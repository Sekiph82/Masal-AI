import Foundation

/// Small anonymous-media protocol for a future paired-device benchmark.
/// It neither opens a connection nor touches the live app or its settings.
struct MasalWatchPreviewInbox {
    static let maxEnvelopeBytes = 24 * 1024 // a bench cap, not an Apple transport guarantee
    private(set) var session: UUID?
    private(set) var timeline = MasalAvatarTimeline()

    struct Envelope: Codable {
        enum Kind: String, Codable { case begin, audio, image, finish, cancel }
        let version: Int
        let session: UUID
        let revision: UInt64
        let kind: Kind
        var index: UInt32? = nil
        var sample: Int? = nil
        var width: Int? = nil
        var height: Int? = nil
        var payload: Data? = nil
    }

    @discardableResult mutating func enterForeground() -> UUID {
        let fresh = UUID()
        timeline = .init()
        session = fresh
        return fresh
    }

    mutating func leaveForeground() {
        session = nil
        timeline = .init()
    }

    mutating func receive(_ bytes: Data) -> MasalAvatarTimeline.Admission {
        guard let session else { return .stale }
        guard !bytes.isEmpty, bytes.count <= Self.maxEnvelopeBytes,
              let m = try? PropertyListDecoder().decode(Envelope.self, from: bytes),
              m.version == 1, m.revision > 0 else { return .malformed }
        guard m.session == session else { return .stale }
        switch m.kind {
        case .begin, .finish, .cancel:
            guard m.index == nil, m.sample == nil, m.width == nil, m.height == nil, m.payload == nil
            else { return .malformed }
            switch m.kind {
            case .begin: return timeline.begin(revision: m.revision) ? .accepted : .stale
            case .finish: return timeline.finishInput(revision: m.revision) ? .accepted : .stale
            case .cancel: return timeline.cancel(revision: m.revision) ? .accepted : .stale
            default: return .malformed
            }
        case .audio:
            guard let index = m.index, let sample = m.sample, let bytes = m.payload,
                  m.width == nil, m.height == nil else { return .malformed }
            return timeline.append(.init(revision: m.revision, index: index, start: sample, bytes: bytes))
        case .image:
            guard m.index == nil, let sample = m.sample, let width = m.width, let height = m.height,
                  (1...64).contains(width), (1...64).contains(height),
                  let bgra = m.payload else { return .malformed }
            return timeline.append(.init(revision: m.revision, pts: sample, width: width, height: height,
                                         rowBytes: width * 4, bgra: bgra))
        }
    }

    mutating func takePCM(session expected: UUID, revision: UInt64) -> MasalAvatarTimeline.PCM? {
        guard session == expected else { return nil }
        return timeline.takePCM(revision: revision)
    }

    mutating func advance(session expected: UUID, revision: UInt64, heard: Int) -> MasalAvatarTimeline.Frame? {
        guard session == expected else { return nil }
        return timeline.advance(revision: revision, audibleSamples: heard)
    }
}
