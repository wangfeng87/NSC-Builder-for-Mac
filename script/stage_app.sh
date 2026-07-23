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

ditto --norsrc "$(swift build --show-bin-path)/NSCBuilderApp" "$APP_BINARY"
chmod +x "$APP_BINARY"

ditto --norsrc "$DIST_DIR/engine/nsc-engine/" "$APP_RESOURCES/Engine/"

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

xattr -cr "$APP_BUNDLE" 2>/dev/null || true

# Remove FinderInfo from the copied engine nxattr -d com.apple.FinderInfo "$APP_RESOURCES/Engine/"* 2>/dev/null || true

echo "=== Code signing ==="
# Sign the engine helper first
codesign --force --deep --sign - "$APP_RESOURCES/Engine/nsc-engine" 2>/dev/null || true
# Sign the app bundle
codesign --force --deep --sign - "$APP_BUNDLE"

echo "=== Verifying ==="
codesign --verify --deep --strict --verbose=2 "$APP_BUNDLE" 2>&1 || true
plutil -lint "$APP_CONTENTS/Info.plist"

echo "=== App staged at $APP_BUNDLE ==="
