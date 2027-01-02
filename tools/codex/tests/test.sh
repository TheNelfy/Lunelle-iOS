#!/bin/bash
set -euo pipefail
src=$(cd "$1" && pwd)
tools=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
swiftc -warnings-as-errors "$tools/launch/LunelleContainer.swift" "$tools/tests/container.swift" -o "$tmp/launch"
"$tmp/launch"
swiftc -warnings-as-errors "$tools/privacy/LunellePrivacy.swift" "$tools/privacy/LunelleWebMedia.swift" "$tools/tests/privacy.swift" -o "$tmp/privacy"
"$tmp/privacy"
python3 "$tools/tests/signin/connections.py" "$src"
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
  ffmpeg -v error -i "$tmp/photo.jpg" -frames:v 1 -threads 1 "$tmp/photo.png"
  ffmpeg -v error -i "$tmp/video.mp4" -frames:v 3 -threads 1 "$tmp/animation.gif"
  ffmpeg -v error -i "$tmp/video.mp4" -c copy "$tmp/clip.mov"
  encoders=$(ffmpeg -v error -encoders)
  if grep -q ' libwebp ' <<<"$encoders"; then
    ffmpeg -v error -i "$tmp/photo.jpg" -c:v libwebp -frames:v 1 -threads 1 "$tmp/image.webp"
  else
    echo 'WebP fixture skipped, encoder unavailable'
  fi
  if grep -q ' libmp3lame ' <<<"$encoders"; then
    ffmpeg -v error -f lavfi -i 'anullsrc=channel_layout=mono:sample_rate=48000' -t 0.25 -c:a libmp3lame "$tmp/sound.mp3"
  else
    echo 'MP3 fixture skipped, encoder unavailable'
  fi
  printf 'Луна 🌙\n' > "$tmp/note.txt"
  # A single page containing the app name. No network or third-party PDF generator.
  python3 - "$tmp/document.pdf" <<'PY'
from pathlib import Path
import sys

body = b'BT /F1 14 Tf 12 22 Td (Lunelle Codex) Tj ET\n'
objects = [
    b'<< /Type /Catalog /Pages 2 0 R >>',
    b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
    b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 180 60] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>',
    b'<< /Length %d >>\nstream\n' % len(body) + body + b'endstream',
    b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
]
pdf = bytearray(b'%PDF-1.4\n')
offsets = []
for n, obj in enumerate(objects, 1):
    offsets.append(len(pdf))
    pdf.extend(b'%d 0 obj\n' % n + obj + b'\nendobj\n')
xref = len(pdf)
pdf.extend(b'xref\n0 6\n0000000000 65535 f \n')
for n in offsets:
    pdf.extend(b'%010d 00000 n \n' % n)
pdf.extend(b'trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n' % xref + b'%%EOF\n')
Path(sys.argv[1]).write_bytes(pdf)
PY
  "$tmp/history" "$tmp"
  for file in "$tmp"/copy-*; do
    case "$file" in
      *.txt) test "$(cat "$file")" = 'Луна 🌙' ;;
      *.pdf)
        if ! command -v pdftotext >/dev/null; then
          echo 'PDF byte match only, pdftotext unavailable'
          continue
        fi
        test "$(pdftotext -nopgbrk "$file" -)" = 'Lunelle Codex' ;;
      *) ffmpeg -v error -xerror -i "$file" -f null - ;;
    esac
    echo "Byte-identical media decoded after removal: $(basename "$file")"
  done
else
  "$tmp/history"
fi
