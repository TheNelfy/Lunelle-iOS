#!/bin/sh
# Execute the actual routing and state functions against local doubles; no live account or funds.
set -eu
HERE="$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
sed '/^import /d' "$HERE/../../native_assets/LunelleAccountAssets.swift" > "$TMP/AccountAssets.swift"
"${SWIFTC:-swiftc}" -parse-as-library -warnings-as-errors "$HERE/fixtures.swift" "$TMP/AccountAssets.swift" "$HERE/check.swift" -o "$TMP/test"
"$TMP/test"
