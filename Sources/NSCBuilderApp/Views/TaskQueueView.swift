import SwiftUI

struct TaskQueueView: View {
    let store: JobStore

    var body: some View {
        Group {
            if store.jobs.isEmpty {
                ContentUnavailableView(
                    "暂无任务",
                    systemImage: "tray",
                    description: Text("执行文件操作后任务会出现在这里")
                )
            } else {
                List(store.jobs) { job in
                    JobRowView(job: job, store: store)
                }
            }
        }
        .navigationTitle("任务记录")
    }
}

struct JobRowView: View {
    let job: Job
    let store: JobStore

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack {
                Image(systemName: statusIcon)
                    .foregroundStyle(statusColor)
                Text(job.displayName)
                    .fontWeight(.medium)
                Spacer()
                Text(statusText)
                    .font(.caption)
                    .foregroundStyle(.secondary)
            }
            ForEach(job.inputs.prefix(3), id: \.self) { input in
                Text(input.lastPathComponent)
                    .font(.caption)
                    .foregroundStyle(.secondary)
            }
            if case .running(let stage, let progress) = job.state {
                ProgressView(value: progress, total: 1) {
                    Text(stage)
                        .font(.caption)
                } currentValueLabel: {
                    Text("\(Int(progress * 100))%")
                        .font(.caption.monospacedDigit())
                }
                .progressViewStyle(.linear)
            }
        }
        .padding(.vertical, 4)
        .contextMenu {
            if !job.state.isTerminal {
                Button("取消") {
                    store.cancel(job)
                }
            }
        }
    }

    private var statusText: String {
        switch job.state {
        case .queued: return "排队中"
        case .running(let stage, let progress):
            return String(format: "%@ (%.0f%%)", stage, progress * 100)
        case .completed: return "完成"
        case .cancelled: return "已取消"
        case .failed(let error):
            switch error {
            case .request(let msg): return msg
            case .engineFailure: return "引擎错误"
            case .cancelled: return "已取消"
            default: return "失败"
            }
        }
    }

    private var statusIcon: String {
        switch job.state {
        case .queued: return "clock"
        case .running: return "arrow.triangle.2.circlepath"
        case .completed: return "checkmark.circle"
        case .cancelled: return "xmark.circle"
        case .failed: return "exclamationmark.circle"
        }
    }

    private var statusColor: Color {
        switch job.state {
        case .queued: return .secondary
        case .running: return .blue
        case .completed: return .green
        case .cancelled: return .orange
        case .failed: return .red
        }
    }
}
