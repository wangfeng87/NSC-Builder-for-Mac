import SwiftUI

enum SidebarItem: String, CaseIterable, Identifiable {
    case fileInfo = "文件信息"
    case verify = "校验"
    case convert = "转换与打包"
    case rename = "重命名"
    case history = "任务记录"
    case settings = "设置"

    var id: String { rawValue }

    var systemImage: String {
        switch self {
        case .fileInfo: return "doc.text.magnifyingglass"
        case .verify:   return "checkmark.shield"
        case .convert:  return "arrow.triangle.2.circlepath"
        case .rename:   return "pencil"
        case .history:  return "clock"
        case .settings: return "gearshape"
        }
    }
}

struct RootView: View {
    let store: JobStore
    let keyStore: KeyStore
    @State private var selection: SidebarItem? = .fileInfo

    var body: some View {
        NavigationSplitView {
            List(SidebarItem.allCases, selection: $selection) { item in
                Label(item.rawValue, systemImage: item.systemImage)
                    .tag(item)
            }
            .listStyle(.sidebar)
            .navigationTitle(AppMetadata.name)
        } detail: {
            if let selection {
                detailView(for: selection)
            } else {
                ContentUnavailableView(
                    "未选择功能",
                    systemImage: "sidebar.left"
                )
            }
        }
    }

    @ViewBuilder
    private func detailView(for item: SidebarItem) -> some View {
        switch item {
        case .fileInfo:
            FileWorkspaceView(store: store, operation: .inspect)
        case .verify:
            FileWorkspaceView(store: store, operation: .verify)
        case .convert:
            FileWorkspaceView(store: store, operation: .convert)
        case .rename:
            FileWorkspaceView(store: store, operation: .rename)
        case .history:
            TaskQueueView(store: store)
        case .settings:
            SettingsView(keyStore: keyStore)
        }
    }
}
