import Foundation

// Transport only. The UI obtains endpoint credentials through private pairing;
// the public project does not contain an endpoint, token or personal number.
struct MasalVoiceReply: Decodable {
    struct Viseme: Decodable {
        let start: Double
        let end: Double
        let shape: String
        let amount: Double
    }
    struct DeviceAction: Decodable {
        let type: String
        let alias: String?
    }
    let text: String
    let expression: String
    let audioWav: String?
    let visemes: [Viseme]
    let action: DeviceAction?
    struct FaceStream: Decodable {
        let id: String
        let fps: Double
        let frames: Int
    }
    /// DH_live talking face still rendering on the server: fetch its frames (watch) or chunks (iPhone) with
    /// `MasalVoiceTransport.face(_:from:)` and show frame floor(audio_seconds * fps).
    let faceStream: FaceStream?

    var audio: Data? {
        audioWav.flatMap { Data(base64Encoded: $0) }
    }
}

/// One /v1/face answer: JPEG frames for the watch, or one-second H.264 chunks
/// (25 frames each) for the iPhone, plus whether rendering is over.
struct MasalFaceFrames: Decodable {
    let frames: [String]?
    let chunks: [String]?
    let done: Bool
}

struct MasalVoiceTransport {
    enum Failure: Error { case invalidEndpoint, invalidAudio, badResponse(Int) }
    let endpoint: URL
    let credential: String
    let sessionID = UUID().uuidString
    private let requests: URLSession

    init(endpoint: URL, credential: String) throws {
        guard endpoint.scheme == "https", endpoint.host != nil,
              endpoint.user == nil, endpoint.password == nil, endpoint.query == nil,
              endpoint.fragment == nil, credential.count >= 32 else {
            throw Failure.invalidEndpoint
        }
        self.endpoint = endpoint
        self.credential = credential
        let cfg = URLSessionConfiguration.ephemeral
        cfg.timeoutIntervalForRequest = 65
        cfg.timeoutIntervalForResource = 80
        self.requests = URLSession(configuration: cfg, delegate: NoRedirect(), delegateQueue: nil)
    }

    func opening() async throws -> MasalVoiceReply {
        try await write("opening", body: JSONSerialization.data(withJSONObject: Self.faceRequest))
    }

    func turn(wav: Data, generation: UInt64) async throws -> MasalVoiceReply {
        guard wav.count > 44, wav.count <= 640_100 else { throw Failure.invalidAudio }
        let fields: [String: Any] = [
            "session": sessionID, "audio_wav": wav.base64EncodedString(), "generation": generation,
            "utc_offset_minutes": TimeZone.current.secondsFromGMT() / 60
        ]
        return try await write("turn", body: JSONSerialization.data(
            withJSONObject: fields.merging(Self.faceRequest) { current, _ in current }))
    }

    /// New talking-face frames from `start` (at most 40 per call) and whether rendering is over.
    func face(_ id: String, from start: Int) async throws -> MasalFaceFrames {
        var req = URLRequest(url: endpoint.appendingPathComponent("v1").appendingPathComponent("face"))
        req.httpMethod = "POST"
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.setValue("Bearer " + credential, forHTTPHeaderField: "Authorization")
        let fields: [String: Any] = ["id": id, "from": start]
        req.httpBody = try JSONSerialization.data(withJSONObject: fields.merging(Self.faceRequest) { a, _ in a })
        let (data, response) = try await requests.data(for: req)
        guard (response as? HTTPURLResponse)?.statusCode == 200, data.count <= 4_000_000 else {
            throw Failure.badResponse((response as? HTTPURLResponse)?.statusCode ?? 0)
        }
        return try JSONDecoder().decode(MasalFaceFrames.self, from: data)
    }

    /// The watch asks for small 12.5 FPS frames; the iPhone gets 360x640 at 25 FPS.
    private static var faceRequest: [String: Any] {
        #if os(watchOS)
        return ["face_format": "jpeg"]
        #else
        return [:]
        #endif
    }

    private func write(_ path: String, body: Data) async throws -> MasalVoiceReply {
        var req = URLRequest(url: endpoint.appendingPathComponent("v1").appendingPathComponent(path))
        req.httpMethod = "POST"
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.setValue("Bearer " + credential, forHTTPHeaderField: "Authorization")
        req.httpBody = body
        let (data, response) = try await requests.data(for: req)
        try Task.checkCancellation()
        guard let status = (response as? HTTPURLResponse)?.statusCode, status == 200 else {
            throw Failure.badResponse((response as? HTTPURLResponse)?.statusCode ?? 0)
        }
        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        guard data.count <= 6_500_000 else { throw Failure.invalidAudio }
        return try decoder.decode(MasalVoiceReply.self, from: data)
    }
}

private final class NoRedirect: NSObject, URLSessionTaskDelegate {
    func urlSession(_ session: URLSession, task: URLSessionTask,
                    willPerformHTTPRedirection response: HTTPURLResponse,
                    newRequest request: URLRequest, completionHandler: @escaping (URLRequest?) -> Void) {
        completionHandler(nil)
    }
}
