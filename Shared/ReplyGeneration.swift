import Foundation

/// Use on the main actor for recorder, player and URLSession completions. A new
/// utterance or background transition invalidates every older reply/action.
@MainActor final class MasalReplyGeneration {
    private var serial: UInt64 = 0
    @discardableResult func next() -> UInt64 { serial &+= 1; return serial }
    func cancel() { serial &+= 1 }
    func owns(_ ticket: UInt64) -> Bool { ticket == serial }
}
