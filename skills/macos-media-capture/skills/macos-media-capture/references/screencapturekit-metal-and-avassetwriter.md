# ScreenCaptureKit, Zero-Copy Metal Compositing, SDK 27 AVAssetWriter & Floating HUDs

Verified Swift 6.4 (`v6`) patterns for **macOS 27.2+ ("Golden Gate")** screen capture, zero-copy `IOSurface` + `CVMetalTextureCache` compositing, SDK 27 `AVFoundation` concurrency-safe receivers, on-device ANE `SpeechAnalyzer`, coordinate-space math, self-excluded `NSPanel` HUDs, and `Carbon.HIToolbox` global hotkeys.

---

## 1. Gear 1: `SCRecordingOutput` + 15-Second `SCClipBufferingOutput`

`SCRecordingOutput` MUST be added **before** `stream.startCapture()`, whereas `SCClipBufferingOutput` MUST be added **after** `stream.startCapture()` completes (`stream.isCapturing == true`):

```swift
import AVFoundation
import ScreenCaptureKit

final class DirectCaptureBridge: NSObject, SCStreamDelegate, SCRecordingOutputDelegate, SCClipBufferingOutputDelegate, @unchecked Sendable {
    private let lock = NSLock()
    private var startCont: CheckedContinuation<Void, any Error>?
    private var finishCont: CheckedContinuation<Void, any Error>?

    nonisolated(nonsending) func start(stream: SCStream) async throws {
        try await withCheckedThrowingContinuation { cont in
            lock.withLock { startCont = cont }
            stream.startCapture { [weak self] error in
                if let error { self?.takeStart()?.resume(throwing: error) }
            }
        }
    }

    nonisolated(nonsending) func stop(stream: SCStream) async throws {
        try await withCheckedThrowingContinuation { cont in
            lock.withLock { finishCont = cont }
            stream.stopCapture { [weak self] error in
                if let error { self?.takeFinish()?.resume(throwing: error) }
            }
        }
    }

    private func takeStart() -> CheckedContinuation<Void, any Error>? {
        lock.withLock { defer { startCont = nil }; return startCont }
    }

    private func takeFinish() -> CheckedContinuation<Void, any Error>? {
        lock.withLock { defer { finishCont = nil }; return finishCont }
    }

    func recordingOutputDidStartRecording(_ output: SCRecordingOutput) {
        takeStart()?.resume(returning: ())
    }

    func recordingOutputDidFinishRecording(_ output: SCRecordingOutput) {
        takeFinish()?.resume(returning: ())
    }

    func recordingOutput(_ output: SCRecordingOutput, didFailWithError error: any Error) {
        takeStart()?.resume(throwing: error)
        takeFinish()?.resume(throwing: error)
    }

    func stream(_ stream: SCStream, didStopWithError error: any Error) {
        takeStart()?.resume(throwing: error)
        takeFinish()?.resume(throwing: error)
    }
}

// Usage:
// 1. Configure SCRecordingOutputConfiguration (mixesAudioWithMicrophone = !separateAudioTracks)
// 2. try stream.addRecordingOutput(recOutput)        // BEFORE startCapture()
// 3. try await bridge.start(stream: stream)          // Starts stream & awaits recordingOutputDidStartRecording
// 4. let clip = SCClipBufferingOutput(delegate: bridge)
//    try stream.addClipBufferingOutput(clip)         // AFTER startCapture() (stream.isCapturing == true)
// 5. On stop: try? stream.removeClipBufferingOutput(clip); try await bridge.stop(stream: stream)
```

---

## 2. Gear 2: Zero-Copy `IOSurface` + `CVMetalTextureCache` & Runtime `.metal` Shaders

Never read back `CVPixelBuffer` bytes to CPU RAM during real-time compositing. Allocate `IOSurface`-backed `32BGRA` buffers and bind them directly to `MTLTexture` via `CVMetalTextureCacheCreateTextureFromImage`:

```swift
import CoreVideo
import Metal

func makeIOSurfacePixelBuffer(width: Int, height: Int) throws -> CVPixelBuffer {
    let evenW = max(2, width & ~1)
    let evenH = max(2, height & ~1)
    let attrs: [CFString: Any] = [
        kCVPixelBufferIOSurfacePropertiesKey: [:] as CFDictionary,
        kCVPixelBufferMetalCompatibilityKey: true,
    ]
    var pb: CVPixelBuffer?
    let rc = CVPixelBufferCreate(
        kCFAllocatorDefault,
        evenW,
        evenH,
        kCVPixelFormatType_32BGRA,
        attrs as CFDictionary,
        &pb
    )
    guard rc == kCVReturnSuccess, let pixelBuffer = pb else {
        throw CocoaError(.fileWriteUnknown)
    }
    return pixelBuffer
}

func makeMetalTexture(
    from pixelBuffer: CVPixelBuffer,
    cache: CVMetalTextureCache,
    usage: MTLTextureUsage
) -> (CVMetalTexture, MTLTexture)? {
    let width = CVPixelBufferGetWidth(pixelBuffer)
    let height = CVPixelBufferGetHeight(pixelBuffer)
    let attrs: [CFString: Any] = [kCVMetalTextureUsage: usage.rawValue]
    var cvTex: CVMetalTexture?
    let rc = CVMetalTextureCacheCreateTextureFromImage(
        kCFAllocatorDefault,
        cache,
        pixelBuffer,
        attrs as CFDictionary,
        .bgra8Unorm,
        width,
        height,
        0,
        &cvTex
    )
    guard rc == kCVReturnSuccess, let cvTex, let mtlTex = CVMetalTextureGetTexture(cvTex) else {
        return nil
    }
    // Retain `cvTex` until the MTLCommandBuffer finishes!
    return (cvTex, mtlTex)
}
```

### Runtime User `.metal` Compute Kernel Contract
Compile user-authored `.metal` files from `<HOME>/.config/<app>/shaders/*.metal` at runtime using `device.makeLibrary(source: sourceText, options: nil)` against a stable ABI:

```metal
#include <metal_stdlib>
using namespace metal;

struct FilterParams {
    float timeSeconds;
    float intensity;
    float paramA;
    float paramB;
};

kernel void custom_filter(
    texture2d<half, access::read> inTex [[texture(0)]],
    texture2d<half, access::write> outTex [[texture(1)]],
    constant FilterParams &params [[buffer(0)]],
    uint2 gid [[thread_position_in_grid]]
) {
    if (gid.x >= outTex.get_width() || gid.y >= outTex.get_height()) { return; }
    half4 color = inTex.read(gid);
    outTex.write(color, gid);
}
```

---

## 3. SDK 27 Concurrency-Safe `AVAssetWriter` & `AVAssetReader`

In Swift 6.4 (`macOS 27+` / `iOS 27+`), replace deprecated `AVAssetWriter.add(_:)` / `AVAssetWriterInputPixelBufferAdaptor` / `AVAssetReader.copyNextSampleBuffer()` with `PixelBufferReceiver`, `SampleBufferReceiver`, and `OutputProvider`:

```swift
import AVFoundation
import CoreMedia
import CoreVideo

// Writing video + N audio tracks:
let writer = try AVAssetWriter(outputURL: outputURL, fileType: .mov)
let videoInput = AVAssetWriterInput(mediaType: .video, outputSettings: [
    AVVideoCodecKey: AVVideoCodecType.hevc,
    AVVideoWidthKey: evenWidth,
    AVVideoHeightKey: evenHeight,
])
let videoReceiver = writer.inputPixelBufferReceiver(for: videoInput, pixelBufferAttributes: nil)

let audioInput = AVAssetWriterInput(mediaType: .audio, outputSettings: [
    AVFormatIDKey: kAudioFormatMPEG4AAC,
    AVSampleRateKey: 48_000,
    AVNumberOfChannelsKey: 2,
    AVEncoderBitRateKey: 192_000,
])
let audioReceiver = writer.inputReceiver(for: audioInput)
try writer.start()

// Real-time capture callback (non-blocking; drops frame truthfully under backpressure):
// let ro = CVReadOnlyPixelBuffer(unsafeBuffer: pixelBuffer)
// _ = try videoReceiver.appendImmediately(ro, with: pts)

// Offline / synthetic test loop (awaits backpressure; never drops frames):
// try await videoReceiver.append(ro, with: pts)
// try await audioReceiver.append(readyAudioSampleBuffer)

// Finalize:
// videoReceiver.finish()
// audioReceiver.finish()
// await writer.finishWriting()
```

### On-Device ANE Transcription (`AVAssetReader.outputProvider` $\rightarrow$ `SpeechAnalyzer`)
For macOS 27+ on-device Apple Neural Engine transcription (`.srt` / `.vtt`):
1. Check `SpeechTranscriber.isAvailable` and resolve a supported locale via `await SpeechTranscriber.supportedLocale(equivalentTo: .current)`.
2. Extract PCM audio from any `.mp4` / `.mov` via `AVAssetReader` + `AVAssetReaderTrackOutput` + `reader.outputProvider(for: trackOutput)` + `try reader.start()`, iterating `while let readyBuf = try await provider.next()`.
3. Convert each `CMReadySampleBuffer` to `AVAudioPCMBuffer` in `SpeechAnalyzer.bestAvailableAudioFormat(compatibleWith: [transcriber])` and yield `AnalyzerInput(buffer:)` into an `AsyncStream<AnalyzerInput>` fed to `SpeechAnalyzer(modules: [transcriber])`.

---

## 4. Coordinate-Space Conversion & Even-Pixel Clamping

```swift
import AppKit

/// Converts a drag rectangle in AppKit screen points (bottom-left origin)
/// into ScreenCaptureKit `sourceRect` points (top-left origin of `screen`).
func appKitRectToSCSourceRect(_ selectionInScreenPoints: CGRect, on screen: NSScreen) -> CGRect {
    let screenFrame = screen.frame
    let localX = selectionInScreenPoints.minX - screenFrame.minX
    let localTopY = screenFrame.maxY - selectionInScreenPoints.maxY
    return CGRect(
        x: max(0, localX),
        y: max(0, localTopY),
        width: max(2, selectionInScreenPoints.width),
        height: max(2, selectionInScreenPoints.height)
    )
}

/// Computes even VideoToolbox-safe pixel dimensions from logical points.
func evenPixelDimensions(points: CGSize, pointPixelScale: CGFloat) -> (width: Int, height: Int) {
    let scale = max(1.0, pointPixelScale)
    let rawW = Int((points.width * scale).rounded(.down))
    let rawH = Int((points.height * scale).rounded(.down))
    return (width: max(2, rawW & ~1), height: max(2, rawH & ~1))
}
```

---

## 5. Self-Excluded Liquid Glass `NSPanel` HUD & `Carbon.HIToolbox` Hotkeys

```swift
import AppKit
import Carbon.HIToolbox

@MainActor
func makeSelfExcludedHUDPanel(frame: NSRect, ignoresClicks: Bool = false) -> NSPanel {
    let panel = NSPanel(
        contentRect: frame,
        styleMask: [.borderless, .nonactivatingPanel],
        backing: .buffered,
        defer: false
    )
    panel.isFloatingPanel = true
    panel.level = .statusBar
    panel.backgroundColor = .clear
    panel.isOpaque = false
    panel.hasShadow = false
    panel.hidesOnDeactivate = false
    panel.ignoresMouseEvents = ignoresClicks
    panel.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .stationary]
    // Critical: WindowServer excludes this panel from ScreenCaptureKit display streams.
    panel.sharingType = .none
    return panel
}
```

- **Global Hotkeys (`Carbon.HIToolbox`)**: Call `InstallEventHandler(GetApplicationEventTarget(), ...)` for `kEventClassKeyboard` / `kEventHotKeyPressed` and register shortcuts via `RegisterEventHotKey(keyCode, modifiers, hotKeyID, GetApplicationEventTarget(), 0, &hotKeyRef)`. Requires zero Accessibility TCC prompts.
- **Swift 6.4 Teardown**: Declare `isolated deinit` on your `@MainActor` hotkey manager class so `UnregisterEventHotKey` and `RemoveEventHandler` run safely on the main actor without non-`Sendable` pointer diagnostics.
