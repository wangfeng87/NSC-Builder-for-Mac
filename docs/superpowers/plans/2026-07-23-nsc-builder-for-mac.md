# NSC Builder for Mac Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build an Apple Silicon SwiftUI application with a bundled Python NSC_Builder engine, verify its selected local workflows, and ship it as `NSC-Builder-for-Mac-arm64.dmg`.

**Architecture:** A SwiftUI executable owns file selection, key import, job state, progress, logs, and Chinese UI. A PyInstaller-built ARM64 helper accepts one JSON request, emits NDJSON events, and adapts a pinned, source-only subset of upstream NSC_Builder; project-local scripts stage, sign, launch, and package the app.

**Tech Stack:** Swift 6.3, SwiftUI, Swift Package Manager, Foundation `Process`, Python 3, `unittest`, PyInstaller, upstream NSC_Builder commit `e9083e83383281bdd9e167d3141163dcc56b6710`, shell, `codesign`, and `hdiutil`.

---

## File Map

- `Package.swift`: Swift package, executable target, and test target.
- `Sources/NSCBuilderApp/App/NSCBuilderApp.swift`: application and window entry point.
- `Sources/NSCBuilderApp/Models/Job.swift`: job request, event, state, and operation models.
- `Sources/NSCBuilderApp/Services/EngineClient.swift`: helper process lifecycle and NDJSON decoding.
- `Sources/NSCBuilderApp/Services/JobStore.swift`: serial queue, progress updates, cancellation, and task history.
- `Sources/NSCBuilderApp/Services/KeyStore.swift`: secure key import, validation request, replacement, and removal.
- `Sources/NSCBuilderApp/Services/OutputPlanner.swift`: source-adjacent destinations and collision-safe names.
- `Sources/NSCBuilderApp/Views/RootView.swift`: navigation split view and global task area.
- `Sources/NSCBuilderApp/Views/FileWorkspaceView.swift`: drop target, file table, and operation forms.
- `Sources/NSCBuilderApp/Views/TaskQueueView.swift`: queue, progress, cancellation, and log disclosure.
- `Sources/NSCBuilderApp/Views/SettingsView.swift`: key status and key management.
- `Tests/NSCBuilderAppTests/*.swift`: Swift domain and service tests.
- `engine/nsc_engine/*.py`: request protocol, key validation, output planning, upstream routing, and CLI.
- `engine/tests/*.py`: Python unit and integration tests with synthetic fixtures.
- `Vendor/NSCBuilder/`: pinned upstream Python source subset and attribution.
- `script/sync_upstream.sh`: reproducible sparse source import and exclusion policy.
- `script/build_engine.sh`: isolated Python environment and PyInstaller helper build.
- `script/stage_app.sh`: conventional `.app` assembly and ad-hoc signing.
- `script/build_and_run.sh`: canonical kill, build, stage, launch, and verify entry point.
- `script/package_dmg.sh`: deterministic DMG staging, creation, mount validation, and cleanup.
- `.codex/environments/environment.toml`: Codex Run action.
- `README.md`: installation, key import, supported features, limitations, and build commands.
- `THIRD_PARTY_NOTICES.md`: upstream and dependency attribution.

### Task 1: Bootstrap the SwiftPM macOS Application

**Files:**
- Create: `Package.swift`
- Create: `Sources/NSCBuilderApp/App/NSCBuilderApp.swift`
- Create: `Sources/NSCBuilderApp/Views/RootView.swift`
- Create: `Tests/NSCBuilderAppTests/AppMetadataTests.swift`

- [ ] **Step 1: Write the failing package metadata test**

```swift
import XCTest
@testable import NSCBuilderApp

final class AppMetadataTests: XCTestCase {
    func testApplicationIdentity() {
        XCTAssertEqual(AppMetadata.name, "NSC Builder for Mac")
        XCTAssertEqual(AppMetadata.bundleIdentifier, "com.nscbuilder.mac")
        XCTAssertEqual(AppMetadata.minimumSystemVersion, "14.0")
    }
}
```

- [ ] **Step 2: Run the test and verify the target is missing**

Run: `swift test --filter AppMetadataTests`

Expected: FAIL because `Package.swift` and `NSCBuilderApp` do not exist.

- [ ] **Step 3: Create the package, metadata, and a launchable shell**

Use macOS 14 as the minimum, define executable product `NSCBuilderApp`, and add an `NSCBuilderAppTests` test target. Define:

```swift
enum AppMetadata {
    static let name = "NSC Builder for Mac"
    static let bundleIdentifier = "com.nscbuilder.mac"
    static let minimumSystemVersion = "14.0"
}
```

Create an `@main` SwiftUI app with a `WindowGroup` whose root is a placeholder `NavigationSplitView`. Set a stable minimum window size of 920x620.

- [ ] **Step 4: Run tests and compile the executable**

Run: `swift test && swift build --product NSCBuilderApp`

Expected: all tests PASS and `.build/debug/NSCBuilderApp` exists.

- [ ] **Step 5: Commit the bootstrap**

```bash
git add Package.swift Sources Tests
git commit -m "feat: bootstrap macOS SwiftUI app"
```

### Task 2: Define and Test the Engine Protocol

**Files:**
- Create: `engine/nsc_engine/__init__.py`
- Create: `engine/nsc_engine/__main__.py`
- Create: `engine/nsc_engine/models.py`
- Create: `engine/nsc_engine/protocol.py`
- Create: `engine/nsc_engine/keys.py`
- Create: `engine/nsc_engine/output.py`
- Create: `engine/tests/test_protocol.py`
- Create: `engine/tests/test_keys.py`
- Create: `engine/tests/test_output.py`

- [ ] **Step 1: Write failing protocol, key, and output tests**

Cover these exact cases:

```python
self.assertEqual(JobRequest.from_json('{"id":"1","operation":"inspect","inputs":["/tmp/a.nsp"]}').operation, "inspect")
self.assertRaises(RequestError, JobRequest.from_json, '{"id":"1","operation":"erase","inputs":[]}')
self.assertTrue(validate_key_text("header_key = " + "A" * 64).syntax_valid)
self.assertFalse(validate_key_text("header_key = xyz").syntax_valid)
self.assertEqual(collision_safe_path(Path("Game.xci"), {Path("Game.xci")}), Path("Game (2).xci"))
```

Also assert that `EventEmitter` emits a single compact JSON object followed by `\n`, with fields `jobID`, `kind`, `message`, and optional `progress`/`payload`.

- [ ] **Step 2: Run Python tests and verify imports fail**

Run: `PYTHONPATH=engine python3 -m unittest discover -s engine/tests -v`

Expected: FAIL because `nsc_engine` modules are missing.

- [ ] **Step 3: Implement strict request and event types**

Allow only `inspect`, `verify`, `rename`, `convert`, `pack`, and `validateKeys`. Reject empty IDs, empty inputs for file operations, unsupported extensions, invalid destination formats, and non-absolute paths. Implement dataclasses `JobRequest`, `KeyValidation`, and exception `RequestError`.

Key parsing accepts only `name = hexadecimal-value` lines, ignores blank/comment lines, and never includes values in returned errors. The minimum syntax-only fixture key is `header_key`; operation readiness checks separately require the upstream keys used by that operation.

Output naming inserts ` (2)`, ` (3)`, and so on before the extension and never removes an existing file.

- [ ] **Step 4: Implement the CLI protocol shell**

`python3 -m nsc_engine` reads exactly one JSON request from stdin, emits `started`, calls a handler, emits `completed`, and returns 0. It maps `RequestError` to an `error` event and exit 2, cancellation to exit 130, and unexpected exceptions to a redacted `engineFailure` event and exit 1.

- [ ] **Step 5: Run the protocol test suite**

Run: `PYTHONPATH=engine python3 -m unittest discover -s engine/tests -v`

Expected: all protocol, key, and output tests PASS.

- [ ] **Step 6: Commit the protocol**

```bash
git add engine
git commit -m "feat: define NSC engine protocol"
```

### Task 3: Import and Audit the Pinned Upstream Source

**Files:**
- Create: `script/sync_upstream.sh`
- Create: `Vendor/NSCBuilder/UPSTREAM_COMMIT`
- Create: `Vendor/NSCBuilder/LICENSE`
- Create: `Vendor/NSCBuilder/PATCHES.md`
- Create: `Vendor/NSCBuilder/patches/0001-runtime-paths.patch`
- Create: `engine/tests/test_vendor_policy.py`
- Create or refresh: `Vendor/NSCBuilder/py/ztools/Fs/**`
- Create or refresh: `Vendor/NSCBuilder/py/ztools/nutFs/**`
- Create or refresh: `Vendor/NSCBuilder/py/ztools/lib/**`
- Create or refresh: `Vendor/NSCBuilder/py/ztools/squirrel.py`

- [ ] **Step 1: Write the failing vendor-policy test**

The test recursively rejects `.exe`, `.bat`, `.cmd`, `.nsp`, `.nro`, `.dll`, `.rar`, `.zip`, and `.keys`; rejects files named `keys.txt`, `dev_keys.txt`, and `title.keys`; rejects path components `DBI`, `Drive`, `mtp`, `web`, `bin`, and `_EEL_`; verifies the MIT license; and verifies `UPSTREAM_COMMIT` exactly equals `e9083e83383281bdd9e167d3141163dcc56b6710`.

- [ ] **Step 2: Run the policy test and verify it fails**

Run: `PYTHONPATH=engine python3 -m unittest engine.tests.test_vendor_policy -v`

Expected: FAIL because the vendor directory is absent.

- [ ] **Step 3: Implement a pinned sparse import script**

The script clones `https://github.com/julesontheroad/NSC_BUILDER.git` into a `mktemp -d` directory with `--filter=blob:none --no-checkout`, checks out the exact commit, and copies only the listed Python source trees and root `LICENSE`. It removes `__pycache__` and all key-named files, applies `0001-runtime-paths.patch`, enforces the denied extension/component list with `find`, writes `UPSTREAM_COMMIT`, and exits nonzero on any policy violation.

- [ ] **Step 4: Record the compatibility adaptations**

`0001-runtime-paths.patch` changes only path/bootstrap behavior: `Keys.py` reads the absolute file from `NSCB_KEYS_PATH`, and `squirrel.py` uses `NSCB_WORK_DIR` for writable database/config output while importing code from its source directory. `PATCHES.md` records those hunks, states that the wrapper disables Windows-only routes and captures upstream output, and confirms that no cryptographic algorithm is altered.

- [ ] **Step 5: Run the import and policy tests**

Run: `./script/sync_upstream.sh && PYTHONPATH=engine python3 -m unittest engine.tests.test_vendor_policy -v`

Expected: PASS, and `find Vendor/NSCBuilder -type f` contains only permitted source/data/license files.

- [ ] **Step 6: Commit the pinned source subset**

```bash
git add script/sync_upstream.sh Vendor engine/tests/test_vendor_policy.py
git commit -m "build: vendor pinned NSC Builder engine sources"
```

### Task 4: Adapt Inspect, Verify, Rename, Convert, and Pack

**Files:**
- Create: `engine/nsc_engine/upstream.py`
- Create: `engine/nsc_engine/operations.py`
- Create: `engine/nsc_engine/workspace.py`
- Modify: `engine/nsc_engine/__main__.py`
- Create: `engine/tests/test_operations.py`
- Create: `engine/tests/test_workspace.py`
- Create: `engine/tests/fixtures/minimal.pfs0`

- [ ] **Step 1: Write failing command-routing and safety tests**

Use a fake `UpstreamExecutor` to assert exact upstream routes:

```python
inspect  -> ["--ADVfilelist", input]
verify   -> ["--verify", input, "-vt", "full"]
convert  -> ["-dc", input, "-t", "xci" or "nsp", "-o", work_output]
pack     -> ["-dmul", "calculate", "-t", "xci" or "nsp", "-o", work_output, "-tfile", input_list]
rename   -> ["-renf", "single", "-tfile", input_list, "-t", "nsp", "xci", "nsx", "nsz", "xcz", "-renm", "force"]
```

Assert that rename first copies the input into the unique job directory, all route outputs remain in that directory, the original input bytes never change, and a failed/cancelled task removes the directory.

- [ ] **Step 2: Run focused tests and verify the operation layer is missing**

Run: `PYTHONPATH=engine python3 -m unittest engine.tests.test_operations engine.tests.test_workspace -v`

Expected: FAIL because `operations` and `workspace` are absent.

- [ ] **Step 3: Implement isolated job workspaces**

Create workspaces under `$TMPDIR/com.nscbuilder.mac/<job-id>/`, write input lists as UTF-8 with one absolute path per line, and expose `commit_output(source, desired_destination)` using `os.replace` only after the output passes existence and nonzero-size checks. Signal handlers set a cancellation flag and workspace cleanup runs in `finally`.

- [ ] **Step 4: Implement the upstream executor**

Set absolute import paths for `Vendor/NSCBuilder/py/ztools`, `lib`, `Fs`, and `nutFs`; set `NSCB_KEYS_PATH` and `NSCB_WORK_DIR`; run the pinned `squirrel.py` route in a child process; capture stdout/stderr; translate common progress lines to NDJSON progress events; and reject any route containing network, MTP, compression, title-right removal, key-generation downgrade, or arbitrary library-call flags.

The wrapper must never place `keys.txt` inside the repository or app bundle. It supplies the selected support-directory key path to a minimal compatibility shim loaded before upstream `Keys.py`.

- [ ] **Step 5: Implement operation handlers**

Inspect returns structured fields for path, extension, size, and upstream detail text. Verify returns `valid`, `warnings`, and captured detail. Convert and pack resolve the actual created artifact in the workspace and commit it to the collision-safe destination. Rename commits the renamed copy beside the original. Every handler emits stage events in Chinese.

- [ ] **Step 6: Create the synthetic PFS0 fixture and run tests**

Generate the fixture from fixed bytes in the test setup rather than storing commercial data. Run:

`PYTHONPATH=engine python3 -m unittest discover -s engine/tests -v`

Expected: all engine unit tests PASS; upstream integration tests that require a complete keyset are explicitly skipped with reason `NSCB_TEST_KEYS not set`.

- [ ] **Step 7: Commit the adapted operations**

```bash
git add engine
git commit -m "feat: adapt local NSC processing operations"
```

### Task 5: Build a Self-Contained ARM64 Engine

**Files:**
- Create: `engine/requirements-build.txt`
- Create: `engine/nsc-engine.spec`
- Create: `script/build_engine.sh`
- Create: `engine/tests/test_frozen_engine.py`
- Modify: `.gitignore`

- [ ] **Step 1: Write a failing frozen-engine smoke test**

The test launches `dist/engine/nsc-engine`, sends a `validateKeys` request containing an invalid temporary key file, and asserts an NDJSON `error` event with no key contents in stdout or stderr.

- [ ] **Step 2: Run the smoke test and verify the binary is absent**

Run: `python3 -m unittest engine.tests.test_frozen_engine -v`

Expected: SKIP or FAIL with a clear missing-binary assertion before the build script exists.

- [ ] **Step 3: Define the reproducible build environment**

Pin PyInstaller and the non-Windows runtime packages required by imported upstream modules. `build_engine.sh` creates `.build-tools/engine-venv`, installs pinned packages, asserts `platform.machine() == "arm64"`, runs PyInstaller with the vendor source as collected data/import paths, and writes `dist/engine/nsc-engine` plus its internal libraries.

- [ ] **Step 4: Build and inspect the helper**

Run: `./script/build_engine.sh && file dist/engine/nsc-engine`

Expected: `Mach-O 64-bit executable arm64`.

- [ ] **Step 5: Run frozen helper smoke tests**

Run: `NSCB_FROZEN_ENGINE=dist/engine/nsc-engine python3 -m unittest engine.tests.test_frozen_engine -v`

Expected: PASS with no secret text in captured output.

- [ ] **Step 6: Commit build configuration, not generated binaries**

```bash
git add engine/requirements-build.txt engine/nsc-engine.spec engine/tests/test_frozen_engine.py script/build_engine.sh .gitignore
git commit -m "build: freeze ARM64 NSC helper"
```

### Task 6: Implement Swift Models and Engine Client

**Files:**
- Create: `Sources/NSCBuilderApp/Models/Job.swift`
- Create: `Sources/NSCBuilderApp/Services/EngineClient.swift`
- Create: `Tests/NSCBuilderAppTests/JobCodingTests.swift`
- Create: `Tests/NSCBuilderAppTests/EngineClientTests.swift`

- [ ] **Step 1: Write failing model coding tests**

Decode representative `started`, `progress`, `warning`, `completed`, and `error` lines. Assert unknown event kinds become a logged warning instead of crashing. Encode a convert request with absolute input, destination format, key path, and output directory using engine field names exactly.

- [ ] **Step 2: Write a failing process integration test**

Use a temporary executable shell fixture that reads one line and emits three NDJSON lines. Assert `EngineClient.run(request:onEvent:)` receives events in order, returns the completed payload, and cancellation terminates a long-running fixture and returns `EngineClientError.cancelled`.

- [ ] **Step 3: Run the focused tests**

Run: `swift test --filter 'JobCodingTests|EngineClientTests'`

Expected: FAIL because the models and client are absent.

- [ ] **Step 4: Implement Codable domain types**

Define `JobOperation`, `JobRequest`, `EngineEvent`, `EngineEventKind`, `JobState`, and `JobError`. Use `UUID` job IDs and `URL` internally while encoding absolute path strings at the protocol boundary.

- [ ] **Step 5: Implement process and NDJSON handling**

Resolve the helper from `Bundle.main.resourceURL/Engine/nsc-engine` with a `NSCB_ENGINE_PATH` test override. Use `Pipe` for stdin/stdout/stderr, serialize writes on an actor, decode lines incrementally, retain redacted stderr, terminate on cancellation, and surface nonzero exit status if no structured error event was received.

- [ ] **Step 6: Run Swift tests**

Run: `swift test --filter 'JobCodingTests|EngineClientTests'`

Expected: PASS.

- [ ] **Step 7: Commit models and client**

```bash
git add Sources/NSCBuilderApp/Models Sources/NSCBuilderApp/Services/EngineClient.swift Tests/NSCBuilderAppTests
git commit -m "feat: connect Swift app to NSC engine"
```

### Task 7: Implement Key Storage, Output Planning, and Job Queue

**Files:**
- Create: `Sources/NSCBuilderApp/Services/KeyStore.swift`
- Create: `Sources/NSCBuilderApp/Services/OutputPlanner.swift`
- Create: `Sources/NSCBuilderApp/Services/JobStore.swift`
- Create: `Tests/NSCBuilderAppTests/KeyStoreTests.swift`
- Create: `Tests/NSCBuilderAppTests/OutputPlannerTests.swift`
- Create: `Tests/NSCBuilderAppTests/JobStoreTests.swift`

- [ ] **Step 1: Write failing service tests**

Assert valid key import copies to an injected support directory with POSIX mode `0600`; invalid replacement leaves the previous file unchanged; removal deletes only the managed key file. Assert source-adjacent destination names and numeric collision suffixes. Assert `JobStore` runs one job at a time, records progress, transitions cancelled jobs to `.cancelled`, and starts the next queued job.

- [ ] **Step 2: Run focused tests**

Run: `swift test --filter 'KeyStoreTests|OutputPlannerTests|JobStoreTests'`

Expected: FAIL because the services are absent.

- [ ] **Step 3: Implement key storage**

Use `FileManager.url(for: .applicationSupportDirectory, in: .userDomainMask, appropriateFor: nil, create: true)`, append `NSC Builder for Mac/keys.txt`, validate through `EngineClient`, write to a sibling temporary file, set mode `0600`, and atomically replace only after validation succeeds.

- [ ] **Step 4: Implement output planning**

Use the source directory by default; convert `.nsp` to `.xci` and `.xci` to `.nsp`; append operation-specific names for packs; and reserve collision-safe names without deleting or overwriting any path.

- [ ] **Step 5: Implement the serial queue**

Make `JobStore` `@MainActor` and observable. Hold `jobs`, the active `Task`, and injected `EngineClient`. Consume events to update stage, progress, messages, outputs, and technical logs. Cancellation affects only the selected active or queued job.

- [ ] **Step 6: Run service and full Swift tests**

Run: `swift test`

Expected: all Swift tests PASS.

- [ ] **Step 7: Commit app services**

```bash
git add Sources/NSCBuilderApp/Services Tests/NSCBuilderAppTests
git commit -m "feat: add secure keys and processing queue"
```

### Task 8: Build the Native Chinese Interface

**Files:**
- Modify: `Sources/NSCBuilderApp/App/NSCBuilderApp.swift`
- Modify: `Sources/NSCBuilderApp/Views/RootView.swift`
- Create: `Sources/NSCBuilderApp/Views/FileWorkspaceView.swift`
- Create: `Sources/NSCBuilderApp/Views/TaskQueueView.swift`
- Create: `Sources/NSCBuilderApp/Views/SettingsView.swift`
- Create: `Sources/NSCBuilderApp/Views/KeyImportView.swift`
- Create: `Tests/NSCBuilderAppTests/NavigationTests.swift`

- [ ] **Step 1: Write failing navigation and operation availability tests**

Assert the six sidebar destinations have stable IDs, file operations are disabled without a valid key where required, inspect remains available for syntactically supported files, convert permits only NSP/XCI direction pairs, and pack requires at least one input and a destination format.

- [ ] **Step 2: Run the tests**

Run: `swift test --filter NavigationTests`

Expected: FAIL because navigation and availability models are absent.

- [ ] **Step 3: Implement the navigation shell**

Use `NavigationSplitView` with `文件信息`, `校验`, `转换与打包`, `重命名`, `任务记录`, and `设置`. Use SF Symbols for sidebar and command icons, tooltips for unfamiliar icon-only controls, a 220-point sidebar, and a detail pane that remains usable at the 920x620 minimum.

- [ ] **Step 4: Implement file workflows**

Use a drop target plus `NSOpenPanel`, a stable table with name/type/size/status columns, segmented controls for NSP/XCI destination, and explicit start/cancel commands. Do not nest cards or add marketing/tutorial copy. Keep progress and errors visible without covering the file table.

- [ ] **Step 5: Implement first-launch key import and settings**

Present a focused sheet when no managed key exists. Use `NSOpenPanel` for `keys.txt`, show only valid/invalid state, and expose replace/remove actions in Settings. Never render or log key values.

- [ ] **Step 6: Run tests and compile**

Run: `swift test && swift build --product NSCBuilderApp`

Expected: PASS with no compiler warnings introduced by the new views.

- [ ] **Step 7: Commit the interface**

```bash
git add Sources/NSCBuilderApp Tests/NSCBuilderAppTests
git commit -m "feat: build native Chinese NSC workflows"
```

### Task 9: Stage, Sign, Launch, and Wire the Codex Run Action

**Files:**
- Create: `script/stage_app.sh`
- Create: `script/build_and_run.sh`
- Create: `.codex/environments/environment.toml`
- Create: `Resources/AppIcon.png`
- Create: `Resources/AppIcon.icns`
- Create: `script/generate_icon.sh`
- Create: `Tests/Packaging/test_app_bundle.sh`

- [ ] **Step 1: Write the failing bundle-structure test**

Assert `dist/NSC Builder for Mac.app` contains `Contents/MacOS/NSCBuilderApp`, `Contents/Resources/Engine/nsc-engine`, `Contents/Resources/AppIcon.icns`, and an `Info.plist` with `CFBundlePackageType=APPL`, executable, identifier, name, version, `LSMinimumSystemVersion=14.0`, and `NSPrincipalClass=NSApplication`.

- [ ] **Step 2: Run the test and verify the bundle is missing**

Run: `bash Tests/Packaging/test_app_bundle.sh`

Expected: FAIL because the staged app does not exist.

- [ ] **Step 3: Create and compile the application icon**

Create one original 1024x1024 raster icon with the `imagegen` skill: a restrained red, white, charcoal, and neutral-gray utility-app mark built around the letters `NSC`, with no Nintendo logos, console silhouettes, controller shapes, gradients, or third-party trademarks. `generate_icon.sh` uses `sips` to render the standard 16, 32, 128, 256, 512, and 1024 pixel iconset variants, then runs `iconutil -c icns` to produce `Resources/AppIcon.icns`. Run `file` on both assets and verify the PNG is 1024x1024 and the ICNS is recognized as Apple icon data.

- [ ] **Step 4: Implement staging and signing**

`stage_app.sh` builds Swift and the engine, creates the exact app layout, copies the Swift binary and engine directory, writes `Info.plist`, applies executable permissions, signs nested helper code first, then signs the app with `codesign --force --deep --sign -`. It verifies with `codesign --verify --deep --strict --verbose=2` and `plutil -lint`.

- [ ] **Step 5: Implement the canonical run script**

`build_and_run.sh` kills `NSCBuilderApp`, invokes staging, opens the app with `/usr/bin/open -n`, and supports `--verify` by waiting for `pgrep -x NSCBuilderApp`. Add `--logs` and `--telemetry` using unified log predicates scoped to bundle identifier `com.nscbuilder.mac`.

- [ ] **Step 6: Add the Codex action**

Create the exact `Run` action from the build-macos-apps run-button bootstrap reference and point it to `./script/build_and_run.sh`.

- [ ] **Step 7: Build, test, and launch**

Run: `./script/build_and_run.sh --verify && bash Tests/Packaging/test_app_bundle.sh`

Expected: the app builds, opens, `pgrep` finds `NSCBuilderApp`, the bundle test passes, and code-sign verification succeeds.

- [ ] **Step 8: Commit launch tooling**

```bash
git add script .codex Resources Tests/Packaging
git commit -m "build: stage and launch macOS app bundle"
```

### Task 10: Package and Validate the DMG

**Files:**
- Create: `script/package_dmg.sh`
- Create: `Tests/Packaging/test_dmg.sh`
- Create: `README.md`
- Create: `THIRD_PARTY_NOTICES.md`

- [ ] **Step 1: Write the failing DMG validation test**

The test asserts `dist/NSC-Builder-for-Mac-arm64.dmg` exists, mounts it under a `mktemp -d` mount point with `hdiutil attach -nobrowse -readonly`, finds the app and `Applications` symlink, validates the copied app signature, and always detaches in a trap.

- [ ] **Step 2: Run it and verify the DMG is absent**

Run: `bash Tests/Packaging/test_dmg.sh`

Expected: FAIL because the DMG does not exist.

- [ ] **Step 3: Implement DMG packaging**

`package_dmg.sh` calls `stage_app.sh`, copies the app to a temporary root named `NSC Builder for Mac`, creates an `/Applications` symlink, and runs `hdiutil create -fs HFS+ -format UDZO -volname 'NSC Builder for Mac'`. It removes any previous DMG only at the exact resolved output path inside `dist/`, then calls the validation test.

- [ ] **Step 4: Document supported behavior and attribution**

README sections: install from DMG, first-launch key import, supported formats/operations, no-overwrite behavior, Apple Silicon/macOS 14 requirement, local ad-hoc/Gatekeeper notes, limitations, build/run/package commands, and privacy. Notices include the upstream MIT license URL/commit and licenses for packaged Python dependencies.

- [ ] **Step 5: Package and validate**

Run: `./script/package_dmg.sh && bash Tests/Packaging/test_dmg.sh`

Expected: PASS; `hdiutil imageinfo dist/NSC-Builder-for-Mac-arm64.dmg` reports a valid UDZO image.

- [ ] **Step 6: Commit packaging and docs**

```bash
git add script/package_dmg.sh Tests/Packaging/test_dmg.sh README.md THIRD_PARTY_NOTICES.md
git commit -m "build: package NSC Builder for Mac DMG"
```

### Task 11: Full Verification and Release Artifact Audit

**Files:**
- Modify only if a verification failure requires a scoped fix.

- [ ] **Step 1: Run all Python and Swift tests**

Run: `PYTHONPATH=engine python3 -m unittest discover -s engine/tests -v && swift test`

Expected: all non-secret tests PASS; real-key integration tests may only skip with the documented `NSCB_TEST_KEYS not set` reason.

- [ ] **Step 2: Rebuild from clean generated output**

Move only generated `dist/` and `.build/` artifacts to a task-specific temporary directory, then run `./script/package_dmg.sh`.

Expected: clean build recreates the app and DMG without using stale artifacts.

- [ ] **Step 3: Audit artifact contents**

Run extension and path scans against the mounted DMG and assert there is no `keys.txt`, `.nsp`, `.nro`, `.exe`, `.bat`, `DBI`, `Drive`, `mtp`, or web UI. Run `file` on the Swift binary and helper and assert ARM64. Run `codesign --verify --deep --strict` on the app.

- [ ] **Step 4: Launch from a copied DMG app**

Mount the DMG, copy the app to a task-specific temporary `Applications` directory, launch with `open -n`, verify `pgrep -x NSCBuilderApp`, then terminate that process and detach the image.

Expected: double-click-equivalent launch succeeds with no runtime Python dependency.

- [ ] **Step 5: Inspect the final Git diff and status**

Run: `git diff --check && git status --short && git log --oneline --decorate -12`

Expected: no whitespace errors, no secrets, and only intended source/documentation plus ignored generated artifacts.

- [ ] **Step 6: Record final artifact checksums**

Run: `shasum -a 256 'dist/NSC-Builder-for-Mac-arm64.dmg' && du -h 'dist/NSC-Builder-for-Mac-arm64.dmg'`

Expected: print the final SHA-256 and size for handoff.
