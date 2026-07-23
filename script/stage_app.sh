#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
DIST_DIR="$ROOT_DIR/dist"
APP_NAME="NSC Builder for Mac"
BUNDLE_ID="com.nscbuilder.mac"
MIN_SYSTEM_VERSION="14.0"
APP_BUNDLE="$DIST_DIR/$APP_NAME.app"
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
rm -rf "$APP_BUNDLE"
mkdir -p "$APP_MACOS" "$APP_RESOURCES/Engine"

cp "$(swift build --show-bin-path)/NSCBuilderApp" "$APP_BINARY"
chmod +x "$APP_BINARY"

ditto --norsrc "$DIST_DIR/engine/nsc-engine/" "$APP_RESOURCES/Engine/"

# === Bundle Python venv for squirrel.py runtime ===
RUNTIME_VENV="$APP_RESOURCES/Engine/venv"
if [ -f "$ROOT_DIR/engine/requirements-runtime.txt" ]; then
	echo "Creating runtime venv..."
	python3 -m venv --copies "$RUNTIME_VENV"
	"$RUNTIME_VENV/bin/pip" install \
		-i https://pypi.tuna.tsinghua.edu.cn/simple \
		-r "$ROOT_DIR/engine/requirements-runtime.txt"
	# Remove __pycache__ to save space
	find "$RUNTIME_VENV" -name '__pycache__' -type d -exec rm -rf {} + 2>/dev/null || true
else
	echo "WARNING: No requirements-runtime.txt, venv will be empty"
	python3 -m venv --copies "$RUNTIME_VENV"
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

echo "=== App staged at $APP_BUNDLE ==="
