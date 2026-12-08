import Foundation

struct ListeningGate {
    enum Outcome: Equatable { case wait, answer, cancel }
    private var onset: TimeInterval?
    private var lastVoice: TimeInterval?
    private(set) var heardSpeech = false

    mutating func sample(_ level: Float, at elapsed: TimeInterval) -> Outcome {
        if level > -39 {
            if onset == nil { onset = elapsed }
            if let onset, elapsed - onset >= 0.15 { heardSpeech = true }
            if heardSpeech { lastVoice = elapsed }
        } else {
            onset = nil
        }
        if let lastVoice, elapsed - lastVoice >= 0.85 { return .answer }
        if elapsed >= 9 { return heardSpeech ? .answer : .cancel }
        return .wait
    }
}

enum AvatarClock {
    static let frameCount = 90
    static func replyFrame(at seconds: TimeInterval) -> Int {
        guard seconds.isFinite else { return 0 }
        return Int((max(0, min(2.9999, seconds)) * 30).rounded(.down))
    }
    static func idleFrame(at seconds: TimeInterval) -> Int {
        let t = max(0, seconds).truncatingRemainder(dividingBy: 4.2)
        if (2...2.40).contains(t) { return 72 + min(17, Int((t - 2) * 30)) }
        return 0
    }
}
