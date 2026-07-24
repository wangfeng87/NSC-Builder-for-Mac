#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
DIST_DIR="$ROOT_DIR/dist"
APP_NAME="NSC Builder for Mac"
BUNDLE_ID="com.nscbuilder.mac"
MIN_SYSTEM_VERSION="14.0"
FINAL_APP_BUNDLE="$DIST_DIR/$APP_NAME.app"
STAGING_ROOT="$(mktemp -d /tmp/nsc-app-stage-XXXXXX)"
trap 'rm -rf "$STAGING_ROOT"' EXIT
APP_BUNDLE="$STAGING_ROOT/$APP_NAME.app"
APP_CONTENTS="$APP_BUNDLE/Contents"
APP_MACOS="$APP_CONTENTS/MacOS"
APP_RESOURCES="$APP_CONTENTS/Resources"
APP_BINARY="$APP_MACOS/NSCBuilderApp"

echo "=== Building Swift executable ==="
cd "$ROOT_DIR"
swift build

echo "=== Ensuring engine is built ==="
if [ ! -f "$DIST_DIR/engine/nsc-engine/nsc-engine" ]; then
	./script/build_engine.sh
fi

echo "=== Staging app bundle ==="
rm -rf "$FINAL_APP_BUNDLE"
mkdir -p "$APP_MACOS" "$APP_RESOURCES/Engine"

cp "$(swift build --show-bin-path)/NSCBuilderApp" "$APP_BINARY"
chmod +x "$APP_BINARY"

ditto --norsrc "$DIST_DIR/engine/nsc-engine/" "$APP_RESOURCES/Engine/"

# === Bundle Python venv for squirrel.py runtime ===
RUNTIME_VENV="$APP_RESOURCES/Engine/venv"
create_runtime_venv() {
	python3 -m venv "$RUNTIME_VENV"
}

make_runtime_venv_portable() {
	local source_python
	source_python="$(readlink "$RUNTIME_VENV/bin/python3")"
	if [[ "$source_python" != /* ]]; then
		source_python="$RUNTIME_VENV/bin/$source_python"
	fi
	cp -L "$source_python" "$RUNTIME_VENV/bin/python3.portable"
	rm -f "$RUNTIME_VENV/bin/python" "$RUNTIME_VENV/bin/python3" "$RUNTIME_VENV/bin/python3.9"
	mv "$RUNTIME_VENV/bin/python3.portable" "$RUNTIME_VENV/bin/python3"
	ln -s python3 "$RUNTIME_VENV/bin/python"
	ln -s python3 "$RUNTIME_VENV/bin/python3.9"
	ln -sfn ../_internal/Python3 "$RUNTIME_VENV/Python3"
	# The framework launcher delegates to this helper app. PyInstaller only
	# retains the shared library, so copy the helper from the build Python.
	local framework_root
	framework_root="$(python3 -c 'import sys; print(sys.base_prefix)')"
	ditto --norsrc "$framework_root/Resources/Python.app" \
		"$APP_RESOURCES/Engine/_internal/Python3.framework/Versions/3.9/Resources/Python.app"
	ditto --norsrc "$framework_root/lib" \
		"$APP_RESOURCES/Engine/_internal/Python3.framework/Versions/3.9/lib"
}

if [ -f "$ROOT_DIR/engine/requirements-runtime.txt" ]; then
	echo "Creating runtime venv..."
	create_runtime_venv
	"$RUNTIME_VENV/bin/pip" install \
		-i https://pypi.tuna.tsinghua.edu.cn/simple \
		-r "$ROOT_DIR/engine/requirements-runtime.txt"
	make_runtime_venv_portable
	# A copied python.org venv launcher loads ../Python3. Keep that expected
	# location inside Engine while reusing PyInstaller's bundled framework.
	# Remove __pycache__ to save space
	find "$RUNTIME_VENV" -name '__pycache__' -type d -exec rm -rf {} + 2>/dev/null || true
else
	echo "WARNING: No requirements-runtime.txt, venv will be empty"
	create_runtime_venv
	make_runtime_venv_portable
fi

# Copy icon if present
if [ -f "$ROOT_DIR/Resources/AppIcon.icns" ]; then
	ditto --norsrc "$ROOT_DIR/Resources/AppIcon.icns" "$APP_RESOURCES/AppIcon.icns"
fi

# Write Info.plist
cat > "$APP_CONTENTS/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
	<key>CFBundleExecutable</key>
	<string>NSCBuilderApp</string>
	<key>CFBundleIdentifier</key>
	<string>$BUNDLE_ID</string>
	<key>CFBundleName</key>
	<string>$APP_NAME</string>
	<key>CFBundleIconFile</key>
	<string>AppIcon</string>
	<key>CFBundlePackageType</key>
	<string>APPL</string>
	<key>CFBundleInfoDictionaryVersion</key>
	<string>6.0</string>
	<key>CFBundleShortVersionString</key>
	<string>1.0</string>
	<key>CFBundleVersion</key>
	<string>1</string>
	<key>LSMinimumSystemVersion</key>
	<string>$MIN_SYSTEM_VERSION</string>
	<key>NSPrincipalClass</key>
	<string>NSApplication</string>
	<key>NSHighResolutionCapable</key>
	<true/>
</dict>
</plist>
PLIST

# Strip all extended attributes and Finder info from the entire bundle
xattr -cr "$APP_BUNDLE" 2>/dev/null || true
# File Provider can immediately restore metadata on cloud-backed worktrees.
# Clear the known signing blockers explicitly on every bundle directory.
find "$APP_BUNDLE" -type d -exec xattr -d com.apple.FinderInfo {} + 2>/dev/null || true
find "$APP_BUNDLE" -type d -exec xattr -d 'com.apple.fileprovider.fpfs#P' {} + 2>/dev/null || true
# Also remove .DS_Store and other AppleDouble files
find "$APP_BUNDLE" -name '.DS_Store' -delete 2>/dev/null || true
find "$APP_BUNDLE" -name '._*' -delete 2>/dev/null || true
# Sign individual binaries in the venv first, then the engine
for f in "$APP_RESOURCES/Engine/venv/bin/python"*; do
	codesign --force --deep --sign - "$f" 2>/dev/null || true
done
# Sign any .so/.dylib files in the venv
find "$APP_RESOURCES/Engine/venv" -name '*.so' -o -name '*.dylib' | while read f; do
	xattr -cr "$f" 2>/dev/null || true
	codesign --force --sign - "$f" 2>/dev/null || true
done

# Remove FinderInfo from the copied engine nxattr -d com.apple.FinderInfo "$APP_RESOURCES/Engine/"* 2>/dev/null || true

echo "=== Code signing ==="
# Strip FinderInfo from the app bundle itself (set by Finder)
xattr -d com.apple.FinderInfo "$APP_BUNDLE" 2>/dev/null || true
# Recursively clean all xattrs
xattr -cr "$APP_BUNDLE" 2>/dev/null || true
find "$APP_BUNDLE" -type d -exec xattr -d com.apple.FinderInfo {} + 2>/dev/null || true
find "$APP_BUNDLE" -type d -exec xattr -d 'com.apple.fileprovider.fpfs#P' {} + 2>/dev/null || true
# Remove any .DS_Store or AppleDouble files
find "$APP_BUNDLE" -name '.DS_Store' -delete 2>/dev/null || true
find "$APP_BUNDLE" -name '._*' -delete 2>/dev/null || true

# Sign the engine helper first
codesign --force --deep --sign - "$APP_RESOURCES/Engine/nsc-engine" 2>/dev/null || true
# Sign the app bundle
codesign --force --deep --sign - "$APP_BUNDLE"

echo "=== Verifying ==="
codesign --verify --deep --verbose=2 "$APP_BUNDLE" 2>&1 || true
plutil -lint "$APP_CONTENTS/Info.plist"

ditto --norsrc "$APP_BUNDLE" "$FINAL_APP_BUNDLE"
echo "=== App staged at $FINAL_APP_BUNDLE ==="
