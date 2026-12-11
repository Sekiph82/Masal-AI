import Foundation

/// A single reply's raw A/V contract. Call from one serial executor. All timestamps
/// are sample offsets on the 16 kHz mono PCM clock, never wall time or callback arrival.
struct MasalAvatarTimeline {
    static let sampleRate = 16_000
    static let maxTurnSamples = 45 * sampleRate
    static let maxAudioAhead = sampleRate // measured against audible playback, not dequeue
    static let maxPCMChunkSamples = 3_200
    static let maxFrameCount = 4
    static let maxVideoLead = sampleRate / 4
    static let maxVideoLag = 1_280 // 80 ms; tunable after device measurements

    struct PCM: Equatable {
        let revision: UInt64
        let index: UInt32
        let start: Int
        let bytes: Data // signed packed PCM16 little-endian; no WAV header
    }

    struct Frame: Equatable {
        let revision: UInt64
        let pts: Int
        let width: Int
        let height: Int
        let rowBytes: Int
        let bgra: Data // owned bytes, not a live renderer buffer
    }

    enum Phase: Equatable { case idle, streaming, draining, finished, cancelled, visualFallback }
    enum Admission: Equatable { case accepted, stale, malformed, outOfOrder, backpressure, tooLate }

    private(set) var phase: Phase = .idle
    private(set) var revision: UInt64?
    private(set) var renderedThrough = 0
    private var nextIndex: UInt32 = 0
    private var receivedThrough = 0
    private var handedThrough = 0
    private var lastFramePTS = -1
    private var pcm: [PCM] = []
    private var frames: [Frame] = []

    var pendingPCM: Int { pcm.count }
    var pendingFrames: Int { frames.count }

    @discardableResult mutating func begin(revision next: UInt64) -> Bool {
        guard revision.map({ next > $0 }) ?? true else { return false }
        self = Self()
        revision = next
        phase = .streaming
        return true
    }

    mutating func append(_ chunk: PCM) -> Admission {
        guard chunk.revision == revision, phase == .streaming || phase == .visualFallback else { return .stale }
        guard chunk.bytes.count > 0, chunk.bytes.count % 2 == 0,
              chunk.bytes.count / 2 <= Self.maxPCMChunkSamples,
              (0..<Self.maxTurnSamples).contains(chunk.start) else { return .malformed }
        guard chunk.start == receivedThrough, chunk.index == nextIndex else { return .outOfOrder }
        let end = chunk.start + chunk.bytes.count / 2
        guard end <= Self.maxTurnSamples else { return .malformed }
        guard end - renderedThrough <= Self.maxAudioAhead, pcm.count < 32 else { return .backpressure }
        pcm.append(chunk)
        receivedThrough = end
        nextIndex += 1
        return .accepted
    }

    mutating func append(_ frame: Frame) -> Admission {
        guard frame.revision == revision, acceptsVideo else { return .stale }
        guard (1...512).contains(frame.width), (1...512).contains(frame.height),
              (0..<Self.maxTurnSamples).contains(frame.pts),
              (frame.width * 4...frame.width * 4 + 256).contains(frame.rowBytes),
              frame.bgra.count == frame.rowBytes * frame.height else { return .malformed }
        guard frame.pts > lastFramePTS else { return .outOfOrder }
        guard frame.pts >= renderedThrough - Self.maxVideoLag,
              phase != .draining || frame.pts < receivedThrough else { return .tooLate }
        guard frame.pts - renderedThrough <= Self.maxVideoLead else { return .backpressure }
        // At capacity keep already-due and nearest upcoming frames; caller can retry
        // after the consumer advances. No preference for distant frames over the next one.
        guard frames.count < Self.maxFrameCount else { return .backpressure }
        frames.append(frame)
        lastFramePTS = frame.pts
        return .accepted
    }

    /// Pop only for the active, selected audio output; never also play SDK audio.
    mutating func takePCM(revision expected: UInt64) -> PCM? {
        guard revision == expected, phase == .streaming || phase == .draining || phase == .visualFallback,
              !pcm.isEmpty else { return nil }
        let chunk = pcm.removeFirst()
        handedThrough = chunk.start + chunk.bytes.count / 2
        return chunk
    }

    /// A single consumer publishes audible progress. Output sample offsets must
    /// already be converted into the original 16 kHz clock at the audio adapter.
    mutating func advance(revision expected: UInt64, audibleSamples: Int) -> Frame? {
        guard revision == expected, phase == .streaming || phase == .draining || phase == .visualFallback,
              audibleSamples >= renderedThrough, audibleSamples <= handedThrough else { return nil }
        renderedThrough = audibleSamples
        var due: Frame?
        while let first = frames.first, first.pts <= audibleSamples {
            let removed = frames.removeFirst()
            if audibleSamples - removed.pts <= Self.maxVideoLag { due = removed }
        }
        if phase == .draining && audibleSamples == receivedThrough {
            phase = .finished
            frames.removeAll()
        }
        return due
    }

    /// Natural end: retain contiguous audio already queued. Video after the last
    /// audible sample is irrelevant; a renderer may still deliver earlier frames.
    @discardableResult mutating func finishInput(revision expected: UInt64) -> Bool {
        guard revision == expected, phase == .streaming || phase == .visualFallback else { return false }
        frames.removeAll { $0.pts >= receivedThrough }
        phase = renderedThrough == receivedThrough ? .finished : .draining
        return true
    }

    /// A failed renderer must not cause already played audio to replay. The
    /// original audio stays queued and the host selects its existing idle face.
    @discardableResult mutating func useVisualFallback(revision expected: UInt64) -> Bool {
        guard revision == expected, acceptsVideo else { return false }
        frames.removeAll()
        if phase == .streaming { phase = .visualFallback }
        // Prevent late renderer frames even when the audio is already draining.
        rendererEnabled = false
        return true
    }

    private var rendererEnabled = true
    var acceptsVideo: Bool { rendererEnabled && (phase == .streaming || phase == .draining) }

    @discardableResult mutating func cancel(revision expected: UInt64) -> Bool {
        guard revision == expected, phase == .streaming || phase == .draining || phase == .visualFallback
        else { return false }
        phase = .cancelled
        pcm.removeAll()
        frames.removeAll()
        return true
    }
}
