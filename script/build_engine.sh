#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
ENGINE_DIR="$ROOT_DIR/engine"
VENDOR_DIR="$ROOT_DIR/Vendor/NSCBuilder"
DIST_DIR="$ROOT_DIR/dist"
BUILD_TOOLS="$ROOT_DIR/.build-tools"

rm -rf "$DIST_DIR/engine"
mkdir -p "$BUILD_TOOLS" "$DIST_DIR"

# Create and configure build venv if needed
VENV="$BUILD_TOOLS/engine-venv"
if [ ! -d "$VENV" ]; then
	python3 -m venv "$VENV"
	"$VENV/bin/pip" install -i https://pypi.tuna.tsinghua.edu.cn/simple -r "$ENGINE_DIR/requirements-build.txt"
fi

# Verify we're on ARM64
ARCH="$(python3 -c 'import platform; print(platform.machine())')"
if [ "$ARCH" != "arm64" ]; then
	echo "error: expected arm64, got $ARCH" >&2
	exit 1
fi

# Collect Python source paths for the engine
SOURCE_PATHS="$VENDOR_DIR/py/ztools"

# Build with PyInstaller
"$VENV/bin/pyinstaller" \
	--name nsc-engine \
	--onedir \
	--console \
	--clean \
	--noconfirm \
	--distpath "$DIST_DIR/engine" \
	--workpath "$BUILD_TOOLS/pyinstaller-work" \
	--add-data "$SOURCE_PATHS:Vendor/NSCBuilder/py/ztools" \
	--add-data "$ENGINE_DIR/nsc_engine:nsc_engine" \
	--hidden-import nsc_engine \
	--hidden-import nsc_engine.models \
	--hidden-import nsc_engine.operations \
	--hidden-import nsc_engine.upstream \
	--hidden-import nsc_engine.workspace \
	--hidden-import nsc_engine.events \
	--hidden-import nsc_engine.keys \
	--hidden-import nsc_engine.protocol \
	--hidden-import nsc_engine.output \
	"$ENGINE_DIR/nsc_engine/__main__.py"

echo "Engine built: $DIST_DIR/engine/nsc-engine/nsc-engine"
file "$DIST_DIR/engine/nsc-engine/nsc-engine"
