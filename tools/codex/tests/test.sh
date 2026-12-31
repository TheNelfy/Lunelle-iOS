#!/bin/bash
set -euo pipefail
src=$(cd "$1" && pwd)
tools=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
swiftc -warnings-as-errors "$tools/launch/LunelleContainer.swift" "$tools/tests/container.swift" -o "$tmp/launch"
"$tmp/launch"
for name in AccountBackupDataAttribute AccountEnvironmentAttribute AccountSortOrderAttribute; do
  sed '/^import Postbox$/d' "$src/submodules/TelegramCore/Sources/SyncCore/SyncCore_$name.swift" > "$tmp/$name.swift"
done
sed '/^import TelegramCore$/d' "$tools/accounts/LunelleAccountBackup.swift" > "$tmp/backup.swift"
swiftc -warnings-as-errors "$tools/tests/records.swift" "$tools/tests/account-tests.swift" "$tmp"/*.swift -o "$tmp/accounts"
"$tmp/accounts"
