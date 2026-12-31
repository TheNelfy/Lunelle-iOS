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
sim=$(python3 - "$out" <<'PY'
import json, subprocess, sys
from pathlib import Path
from tools.select_composer_simulator import query, select
sdk = subprocess.check_output(['xcrun', '--sdk', 'iphoneos', '--show-sdk-version'], text=True).strip()
matches = json.loads(subprocess.check_output(['xcrun', 'simctl', 'runtime', 'match', 'list', '-j'], text=True))
names, version, runtime = select(query('devices'), query('runtimes'), query('devicetypes'), sdk, matches)
for name in ['iPhone 15'] + [n for n in names if n != 'iPhone 15']:
    try:
        udid = subprocess.check_output(['xcrun','simctl','create','Lunelle-Codex-Renderer',name,runtime], text=True).strip()
    except subprocess.CalledProcessError:
        continue
    Path(sys.argv[1], 'device.txt').write_text(f'{name} simulator iOS {version}. Standalone native UIKit components, synthetic data, no login.\n')
    print(udid)
    break
else:
    raise SystemExit('No compatible simulator')
PY
)
cat "$out/device.txt"
xcrun simctl boot "$sim"
xcrun simctl bootstatus "$sim" -b
xcrun simctl install "$sim" "$app"
xcrun simctl status_bar "$sim" override --time "9:41" --dataNetwork wifi --wifiMode active --wifiBars 3 --batteryState charged --batteryLevel 100 || true
data="$(xcrun simctl get_app_container "$sim" "$bundle" data)"
mark="$data/Documents/ready"
capture() {
  local mode="$1" theme="$2"
  shift 2
  xcrun simctl terminate "$sim" "$bundle" >/dev/null 2>&1 || true
  rm -f "$mark"
  xcrun simctl ui "$sim" appearance "$theme"
  xcrun simctl launch "$sim" "$bundle" -AppleLanguages '(ru)' -AppleLocale ru_RU "$mode" "$theme" "$@"
  for i in {1..30}; do [[ ! -f "$mark" ]] || break; sleep 1; done
  if [[ ! -f "$mark" ]]; then
    xcrun simctl io "$sim" screenshot "$out/failure-$mode.png" || true
    xcrun simctl spawn "$sim" log show --style compact --last 35s --predicate 'process == "CodexRenderer"' | tail -60 || true
    exit 1
  fi
  sleep 0.6
  xcrun simctl io "$sim" screenshot "$out/$mode-$theme.png"
}
capture accounts light
capture accounts dark
capture locked light
capture history light
capture history dark
capture composer light
capture composer dark tail
capture icons light
capture launch dark
xcrun simctl io "$sim" recordVideo --codec=h264 --force "$out/history.mp4" > "$RUNNER_TEMP/record.log" 2>&1 &
rec=$!
for i in {1..80}; do grep -q 'Recording started' "$RUNNER_TEMP/record.log" && break; sleep 0.1; done
grep -q 'Recording started' "$RUNNER_TEMP/record.log"
capture movie dark
kill -INT "$rec"
wait "$rec" || true
rec=""
test -s "$out/history.mp4"
"$RUNNER_TEMP/lunelle-venv/bin/python" - "$out" <<'PY'
from pathlib import Path
from PIL import Image, ImageStat
import sys
files = list(Path(sys.argv[1]).glob('*.png'))
assert len(files) == 10
for path in files:
    with Image.open(path) as image:
        assert min(image.size)>500 and max(image.size)>1000 and max(ImageStat.Stat(image.convert('RGB')).stddev)>10
        print(path.name, image.size)
PY
