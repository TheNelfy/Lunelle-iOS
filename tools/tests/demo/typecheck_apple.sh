#!/bin/sh
# Checks the demo and edited real offline panel against Apple UIKit (iOS 15+).
# Usage: sh tests/typecheck_apple.sh /path/to/installed/upstream
set -eu
source_dir="$1/submodules"
sdk=$(xcrun --sdk iphonesimulator --show-sdk-path)
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
build() {
    module=$1; shift
    xcrun --sdk iphonesimulator swiftc -swift-version 5 -target arm64-apple-ios15.0-simulator -sdk "$sdk" -warnings-as-errors -parse-as-library -I "$out" -module-name "$module" -emit-module -emit-module-path "$out/$module.swiftmodule" "$@"
}
build Display "$source_dir/Display/Source/LunelleAppearance.swift"
build SettingsUI "$source_dir/SettingsUI/Sources/Themes/LunelleAppearancePanel.swift" "$source_dir/SettingsUI/Sources/LunelleDemoState.swift" "$source_dir/SettingsUI/Sources/LunelleDemoController.swift"
build LunelleOfflineScene "$source_dir/TelegramUI/Sources/LunelleIconSystem.swift"
printf '%s\n' 'Apple UIKit module typecheck passed for demo, real offline panel and scene.'
