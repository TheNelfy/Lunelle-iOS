#!/bin/sh
set -eu
DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
OUT=$(mktemp -d)
trap 'rm -rf "$OUT"' EXIT
xcrun --sdk macosx swiftc "$DIR/unified/LunellePreferences.swift" "$DIR/tests/unified_preferences/main.swift" -o "$OUT/unified-preferences"
"$OUT/unified-preferences"
