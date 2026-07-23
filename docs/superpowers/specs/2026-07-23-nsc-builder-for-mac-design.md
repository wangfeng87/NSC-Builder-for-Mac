# NSC Builder for Mac Design

## Goal

Build an Apple Silicon macOS application named **NSC Builder for Mac** that can be opened by double-clicking and distributed locally as a DMG. The application provides a simplified Chinese native interface for inspecting, verifying, renaming, converting, and packing Nintendo Switch container files by adapting the MIT-licensed Python engine from `julesontheroad/NSC_BUILDER`.

The first release is for use on the owner's Mac. It uses ad-hoc code signing and does not require Apple notarization, a Developer ID, Xcode, a separately installed Python runtime, or a separately installed copy of NSC_Builder.

## Scope

### Included

- Import and validate a user-provided `keys.txt` on first launch.
- Inspect supported container files and display structured file information.
- Verify supported NSP, XCI, NSZ, and XCZ inputs where the adapted upstream engine supports verification reliably on macOS.
- Rename files according to parsed content metadata.
- Convert NSP to XCI and XCI to NSP.
- Pack one or more compatible inputs into a new NSP or XCI.
- Queue, monitor, cancel, and review local processing tasks.
- Produce an Apple Silicon `.app` and an installable DMG.

### Excluded

- Intel Mac support.
- MTP, USB device management, DBI integration, Google Drive, remote libraries, and other network functions.
- The upstream Eel/Chromium web interface.
- Windows batch files, Windows executables, bundled DBI binaries, and upstream `.nsp` or `.nro` files.
- Advanced key-generation downgrades or experimental transformations not required for the selected conversion and packing workflows.
- Bundled console keys or copyrighted game content.
- Developer ID signing, notarization, and public distribution.

## Architecture

The application has two layers with a narrow, testable interface.

### Native Application

A SwiftUI application owns the user interface, file selection and drag-and-drop, settings, task scheduling, progress presentation, cancellation, and user-facing error messages. It is built as a Swift Package Manager macOS executable and staged as a conventional application bundle.

The app is not sandboxed in the local first release because it must run a bundled helper process and work with user-selected large files in arbitrary directories. File access is limited by product behavior to explicit user selections and the app's own support and temporary directories.

### Processing Engine

An ARM64 self-contained Python helper is embedded inside the app bundle. Only the upstream Python modules and assets required for the included workflows are adapted and packaged. Windows-only code paths and unrelated bundled binaries are omitted.

The helper accepts one JSON job request per invocation and emits newline-delimited JSON events on standard output. Events include lifecycle state, current stage, numeric progress when available, output paths, warnings, and a final result. Diagnostic details go to standard error and are captured by the app's expandable task log. This contract keeps Python implementation details out of the SwiftUI layer.

Each processing job runs in its own helper process. Cancellation sends a graceful termination request and escalates to process termination after a short timeout. A helper crash affects only its current task and is reported as a structured engine failure.

## User Experience

The application uses a compact desktop tool layout in simplified Chinese.

- The sidebar contains `文件信息`, `校验`, `转换与打包`, `重命名`, `任务记录`, and `设置`.
- The primary workspace accepts files through drag-and-drop or a standard file picker.
- A stable table shows file name, format, size, source location, and processing state.
- The conversion view supports NSP to XCI and XCI to NSP.
- The packing view accepts one or more compatible inputs and produces either NSP or XCI.
- A task area shows queued and active jobs with stage, progress, elapsed time, cancellation, and expandable logs.
- Settings show the imported keyset state and allow replacement or removal of the stored keyset.

No visible tutorial, marketing page, or feature-description screen is added. Empty states use short action-oriented labels and standard controls.

## Key Management

The DMG never contains `keys.txt` or any equivalent key material.

On first launch, the user selects their own `keys.txt`. The app validates syntax and the presence of the minimum keys required by the included operations. It then copies the file to:

`~/Library/Application Support/NSC Builder for Mac/keys.txt`

The containing directory is accessible only to the current user and the key file is assigned mode `0600`. The interface displays only validation state and never displays key values. Logs redact the key path where practical and never emit key contents. Replacing the key file is an explicit action; importing an invalid file does not replace the last valid copy.

## File Safety and Data Flow

Original input files are never overwritten.

1. The app validates selected inputs, key availability, output directory writability, and available temporary space.
2. The helper creates a unique job directory inside the app's cache or temporary container.
3. All intermediate and incomplete outputs remain inside that job directory.
4. After successful validation of the generated artifact, it is moved into the source file's directory.
5. If the desired output name already exists, the app adds a numeric suffix such as ` (2)` before the extension.
6. On failure or cancellation, incomplete files are deleted and the original inputs remain unchanged.

For multi-input packing, the default destination is the directory of the first input. The UI shows the resolved destination before the task starts and allows the user to choose another directory.

## Compatibility Strategy

The upstream project was last substantially updated in 2021, is centered on Windows batch entry points, and describes macOS support as untested. Compatibility work therefore starts with an audit of imports, path handling, subprocess use, archive-bit behavior, optional native modules, and Python-version assumptions.

The app targets Apple Silicon and a modern macOS version supported by the locally available Swift 6.3 toolchain. The Python helper targets ARM64 and bundles its interpreter and dependencies. Functions are exposed in the UI only after their engine path passes automated fixture tests and a local application-level smoke test. Unsupported upstream branches return a clear error instead of falling through to Windows commands or partially processing a file.

## Error Handling

User-facing errors are grouped into stable categories:

- Invalid or incomplete keyset.
- Unsupported or malformed input.
- Incompatible inputs for a pack operation.
- Insufficient free space.
- Output directory permission failure.
- Processing cancelled.
- Engine compatibility failure or crash.
- Output validation or final move failure.

Each error contains a concise Chinese summary and a suggested next action. Technical details remain available in the task log. Paths and job context may be logged, but key values are prohibited from all logs.

## Testing

Tests do not depend on real console keys or commercial content.

### Automated Tests

- Swift unit tests for job state transitions, JSON event decoding, collision-free output naming, settings, and error mapping.
- Python tests for request validation, JSON event emission, key-file syntax checks, path handling, cancellation cleanup, and the adapted engine boundaries.
- Synthetic minimal fixtures for container headers and safe packing/parsing paths.
- Integration tests that launch the bundled helper from the staged app layout and verify successful and failed job lifecycles.

### Application Verification

- Build the app using the project-local build script.
- Launch it as an application bundle and verify that the process and main window appear.
- Verify first-launch key import with a non-secret test fixture and rejection of invalid input.
- Exercise drag-and-drop or file selection, a synthetic inspection job, cancellation, and collision-safe output behavior.
- Validate the app bundle structure and ad-hoc signature.
- Create the DMG, mount it, validate its contents, copy the app to a temporary Applications directory, and launch the copied bundle.

Testing with the user's legally obtained keyset and files is an optional local smoke test. Such files remain outside version control and packaging inputs.

## Packaging and Deliverables

The repository provides one project-local `script/build_and_run.sh` entry point for build and launch, plus a Codex Run action that invokes it. A separate packaging script produces the final DMG from a clean staged app bundle.

The deliverables are:

- `NSC Builder for Mac.app`, ARM64 and ad-hoc signed.
- `NSC-Builder-for-Mac-arm64.dmg` containing the app and an Applications shortcut.
- Build and packaging scripts with deterministic local commands.
- License and attribution notices for the upstream MIT project and bundled dependencies.
- A short README covering installation, first launch, key import, supported operations, limitations, and local Gatekeeper behavior.

## Acceptance Criteria

- The app opens by double-clicking on the target Apple Silicon Mac without requiring Python or Xcode at runtime.
- The first launch imports and validates a user-selected `keys.txt` without exposing its contents.
- The selected information, verification, rename, conversion, and packing workflows are available only when their adapted engine paths are verified.
- All generated files default to the relevant source directory and never overwrite existing files.
- Failed and cancelled jobs leave original inputs intact and remove incomplete temporary outputs.
- The app presents useful Chinese progress and error states and retains technical logs for diagnosis.
- The DMG mounts successfully, contains the expected app bundle, and the copied app launches.
- No console keys, commercial content, Windows executables, DBI binaries, or excluded network/device features are present in the app or DMG.
