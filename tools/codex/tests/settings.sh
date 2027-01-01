#!/bin/bash
# Run the original Foundation-only Telegram settings model tests and the Codex
# limit regression on Linux or macOS. Keep generated files outside the tree.
set -euo pipefail
base="$1/submodules/TelegramUI/Components/Settings/SettingsModel"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/Sources/SettingsModel" "$tmp/Tests/SettingsModelTests"
cp "$base"/Sources/*.swift "$tmp/Sources/SettingsModel/"
cp "$base"/Tests/*.swift "$tmp/Tests/SettingsModelTests/"
if [[ -n "${2:-}" ]]; then
  cp "$2/SettingsRows.swift" "$tmp/Sources/SettingsModel/"
  cp "$2/SettingsModelTests.swift" "$tmp/Tests/SettingsModelTests/"
fi
grep -q 'testCodexAddAccountHasNoFixedCeiling' "$tmp/Tests/SettingsModelTests/SettingsModelTests.swift"
cat > "$tmp/Package.swift" <<'SWIFT'
// swift-tools-version: 5.9
import PackageDescription
let package = Package(name: "CodexModel", platforms: [.macOS(.v13)], targets: [
    .target(name: "SettingsModel"),
    .testTarget(name: "SettingsModelTests", dependencies: ["SettingsModel"])
])
SWIFT
swift test --package-path "$tmp" --scratch-path "$tmp/build" --cache-path "$tmp/cache" --config-path "$tmp/config" --security-path "$tmp/security" --disable-automatic-resolution -Xswiftc -warnings-as-errors
