import Foundation

/// Offline bridge for *paired* phoneme markers. Apple callback sequencing and
/// offset semantics for the selected device voice must be verified first.
/// No eSpeak timestamps or inferred chunk associations are accepted here.
enum MasalAppleMarkerClock {
    struct Buffer: Equatable, Sendable {
        let frameCount: Int
        let sourceBytesPerFrame: Int
    }

    struct Marker: Equatable, Sendable {
        let bufferIndex: Int? // nil if the caller could not establish which buffer owns the mark
        let byteOffset: Int
        let phoneme: String
    }

    /// Sentence-local ranges on the same 16 kHz clock as MasalAvatarTimeline.
    /// Empty means there is no safe closure override; ordinary audio is independent.
    static func closures(
        sourceRate: Double, buffers: [Buffer], markers: [Marker]
    ) -> [Range<Int>] {
        guard (8_000...48_000).contains(sourceRate), let first = buffers.first,
              [2, 4].contains(first.sourceBytesPerFrame),
              (2...512).contains(markers.count), buffers.count <= 4096 else { return [] }

        var bases: [Int] = []
        var frameCount = 0
        let maximum = Int(45 * sourceRate)
        for buffer in buffers {
            guard buffer.sourceBytesPerFrame == first.sourceBytesPerFrame,
                  buffer.frameCount > 0, buffer.frameCount <= maximum - frameCount else { return [] }
            bases.append(frameCount)
            frameCount += buffer.frameCount
        }

        var events: [(Int, String)] = []
        let lastSample = Int(Double(frameCount) * 16_000 / sourceRate)
        for mark in markers {
            guard let index = mark.bufferIndex, buffers.indices.contains(index),
                  mark.byteOffset >= 0, mark.byteOffset % first.sourceBytesPerFrame == 0 else { return [] }
            let offset = mark.byteOffset / first.sourceBytesPerFrame
            guard offset < buffers[index].frameCount else { return [] }
            let sample = Int(Double(bases[index] + offset) * 16_000 / sourceRate)
            let phoneme = mark.phoneme.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
            guard !phoneme.isEmpty, phoneme.utf8.count <= 16, sample < lastSample,
                  events.last.map({ sample > $0.0 }) ?? true else { return [] }
            events.append((sample, phoneme))
        }

        var result: [Range<Int>] = []
        for (start, next) in zip(events, events.dropFirst()) where ["b", "p", "m"].contains(start.1) {
            // Do not hold a guessed pose across sparse or missing marker batches.
            guard next.0 - start.0 <= 4_000 else { return [] }
            result.append(start.0..<next.0)
        }
        return result
    }
}
