---
name: macos-media-capture
description: Ground-truth rules and verified Swift 6.4 recipes for macOS 27.2+ ("Golden Gate") and iOS 27.2+ media capture: Two-Gear ScreenCaptureKit (SCRecordingOutput, SCClipBufferingOutput, SCRecordingEditor), zero-copy IOSurface + CVMetalTextureCache compositing and runtime Metal shaders, SDK 27 AVAssetWriter PixelBufferReceiver / SampleBufferReceiver and AVAssetReader outputProvider, CoreAudio CATapDescription process taps with planar/interleaved 48 kHz normalization and Track-0 Master Mix, on-device ANE SpeechAnalyzer transcription, self-excluded floating Liquid Glass NSPanel HUDs, Carbon.HIToolbox global hotkeys, and sticky-TCC local codesigning. Use whenever building or debugging macOS screen recording, display/window/region capture, camera PiP compositing, per-app CoreAudio tapping, multi-track video muxing, or floating capture HUDs.
---

# macOS 27.2+ & Swift 6.4 Media Capture Rules (`macos-media-capture`)

Follow these verified invariants when building native Apple Silicon screen recorders, Metal video compositors, per-app audio capturers, or floating capture HUDs targeting **macOS 27.2+ ("Golden Gate")** and **Swift 6.4 (`v6`)**.

---

## Rule 1 — Two-Gear `ScreenCaptureKit` Architecture & Lifecycle Order

Choose between two deterministic execution gears based on the scene graph:

1. **Gear 1 — Direct Hardware Fast-Path (`SCRecordingOutput`)**:
   - Use when capturing a single display, window, or region with zero custom pixel shaders, zero multi-layer PiP, standard H.264/HEVC, and standard system/mic audio.
   - **Registration order (strict)**: Call `try stream.addRecordingOutput(recordingOutput)` **before** `try await stream.startCapture()` so the very first frame and audio packet land in the file.
   - Set `recConfig.mixesAudioWithMicrophone = !separateAudioTracks` (`false` yields isolated system + mic tracks; `true` yields a single mixed track).
   - Always set `streamConfig.excludesCurrentProcessAudio = true` so app UI sounds never feed back into system audio.
   - **HDR caveat**: Do not combine raw `captureDynamicRange = .hdrLocalDisplay` / `.hdrCanonicalDisplay` with `SCRecordingOutput` unless using a supported SDR/HDR10 recording preset; raw HDR fails at `addRecordingOutput`.
2. **Gear 2 — Zero-Copy Metal Compositor (`SCStreamOutput` + `CVMetalTextureCache` + `AVAssetWriter`)**:
   - Use when layering 2+ visual sources (Display + Continuity/Mac Camera PiP), running GPU/custom `.metal` filters, recording ProRes 422/4444 (coerce `.mp4` $\rightarrow$ `.mov`), or routing per-app `CoreAudio` `CATapDescription` stems.
   - Allocate output `CVPixelBuffer`s with `kCVPixelBufferIOSurfacePropertiesKey: [:]` and `kCVPixelBufferMetalCompatibilityKey: true`, and bind textures zero-copy via `CVMetalTextureCacheCreateTextureFromImage`.
3. **Rolling 15-Second Instant Replay (`SCClipBufferingOutput`, macOS 27.0+)**:
   - **Registration order (strict)**: `SCStream` **must be actively capturing** (`stream.isCapturing == true`) **before** calling `try stream.addClipBufferingOutput(clipOutput)`.
   - Works in Gear 1, Gear 2, and zero-disk-write Standby Replay mode (stream with only `SCClipBufferingOutput` attached). Always detach via `try? stream.removeClipBufferingOutput(clipOutput)` before stopping.

---

## Rule 2 — Coordinate Spaces & VideoToolbox Even-Pixel Clamping

1. **Three Coordinate Spaces on macOS**:
   - **AppKit Screen Coordinates (`NSScreen.frame`, `NSEvent.mouseLocation`)**: Origin at **bottom-left** of the primary screen, in **points**.
   - **`ScreenCaptureKit` `SCStreamConfiguration.sourceRect`**: Origin at **top-left** of the target `SCDisplay`, in **display logical points**.
   - **Encoder Pixel Dimensions (`SCStreamConfiguration.width` / `.height`, `AVAssetWriterInput`)**: Measured in **pixels** (`rect.width * filter.pointPixelScale`).
2. **Even-Pixel Clamping (Mandatory)**:
   - Hardware VideoToolbox YUV 4:2:0 encoders reject odd pixel widths or heights. Always clamp pixel dimensions to even integers $\ge 2$: `max(2, Int((points * scale).rounded(.down)) & ~1)`.

---

## Rule 3 — Swift 6.4 Real-Time Media Concurrency Firewall

1. **Keep Media Engines Non-`@MainActor`**:
   - Never apply `.defaultIsolation(MainActor.self)` to capture, audio, compositor, or post-processing targets.
   - Consume `CMSampleBuffer` and `CVPixelBuffer` **synchronously on dedicated serial `DispatchQueue`s** (`qos: .userInteractive`); never pass raw C media buffers across actor boundaries into UI layers.
2. **Use SDK 27 Concurrency-Safe `AVFoundation` & `CoreMedia` APIs**:
   - Prefer `AVAssetWriter.inputPixelBufferReceiver(for:pixelBufferAttributes:)` and `AVAssetWriter.inputReceiver(for:)` over deprecated `add(_:)` / `append(_:)`.
   - Use **`appendImmediately(_:with:)`** for real-time live capture (drops frames truthfully under backpressure) and **`async append(_:with:)`** for offline / synthetic test loops so tight loops never drop frames.
   - For `AVAssetReader` (including audio extraction for on-device ANE `SpeechAnalyzer` / `SpeechTranscriber`), use `reader.outputProvider(for: trackOutput)` + `try reader.start()` + `while let buf = try await provider.next() { ... }`.
   - Wrap ObjC callback buffers on the serial queue via `nonisolated(unsafe) let sbuf = sampleBuffer` $\rightarrow$ `CMReadySampleBuffer<CMSampleBuffer.DynamicContent>(unsafeBuffer: sbuf)` and `CVReadOnlyPixelBuffer(unsafeBuffer: px)`.
3. **Swift 6.4 Lock & Region-Isolation Hygiene**:
   - Never call `NSLock.lock()` / `unlock()` inside an `async` function (`NS_SWIFT_UNAVAILABLE_FROM_ASYNC`); always use `lock.withLock { ... }`.
   - Mark `async` methods/initializers receiving non-`Sendable` `SCStream` / `SCContentFilter` / `SCStreamConfiguration` as **`nonisolated(nonsending)`** (`SE-0461`).
   - Use **`isolated deinit`** on `@MainActor` classes holding non-`Sendable` C handles (e.g., Carbon `EventHotKeyRef`).

---

## Rule 4 — `CoreAudio` Process Taps, Planar PCM Normalization & Track-0 Master Mix

1. **Zero-Driver Per-App Audio Taps (`CATapDescription`, macOS 26/27+)**:
   - Use `CATapDescription(stereoMixdownOfProcesses: [])` (include) or `CATapDescription(stereoGlobalTapButExcludeProcesses: [])` (exclude), set `bundleIDs`, `isPrivate = true`, `isProcessRestoreEnabled = true`, and create a private aggregate device (`kAudioAggregateDeviceIsPrivateKey`, `kAudioAggregateDeviceTapAutoStartKey`, `kAudioSubTapDriftCompensationKey: true`) via `AudioHardwareSystem.shared.makeProcessTap` / `makeAggregateDevice` + `AudioDeviceCreateIOProcIDWithBlock`.
2. **Never Read Only `abl.first` (Planar Audio Bug)**:
   - CoreAudio taps and `SCStream` audio callbacks frequently deliver **non-interleaved planar** stereo (`kAudioFormatFlagIsNonInterleaved`) across 2 separate `AudioBuffer` entries (`abl[0]` = Left, `abl[1]` = Right). Reading only `abl.first` drops the right channel.
   - Always extract via the 2-call `CMSampleBufferGetAudioBufferListWithRetainedBlockBuffer` pattern (holding the retained `CMBlockBuffer` until copying completes), normalize both planar and interleaved Float32 / signed Int16 into **48 kHz interleaved Float32 stereo**, apply gain, and clamp to `[-1.0, 1.0]`.
3. **Track-0 Master Mix Without Silent-Tap Stalls**:
   - Never feed two unsynchronized audio streams directly into the same `AVAssetWriterInput` (timestamp collisions cause silent drops).
   - When 2+ audio sources are active in Gear 2, sum them in a time-indexed 48 kHz stereo Float32 mixer into **Track 0 (Master Mix)**—and when `separateAudioTracks` is enabled, also write isolated stems to **Tracks `1..N`**.
   - Use a short holdoff window (e.g. `0.05s`) for peers that have stopped emitting samples so an idle/silent per-app `CATap` never stalls Track 0 emission, and call `flushRemaining()` before `AVAssetWriter.finishWriting()`.
4. **TCC Permission Pre-Flight**:
   - Before starting capture, check `CGPreflightScreenCaptureAccess()` / `CGRequestScreenCaptureAccess()` for screen capture, and call `AVCaptureDevice.requestAccess(for: .audio)` / `.video` when status is `.notDetermined` (failing fast with an actionable message if `.denied` / `.restricted`).

---

## Rule 5 — Self-Excluded Liquid Glass HUDs, Global Hotkeys & Sticky TCC Signing

1. **Self-Invisible Floating HUDs & Region Overlays**:
   - Configure every floating recording strip, toast, countdown, and multi-monitor region-selection `NSPanel` with:
     - `styleMask: [.borderless, .nonactivatingPanel]`
     - `level = .statusBar` (or `.screenSaver` for region selection)
     - `collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .stationary]`
     - **`sharingType = .none`** (WindowServer excludes the panel from `ScreenCaptureKit` captures)
   - Also filter out your app's own `Bundle.main.bundleIdentifier` windows in `SCContentFilter(display:excludingWindows:)`.
2. **Global Hotkeys Without Accessibility TCC**:
   - Register system-wide shortcuts (e.g. Record/Stop, Region, Marker, Save Replay) via `Carbon.HIToolbox` (`RegisterEventHotKey` + `InstallEventHandler`), which requires zero Accessibility privacy prompts.
3. **Sticky TCC Code Signing & Continuous-Squircle `AppIcon.icns`**:
   - Ad-hoc signing (`codesign -s -`) invalidates Screen Recording and Microphone TCC grants on every rebuild. Sign `.app` bundles with an `Apple Development` cert or an auto-bootstrapped self-signed local certificate in Login Keychain so TCC grants stick across rebuilds.
   - Generate macOS 27 continuous-squircle (`exponent = 5.0`, `824pt` on `1024pt` canvas) `AppIcon.icns` via `sips` + `xcrun actool --platform macosx --minimum-deployment-target 27.2` (with `iconutil -c icns` fallback and `-module-cache-path` redirected to `/tmp` when running Swift icon scripts inside sandboxes).

---

## Progressive-Disclosure Reference Guides

Load the relevant reference guide when implementing concrete pipelines:

- **[`references/screencapturekit-metal-and-avassetwriter.md`](references/screencapturekit-metal-and-avassetwriter.md)**: Verified Swift 6.4 recipes for Gear 1 `SCRecordingOutput` + `SCClipBufferingOutput`, Gear 2 `IOSurface` + `CVMetalTextureCache` + runtime `.metal` shaders, SDK 27 `AVAssetWriter` / `AVAssetReader` + ANE `SpeechAnalyzer`, coordinate-space conversion, self-excluded Liquid Glass `NSPanel` HUDs, and `Carbon.HIToolbox` hotkeys.
- **[`references/coreaudio-taps-mixing-and-sticky-tcc.md`](references/coreaudio-taps-mixing-and-sticky-tcc.md)**: Verified Swift 6.4 recipes for `CATapDescription` + private aggregate device + `AudioDeviceCreateIOProcIDWithBlock`, 2-call `CMSampleBufferGetAudioBufferListWithRetainedBlockBuffer` planar/interleaved PCM normalizer & 48 kHz resampler, Track-0 Master Mixer with silent-tap holdoff, `AVCaptureDevice.requestAccess` pre-flight, and sticky-TCC local codesigning + `AppIcon.icns` packaging.
