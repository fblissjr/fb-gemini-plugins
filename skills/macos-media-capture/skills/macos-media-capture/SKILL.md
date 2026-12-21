---
name: macos-media-capture
description: >-
  Verified Swift 6.4 & macOS 27.2+ media capture rules: Two-Gear
  ScreenCaptureKit (SCRecordingOutput, SCClipBufferingOutput), zero-copy
  IOSurface + Metal shaders, SDK 27 AVAssetWriter/AVAssetReader, CoreAudio
  CATapDescription taps & Track-0 mix, ANE SpeechAnalyzer, self-excluded HUDs,
  global hotkeys, and sticky-TCC signing. Use for macOS capture, PiP, or audio taps.
---

# macOS 27.2+ & Swift 6.4 Media Capture (`macos-media-capture`)

Verified invariants for Apple Silicon screen recorders, Metal video compositors, per-app audio taps, and floating capture HUDs targeting **macOS 27.2+ ("Golden Gate")** and **Swift 6.4 (`v6`)**.

## Rule 1 — Two-Gear `ScreenCaptureKit` & Lifecycle Order

- **Gear 1 (`SCRecordingOutput`):** Single display/window/region, standard H.264/HEVC, no custom shaders/PiP.
  - Call `try stream.addRecordingOutput(recordingOutput)` **before** `try await stream.startCapture()`.
  - Set `recConfig.mixesAudioWithMicrophone = !separateAudioTracks` and `streamConfig.excludesCurrentProcessAudio = true`.
  - Do not pair raw `captureDynamicRange = .hdrLocalDisplay`/`.hdrCanonicalDisplay` with `SCRecordingOutput` (fails at registration).
- **Gear 2 (`SCStreamOutput` + `CVMetalTextureCache` + `AVAssetWriter`):** 2+ layers (PiP), custom `.metal` shaders, ProRes (coerce `.mp4` → `.mov`), or per-app `CATapDescription` stems.
  - Allocate output `CVPixelBuffer`s with `kCVPixelBufferIOSurfacePropertiesKey: [:]` and `kCVPixelBufferMetalCompatibilityKey: true`; bind zero-copy via `CVMetalTextureCacheCreateTextureFromImage`.
- **15s Instant Replay (`SCClipBufferingOutput`, macOS 27.0+):** `SCStream` **must be capturing** (`stream.isCapturing == true`) **before** `addClipBufferingOutput`; detach with `removeClipBufferingOutput` before stopping.

## Rule 2 — Coordinate Spaces & Even-Pixel Clamping

- AppKit (`NSScreen.frame`, `NSEvent.mouseLocation`): **bottom-left** of primary screen, **points**.
- `SCStreamConfiguration.sourceRect`: **top-left** of target `SCDisplay`, **logical points**.
- Encoder `width`/`height`: **pixels** (`rect.width * filter.pointPixelScale`), **clamped even ≥ 2**: `max(2, Int((points * scale).rounded(.down)) & ~1)` (VideoToolbox YUV 4:2:0 rejects odd dimensions).

## Rule 3 — Swift 6.4 Real-Time Concurrency Firewall

- Never apply `.defaultIsolation(MainActor.self)` to capture/audio/compositor targets. Consume `CMSampleBuffer`/`CVPixelBuffer` synchronously on dedicated serial `DispatchQueue`s (`qos: .userInteractive`).
- Use SDK 27 APIs: `AVAssetWriter.inputPixelBufferReceiver(for:pixelBufferAttributes:)` / `inputReceiver(for:)` (`appendImmediately` live; `async append` offline/tests) and `AVAssetReader.outputProvider(for:)` (incl. ANE `SpeechAnalyzer` extraction).
- Wrap ObjC callback buffers on the serial queue with `nonisolated(unsafe)` → `CMReadySampleBuffer` / `CVReadOnlyPixelBuffer`.
- Never call `NSLock.lock()`/`unlock()` in `async` functions (`lock.withLock { ... }`). Mark `async` entry points accepting non-`Sendable` SC objects `nonisolated(nonsending)`. Use `isolated deinit` on `@MainActor` classes holding C handles (e.g., `EventHotKeyRef`).

## Rule 4 — `CoreAudio` Process Taps, Planar PCM & Track-0 Master Mix

- **Process taps (`CATapDescription`):** `stereoMixdownOfProcesses` / `stereoGlobalTapButExcludeProcesses` with `bundleIDs`, `isPrivate = true`, `isProcessRestoreEnabled = true`; private aggregate device (`kAudioAggregateDeviceIsPrivateKey`, `kAudioAggregateDeviceTapAutoStartKey`, `kAudioSubTapDriftCompensationKey: true`) via `AudioHardwareSystem.shared.makeProcessTap` / `makeAggregateDevice` + `AudioDeviceCreateIOProcIDWithBlock`.
- **Planar audio bug:** Never read only `abl.first` (non-interleaved stereo puts L in `abl[0]`, R in `abl[1]`). Use the 2-call `CMSampleBufferGetAudioBufferListWithRetainedBlockBuffer` pattern, normalize planar/interleaved Float32 & Int16 to **48 kHz interleaved Float32 stereo**, apply gain, and clamp `[-1.0, 1.0]`.
- **Track-0 Master Mix:** Never feed 2 unsynchronized streams into one `AVAssetWriterInput`. Sum into **Track 0** (with isolated stems on Tracks `1..N` when `separateAudioTracks` is true), apply a short holdoff (e.g., `0.05s`) so silent taps never stall Track 0, and call `flushRemaining()` before `finishWriting()`.
- **TCC pre-flight:** `CGPreflightScreenCaptureAccess()` / `CGRequestScreenCaptureAccess()` and `AVCaptureDevice.requestAccess(for: .audio/.video)` when `.notDetermined`.

## Rule 5 — Self-Excluded HUDs, Global Hotkeys & Sticky TCC

- **Self-invisible `NSPanel`:** `styleMask: [.borderless, .nonactivatingPanel]`, `level = .statusBar` (`.screenSaver` for region picker), `collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .stationary]`, **`sharingType = .none`**. Also exclude own `bundleIdentifier` in `SCContentFilter`.
- **Global hotkeys:** `Carbon.HIToolbox` (`RegisterEventHotKey` + `InstallEventHandler`) — zero Accessibility TCC prompt.
- **Sticky TCC & icon:** Ad-hoc signing invalidates TCC on every rebuild; sign with `Apple Development` or a local self-signed Login Keychain cert. Build continuous-squircle `AppIcon.icns` (`exponent = 5.0`, `824pt` on `1024pt`) via `sips` + `xcrun actool --minimum-deployment-target 27.2`.

## References (Load on Demand)

- [`references/screencapturekit-metal-and-avassetwriter.md`](references/screencapturekit-metal-and-avassetwriter.md): Gear 1/2, `SCClipBufferingOutput`, `IOSurface`/Metal, SDK 27 `AVAssetWriter`/`AVAssetReader` + ANE `SpeechAnalyzer`, HUDs, hotkeys.
- [`references/coreaudio-taps-mixing-and-sticky-tcc.md`](references/coreaudio-taps-mixing-and-sticky-tcc.md): `CATapDescription`, planar/interleaved 48 kHz PCM normalizer, Track-0 mixer, TCC pre-flight, sticky-TCC codesigning, `AppIcon.icns`.
