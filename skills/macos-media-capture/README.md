# macos-media-capture

last updated: 2026-12-09

A **Swift 6.4 & macOS 27.2+ ("Golden Gate") Media Capture, Metal Compositor, CoreAudio Process Tap & AppKit HUD Skill Plugin** (`v0.1.0`) for **Google Antigravity** (`agy` CLI v1.4.0+ and Antigravity App v2.24.0+), **Claude Code**, **Gemini CLI**, and **Gemini Spark** (`Customize > Skills` and Gemini Enterprise).

---

## What It Covers

Building native Apple Silicon screen recorders, capture pipelines, video compositors, or per-app audio tools in **Swift 6.4 (`v6`)** on **macOS 27.2+ ("Golden Gate")** exposes subtle framework contracts that are easy to get wrong from training priors alone:

1. **Two-Gear `ScreenCaptureKit` Architecture**:
   - **Gear 1 (Direct Hardware Fast-Path)**: `SCRecordingOutput` (`addRecordingOutput` *before* `startCapture()`) + optional 15-second `SCClipBufferingOutput` (`addClipBufferingOutput` *after* `startCapture()`), variable frame rate, and `mixesAudioWithMicrophone = false` isolated stems.
   - **Gear 2 (Zero-Copy Metal Compositor)**: `SCStreamOutput` + `AVCaptureVideoDataOutput` composited zero-copy over `IOSurface`-backed `CVPixelBuffer` + `CVMetalTextureCache` + runtime `.metal` compute shaders into SDK 27 `AVAssetWriter.inputPixelBufferReceiver` / `inputReceiver`.
2. **Multi-Stem `CoreAudio` `CATapDescription` & Track-0 Master Mixing**:
   - Zero-driver per-app audio capture (`CATapDescription.bundleIDs` + `isProcessRestoreEnabled = true` + `AudioHardwareSystem.shared.makeProcessTap` + private aggregate device + `AudioDeviceCreateIOProcIDWithBlock`).
   - Safe 2-call `CMSampleBufferGetAudioBufferListWithRetainedBlockBuffer` normalization handling both **non-interleaved planar** (`abl[0]`/`abl[1]`) and **interleaved** Float32 / signed Int16 buffers, 48 kHz linear resampling, and a time-indexed **Track-0 Master Mix** with a `0.05s` silent-tap holdoff so quiet apps never stall the audio pipeline.
3. **Swift 6.4 Real-Time Media Concurrency Firewall**:
   - Keeping `CMSampleBuffer` and `CVPixelBuffer` off `@MainActor`, wrapping buffers via `CMReadySampleBuffer` and `CVReadOnlyPixelBuffer`, using `nonisolated(nonsending)` (`SE-0461`) and `NSLock.withLock`, and running on-device ANE transcription via `AVAssetReader.outputProvider` $\rightarrow$ `SpeechAnalyzer` / `SpeechTranscriber`.
4. **Coordinate Spaces, Self-Excluded Liquid Glass HUDs & Sticky TCC**:
   - Converting AppKit bottom-left points $\leftrightarrow$ `SCStreamConfiguration.sourceRect` top-left points $\leftrightarrow$ Retina even pixel dimensions (`max(2, px & ~1)` for YUV 4:2:0 VideoToolbox encoders).
   - Non-activating, self-excluded (`sharingType = .none`) Liquid Glass `NSPanel` recording strips, toasts, and multi-monitor region selectors, `Carbon.HIToolbox` global hotkeys (zero Accessibility TCC), procedural continuous-squircle `AppIcon.icns`, and persistent local Keychain codesigning so TCC grants survive rebuilds.

This plugin is fully self-contained; it can be used alone or chained with other skills in conversation.

---

## Installation & Setup

### 1. Google Antigravity (`agy` CLI v1.4.0+ & Antigravity App v2.24.0+)

Plugins installed in **Antigravity CLI (`agy`)** and **Antigravity App** share `<HOME>/.gemini/config/plugins/` and synchronize automatically across both surfaces.

```bash
# Install directly from GitHub
agy plugin install https://github.com/fblissjr/fb-gemini-plugins/tree/main/skills/macos-media-capture

# Or install from a local checkout
agy plugin install ./skills/macos-media-capture

# Validate manifest and skill structure
agy plugin validate ./skills/macos-media-capture --strict
```

### 2. Gemini CLI

```bash
gemini skills install https://github.com/fblissjr/fb-gemini-plugins.git --path skills/macos-media-capture/skills/macos-media-capture
```

### 3. Gemini Spark (`Customize > Skills`)

- **Single-file upload**: Upload `skills/macos-media-capture/skills/macos-media-capture/SKILL.md` under **Customize $\rightarrow$ Skills**.
- **Full bundle ZIP (with `references/`)**:
  ```bash
  (cd skills/macos-media-capture/skills/macos-media-capture && zip -r ../../../../macos-media-capture-skill.zip SKILL.md references/)
  ```

---

## Directory Structure

```text
skills/macos-media-capture/
├── plugin.json                                                      # Native Antigravity plugin manifest (v0.1.0)
├── .claude-plugin/
│   └── plugin.json                                                  # Claude Code plugin manifest (v0.1.0)
├── assets/
│   └── logo.svg                                                     # 128x128 square SVG icon for App/Marketplace cards
├── README.md                                                        # Plugin & multi-platform documentation (this file)
└── skills/
    └── macos-media-capture/
        ├── SKILL.md                                                 # Self-contained skill rules (Antigravity + Gemini Spark)
        └── references/
            ├── screencapturekit-metal-and-avassetwriter.md          # Two-Gear SCStream, Metal IOSurface, AVAssetWriter, SpeechAnalyzer, HUDs
            └── coreaudio-taps-mixing-and-sticky-tcc.md              # CATapDescription, planar PCM normalizer, Track-0 mixer, sticky TCC & AppIcon
```
