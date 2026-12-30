#!/bin/sh
# Fast optional Apple SDK check before the full Bazel build. Compiles only
# the three exact new Swift files, preserving their real module boundaries.
set -eu
TOOL_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
SDK=$(xcrun --sdk iphonesimulator --show-sdk-path)
TMP_OUT=$(mktemp -d)
trap 'rm -rf "$TMP_OUT"' EXIT
build_module() {
  module=$1; source=$2
  xcrun --sdk iphonesimulator swiftc -swift-version 5 -target arm64-apple-ios15.0-simulator -sdk "$SDK" \
    -warnings-as-errors -parse-as-library -I "$TMP_OUT" -module-name "$module" -emit-module -emit-module-path "$TMP_OUT/$module.swiftmodule" "$source"
}
build_module Display "$TOOL_DIR/appearance/LunelleAppearance.swift"
build_module SettingsUI "$TOOL_DIR/appearance/LunelleAppearancePanel.swift"
build_module LunelleOfflineAppearance "$TOOL_DIR/appearance/LunelleIconSystem.swift"
echo 'Typechecked the original appearance controllers against the installed Apple SDK.'
