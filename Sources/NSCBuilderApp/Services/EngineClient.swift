import Foundation

enum EngineClientError: Error {
    case cancelled
    case exit(Int32)
    case notFound
}

@MainActor
final class EngineClient {
    private let engineURL: URL
    private var currentProcess: Process?

    init(engineURL: URL? = nil) {
        if let url = engineURL {
            self.engineURL = url
        } else {
            let resourceURL = Bundle.main.resourceURL!
            self.engineURL = resourceURL
                .appendingPathComponent("Engine")
                .appendingPathComponent("nsc-engine")
        }
    }

    func run(
        request: JobRequest,
        onEvent: @escaping @MainActor (EngineEvent) -> Void
    ) async throws {
        guard FileManager.default.isExecutableFile(atPath: engineURL.path) else {
            throw EngineClientError.notFound
        }

        let process = Process()
        process.executableURL = engineURL
        process.arguments = []

        let stdinPipe = Pipe()
        let stdoutPipe = Pipe()
        process.standardInput = stdinPipe
        process.standardOutput = stdoutPipe

        let encoder = JSONEncoder()
        var requestData = try encoder.encode(request)
        if requestData.last != 0x0A { requestData.append(0x0A) }
        try stdinPipe.fileHandleForWriting.write(contentsOf: requestData)
        try stdinPipe.fileHandleForWriting.close()

        self.currentProcess = process
        try process.run()

        let stdoutHandle = stdoutPipe.fileHandleForReading
        let decoder = JSONDecoder()

        for try await line in stdoutHandle.bytes.lines {
            if Task.isCancelled {
                process.terminate()
                throw EngineClientError.cancelled
            }
            guard let data = line.data(using: .utf8),
                  let event = try? decoder.decode(EngineEvent.self, from: data) else {
                continue
            }
            onEvent(event)
        }

        process.waitUntilExit()
        self.currentProcess = nil

        if process.terminationStatus != 0 {
            throw EngineClientError.exit(process.terminationStatus)
        }
    }

    nonisolated func cancel() {
        Task { @MainActor in
            self.currentProcess?.terminate()
        }
    }
}
