import Foundation

@MainActor
@Observable
final class JobStore {
    private(set) var jobs: [Job] = []
    private var activeTask: Task<Void, Never>?
    private let engineClient = EngineClient()

    func enqueue(_ job: Job) {
        jobs.append(job)
        processNextIfIdle()
    }

    func cancel(_ job: Job) {
        if case .running = job.state {
            engineClient.cancel()
            job.state = .cancelled
            job.finishedAt = Date()
        } else if case .queued = job.state {
            job.state = .cancelled
            job.finishedAt = Date()
        }
        processNextIfIdle()
    }

    private func processNextIfIdle() {
        guard activeTask == nil else { return }
        guard let next = jobs.first(where: { if case .queued = $0.state { true } else { false } }) else {
            return
        }
        activeTask = Task { [weak self] in
            await self?.execute(next)
            self?.activeTask = nil
            self?.processNextIfIdle()
        }
    }

    private func execute(_ job: Job) async {
        guard let keyURL = KeyStore().keyURL else {
            job.state = .failed(.request("请先导入 keys.txt"))
            job.finishedAt = Date()
            return
        }

        job.startedAt = Date()
        job.state = .running(stage: "启动中…", progress: 0)

        let request = JobRequest(
            id: job.id,
            operation: job.operation,
            inputs: job.inputs,
            destinationFormat: job.destinationFormat,
            keyPath: keyURL
        )

        do {
            let events = try await engineClient.run(request: request)
            for event in events {
                switch event.kind {
                case .started:
                    job.state = .running(stage: "处理中…", progress: 0)
                case .error:
                    job.state = .failed(.request(event.message))
                    return
                case .engineFailure:
                    job.state = .failed(.engineFailure)
                    return
                case .completed:
                    job.state = .completed(payload: event)
                default:
                    job.state = .running(stage: event.message, progress: event.progress ?? 0)
                }
                job.messages.append(event.message)
            }
        } catch EngineClientError.cancelled {
            job.state = .cancelled
        } catch EngineClientError.exit {
            job.state = .failed(.engineFailure)
        } catch {
            job.state = .failed(.unknown(error.localizedDescription))
        }

        job.finishedAt = Date()
    }
}
