import SwiftUI

enum AppMetadata {
    static let name = "NSC Builder for Mac"
    static let bundleIdentifier = "com.nscbuilder.mac"
    static let minimumSystemVersion = "14.0"
}

@main
struct NSCBuilderApp: App {
    var body: some Scene {
        WindowGroup(AppMetadata.name) {
            RootView()
                .frame(minWidth: 920, minHeight: 620)
        }
    }
}
