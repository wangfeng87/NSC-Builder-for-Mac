#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
DIST_DIR="$ROOT_DIR/dist"
APP_NAME="NSC Builder for Mac"
APP_BUNDLE="$DIST_DIR/$APP_NAME.app"
DMG_NAME="NSC-Builder-for-Mac-arm64.dmg"
DMG_PATH="$DIST_DIR/$DMG_NAME"

echo "=== Staging app ==="
"$SCRIPT_DIR/stage_app.sh"

echo "=== Creating DMG ==="
TMP_DMG_ROOT="$(mktemp -d /tmp/nsc-dmg-XXXXXX)"
mkdir -p "$TMP_DMG_ROOT"
ditto --norsrc "$APP_BUNDLE" "$TMP_DMG_ROOT/$APP_NAME.app"
ln -s /Applications "$TMP_DMG_ROOT/Applications"
xattr -cr "$TMP_DMG_ROOT/$APP_NAME.app" 2>/dev/null || true
find "$TMP_DMG_ROOT/$APP_NAME.app" -type d -exec xattr -d com.apple.FinderInfo {} + 2>/dev/null || true
find "$TMP_DMG_ROOT/$APP_NAME.app" -type d -exec xattr -d 'com.apple.fileprovider.fpfs#P' {} + 2>/dev/null || true
codesign --force --deep --sign - "$TMP_DMG_ROOT/$APP_NAME.app"
codesign --verify --deep --strict --verbose=2 "$TMP_DMG_ROOT/$APP_NAME.app"

rm -f "$DMG_PATH"
hdiutil create \
	-fs HFS+ \
	-format UDZO \
	-volname "$APP_NAME" \
	-srcfolder "$TMP_DMG_ROOT" \
	"$DMG_PATH"

echo "=== Cleaning up ==="
rm -rf "$TMP_DMG_ROOT"

echo "=== Verifying DMG ==="
hdiutil imageinfo "$DMG_PATH" | head -5
echo "DMG created at $DMG_PATH"
echo "Size: $(du -h "$DMG_PATH" | cut -f1)"
