# CoreAudio Process Taps, Planar PCM Normalization, Track-0 Mixing & Sticky TCC

Verified Swift 6.4 (`v6`) patterns for **macOS 27.2+** zero-driver per-app `CoreAudio` `CATapDescription` audio taps, planar/interleaved 48 kHz stereo PCM normalization, time-indexed Track-0 master mixing without silent-tap stalls, TCC permission pre-flight, continuous-squircle `AppIcon.icns`, and sticky-TCC local codesigning.

---

## 1. Zero-Driver Per-App `CoreAudio` Process Taps (`CATapDescription`)

macOS 26/27+ captures or excludes specific applications by bundle ID with zero virtual audio drivers:

```swift
import CoreAudio
import CoreMedia
import Foundation

func startProcessTap(
    id: String,
    bundleIDs: [String],
    isExclusive: Bool,
    ioQueue: DispatchQueue,
    onInput: @escaping @Sendable (UnsafeMutableAudioBufferListPointer, AudioStreamBasicDescription, CMTime) -> Void
) throws -> (AudioHardwareTap, AudioHardwareAggregateDevice, AudioDeviceIOProcID) {
    let tapDesc: CATapDescription = isExclusive
        ? CATapDescription(stereoGlobalTapButExcludeProcesses: [])
        : CATapDescription(stereoMixdownOfProcesses: [])
    tapDesc.name = "AppTap-\(id)"
    tapDesc.bundleIDs = bundleIDs
    tapDesc.isExclusive = isExclusive
    tapDesc.isPrivate = true
    tapDesc.isProcessRestoreEnabled = true
    tapDesc.muteBehavior = .unmuted

    guard let tap = try AudioHardwareSystem.shared.makeProcessTap(description: tapDesc) else {
        throw CocoaError(.fileReadUnknown)
    }
    let tapUID = try tap.uid
    let tapFormat = try tap.format

    let aggDesc: [String: Any] = [
        kAudioAggregateDeviceNameKey: "AppTapAgg-\(id)",
        kAudioAggregateDeviceUIDKey: "com.example.tap.\(UUID().uuidString.lowercased())",
        kAudioAggregateDeviceIsPrivateKey: true,
        kAudioAggregateDeviceTapAutoStartKey: true,
        kAudioAggregateDeviceTapListKey: [
            [
                kAudioSubTapUIDKey: tapUID,
                kAudioSubTapDriftCompensationKey: true,
            ]
        ],
    ]
    guard let agg = try AudioHardwareSystem.shared.makeAggregateDevice(description: aggDesc) else {
        try? AudioHardwareSystem.shared.destroyProcessTap(tap)
        throw CocoaError(.fileReadUnknown)
    }

    var procID: AudioDeviceIOProcID?
    let rc = AudioDeviceCreateIOProcIDWithBlock(&procID, agg.id, ioQueue) { _, inInputData, inInputTime, _, _ in
        let abl = UnsafeMutableAudioBufferListPointer(UnsafeMutablePointer(mutating: inInputData))
        let hostTime = inInputTime.pointee.mHostTime
        let pts = hostTime > 0
            ? CMClock.convertSystemUnitsToHostTime(hostTime)
            : CMClockGetTime(CMClock.hostTimeClock)
        onInput(abl, tapFormat, pts)
    }
    guard rc == noErr, let validProcID = procID else {
        try? AudioHardwareSystem.shared.destroyAggregateDevice(agg)
        try? AudioHardwareSystem.shared.destroyProcessTap(tap)
        throw NSError(domain: NSOSStatusErrorDomain, code: Int(rc))
    }
    try agg.start(IOProcID: validProcID)
    return (tap, agg, validProcID)
}
```

---

## 2. Planar + Interleaved PCM Extraction (`CMSampleBufferGetAudioBufferListWithRetainedBlockBuffer`)

Never read only `abl.first` from a CoreAudio tap or `SCStream` audio callback—macOS frequently delivers **non-interleaved planar** stereo (`kAudioFormatFlagIsNonInterleaved`) where `abl[0]` is Left and `abl[1]` is Right.

Use the safe 2-call `CMSampleBufferGetAudioBufferListWithRetainedBlockBuffer` pattern (holding `retainedBlock` alive until copying completes):

```swift
import CoreMedia

func extractAudioBufferList(
    from sampleBuffer: CMSampleBuffer,
    body: (UnsafeMutableAudioBufferListPointer, AudioStreamBasicDescription, Int, CMTime) -> Void
) {
    guard CMSampleBufferIsValid(sampleBuffer),
          let fmtDesc = CMSampleBufferGetFormatDescription(sampleBuffer),
          let asbdPtr = CMAudioFormatDescriptionGetStreamBasicDescription(fmtDesc) else {
        return
    }
    var neededSize = 0
    let sizeRC = CMSampleBufferGetAudioBufferListWithRetainedBlockBuffer(
        sampleBuffer,
        bufferListSizeNeededOut: &neededSize,
        bufferListOut: nil,
        bufferListSize: 0,
        blockBufferAllocator: kCFAllocatorDefault,
        blockBufferMemoryAllocator: kCFAllocatorDefault,
        flags: kCMSampleBufferFlag_AudioBufferList_Assure16ByteAlignment,
        blockBufferOut: nil
    )
    guard (sizeRC == noErr || sizeRC == kCMSampleBufferError_BufferHasNoSampleSizes),
          neededSize >= MemoryLayout<AudioBufferList>.size else {
        return
    }

    let rawMem = UnsafeMutableRawPointer.allocate(
        byteCount: neededSize,
        alignment: MemoryLayout<AudioBufferList>.alignment
    )
    defer { rawMem.deallocate() }
    let ablPtr = rawMem.bindMemory(to: AudioBufferList.self, capacity: 1)

    var retainedBlock: CMBlockBuffer?
    let fillRC = CMSampleBufferGetAudioBufferListWithRetainedBlockBuffer(
        sampleBuffer,
        bufferListSizeNeededOut: nil,
        bufferListOut: ablPtr,
        bufferListSize: neededSize,
        blockBufferAllocator: kCFAllocatorDefault,
        blockBufferMemoryAllocator: kCFAllocatorDefault,
        flags: kCMSampleBufferFlag_AudioBufferList_Assure16ByteAlignment,
        blockBufferOut: &retainedBlock
    )
    guard fillRC == noErr else { return }

    body(
        UnsafeMutableAudioBufferListPointer(ablPtr),
        asbdPtr.pointee,
        Int(CMSampleBufferGetNumSamples(sampleBuffer)),
        CMSampleBufferGetPresentationTimeStamp(sampleBuffer)
    )
    _ = retainedBlock
}
```

### Normalization Checklist
1. **Planar (`(asbd.mFormatFlags & kAudioFormatFlagIsNonInterleaved) != 0`)**: Interleave `abl[0]` (L) and `abl.count > 1 ? abl[1] : abl[0]` (R).
2. **Interleaved**: Read `abl[0]` with `channels = max(1, Int(asbd.mChannelsPerFrame))`; duplicate mono to `[s, s]`, or take channels `0` & `1`.
3. **Sample Types**: Support both `Float32` (`kAudioFormatFlagIsFloat`) and signed 16-bit integer (`kAudioFormatFlagIsSignedInteger` with `mBitsPerChannel == 16`, scaling by `1.0 / 32768.0`).
4. **Resampling & Gain**: Linear-resample to `48_000 Hz` when `abs(srcRate - 48_000) > 1.0`, multiply by `linearGain = pow(10.0, gainDB / 20.0)`, and clamp to `[-1.0, 1.0]`.
5. **Rebuild `CMReadySampleBuffer`**: Pack into `CMBlockBufferCreateWithMemoryBlock` + `CMAudioSampleBufferCreateReadyWithPacketDescriptions` $\rightarrow$ `CMReadySampleBuffer<CMSampleBuffer.DynamicContent>(unsafeBuffer: sbuf)`.

---

## 3. Track-0 Master Mix Without Silent-Tap Stalls

When 2+ audio sources are active in a custom `AVAssetWriter` pipeline:
- **Track Layout**:
  - `0` sources $\rightarrow$ `0` tracks.
  - `1` source $\rightarrow$ `1` track (Track 0 normalized).
  - `>= 2` sources & `!separateAudioTracks` $\rightarrow$ `1` track (Track 0 Master Mix).
  - `>= 2` sources & `separateAudioTracks` $\rightarrow$ `1 + N` tracks (**Track 0 Master Mix** so QuickTime/Finder/browsers play all audio immediately + **Tracks `1..N` isolated stems** for NLE editing).
- **Silent-Tap Holdoff Rule**:
  - Buffer per-source 48 kHz stereo Float32 samples behind an `NSLock.withLock` queue and emit `1024`-frame packets with monotonic PTS (`basePTS + emittedFrames / 48000`).
  - Only wait for a peer source that has `< 1024` frames buffered if `(nowUptime - peerLastIngestUptime) < 0.05` (or within `0.05s` of the first packet on startup). Once a quiet app or muted tap exceeds the `0.05s` holdoff, emit immediately so Track 0 never stalls.
  - Cap each per-source FIFO (e.g., 2 seconds) to prevent runaway latency, and drain remaining buffered samples via `flushRemaining()` right before `AVAssetWriter.finishWriting()`.

---

## 4. TCC Permission Pre-Flight (`ScreenCaptureKit`, Microphone & Camera)

Before starting a capture session:
1. **Screen Recording**: `CGPreflightScreenCaptureAccess() || CGRequestScreenCaptureAccess()`.
2. **Microphone / Camera**: Check `AVCaptureDevice.authorizationStatus(for: .audio)` (or `.video` when a camera PiP source is enabled):
   - `.notDetermined` $\rightarrow$ `let granted = await AVCaptureDevice.requestAccess(for: .audio)` (throw a clear actionable error if `!granted`).
   - `.denied` / `.restricted` $\rightarrow$ fail fast with the exact System Settings path rather than letting `SCStream` or `AVCaptureSession` silently record empty audio/black frames.

---

## 5. Sticky-TCC Local Code Signing & Continuous-Squircle `AppIcon.icns`

1. **Sticky TCC Across Rebuilds**:
   - macOS binds `Screen Recording` (`kTCCServiceScreenCapture`) and `Microphone` (`kTCCServiceMicrophone`) permissions to the app bundle's code-signing designated requirement.
   - Ad-hoc signing (`codesign -s -`) changes the CDHash on every compile and breaks TCC trust.
   - Create a 10-year self-signed local Code Signing certificate in Login Keychain (e.g., `MyApp Local Dev` with `extendedKeyUsage = codeSigning`), sign the bundle with `codesign --force --deep --options runtime --sign "<Identity>" MyApp.app`, and verify with `codesign --verify --strict --verbose=2 MyApp.app`.
   - Always fall back gracefully to ad-hoc signing only when Login Keychain is inaccessible (e.g. headless CI/sandbox).
2. **macOS 27 Continuous-Squircle `AppIcon.icns`**:
   - Render a `1024x1024` PNG using a continuous superellipse (`exponent = 5.0`, `824pt` box centered on `1024pt` canvas), resize via `sips` into `16/32/128/256/512` (`1x` and `@2x`), and compile with `xcrun actool --platform macosx --minimum-deployment-target 27.2 --app-icon AppIcon` (falling back to `iconutil -c icns` if `actool` is unavailable).
   - When running a Swift icon generator script inside a restricted sandbox, compile with `CLANG_MODULE_CACHE_PATH="$WORK_DIR/clang-modcache" xcrun swiftc -disable-sandbox -module-cache-path "$WORK_DIR/swift-modcache"` so it never touches `/var/folders/.../clang/ModuleCache`.
