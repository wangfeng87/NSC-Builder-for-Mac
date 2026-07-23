import Testing
@testable import NSCBuilderApp

@Suite("AppMetadataTests")
struct AppMetadataTests {
    @Test
    func applicationIdentity() {
        #expect(AppMetadata.name == "NSC Builder for Mac")
        #expect(AppMetadata.bundleIdentifier == "com.nscbuilder.mac")
        #expect(AppMetadata.minimumSystemVersion == "14.0")
    }
}
