"""Mount the production ItemList and CoreList in the upstream offline ComposerHarness."""
import argparse
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from devices import create

BUNDLE = 'org.telegram.ComposerHarness'
OUT = Path('menu-frames')


def prepare(root):
    # Do not change the application's targets or any of the SettingsUI sources.
    harness = root / 'Tests/ComposerHarness'
    account = harness / 'AppContext'

    def replace(path, old, new):
        source = path.read_text()
        if source.count(old) != 1:
            raise ValueError(f'Unexpected 13.5 test host: {path.name} ({old[:36]})')
        path.write_text(source.replace(old, new))

    for key in ('starsContext', 'tonContext'):
        replace(account / 'HarnessAccountContext+Generated.swift',
                f'fatalError("harness: AccountContext.{key} is not provided")', 'return nil')
    replace(account / 'HarnessSharedAccountContext+Generated.swift',
            'fatalError("harness: SharedAccountContext.presentationData is not provided")',
            'return .single(self.currentPresentationData.with { $0 })')
    replace(account / 'HarnessSharedAccountContext.swift',
            'getAvailableAlternateIcons: { [] }, getAlternateIconName: { nil }',
            '''getAvailableAlternateIcons: {
                guard UIApplication.shared.supportsAlternateIcons else { return [] }
                return LunelleAppearance.icons.map { icon in
                    PresentationAppIcon(name: icon.id ?? "LunelleOriginal", imageName: icon.preview, isDefault: icon.id == nil)
                }
            }, getAlternateIconName: { UIApplication.shared.alternateIconName }''')
    replace(account / 'HarnessSharedAccountContext.swift', 'import Foundation\n', 'import Foundation\nimport UIKit\n')
    replace(account / 'HarnessSharedAccountContext.swift', 'presentNativeController: { _ in },',
            '''presentNativeController: { controller in
                UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
                    .flatMap { $0.windows }.first(where: { $0.isKeyWindow })?
                    .rootViewController?.present(controller, animated: true)
            },''')
    replace(harness / 'BUILD', '        "//submodules/BrowserUI",', '''        "//submodules/BrowserUI",
        "//submodules/SettingsUI",
        "//submodules/ItemListUI",
        "//submodules/TelegramUI/Components/NavigationBarNode",
        "//submodules/TelegramUI/Components/PeerInfo/PeerInfoData",''')
    replace(harness / 'Sources/AppDelegate.swift',
            '        let root = HarnessRootViewController()\n        AppDelegate.setRootViewController(root)',
            '        let root = CodexMenuHost()')
    with (harness / 'Sources/CodexMenuHost.swift').open('x') as dst:
        dst.write(Path(__file__).with_name('CodexMenuHost.swift').read_text())
    # WidgetHarness uses the same rotated CoreList, message nodes and date
    # headers as a regular conversation. Bring its list host into this one
    # offline test executable, without any widget runtime, corpus or extension.
    widgets = root / 'Tests/WidgetHarness'
    deps = (widgets / 'BUILD').read_text().split('name = "WidgetHarnessLib",', 1)[1].split('visibility =', 1)[0]
    original = (harness / 'BUILD').read_text().split('name = "ComposerHarnessLib",', 1)[1].split('visibility =', 1)[0]
    deps = [line for line in re.findall(r'^        "//submodules/.+",$', deps, re.M)
            if line not in original and 'MessageWidgetStress' not in line]
    assert any('/ChatHistoryListViewBackend"' in item for item in deps)
    replace(harness / 'BUILD', '        "//submodules/SettingsUI",',
            '        "//submodules/SettingsUI",\n' + '\n'.join(deps))
    sources = harness / 'Sources'
    for name in ('LunelleTimeline.swift', 'LunelleTimelineItem.swift'):
        shutil.copy(root / 'submodules/TelegramUI/Sources' / name, sources / name)
    shutil.copy(widgets / 'Sources/WidgetHarnessContextMenu.swift', sources)
    post = (widgets / 'Sources/WidgetHarnessPosts.swift').read_text().split('\nenum WidgetHarnessPosts {', 1)[0]
    assert 'public struct WidgetHarnessPost {' in post and 'enum WidgetHarnessPosts' not in post
    (sources / 'WidgetHarnessPost.swift').write_text(post)
    with (sources / 'WidgetHarnessListHost.swift').open('x') as dst:
        dst.write('import SettingsUI\nimport QuickLook\n')
        dst.write((widgets / 'Sources/WidgetHarnessListHost.swift').read_text())
        # A same-file extension can call the official host's private makeItem().
        dst.write('\n' + Path(__file__).with_name('CodexTimeline.swift').read_text())
    fixture = (account / 'HarnessAccount.swift').read_text()
    assert 'shouldKeepAutoConnection: false' in fixture and 'host: "127.0.0.1", port: 1' in fixture
    assert 'beginWithTestingEnvironment: false' in fixture


def package(root, tmp):
    ipa = root / 'bazel-bin/Tests/ComposerHarness/ComposerHarness.ipa'
    subprocess.run(['ditto', '-x', '-k', ipa, tmp], check=True)
    app, = (tmp / 'Payload').glob('*.app')
    info = plistlib.loads((app / 'Info.plist').read_bytes())
    assert info['CFBundleIdentifier'] == BUNDLE
    assert info['CFBundleSupportedPlatforms'] == ['iPhoneSimulator']
    for image in (root / 'Telegram/Telegram-iOS/LunelleIconPreviews').glob('*Preview@*png'):
        shutil.copy(image, app / image.name)
        shutil.copy(image, app / image.name.replace('Preview', ''))
    info['CFBundleIcons'] = {
        'CFBundlePrimaryIcon': {'CFBundleIconFiles': ['LunelleRoast']},
        'CFBundleAlternateIcons': {'Lunelle'+name: {'CFBundleIconFiles': ['Lunelle'+name]}
                                   for name in ('Terra', 'Ink', 'Jade')},
    }
    (app / 'Info.plist').write_bytes(plistlib.dumps(info))
    subprocess.run(['codesign', '--force', '--sign', '-', '--timestamp=none', app], check=True)
    return app


def exercise(app):
    from PIL import Image, ImageStat
    OUT.mkdir()
    uid, model, version = create('Lunelle-Native-Settings')
    report = [f'{model} simulator iOS {version}', 'Production SettingsUI ItemList, disposable offline ComposerHarness account.']
    failures = set()

    def sim(*args, check=True):
        result = subprocess.run(['xcrun', 'simctl', *args], capture_output=True, text=True, check=check)
        if check:
            result.check_returncode()
        return result.stdout.strip()

    def mark_failure(label, reached):
        # Only expose a missing host member or a test source position.
        # No simulator log, user content or environment is an artifact.
        logs = sim('spawn', uid, 'log', 'show', '--last', '130s', '--style', 'compact',
                   '--predicate', 'process == "ComposerHarness"', check=False)
        hints = sorted(set(re.findall(r'harness: (?:Shared)?AccountContext\.[a-zA-Z0-9_]+ is not provided'
                                      r'|(?:CodexMenuHost|WidgetHarnessListHost)\.swift:[0-9]{1,5}', logs)))
        failures.add(label.split('-', 1)[-1])
        message = label + ' FAIL after ' + reached + ' ' + ', '.join(hints[:6])
        print(message, flush=True)
        report.append(message)
        (OUT / 'result.txt').write_text('\n'.join(report)+'\n')
        sim('terminate', uid, BUNDLE, check=False)

    try:
        sim('boot', uid)
        sim('bootstatus', uid, '-b')
        sim('install', uid, app)
        root = Path(sim('get_app_container', uid, BUNDLE, 'data'))
        assert root.is_dir() and uid in str(root)
        marker = root / 'Documents/menu-ready'
        stage = root / 'Documents/menu-stage'
        display = ['--display=1'] if 'Duo' in model else []
        sim('status_bar', uid, 'override', '--time', '9:41', '--batteryLevel', '100', check=False)
        for theme in ('light', 'dark'):
            for view in ('overview', 'lower', 'switched', 'privacy', 'conversation', 'attachment'):
                if view in failures or ('overview' in failures and view in {'lower', 'switched'}) or (
                        'conversation' in failures and view == 'attachment'):
                    continue
                label = theme+'-'+view
                print(model, version, label, flush=True)
                marker.unlink(missing_ok=True)
                stage.unlink(missing_ok=True)
                sim('ui', uid, 'appearance', theme)
                sim('launch', uid, BUNDLE, '-AppleLanguages', '(en)', '-AppleLocale', 'en_US', theme, view)
                for _ in range(90):
                    if marker.exists():
                        break
                    time.sleep(1)
                dest = OUT / (label+'.png')
                sim('io', uid, 'screenshot', *display, dest)
                if not marker.exists():
                    # No raw app logs or account contents in artifacts.
                    reached = stage.read_text() if stage.is_file() else 'launch'
                    if reached not in ('scene', 'postbox', 'profiles', 'icons', 'mounted', 'switches', 'callbacks',
                                       'toolbar', 'badge', 'privacy', 'restore',
                                       'host', 'seeded', 'projected', 'inserted', 'updated', 'verified', 'opened'):
                        reached = 'launch'
                    mark_failure(label, reached)
                    continue
                with Image.open(dest) as image:
                    w, h = image.size
                    center = image.crop((0, h//6, w, h*5//6)).convert('RGB')
                    if max(ImageStat.Stat(center).stddev) < 5:
                        mark_failure(label, 'empty screen')
                        continue
                sim('terminate', uid, BUNDLE)
                report.append(label + ' PASS')
                (OUT / 'result.txt').write_text('\n'.join(report)+'\n')
        if failures:
            raise RuntimeError('Failed screens: ' + ', '.join(sorted(failures)))
        report += ['Validated the native toolbar and badge switch callbacks.',
                   'Toggled the four device privacy preferences in both directions in the mounted SettingsUI list.',
                   'CoreList: live messages, replacement by independent local rows, update, geometry and thumbnail.',
                   'Activated the photo card, checked chat-scoped history and Quick Look preview.',
                   'Verified real profile rows for a synthetic 64-bit user ID, avatar file DC, own connection DC, mismatched and saved peers.']
        (OUT / 'result.txt').write_text('\n'.join(report)+'\n')
    finally:
        sim('shutdown', uid, check=False)
        sim('delete', uid, check=False)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('step', choices=['prepare', 'capture'])
    opts = p.parse_args()
    src = Path('upstream').resolve()
    if opts.step == 'prepare':
        prepare(src)
    else:
        if os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted':
            raise SystemExit('Requires a disposable simulator')
        tools = Path('/Applications/Xcode_27.2.app/Contents/Developer')
        if tools.is_dir():
            os.environ['DEVELOPER_DIR'] = str(tools)
        with tempfile.TemporaryDirectory(dir=os.environ['RUNNER_TEMP']) as scratch:
            exercise(package(src, Path(scratch)))
