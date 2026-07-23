import SwiftUI

struct KeyImportView: View {
    let keyStore: KeyStore
    @Binding var isPresented: Bool
    @State private var showPicker = false

    var body: some View {
        VStack(spacing: 24) {
            Image(systemName: "key.fill")
                .font(.system(size: 48))
                .foregroundStyle(.blue)

            Text("欢迎使用 NSC Builder for Mac")
                .font(.title)

            Text("首次使用需要导入 keys.txt 文件。\n密钥文件仅保存在您的电脑上，不会上传。")
                .multilineTextAlignment(.center)
                .foregroundStyle(.secondary)

            Button("选择 keys.txt…") {
                showPicker = true
            }
            .buttonStyle(.borderedProminent)
        }
        .padding(48)
        .frame(width: 400, height: 300)
        .fileImporter(
            isPresented: $showPicker,
            allowedContentTypes: [.plainText],
            allowsMultipleSelection: false
        ) { result in
            if case .success(let urls) = result, let url = urls.first {
                Task {
                    try? await keyStore.importKey(from: url)
                    isPresented = false
                }
            }
        }
    }
}
