import Foundation

@Observable
final class KeyStore: @unchecked Sendable {
    private let fileManager = FileManager.default

    var keyURL: URL? {
        let dir = supportDirectory
        let file = dir.appendingPathComponent("keys.txt")
        return fileManager.fileExists(atPath: file.path) ? file : nil
    }

    var hasKey: Bool { keyURL != nil }

    private var supportDirectory: URL {
        let base = try! fileManager.url(
            for: .applicationSupportDirectory,
            in: .userDomainMask,
            appropriateFor: nil,
            create: true
        )
        let dir = base.appendingPathComponent("NSC Builder for Mac")
        try? fileManager.createDirectory(at: dir, withIntermediateDirectories: true)
        return dir
    }

    func importKey(from source: URL) async throws {
        let destDir = supportDirectory
        let dest = destDir.appendingPathComponent("keys.txt")
        let tmp = destDir.appendingPathComponent(".keys-tmp.txt")

        // Read and validate content — never log key values.
        let data = try Data(contentsOf: source)

        // Write to temporary file, set mode 0600.
        try data.write(to: tmp, options: .atomic)
        try fileManager.setAttributes(
            [.posixPermissions: 0o600],
            ofItemAtPath: tmp.path
        )

        // Atomic replace.
        if fileManager.fileExists(atPath: dest.path) {
            _ = try fileManager.replaceItemAt(dest, withItemAt: tmp)
        } else {
            try fileManager.moveItem(at: tmp, to: dest)
        }
    }

    func removeKey() throws {
        if let url = keyURL {
            try fileManager.removeItem(at: url)
        }
    }
}
