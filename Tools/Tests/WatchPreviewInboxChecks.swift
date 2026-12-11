import Foundation

@main struct WatchPreviewInboxChecks {
    typealias Packet = MasalWatchPreviewInbox.Envelope
    static func main() throws {
        let encoder = PropertyListEncoder()
        encoder.outputFormat = .binary
        var inbox = MasalWatchPreviewInbox()
        let old = inbox.enterForeground()
        func data(_ kind: Packet.Kind, _ rev: UInt64 = 1, session: UUID = old) throws -> Data {
            try encoder.encode(Packet(version: 1, session: session, revision: rev, kind: kind))
        }
        let start = try data(.begin)
        precondition(inbox.receive(start) == .accepted)
        var audio = Packet(version: 1, session: old, revision: 1, kind: .audio, index: 0, sample: 0,
                           payload: Data(repeating: 0, count: 640))
        let wave = try encoder.encode(audio)
        let frame = try encoder.encode(Packet(version: 1, session: old, revision: 1, kind: .image,
                                              sample: 160, width: 64, height: 64,
                                              payload: Data(repeating: 1, count: 64 * 64 * 4)))
        precondition(inbox.receive(wave) == .accepted && inbox.receive(frame) == .accepted)
        precondition(inbox.receive(wave) == .outOfOrder)
        precondition(inbox.takePCM(session: old, revision: 1)?.bytes.count == 640)
        precondition(inbox.advance(session: old, revision: 1, heard: 159) == nil)
        precondition(inbox.advance(session: old, revision: 1, heard: 160)?.pts == 160)
        audio.index = 1
        audio.sample = 900
        let gap = try encoder.encode(audio)
        precondition(inbox.receive(gap) == .outOfOrder)
        let cancel = try data(.cancel)
        precondition(inbox.receive(cancel) == .accepted)
        precondition(inbox.receive(wave) == .stale && inbox.receive(frame) == .stale)
        precondition(inbox.receive(start) == .stale)
        let newer = try data(.begin, 2)
        precondition(inbox.receive(newer) == .accepted && inbox.receive(cancel) == .stale)
        inbox.leaveForeground()
        precondition(inbox.receive(newer) == .stale)
        let fresh = inbox.enterForeground()
        let newStart = try data(.begin, session: fresh)
        precondition(inbox.receive(newer) == .stale && inbox.receive(newStart) == .accepted)
        precondition(inbox.advance(session: old, revision: 1, heard: 0) == nil)
        precondition(inbox.receive(Data(repeating: 0, count: 24 * 1024 + 1)) == .malformed)
        precondition(inbox.receive(Data([42])) == .malformed)
        let finish = try data(.finish, session: fresh)
        precondition(inbox.receive(finish) == .accepted && inbox.timeline.phase == .finished)
        print("Watch playback inbox: timing, order, cancel, foreground, and size checks passed")
    }
}
