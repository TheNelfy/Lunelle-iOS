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
types="$src/submodules/TelegramCore/Sources/Utils/LunelleMediaTypes.swift"
if [[ ! -f "$types" ]]; then
  # Also allow testing the model just before applying the final overlay.
  types="$tmp/formats.swift"
  sed '/^public struct LunelleArchiveEntry/,$d' "$src/submodules/SettingsUI/Sources/LunelleArchiveStorage.swift" > "$types"
fi
sed '/^import TelegramCore$/d' "$tools/timeline/LunelleTimeline.swift" > "$tmp/timeline.swift"
swiftc -warnings-as-errors "$types" "$tmp/timeline.swift" "$tools/history/LunelleHistoryStore.swift" "$tools/tests/history.swift" -o "$tmp/history"
if command -v ffmpeg >/dev/null; then
  ffmpeg -v error -f lavfi -i 'color=size=128x128:rate=1:color=0x6746db' -frames:v 1 -threads 1 "$tmp/photo.jpg"
  ffmpeg -v error -f lavfi -i 'testsrc=size=128x96:rate=12' -t 1 -pix_fmt yuv420p -c:v libx264 -threads 1 "$tmp/video.mp4"
  ffmpeg -v error -f lavfi -i 'testsrc=size=96x96:rate=12' -t 1 -pix_fmt yuv420p -c:v libx264 -threads 1 "$tmp/round.mp4"
  ffmpeg -v error -f lavfi -i 'sine=frequency=440:sample_rate=48000' -t 1 -c:a libopus "$tmp/voice.ogg"
  ffmpeg -v error -f lavfi -i 'sine=frequency=520:sample_rate=48000' -t 1 -c:a aac "$tmp/audio.m4a"
  "$tmp/history" "$tmp"
  for file in "$tmp"/copy-*; do
    ffmpeg -v error -xerror -i "$file" -f null -
    echo "Byte-identical media decoded after removal: $(basename "$file")"
  done
else
  "$tmp/history"
fi
