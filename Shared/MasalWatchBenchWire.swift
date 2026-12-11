import Foundation

/// Private developer bench: its only source is a fixed anonymous tone and two solid colors.
enum MasalWatchBenchWire {
    static let positive = Data([1])
    static let negative = Data([0])
    private static let prefix = "MASAL-AV-BENCH/1 "

    static func start(_ session: UUID) -> Data {
        Data((prefix + session.uuidString).utf8)
    }

    static func session(from request: Data) -> UUID? {
        guard request.count == prefix.utf8.count + 36, let token = String(data: request, encoding: .utf8),
              token.hasPrefix(prefix) else { return nil }
        return UUID(uuidString: String(token.dropFirst(prefix.count)))
    }

    static let samples = 3_200
    static let tone: Data = {
        var bytes = Data()
        for i in 0..<samples {
            // Integer 400 Hz triangle: identical bytes across both CPU targets.
            let envelope = min(160, i, samples - 1 - i)
            let amplitude = (10 - abs(20 - i % 40)) * 300
            var sample = Int16(amplitude * envelope / 160).littleEndian
            withUnsafeBytes(of: &sample) { bytes.append(contentsOf: $0) }
        }
        return bytes
    }()

    static func pixels(_ sample: Int) -> Data {
        let color: [UInt8] = sample == 320 ? [235, 105, 40, 255] : [45, 180, 220, 255]
        return Data(Array(repeating: color, count: 256).joined())
    }

    static func wav(_ pcm: Data) -> Data? {
        guard pcm == tone else { return nil }
        var bytes = Data()
        func number<T: FixedWidthInteger>(_ value: T) {
            var le = value.littleEndian
            withUnsafeBytes(of: &le) { bytes.append(contentsOf: $0) }
        }
        bytes.append(contentsOf: "RIFF".utf8)
        number(UInt32(36 + pcm.count))
        bytes.append(contentsOf: "WAVEfmt ".utf8)
        number(UInt32(16)); number(UInt16(1)); number(UInt16(1))
        number(UInt32(16_000)); number(UInt32(32_000))
        number(UInt16(2)); number(UInt16(16))
        bytes.append(contentsOf: "data".utf8)
        number(UInt32(pcm.count))
        bytes.append(pcm)
        return bytes
    }

    static func position(_ time: TimeInterval) -> Int? {
        guard time.isFinite, time >= 0 else { return nil }
        return Int(min(Double(samples), time * 16_000))
    }

    typealias Packet = MasalWatchPreviewInbox.Envelope
    static func expected(_ packet: Packet, index: Int) -> Bool {
        let order: [Packet.Kind] = [.begin, .audio, .image, .image, .finish]
        return order.indices.contains(index) && packet.kind == order[index] &&
            (packet.kind != .image || packet.sample == (index == 2 ? 320 : 1_600))
    }

    static func packet(_ data: Data, session: UUID) -> Packet? {
        guard data.count <= MasalWatchPreviewInbox.maxEnvelopeBytes,
              let packet = try? PropertyListDecoder().decode(Packet.self, from: data),
              packet.session == session, packet.version == 1, packet.revision == 1
        else { return nil }
        switch packet.kind {
        case .audio:
            guard packet.index == 0, packet.sample == 0, packet.payload == tone else { return nil }
        case .image:
            guard let pts = packet.sample, pts == 320 || pts == 1_600,
                  packet.width == 16, packet.height == 16, packet.payload == pixels(pts) else { return nil }
        default: break
        }
        return packet
    }

    static func prepare(_ sender: inout MasalWatchPreviewOutbox, session: UUID) -> Bool {
        guard sender.begin(session: session, revision: 1),
              sender.enqueue(Packet(version: 1, session: session, revision: 1, kind: .audio,
                                    index: 0, sample: 0, payload: tone)) else { return false }
        for pts in [320, 1_600] {
            guard sender.enqueue(Packet(version: 1, session: session, revision: 1, kind: .image,
                                        sample: pts, width: 16, height: 16, payload: pixels(pts))) else { return false }
        }
        return sender.finish()
    }
}
