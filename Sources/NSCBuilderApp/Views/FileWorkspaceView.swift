import SwiftUI

struct FileWorkspaceView: View {
    let store: JobStore
    let operation: JobOperation

    @State private var selectedURLs: [URL] = []
    @State private var destinationFormat: String = "xci"
    @State private var isDropping = false

    private var needsFormatPicker: Bool {
        operation == .convert || operation == .pack
    }

    var body: some View {
        VStack(spacing: 0) {
            // Drop zone
            ZStack {
                RoundedRectangle(cornerRadius: 12)
                    .strokeBorder(style: StrokeStyle(lineWidth: 2, dash: [6]))
                    .foregroundStyle(isDropping ? .blue : .secondary.opacity(0.4))
                    .background(
                        RoundedRectangle(cornerRadius: 12)
                            .fill(isDropping ? .blue.opacity(0.08) : .clear)
                    )

                VStack(spacing: 8) {
                    Image(systemName: "doc.badge.plus")
                        .font(.largeTitle)
                        .foregroundStyle(.secondary)
                    Text("拖放 NSP/XCI/NSZ/XCZ 文件到此处")
                        .foregroundStyle(.secondary)
                    Button("选择文件…") {
                        selectFiles()
                    }
                }
                .padding(40)
            }
            .padding()
            .onDrop(of: [.fileURL], isTargeted: $isDropping) { providers in
                handleDrop(providers: providers)
                return true
            }

            // File table
            if !selectedURLs.isEmpty {
                List(selectedURLs, id: \.self) { url in
                    HStack {
                        Text(url.lastPathComponent)
                            .lineLimit(1)
                        Spacer()
                        Text(url.pathExtension.uppercased())
                            .foregroundStyle(.secondary)
                        Text(formattedSize(for: url))
                            .foregroundStyle(.secondary)
                    }
                }
                .listStyle(.bordered)
                .padding(.horizontal)
            }

            // Controls
            if !selectedURLs.isEmpty {
                HStack {
                    if needsFormatPicker {
                        Picker("目标格式", selection: $destinationFormat) {
                            Text("XCI").tag("xci")
                            Text("NSP").tag("nsp")
                        }
                        .pickerStyle(.segmented)
                        .frame(width: 160)
                    }

                    Spacer()

                    Button("清空") { selectedURLs.removeAll() }

                    Button(action: startJob) {
                        Label(operationLabel, systemImage: "play.fill")
                    }
                    .keyboardShortcut(.return, modifiers: .command)
                    .disabled(selectedURLs.isEmpty)
                }
                .padding()
            }
        }
        .navigationTitle(SidebarItem.allCases.first(where: {
            switch ($0, operation) {
            case (.fileInfo, .inspect): return true
            case (.verify, .verify): return true
            case (.convert, .convert): return true
            case (.rename, .rename): return true
            default: return false
            }
        })?.rawValue ?? "")
    }

    private var operationLabel: String {
        switch operation {
        case .inspect: return "查看信息"
        case .verify:  return "开始校验"
        case .convert: return selectedURLs.count > 1 ? "合并并打包" : "开始转换"
        case .rename:  return "开始重命名"
        case .pack:    return "开始打包"
        default:       return "开始"
        }
    }

    private func selectFiles() {
        let panel = NSOpenPanel()
        panel.allowsMultipleSelection = true
        panel.allowedContentTypes = [.init(filenameExtension: "nsp")!,
                                      .init(filenameExtension: "xci")!,
                                      .init(filenameExtension: "nsz")!,
                                      .init(filenameExtension: "xcz")!,
                                      .init(filenameExtension: "nsx")!]
        panel.canChooseDirectories = false
        if panel.runModal() == .OK {
            selectedURLs = panel.urls.filter(isSupportedInput)
        }
    }

    private func handleDrop(providers: [NSItemProvider]) {
        for provider in providers {
            _ = provider.loadObject(ofClass: URL.self) { url, _ in
                if let url {
                    DispatchQueue.main.async {
                        if isSupportedInput(url), !selectedURLs.contains(url) {
                            selectedURLs.append(url)
                        }
                    }
                }
            }
        }
    }

    private func startJob() {
        let job = Job(
            operation: operation == .convert && selectedURLs.count > 1 ? .pack : operation,
            inputs: selectedURLs,
            destinationFormat: needsFormatPicker ? destinationFormat : nil
        )
        store.enqueue(job)
        selectedURLs.removeAll()
    }

    private func isSupportedInput(_ url: URL) -> Bool {
        let name = url.lastPathComponent
        let supported = ["nsp", "xci", "nsz", "xcz", "nsx"]
        return !name.hasPrefix("._") && supported.contains(url.pathExtension.lowercased())
    }

    private func formattedSize(for url: URL) -> String {
        guard let size = try? url.resourceValues(forKeys: [.fileSizeKey]).fileSize else {
            return "—"
        }
        let formatter = ByteCountFormatter()
        formatter.countStyle = .file
        return formatter.string(fromByteCount: Int64(size))
    }
}
