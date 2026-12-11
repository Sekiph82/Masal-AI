import Foundation
import OSLog
import WatchConnectivity
#if os(watchOS)
import AVFAudio
import CoreGraphics
#endif

/// Reuses the configuration store's WCSession delegate. Activated only by an
/// explicit developer launch flag on both peers; never sends live replies.
@MainActor final class MasalWatchBench {
    static let enabled = ProcessInfo.processInfo.arguments.contains("--masal-watch-media-bench")
    private let logger = Logger(subsystem: "app.masal", category: "watch-media-bench")
    #if os(watchOS)
    private var inbox = MasalWatchPreviewInbox()
    private var requested = false
    private var acceptedCount = 0
    private var player: AVAudioPlayer?
    private var playback: Task<Void, Never>?
    var onFrame: ((CGImage?) -> Void)?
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
            stopPlayback()
            inbox.leaveForeground()
            requested = false
        }
        #endif
    }

    func sessionChanged() {
        guard Self.enabled, WCSession.isSupported() else { return }
        let bridge = WCSession.default
        #if os(watchOS)
        guard let session = inbox.session else { return }
        guard bridge.activationState == .activated, bridge.isReachable else {
            if requested { abort() }
            return
        }
        guard !requested else { return }
        requested = true
        bridge.sendMessageData(MasalWatchBenchWire.start(session), replyHandler: { [weak self] receipt in
            if receipt != MasalWatchBenchWire.positive {
                Task { @MainActor in self?.requestFailed(session) }
            }
        }, errorHandler: { [weak self] _ in
            Task { @MainActor in self?.requestFailed(session) }
        })
        #else
        if bridge.activationState != .activated || !bridge.isReachable { _ = outbox.cancel() }
        #endif
    }

    func receive(_ data: Data) -> Data {
        guard Self.enabled, data.count <= MasalWatchPreviewInbox.maxEnvelopeBytes else { return MasalWatchBenchWire.negative }
        #if os(watchOS)
        guard requested, let session = inbox.session,
              let packet = MasalWatchBenchWire.packet(data, session: session) else { return MasalWatchBenchWire.negative }
        if packet.kind == .cancel {
            guard inbox.receive(data) == .accepted else { return MasalWatchBenchWire.negative }
            abort()
            return MasalWatchBenchWire.positive
        }
        guard MasalWatchBenchWire.expected(packet, index: acceptedCount),
              inbox.receive(data) == .accepted else { return MasalWatchBenchWire.negative }
        acceptedCount += 1
        logger.notice("Anonymous packets accepted: \(self.acceptedCount)")
        if packet.kind == .finish {
            // ACK transport independently of the audio route and renderer.
            playback = Task { @MainActor [weak self] in
                guard !Task.isCancelled else { return }
                await self?.playFixture(session: session)
            }
        }
        return MasalWatchBenchWire.positive
        #else
        guard let session = MasalWatchBenchWire.session(from: data),
              MasalWatchBenchWire.prepare(&outbox, session: session) else { return MasalWatchBenchWire.negative }
        Task { @MainActor [weak self] in self?.pump() }
        return MasalWatchBenchWire.positive
        #endif
    }

    #if os(watchOS)
    func abort() {
        guard Self.enabled else { return }
        stopPlayback()
        inbox.leaveForeground()
        requested = false
    }

    private func requestFailed(_ session: UUID) {
        guard inbox.session == session else { return }
        abort()
        logger.notice("Paired bench request not delivered")
    }

    private func stopPlayback() {
        playback?.cancel()
        playback = nil
        player?.stop()
        player = nil
        onFrame?(nil)
    }

    private func playFixture(session: UUID) async {
        guard inbox.session == session,
              let pcm = inbox.takePCM(session: session, revision: 1),
              let wav = MasalWatchBenchWire.wav(pcm.bytes),
              let player = try? AVAudioPlayer(data: wav),
              player.prepareToPlay(), player.play() else {
            logger.notice("Anonymous bench audio could not start")
            return
        }
        self.player = player
        let clock = ContinuousClock()
        let deadline = clock.now.advanced(by: .seconds(1))
        while !Task.isCancelled, inbox.session == session, player.isPlaying, clock.now < deadline {
            if let sample = MasalWatchBenchWire.position(player.currentTime),
               let frame = inbox.advance(session: session, revision: 1, heard: sample),
               let provider = CGDataProvider(data: frame.bgra as CFData),
               let image = CGImage(width: frame.width, height: frame.height,
                                  bitsPerComponent: 8, bitsPerPixel: 32, bytesPerRow: frame.rowBytes,
                                  space: CGColorSpaceCreateDeviceRGB(),
                                  bitmapInfo: [.byteOrder32Little,
                                               CGBitmapInfo(rawValue: CGImageAlphaInfo.premultipliedFirst.rawValue)],
                                  provider: provider, decode: nil, shouldInterpolate: false, intent: .defaultIntent) {
                onFrame?(image)
                logger.notice("Anonymous frame submitted at audio sample \(sample)")
            }
            try? await Task.sleep(for: .milliseconds(10))
        }
        // A cancelled task must never clear a newer session's frame.
        guard !Task.isCancelled, inbox.session == session else { return }
        stopPlayback()
    }
    #endif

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
