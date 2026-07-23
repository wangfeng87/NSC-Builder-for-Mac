import SwiftUI

struct RootView: View {
    var body: some View {
        NavigationSplitView {
            List {
                Label("Files", systemImage: "doc")
            }
            .listStyle(.sidebar)
            .navigationTitle(AppMetadata.name)
        } detail: {
            ContentUnavailableView(
                "No Files Selected",
                systemImage: "doc.badge.plus"
            )
        }
    }
}
