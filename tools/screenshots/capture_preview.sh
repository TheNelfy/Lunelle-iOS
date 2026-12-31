#!/bin/bash
# Capture the exact offline appearance controllers in a small standalone
# simulator host. This is a genuine rendered UIKit harness, NOT Telegram login.
set -euo pipefail
TOOL_DIR="$(cd "$(dirname "$0")/.." && pwd)"
OUTPUT="$(mkdir -p "$1"; cd "$1"; pwd)"
TMP="$(mktemp -d)"
DEVICE=""
cleanup() {
  if [[ -n "$DEVICE" ]]; then
    xcrun simctl shutdown "$DEVICE" >/dev/null 2>&1 || true
    xcrun simctl delete "$DEVICE" >/dev/null 2>&1 || true
  fi
  rm -rf "$TMP"
}
trap cleanup EXIT
APP="$TMP/LunelleScreenshot.app"
mkdir -p "$APP"
SDK="$(xcrun --sdk iphonesimulator --show-sdk-path)"
SWIFT=(xcrun --sdk iphonesimulator swiftc -swift-version 5 -target arm64-apple-ios15.0-simulator -sdk "$SDK" -warnings-as-errors -I "$TMP")
build_module() {
  local name="$1" source="$2"
  "${SWIFT[@]}" -parse-as-library -module-name "$name" -emit-module -emit-module-path "$TMP/$name.swiftmodule" -emit-object "$source" -o "$TMP/$name.o"
}
build_module Display "$TOOL_DIR/appearance/LunelleAppearance.swift"
build_module SettingsUI "$TOOL_DIR/appearance/LunelleAppearancePanel.swift"
cat >"$TMP/main.swift" <<'SWIFT'
import UIKit
UIApplicationMain(CommandLine.argc, CommandLine.unsafeArgv, nil, NSStringFromClass(LunelleOfflineAppDelegate.self))
SWIFT
"${SWIFT[@]}" -module-name LunelleScreenshot "$TMP/main.swift" "$TOOL_DIR/appearance/LunelleIconSystem.swift" "$TMP/Display.o" "$TMP/SettingsUI.o" -o "$APP/LunelleScreenshot"
export APP TOOL_DIR
python3 - <<'PY'
import os,plistlib,sys
from pathlib import Path
sys.path.insert(0,os.environ['TOOL_DIR'])
from apply_icons import original_design,DESIGNS
from PIL import Image
app=Path(os.environ['APP'])
for design in DESIGNS:
    master=original_design(design)
    for scale in [2,3]:
        master.resize((60*scale,60*scale),Image.Resampling.LANCZOS).save(app/f'Lunelle{design}Preview@{scale}x.png')
    if design!='Roast':
        master.resize((180,180),Image.Resampling.LANCZOS).save(app/f'Lunelle{design}@3x.png')
original_design('Roast').resize((180,180),Image.Resampling.LANCZOS).save(app/'LunelleRoast@3x.png')
icons={'CFBundlePrimaryIcon':{'CFBundleIconFiles':['LunelleRoast']},'CFBundleAlternateIcons':{'Lunelle'+d:{'CFBundleIconFiles':['Lunelle'+d]} for d in DESIGNS if d!='Roast'}}
meta={'CFBundleIdentifier':'app.lunelle.screenshot','CFBundleExecutable':'LunelleScreenshot','CFBundleName':'Lunelle Screenshot','CFBundleDisplayName':'Lunelle','CFBundlePackageType':'APPL','CFBundleShortVersionString':'13.5','CFBundleVersion':'1','MinimumOSVersion':'15.0','CFBundleSupportedPlatforms':['iPhoneSimulator'],'UIDeviceFamily':[1], 'UILaunchScreen':{}, 'CFBundleIcons':icons,
'UIApplicationSceneManifest':{'UIApplicationSupportsMultipleScenes':False,'UISceneConfigurations':{'UIWindowSceneSessionRoleApplication':[{'UISceneConfigurationName':'Default Configuration','UISceneDelegateClassName':'LunelleOfflineSceneDelegate'}]}}}
(app/'Info.plist').write_bytes(plistlib.dumps(meta))
PY
codesign --force --sign - "$APP"
# Create a disposable compatible device. Never delete or shut down user devices.
read -r TYPE RUNTIME < <(python3 - <<'PY'
import json,subprocess
def q(kind): return json.loads(subprocess.check_output(['xcrun','simctl','list',kind,'-j'],text=True))
rs={r['identifier']:r for r in q('runtimes')['runtimes'] if r.get('isAvailable') and r.get('platform')=='iOS'}
ds=q('devices')['devices']
choices=[]
for rid,r in rs.items():
    for d in ds.get(rid,[]):
        typ=d.get('deviceTypeIdentifier','')
        if d.get('isAvailable') and '.iPhone-' in typ:
            choices.append((typ,rid,tuple(map(int,r['version'].split('.')))))
if not choices: raise SystemExit('No installed iPhone simulator')
t,r,_=max(choices,key=lambda a:(a[2],'iPhone-17' in a[0],not ('Max' in a[0] or 'Duo' in a[0]),a[0]))
print(t,r)
PY
)
DEVICE="$(xcrun simctl create "Lunelle-appearance-evidence-$$" "$TYPE" "$RUNTIME")"
[[ "$DEVICE" =~ ^[A-Fa-f0-9-]{36}$ ]]
xcrun simctl boot "$DEVICE"
xcrun simctl bootstatus "$DEVICE" -b
xcrun simctl install "$DEVICE" "$APP"
xcrun simctl status_bar "$DEVICE" override --time "9:41" --dataNetwork wifi --wifiMode active --wifiBars 3 --batteryState charged --batteryLevel 100 || true
shot() {
  local theme="$1" badge="$2" name="$3"
  xcrun simctl terminate "$DEVICE" app.lunelle.screenshot >/dev/null 2>&1 || true
  xcrun simctl ui "$DEVICE" appearance "$theme"
  xcrun simctl launch "$DEVICE" app.lunelle.screenshot -AppleLanguages '(ru)' -AppleLocale ru_RU -Lunelle.Appearance.ChatTitleBadge.v1 "$badge"
  sleep 5
  xcrun simctl io "$DEVICE" screenshot "$OUTPUT/$name.png"
}
shot light NO appearance-light
shot dark YES appearance-dark-badge
python3 - "$OUTPUT" <<'PY'
from pathlib import Path
import sys
from PIL import Image,ImageStat
out=Path(sys.argv[1])
for path in sorted(out.glob('appearance-*.png')):
    im=Image.open(path).convert('RGB')
    assert min(im.size)>500 and max(im.size)>1000,im.size
    assert max(ImageStat.Stat(im).stddev)>10,'Blank screenshot'
    print(path.name,im.size)
assert len(list(out.glob('appearance-*.png')))==2
PY
printf 'Actual simulator screenshots from original offline appearance controllers; not full authenticated app. Device %s, runtime %s.\n' "$TYPE" "$RUNTIME" >"$OUTPUT/README.txt"
