#!/bin/bash
set -euo pipefail
src="$PWD/upstream/submodules"
host="$PWD/tools/codex/visual"
tmp="$RUNNER_TEMP/codex-render"
app="$tmp/CodexRenderer.app"
mkdir -p "$app" "$tmp/core" "$tmp/opus" "$tmp/keychain"
sdk="$(xcrun --sdk iphonesimulator --show-sdk-path)"
swift=(xcrun --sdk iphonesimulator swiftc -swift-version 5 -target arm64-apple-ios15.0-simulator -sdk "$sdk" -warnings-as-errors -I "$tmp" -parse-as-library)

# Standalone host: the exact generated UIKit views and store share a module.
# Strip only imports of modules compiled into the host. No changes to production.
for file in "$src"/SettingsUI/Sources/LunelleHistory{ViewController,Bubble,VoiceController}.swift \
            "$src"/TelegramUI/Sources/LunellePrivacyCover.swift \
            "$src"/SettingsUI/Sources/Themes/LunelleAppearancePanel.swift; do
  sed -e '/^import TelegramCore$/d' -e '/^import Display$/d' "$file" > "$tmp/core/$(basename "$file")"
done
for name in AccountBackupDataAttribute AccountEnvironmentAttribute AccountSortOrderAttribute; do
  sed '/^import Postbox$/d' "$src/TelegramCore/Sources/SyncCore/SyncCore_$name.swift" > "$tmp/keychain/$name.swift"
done
sed '/^import TelegramCore$/d' "$src/AccountContext/Sources/LunelleAccountBackup.swift" > "$tmp/keychain/backup.swift"
python3 "$host/scope.py" build "$src/AccountContext/Sources/LunelleAccountKeychain.swift" "$tmp/keychain/scope.swift"
# Run the exact application icon setter from the final overlay.
sed -e '/^import Display$/d' -e '/^import SettingsUI$/d' \
    "$src/TelegramUI/Sources/LunelleIconSystem.swift" > "$tmp/core/icon-system.swift"
binding="$src/OpusBinding"
cp "$binding/PublicHeaders/OpusBinding/OggOpusReader.h" "$tmp/"
echo 'module OpusBinding { header "OggOpusReader.h" export * }' > "$tmp/module.modulemap"
sed -n '/^    func application(_ application: UIApplication, shouldAllowExtensionPointIdentifier /,/^    }$/p' "$src/TelegramUI/Sources/AppDelegate.swift" > "$tmp/keyboard.swift"
test "$(wc -l < "$tmp/keyboard.swift")" -eq 3
sed -e "/^@main final class CaptureDelegate/r $tmp/keyboard.swift" "$host/Host.swift" > "$tmp/core/Host.swift"
views=("$host/DeviceChecks.swift" "$tmp"/core/*.swift "$src"/TelegramCore/Sources/Utils/Lunelle{MediaTypes,HistoryStore}.swift
    "$src/Display/Source/LunellePrivacy.swift"
    "$tmp"/keychain/*.swift "$src/AccountContext/Sources/LunelleAccountKeychain.swift" tools/codex/tests/records.swift
    "$src"/TelegramUI/Sources/Lunelle{Container,LaunchNotice}.swift
    "$src/AccountContext/Sources/LunelleAccountsViewController.swift"
    "$src/TelegramUI/Components/Chat/ChatTextInputPanelNode/Sources/LunelleFormattingToolbar.swift"
    "$src/Display/Source/LunelleAppearance.swift" "$src"/SettingsUI/Sources/LunelleDemo{State,Controller}.swift)
"${swift[@]}" -typecheck "${views[@]}"
# Use the same Opus codec as the real application, including its pinned tarball.
cp upstream/third-party/opus/{build-opus-bazel.sh,opus-1.6.1.tar.gz} "$tmp/opus/"
(cd "$tmp/opus" && sh build-opus-bazel.sh sim_arm64 . opus-1.6.1.tar.gz > "$tmp/opus.log" 2>&1) || { tail -30 "$tmp/opus.log"; exit 1; }
clang=(xcrun --sdk iphonesimulator clang -arch arm64 -target arm64-apple-ios15.0-simulator -isysroot "$sdk"
  -I "$tmp/opus/built/include" -I "$binding/Sources" -I "$binding/PublicHeaders/OpusBinding" -I "$binding/Sources/opusfile")
for file in "$binding"/Sources/{ogg,opusfile}/*.c; do
  "${clang[@]}" -c "$file" -o "$tmp/$(basename "$file").o"
done
"${clang[@]}" -fobjc-arc -c "$binding/Sources/OggOpusReader.m" -o "$tmp/reader.o"
"${swift[@]}" -module-name CodexRenderer "${views[@]}" "$tmp"/*.o "$tmp/opus/built/lib/libopus.a" -o "$app/CodexRenderer"
cp upstream/Telegram/Telegram-iOS/LunelleIconPreviews/*.png "$app/"
python3 - "$app" <<'PY'
from pathlib import Path
import sys, shutil, plistlib, base64
app = Path(sys.argv[1])
test = Path('tools/codex/tests/LunelleDeletionTests.swift').read_text()
for token, name in [('voice', 'voice.ogg'), ('video', 'round.mp4')]:
    text = test.split('let '+token+' = try XCTUnwrap(Data(base64Encoded: """')[1].split('"""')[0]
    (app/name).write_bytes(base64.b64decode(''.join(text.split()), validate=True))
for path in app.glob('LunelleRoastPreview@*png'):
    shutil.copy(path, app/path.name.replace('Preview', ''))
variants = {}
for name in ('LunelleTerra', 'LunelleInk', 'LunelleJade'):
    paths = sorted((Path('upstream/Telegram/Telegram-iOS') / (name+'.alticon')).glob('*.png'))
    assert len(paths) == 14
    for path in paths:
        shutil.copy(path, app/path.name)
    bases = sorted({x.stem.split('@')[0] for x in paths})
    assert len(bases) == 6
    variants[name] = {'CFBundleIconFiles': bases}
icons = {'CFBundlePrimaryIcon': {'CFBundleIconFiles':['LunelleRoast']},
         'CFBundleAlternateIcons': variants}
metadata = dict(CFBundleIdentifier='app.lunelle.codex.renderer', CFBundleExecutable='CodexRenderer', CFBundleName='CodexRenderer',
    CFBundlePackageType='APPL', CFBundleShortVersionString='13.5', CFBundleVersion='1', MinimumOSVersion='15.0',
    NSFaceIDUsageDescription='Check that account backups stay locked without device authentication.',
    CFBundleSupportedPlatforms=['iPhoneSimulator'], UIDeviceFamily=[1], UILaunchScreen={}, CFBundleIcons=icons,
    UIApplicationSceneManifest={'UIApplicationSupportsMultipleScenes':False,'UISceneConfigurations':{'UIWindowSceneSessionRoleApplication':[{'UISceneConfigurationName':'Default Configuration','UISceneDelegateClassName':'CaptureScene'}]}})
(app/'Info.plist').write_bytes(plistlib.dumps(metadata))
PY
codesign --force --sign - "$app"
