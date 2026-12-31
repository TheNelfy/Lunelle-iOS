#!/usr/bin/env bash
set -euo pipefail
# Usage: archive-media-test.sh /path/to/upstream [swiftc]
source_root="$1"
compiler="${2:-swiftc}"
here="$(cd "$(dirname "$0")" && pwd)"
testdir="$(mktemp -d)"
trap 'rm -rf -- "$testdir"' EXIT
ffmpeg -v error -f lavfi -i 'color=size=128x128:rate=1:color=0x85664f' -frames:v 1 -threads 1 "$testdir/photo.jpg"
ffmpeg -v error -f lavfi -i 'testsrc=size=128x96:rate=12' -t 1 -pix_fmt yuv420p -c:v libx264 -threads 1 "$testdir/video.mp4"
ffmpeg -v error -f lavfi -i 'testsrc=size=96x96:rate=12' -t 1 -pix_fmt yuv420p -c:v libx264 -threads 1 "$testdir/round.mp4"
ffmpeg -v error -f lavfi -i 'sine=frequency=440:sample_rate=48000' -t 1 -c:a libopus "$testdir/voice.ogg"
ffmpeg -v error -f lavfi -i 'sine=frequency=520:sample_rate=48000' -t 1 -c:a aac "$testdir/audio.m4a"
"$compiler" "$source_root/submodules/SettingsUI/Sources/LunelleArchiveStorage.swift" "$here/archive-media.swift" -o "$testdir/media-test"
"$testdir/media-test" "$testdir" > "$testdir/copied-paths"
while IFS= read -r copy; do
    ffmpeg -v error -xerror -i "$copy" -f null -
    echo "Byte-exact copy decoded: $(basename "$copy")"
done < "$testdir/copied-paths"
test "$(wc -l < "$testdir/copied-paths")" -eq 5
