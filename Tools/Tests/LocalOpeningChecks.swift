import Foundation

@main struct LocalOpeningChecks {
    enum Failure: Error { case render }
    @MainActor static func main() async throws {
        let generation = MasalReplyGeneration()
        let opening = Data([1, 2, 3])
        var played: [Data] = []
        var id = generation.next()
        try await generation.playLocalOpening(ticket: id, render: { opening }, play: { played.append($0) })
        precondition(played == [opening])

        id = generation.next()
        do {
            try await generation.playLocalOpening(ticket: id, render: {
                generation.cancel()
                return opening
            }, play: { _ in preconditionFailure("stale greeting queued") })
            preconditionFailure("expected cancellation")
        } catch is CancellationError {}

        id = generation.next()
        do {
            try await generation.playLocalOpening(ticket: id, render: { opening }, play: { _ in
                _ = generation.next()
            })
            preconditionFailure("old playback must not change a new turn")
        } catch is CancellationError {}

        id = generation.next()
        do {
            try await generation.playLocalOpening(ticket: id, render: { throw Failure.render },
                                                   play: { _ in preconditionFailure("failed greeting queued") })
            preconditionFailure("expected synthesis error")
        } catch Failure.render {}

        let cancelledID = generation.next()
        let task = Task { @MainActor in
            try await generation.playLocalOpening(ticket: cancelledID, render: {
                preconditionFailure("cancelled task still started synthesis")
            }, play: { _ in preconditionFailure("cancelled greeting queued") })
        }
        task.cancel()
        do {
            try await task.value
            preconditionFailure("expected cancellation")
        } catch is CancellationError {}

        print("5 offline opening checks passed")
    }
}
