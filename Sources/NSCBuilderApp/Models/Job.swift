import Foundation

// MARK: - Operation

enum JobOperation: String, Codable, CaseIterable {
    case inspect
    case verify
    case rename
    case convert
    case pack
    case validateKeys
}

// MARK: - Request

struct JobRequest: Encodable {
    let id: String
    let operation: JobOperation
    let inputs: [String]
    let destinationFormat: String?
    let keyPath: String?
    let outputDirectory: String?

    init(
        id: String,
        operation: JobOperation,
        inputs: [URL],
        destinationFormat: String? = nil,
        keyPath: URL? = nil,
        outputDirectory: URL? = nil
    ) {
        self.id = id
        self.operation = operation
        self.inputs = inputs.map(\.path)
        self.destinationFormat = destinationFormat
        self.keyPath = keyPath?.path
        self.outputDirectory = outputDirectory?.path
    }
}

// MARK: - Engine Event

enum EngineEventKind: String, Codable {
    case started
    case inspect
    case verify
    case rename
    case convert
    case pack
    case completed
    case error
    case engineFailure
}

struct EngineEvent: Decodable {
    let jobID: String
    let kind: EngineEventKind
    let message: String
    let progress: Double?
    let payload: [String: AnyCodable]?

    struct AnyCodable: Decodable {
        let value: Any

        init(from decoder: Decoder) throws {
            let container = try decoder.singleValueContainer()
            if let string = try? container.decode(String.self) {
                value = string
            } else if let double = try? container.decode(Double.self) {
                value = double
            } else if let bool = try? container.decode(Bool.self) {
                value = bool
            } else if let array = try? container.decode([AnyCodable].self) {
                value = array.map(\.value)
            } else if let dict = try? container.decode([String: AnyCodable].self) {
                value = dict.mapValues(\.value)
            } else {
                value = NSNull()
            }
        }
    }
}

// MARK: - Job State

enum JobState {
    case queued
    case running(stage: String, progress: Double)
    case completed(payload: EngineEvent?)
    case cancelled
    case failed(JobError)

    var isTerminal: Bool {
        switch self {
        case .completed, .cancelled, .failed: return true
        default: return false
        }
    }
}

enum JobError: Error {
    case request(String)
    case engineFailure
    case engineCrash(Int32)
    case cancelled
    case unknown(String)
}

// MARK: - Job

@Observable
final class Job: Identifiable {
    let id: String
    let operation: JobOperation
    let inputs: [URL]
    let destinationFormat: String?
    var state: JobState = .queued
    var messages: [String] = []
    var logLines: [String] = []
    var enqueuedAt: Date = Date()
    var startedAt: Date?
    var finishedAt: Date?

    init(
        id: String = UUID().uuidString,
        operation: JobOperation,
        inputs: [URL],
        destinationFormat: String? = nil
    ) {
        self.id = id
        self.operation = operation
        self.inputs = inputs
        self.destinationFormat = destinationFormat
    }

    var displayName: String {
        switch operation {
        case .inspect: return "文件信息"
        case .verify:  return "校验"
        case .rename:  return "重命名"
        case .convert: return destinationFormat?.uppercased() ?? "转换"
        case .pack:    return "打包"
        case .validateKeys: return "密钥验证"
        }
    }
}
