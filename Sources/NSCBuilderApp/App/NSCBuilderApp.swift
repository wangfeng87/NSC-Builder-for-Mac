import SwiftUI

enum AppMetadata {
    static let name = "NSC Builder for Mac"
    static let bundleIdentifier = "com.nscbuilder.mac"
    static let minimumSystemVersion = "14.0"
}

@main
struct NSCBuilderApp: App {
    @State private var store = JobStore()
    @State private var keyStore = KeyStore()
    @State private var showingKeyImport = false

    var body: some Scene {
        WindowGroup(AppMetadata.name) {
            RootView(store: store, keyStore: keyStore)
                .frame(minWidth: 920, minHeight: 620)
                .sheet(isPresented: $showingKeyImport) {
                    KeyImportView(keyStore: keyStore, isPresented: $showingKeyImport)
                }
        }
        .onChange(of: keyStore.hasKey, initial: true) { _, hasKey in
            showingKeyImport = !hasKey
        }
    }
}
