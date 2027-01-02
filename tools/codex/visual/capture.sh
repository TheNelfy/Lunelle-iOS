#!/bin/bash
set -euo pipefail
out="$PWD/frames"
mkdir -p "$out"
app="$RUNNER_TEMP/codex-render/CodexRenderer.app"
bundle=app.lunelle.codex.renderer
sim=""
rec=""
cleanup() {
  if [[ -n "$rec" ]]; then kill -INT "$rec" || true; fi
  if [[ -n "$sim" ]]; then
    xcrun simctl shutdown "$sim" || true
    xcrun simctl delete "$sim" || true
  fi
}
trap cleanup EXIT
# Compilation stays on Telegram's pinned Xcode 27.1. Use a stable 27.2
# CoreSimulator when available so a normal iPhone 15 can be created.
if [[ -d /Applications/Xcode_27.2.app/Contents/Developer ]]; then
  export DEVELOPER_DIR=/Applications/Xcode_27.2.app/Contents/Developer
fi
xcrun simctl list runtimes
sim=$(python3 tools/codex/tests/devices.py "$out")
# CoreSimulator refuses ambiguous screenshot and recordVideo commands on Duo.
# LCD (primary) is display 1 on the Xcode 27.1 iPhone Duo runtime.
display=""
if grep -q 'iPhone Duo' "$out/device.txt"; then display="--display=1"; fi
cat "$out/device.txt"
xcrun simctl boot "$sim"
xcrun simctl bootstatus "$sim" -b
xcrun simctl install "$sim" "$app"
xcrun simctl status_bar "$sim" override --time "9:41" --dataNetwork wifi --wifiMode active --wifiBars 3 --batteryState charged --batteryLevel 100 || true
data="$(xcrun simctl get_app_container "$sim" "$bundle" data)"
mark="$data/Documents/ready"
checks="$data/Documents/inline-checks"
system="$data/Documents/system-check"
failures=0
capture() {
  local mode="$1" theme="$2"
  echo "Checking $mode ($theme)"
  shift 2
  xcrun simctl terminate "$sim" "$bundle" >/dev/null 2>&1 || true
  rm -f "$mark" "$checks" "$system"
  xcrun simctl ui "$sim" appearance "$theme"
  xcrun simctl launch "$sim" "$bundle" -AppleLanguages '(ru)' -AppleLocale ru_RU "$mode" "$theme" "$@"
  for i in {1..100}; do [[ ! -f "$mark" ]] || break; sleep 1; done
  if [[ ! -f "$mark" ]]; then
    echo "No view readiness marker"
    xcrun simctl io "$sim" screenshot $display "$out/failure-$mode.png" || true
    if [[ -n "$display" ]]; then xcrun simctl io "$sim" screenshot --display=3 "$out/alternate-$mode.png" || true; fi
    if [[ -s "$checks" ]]; then cp "$checks" "$out/last-checks.txt"; cat "$checks"; fi
    xcrun simctl spawn "$sim" log show --style compact --last 180s --predicate 'process == "CodexRenderer"' | grep -Ei 'fatal error|precondition|assertion|exception' | tail -12 || true
    exit 1
  fi
  sleep 0.6
  xcrun simctl io "$sim" screenshot $display "$out/$mode-$theme.png"
  if [[ "$mode" = privacy || "$mode" = setIcon ]]; then
    test -s "$system"
    tee -a "$out/system.txt" < "$system"
    if [[ "$mode" = setIcon && "$*" != *"read-only"* ]]; then
      if ! grep -Eq '^(REQUEST|PASS) ' "$system"; then failures=1; fi
    elif ! grep -q '^PASS ' "$system"; then
      failures=1
    fi
  fi
  if [[ "$mode" = inline ]]; then
    cp "$checks" "$out/inline-$theme.txt"
    cat "$checks"
    if grep -q '^FAIL' "$checks" || ! grep -q '^Finished inline checks$' "$checks"; then failures=1; fi
  fi
  if [[ "$mode" = accounts && "$theme" = light && -n "$display" ]]; then
    mkdir -p "$out/alternate"
    xcrun simctl io "$sim" screenshot --display=3 "$out/alternate/second.png" || true
  fi
}
capture accounts light
capture accounts dark
capture locked light
capture history light
capture history dark
capture inline light
capture inline dark
# On a new simulator iOS presents QuickPath onboarding on the first keyboard.
# Let it finish once, then capture the actual light and dark keyboards.
capture composer light
capture composer light
capture composer dark tail
capture icons light
capture launch dark
xcrun simctl io "$sim" recordVideo $display --codec=h264 --force "$out/history.mp4" > "$RUNNER_TEMP/record.log" 2>&1 &
rec=$!
for i in {1..400}; do grep -q 'Recording started' "$RUNNER_TEMP/record.log" && break; sleep 0.1; done
grep -q 'Recording started' "$RUNNER_TEMP/record.log" || { tail -8 "$RUNNER_TEMP/record.log"; exit 1; }
capture movie dark
kill -INT "$rec"
wait "$rec" || true
rec=""
test -s "$out/history.mp4"
capture privacy light
capture shield light
capture shield dark
mkdir -p "$out/icons"
for target in 1 2 3 0; do
  # Every launch checks the icon selected in the previous process before
  # asking iOS to change it. Capture the home screen as independent evidence.
  capture setIcon light "target-$target"
  mv "$out/setIcon-light.png" "$out/icons/selected-$target.png"
  xcrun simctl terminate "$sim" "$bundle"
  sleep 2
  xcrun simctl io "$sim" screenshot $display "$out/icons/home-$target.png"
  capture setIcon light "target-$target" read-only
  mv "$out/setIcon-light.png" "$out/icons/reopened-$target.png"
done
test "$(grep -c '^PASS .* confirmed on relaunch:' "$out/system.txt")" = 4
"$RUNNER_TEMP/lunelle-venv/bin/python" - "$out" <<'PY'
from pathlib import Path
from PIL import Image, ImageStat
import sys
files = list(Path(sys.argv[1]).glob('*.png'))
assert len(files) == 15
for path in files:
    with Image.open(path) as image:
        assert min(image.size)>500 and max(image.size)>1000 and max(ImageStat.Stat(image.convert('RGB')).stddev)>10
        if path.name.startswith('shield-'):
            # The root view behind the non-key window is system pink.
            rgb = image.convert('RGB').resize((100, 200))
            assert sum(r > 220 and g < 95 and b < 145 for r, g, b in [rgb.getpixel((x, y))
                       for x in range(100) for y in range(200)]) < 2
        print(path.name, image.size)
PY
test "$failures" = 0
xcrun simctl terminate "$sim" "$bundle" >/dev/null 2>&1 || true
python3 tools/codex/visual/scope.py check "$sim" "$app" "$out/keychain.txt"
