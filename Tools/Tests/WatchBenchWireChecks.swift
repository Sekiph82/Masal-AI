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
            precondition(inbox.receive(packet.bytes) == .accepted)
            precondition(outbox.acknowledge(packet, accepted: true, now: .milliseconds(11)))
            packets += 1
        }
        precondition(packets == 4 && outbox.phase == .finished)
        precondition(inbox.takePCM(session: id, revision: 1)?.bytes == Data(repeating: 0, count: 640))
        precondition(inbox.advance(session: id, revision: 1, heard: 160)?.bgra == Data(repeating: 127, count: 1024))
        precondition(!MasalWatchBenchWire.prepare(&outbox, session: id))
        print("Watch bench wire fixture: no real media, 4 ordered packets, stale repeat rejected")
    }
}
