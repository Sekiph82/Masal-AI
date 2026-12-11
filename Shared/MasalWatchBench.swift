import Foundation
import OSLog
import WatchConnectivity

/// Reuses the configuration store's WCSession delegate. Activated only by an
/// explicit developer launch flag on both peers; never sends live replies.
@MainActor final class MasalWatchBench {
    static let enabled = ProcessInfo.processInfo.arguments.contains("--masal-watch-media-bench")
    private let logger = Logger(subsystem: "app.masal", category: "watch-media-bench")
    #if os(watchOS)
    private var inbox = MasalWatchPreviewInbox()
    private var requested = false
    private var acceptedCount = 0
    #else
    private var outbox = MasalWatchPreviewOutbox()
    private let clock = ContinuousClock()
    private lazy var start = clock.now
    private var timeout: Task<Void, Never>?
    #endif

    func setForeground(_ active: Bool) {
        #if os(watchOS)
        guard Self.enabled else { return }
        if active {
            if inbox.session == nil {
                inbox.enterForeground()
                requested = false
                acceptedCount = 0
            }
            sessionChanged()
        } else {
            inbox.leaveForeground()
            requested = false
        }
        #endif
    }

    func sessionChanged() {
        guard Self.enabled, WCSession.isSupported() else { return }
        let bridge = WCSession.default
        #if os(watchOS)
        guard let session = inbox.session, !requested,
              bridge.activationState == .activated, bridge.isReachable else { return }
        requested = true
        bridge.sendMessageData(MasalWatchBenchWire.start(session), replyHandler: { [weak self] receipt in
            if receipt != MasalWatchBenchWire.positive {
                Task { @MainActor in self?.logger.notice("Paired bench unavailable") }
            }
        }, errorHandler: { [weak self] _ in
            Task { @MainActor in self?.logger.notice("Paired bench request not delivered") }
        })
        #else
        if bridge.activationState != .activated || !bridge.isReachable { _ = outbox.cancel() }
        #endif
    }

    func receive(_ data: Data) -> Data {
        guard Self.enabled, data.count <= MasalWatchPreviewInbox.maxEnvelopeBytes else { return MasalWatchBenchWire.negative }
        #if os(watchOS)
        guard requested, inbox.receive(data) == .accepted else { return MasalWatchBenchWire.negative }
        acceptedCount += 1
        // This metric is delivery only. Do not play the fixture or count
        // bytes accepted as speaker output, first picture, or lip sync.
        logger.notice("Anonymous packets accepted: \(self.acceptedCount)")
        return MasalWatchBenchWire.positive
        #else
        guard let session = MasalWatchBenchWire.session(from: data),
              MasalWatchBenchWire.prepare(&outbox, session: session) else { return MasalWatchBenchWire.negative }
        Task { @MainActor [weak self] in self?.pump() }
        return MasalWatchBenchWire.positive
        #endif
    }

    #if os(iOS)
    private func pump() {
        let bridge = WCSession.default
        guard bridge.activationState == .activated, bridge.isReachable else { _ = outbox.cancel(); return }
        guard let ticket = outbox.next(now: start.duration(to: clock.now)) else { return }
        timeout?.cancel()
        timeout = Task { @MainActor [weak self] in
            try? await Task.sleep(for: .seconds(2))
            guard let self, !Task.isCancelled else { return }
            self.expire(ticket)
        }
        bridge.sendMessageData(ticket.bytes, replyHandler: { [weak self] receipt in
            Task { @MainActor in self?.confirmed(ticket, receipt == MasalWatchBenchWire.positive) }
        }, errorHandler: { [weak self] _ in
            Task { @MainActor in self?.confirmed(ticket, false) }
        })
    }

    private func confirmed(_ ticket: MasalWatchPreviewOutbox.Ticket, _ accepted: Bool) {
        let changed = outbox.acknowledge(ticket, accepted: accepted, now: start.duration(to: clock.now))
        if changed {
            timeout?.cancel()
            if outbox.phase == .finished { logger.notice("Anonymous transfer acknowledged") }
            pump()
        } else if outbox.phase == .failed {
            expire(ticket)
        }
    }

    private func expire(_ ticket: MasalWatchPreviewOutbox.Ticket) {
        // A stale timeout must not cancel any newer in-flight packet.
        if outbox.phase != .failed {
            guard outbox.expire(ticket, now: start.duration(to: clock.now)) else { return }
        }
        timeout?.cancel()
        let bridge = WCSession.default
        if let cancel = outbox.cancel(), bridge.activationState == .activated, bridge.isReachable {
            bridge.sendMessageData(cancel, replyHandler: nil, errorHandler: nil)
        }
        logger.notice("Anonymous transfer interrupted")
    }
    #endif
}
