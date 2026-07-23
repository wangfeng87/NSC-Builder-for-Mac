import SwiftUI

struct SettingsView: View {
    let keyStore: KeyStore
    @State private var showKeyPicker = false

    var body: some View {
        Form {
            Section("密钥管理") {
                HStack {
                    Image(systemName: keyStore.hasKey ? "checkmark.shield.fill" : "xmark.shield.fill")
                        .foregroundStyle(keyStore.hasKey ? .green : .red)
                    Text(keyStore.hasKey ? "密钥已导入" : "未导入密钥")
                    Spacer()
                    if keyStore.hasKey {
                        Button("移除密钥", role: .destructive) {
                            try? keyStore.removeKey()
                        }
                    }
                }
                Button("导入 keys.txt…") {
                    showKeyPicker = true
                }
            }
        }
        .formStyle(.grouped)
        .navigationTitle("设置")
        .fileImporter(
            isPresented: $showKeyPicker,
            allowedContentTypes: [.plainText],
            allowsMultipleSelection: false
        ) { result in
            if case .success(let urls) = result, let url = urls.first {
                Task {
                    try? await keyStore.importKey(from: url)
                }
            }
        }
    }
}
