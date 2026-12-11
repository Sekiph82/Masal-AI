import Foundation

@main struct WatchBenchWireChecks {
    static func main() {
        var inbox = MasalWatchPreviewInbox()
        var outbox = MasalWatchPreviewOutbox()
        let id = inbox.enterForeground()
        let hello = MasalWatchBenchWire.start(id)
        precondition(MasalWatchBenchWire.session(from: hello) == id)
        precondition(MasalWatchBenchWire.session(from: hello + Data([0])) == nil)
        precondition(MasalWatchBenchWire.session(from: Data(repeating: 1, count: hello.count)) == nil)
        precondition(MasalWatchBenchWire.prepare(&outbox, session: id))
        var packets = 0
        while let packet = outbox.next(now: .milliseconds(10)) {
            guard let decoded = MasalWatchBenchWire.packet(packet.bytes, session: id) else {
                preconditionFailure("Invalid fixture packet")
            }
            precondition(MasalWatchBenchWire.expected(decoded, index: packets))
            precondition(!MasalWatchBenchWire.expected(decoded, index: packets + 1))
            precondition(MasalWatchBenchWire.packet(packet.bytes, session: UUID()) == nil)
            precondition(inbox.receive(packet.bytes) == .accepted)
            precondition(outbox.acknowledge(packet, accepted: true, now: .milliseconds(11)))
            packets += 1
        }
        precondition(packets == 5 && outbox.phase == .finished)
        let tone = MasalWatchBenchWire.tone
        precondition(inbox.takePCM(session: id, revision: 1)?.bytes == tone)
        precondition(tone.count == 6_400 && tone.contains { $0 != 0 })
        guard let wav = MasalWatchBenchWire.wav(tone) else { preconditionFailure("Missing fixture WAV") }
        precondition(wav.count == 6_444 && wav.prefix(4) == Data("RIFF".utf8))
        precondition(wav[24..<28] == Data([128, 62, 0, 0])) // 16,000 Hz LE
        precondition(wav[36..<44] == Data([100, 97, 116, 97, 0, 25, 0, 0]))
        precondition(wav.suffix(tone.count) == tone)
        precondition(MasalWatchBenchWire.wav(Data(repeating: 0, count: tone.count)) == nil)
        let wrongTone = MasalWatchBenchWire.Packet(version: 1, session: id, revision: 1, kind: .audio,
                                                  index: 0, sample: 0, payload: Data(repeating: 0, count: tone.count))
        precondition(MasalWatchBenchWire.packet(try! PropertyListEncoder().encode(wrongTone), session: id) == nil)
        precondition(MasalWatchBenchWire.position(.nan) == nil && MasalWatchBenchWire.position(-1) == nil)
        precondition(MasalWatchBenchWire.position(0.02) == 320)
        precondition(MasalWatchBenchWire.position(60) == MasalWatchBenchWire.samples)
        precondition(inbox.advance(session: id, revision: 1, heard: 319) == nil)
        precondition(inbox.advance(session: id, revision: 1, heard: 320)?.bgra == MasalWatchBenchWire.pixels(320))
        precondition(inbox.advance(session: id, revision: 1, heard: 1_599) == nil)
        precondition(inbox.advance(session: id, revision: 1, heard: 1_600)?.bgra == MasalWatchBenchWire.pixels(1_600))
        precondition(inbox.advance(session: id, revision: 1, heard: 3_200) == nil && inbox.timeline.phase == .finished)
        inbox.leaveForeground()
        precondition(inbox.takePCM(session: id, revision: 1) == nil)
        precondition(inbox.advance(session: id, revision: 1, heard: 3_200) == nil)
        precondition(!MasalWatchBenchWire.prepare(&outbox, session: id))
        print("Watch bench wire fixture: 5 ordered packets, WAV, 2 audio-clock frames, stale and foreign media rejected")
    }
}
