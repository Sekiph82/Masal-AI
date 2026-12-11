import Foundation

@main struct WatchPreviewOutboxChecks {
    static func main() {
        var inbox = MasalWatchPreviewInbox()
        var sender = MasalWatchPreviewOutbox()
        let s = inbox.enterForeground()
        precondition(sender.begin(session: s, revision: 1))
        let wave = MasalWatchPreviewInbox.Envelope(version: 1, session: s, revision: 1, kind: .audio,
                                                  index: 0, sample: 0, payload: Data(repeating: 0, count: 640))
        precondition(sender.enqueue(wave) && sender.finish())
        let begin = sender.next(now: .zero)!
        precondition(sender.next(now: .milliseconds(10)) == nil)
        precondition(inbox.receive(begin.bytes) == .accepted)
        precondition(sender.acknowledge(begin, accepted: true, now: .milliseconds(10)))
        let audio = sender.next(now: .milliseconds(11))!
        precondition(!sender.acknowledge(begin, accepted: true, now: .milliseconds(12)))
        precondition(inbox.receive(audio.bytes) == .accepted)
        precondition(sender.acknowledge(audio, accepted: true, now: .milliseconds(15)))
        let finish = sender.next(now: .milliseconds(16))!
        precondition(inbox.receive(finish.bytes) == .accepted && inbox.timeline.phase == .draining)
        precondition(sender.acknowledge(finish, accepted: true, now: .milliseconds(17)))
        precondition(sender.phase == .finished)
        precondition(sender.begin(session: s, revision: 2))
        let old = sender.next(now: .seconds(1))!
        precondition(inbox.receive(old.bytes) == .accepted)
        precondition(sender.next(now: .seconds(3)) == nil && sender.phase == .failed)
        let cancellation = sender.cancel()!
        precondition(inbox.receive(cancellation) == .accepted && sender.cancel() == nil)
        precondition(sender.begin(session: s, revision: 3))
        precondition(!sender.acknowledge(old, accepted: true, now: .seconds(3)))
        let newer = sender.next(now: .seconds(3))!
        precondition(!sender.acknowledge(newer, accepted: false, now: .seconds(3)))
        precondition(sender.phase == .failed && sender.next(now: .seconds(4)) == nil)
        print("Watch preview outbox: bounded single-flight, timeout, rejection, cancellation passed")
    }
}
