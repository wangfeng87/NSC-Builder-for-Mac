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

    func run(request: JobRequest) async throws -> [EngineEvent] {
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
        var buffer = Data()
        var events: [EngineEvent] = []
        var isReading = true
        let decoder = JSONDecoder()

        while isReading {
            if Task.isCancelled {
                process.terminate()
                throw EngineClientError.cancelled
            }
            let available = (try? stdoutHandle.read(upToCount: 4096)) ?? Data()
            if available.isEmpty {
                isReading = false
                continue
            }
            buffer.append(available)
            while let nl = buffer.range(of: Data([0x0A])) {
                let line = buffer.subdata(in: 0..<nl.lowerBound)
                buffer.removeSubrange(0...nl.lowerBound)
                guard !line.isEmpty else { continue }
                if let event = try? decoder.decode(EngineEvent.self, from: line) {
                    events.append(event)
                }
            }
        }

        process.waitUntilExit()
        self.currentProcess = nil

        if process.terminationStatus != 0 {
            throw EngineClientError.exit(process.terminationStatus)
        }
        return events
    }

    nonisolated func cancel() {
        Task { @MainActor in
            self.currentProcess?.terminate()
        }
    }
}
