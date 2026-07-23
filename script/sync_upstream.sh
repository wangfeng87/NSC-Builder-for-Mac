#!/usr/bin/env bash

set -euo pipefail

readonly UPSTREAM_URL="https://github.com/julesontheroad/NSC_BUILDER.git"
readonly UPSTREAM_COMMIT="e9083e83383281bdd9e167d3141163dcc56b6710"

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repository_root="$(cd "$script_dir/.." && pwd)"
vendor_root="$repository_root/Vendor/NSCBuilder"
patch_file="$vendor_root/patches/0001-runtime-paths.patch"
sync_tmp="$(mktemp -d "${TMPDIR:-/tmp}/nsc-builder-sync.XXXXXX")"
trap 'rm -rf -- "$sync_tmp"' EXIT

checkout_root="$sync_tmp/upstream"
staging_root="$sync_tmp/staging"
staging_ztools="$staging_root/py/ztools"

git clone --filter=blob:none --no-checkout "$UPSTREAM_URL" "$checkout_root"
git -C "$checkout_root" checkout --detach "$UPSTREAM_COMMIT"

actual_commit="$(git -C "$checkout_root" rev-parse HEAD)"
if [[ "$actual_commit" != "$UPSTREAM_COMMIT" ]]; then
	printf 'error: expected upstream commit %s, got %s\n' "$UPSTREAM_COMMIT" "$actual_commit" >&2
	exit 1
fi

mkdir -p "$staging_ztools"
cp "$checkout_root/LICENSE" "$staging_root/LICENSE"
cp -R "$checkout_root/py/ztools/Fs" "$staging_ztools/Fs"
cp -R "$checkout_root/py/ztools/nutFs" "$staging_ztools/nutFs"
cp -R "$checkout_root/py/ztools/lib" "$staging_ztools/lib"
cp "$checkout_root/py/ztools/squirrel.py" "$staging_ztools/squirrel.py"

find "$staging_root" -type d \( \
	-iname '__pycache__' -o \
	-iname 'DBI' -o \
	-iname 'Drive' -o \
	-iname 'mtp' -o \
	-iname 'web' -o \
	-iname 'bin' -o \
	-iname '_EEL_' \
\) -prune -exec rm -rf -- {} +

find "$staging_root" -type f \( \
	-iname '*.exe' -o \
	-iname '*.bat' -o \
	-iname '*.cmd' -o \
	-iname '*.nsp' -o \
	-iname '*.nro' -o \
	-iname '*.dll' -o \
	-iname '*.rar' -o \
	-iname '*.zip' -o \
	-iname '*.keys' -o \
	-iname 'keys.txt' -o \
	-iname 'dev_keys.txt' -o \
	-iname 'title.keys' \
\) -delete

# These two upstream files use CRLF. Normalize them so the tracked patch is portable.
perl -pi -e 's/\r$//' \
	"$staging_ztools/lib/Keys.py" \
	"$staging_ztools/squirrel.py"
patch -d "$staging_root" -p1 < "$patch_file"

denied_paths="$(find "$staging_root" \( \
	-type d \( \
		-iname '__pycache__' -o \
		-iname 'DBI' -o \
		-iname 'Drive' -o \
		-iname 'mtp' -o \
		-iname 'web' -o \
		-iname 'bin' -o \
		-iname '_EEL_' \
	\) -o \
	-type f \( \
		-iname '*.exe' -o \
		-iname '*.bat' -o \
		-iname '*.cmd' -o \
		-iname '*.nsp' -o \
		-iname '*.nro' -o \
		-iname '*.dll' -o \
		-iname '*.rar' -o \
		-iname '*.zip' -o \
		-iname '*.keys' -o \
		-iname 'keys.txt' -o \
		-iname 'dev_keys.txt' -o \
		-iname 'title.keys' \
	\) \
\) -print)"

if [[ -n "$denied_paths" ]]; then
	printf 'error: denied content remains in staged vendor source:\n%s\n' "$denied_paths" >&2
	exit 1
fi

mkdir -p "$vendor_root"
rm -rf -- "$vendor_root/py"
mv "$staging_root/py" "$vendor_root/py"
cp "$staging_root/LICENSE" "$vendor_root/LICENSE"
printf '%s\n' "$UPSTREAM_COMMIT" > "$vendor_root/UPSTREAM_COMMIT"

printf 'Vendored NSC Builder at %s\n' "$UPSTREAM_COMMIT"
