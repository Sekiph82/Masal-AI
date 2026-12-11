import Foundation

/// Use on the main actor for recorder, player and URLSession completions. A new
/// utterance or background transition invalidates every older reply/action.
@MainActor final class MasalReplyGeneration {
    private var serial: UInt64 = 0
    @discardableResult func next() -> UInt64 { serial &+= 1; return serial }
    func cancel() { serial &+= 1 }
    func owns(_ ticket: UInt64) -> Bool { ticket == serial }

    func playLocalOpening(ticket: UInt64, render: () async throws -> Data,
                          play: (Data) async throws -> Void) async throws {
        try requireCurrent(ticket)
        let audio = try await render()
        try requireCurrent(ticket)
        try await play(audio)
        try requireCurrent(ticket)
    }

    private func requireCurrent(_ ticket: UInt64) throws {
        try Task.checkCancellation()
        guard owns(ticket) else { throw CancellationError() }
    }
}
