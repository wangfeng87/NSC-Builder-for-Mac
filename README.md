# NSC Builder for Mac

Nintendo Switch 文件处理工具 for Apple Silicon Mac。支持文件信息查看、校验、重命名、NSP/XCI 互转和多文件打包。

## 安装

1. 打开 `NSC-Builder-for-Mac-arm64.dmg`
2. 将 `NSC Builder for Mac` 拖入 `Applications` 文件夹
3. 首次打开时按住 Control 点击 → 选择「打开」（仅首次需要）

## 首次使用

1. 启动后点击「选择 keys.txt…」导入你的密钥文件
2. 密钥仅保存在 `~/Library/Application Support/NSC Builder for Mac/keys.txt`，权限 0600
3. 验证通过后即可使用全部功能

## 支持操作

- **文件信息**：查看 NSP/XCI/NSZ/XCZ 内容详情
- **校验**：解密和签名验证
- **重命名**：根据元数据规范化文件名
- **转换**：NSP → XCI 或 XCI → NSP
- **打包**：多文件合并为 NSP 或 XCI

## 安全

- 绝不覆盖原始文件，输出默认放在源文件目录
- 失败或取消时自动清理未完成产物
- 密钥内容不会出现在界面或日志中

## 系统要求

- macOS 14.0 或更高版本
- Apple Silicon (M1/M2/M3/M4/M5)

## 限制

- 仅支持本地处理，不支持 MTP、Google Drive、网络功能
- 不含加密降级、压缩/解压、DBI 集成
- ad-hoc 签名，不经过 Apple 公证

## 构建

```bash
./script/build_and_run.sh          # 构建并启动
./script/package_dmg.sh            # 生成 DMG
```

## 许可

- 本项目：MIT
- 上游 NSC_Builder：[julesontheroad/NSC_BUILDER](https://github.com/julesontheroad/NSC_BUILDER) (MIT)
