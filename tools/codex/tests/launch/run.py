"""Cold launch the complete simulator build, independently of the UIKit component fixtures."""
import os
from pathlib import Path
import plistlib
import re
import subprocess
import sys
import tempfile
import time
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from devices import create

ARTIFACT = Path('upstream/bazel-bin/Telegram/Telegram.ipa').resolve()
BUNDLE = 'app.lunelle.codex'
ENTITLEMENT = 'com.apple.security.application-groups'
OUTPUT = Path('launch-frames').resolve()
TEMP = Path(os.environ['RUNNER_TEMP'])
OUTPUT.mkdir(exist_ok=True)


def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def sim(*args, check=True):
    return subprocess.run(['xcrun', 'simctl', *args], stdout=subprocess.PIPE, text=True, check=check).stdout.strip()


def record(message):
    with (OUTPUT/'startup.txt').open('a') as f:
        print(message, file=f)
    print(message)


def contains_icon(path):
    # Exclude status indicators and the home indicator. Reject the system
    # splash, a single solid background and screens without our violet icon.
    with Image.open(path) as source:
        image = source.convert('RGB').resize((120, 180)).crop((29, 22, 91, 101))
        return sum(1 for r, g, b in image.get_flattened_data() if b > 160 and b - r > 37 and b - g > 50) >= 24


def launch(uid, name, bundle=BUNDLE):
    sim('ui', uid, 'appearance', 'dark' if name in ('group', 'unavailable') else 'light')
    response = sim('launch', uid, bundle, '-AppleLanguages', '(en)', '-AppleLocale', 'en_US')
    if not re.fullmatch(re.escape(bundle) + r': \d+', response):
        raise RuntimeError('Unexpected launch result')
    image = OUTPUT/(name + '.png')
    for pause in (8, 15, 30, 40):
        time.sleep(pause)
        display = ['--display=1'] if 'iPhone Duo' in (OUTPUT/'startup.txt').read_text() else []
        sim('io', uid, 'screenshot', *display, image)
        if contains_icon(image):
            # OCR independently checks the text of the same frame on Linux.
            # A process that has already exited fails terminate.
            sim('terminate', uid, bundle)
            record(name + ': running process, central icon visible')
            return True
    sim('terminate', uid, bundle, check=False)
    record(name + ': missing icon')
    return False


def install(uid, app, tmp, name, with_group, bundle=BUNDLE):
    group = 'group.' + bundle
    args = ['codesign', '--force', '--sign', '-', '--timestamp=none', '--identifier', bundle]
    if with_group:
        profile = tmp/'group.plist'
        profile.write_bytes(plistlib.dumps({ENTITLEMENT: [group]}))
        args += ['--entitlements', profile]
    run(*args, app)
    run('codesign', '--verify', '--strict', app)
    data = subprocess.check_output(['codesign', '-d', '--entitlements', ':-', app], stderr=subprocess.PIPE)
    groups = plistlib.loads(data).get(ENTITLEMENT, []) if data else []
    if groups != ([group] if with_group else []):
        raise RuntimeError('Unexpected test entitlements')
    sim('install', uid, app)
    root = Path(sim('get_app_container', uid, bundle, 'data'))
    if not root.is_absolute() or uid not in str(root) or not root.is_dir():
        raise RuntimeError('Not the isolated simulator data path')
    binding = root/'Library/Application Support/LunelleCodex.container'
    if binding.exists():
        raise RuntimeError('First launch must use a fresh app sandbox')
    visible = launch(uid, name, bundle)
    observed = binding.read_text() if binding.is_file() else None
    if observed not in ('private', group):
        record(name + ': expected storage binding absent')
        return False
    record(name + ': selected ' + observed)
    # Some CoreSimulator versions vend group URLs even without a signed grant.
    # Report the actual branch exercised and keep the deterministic nil test.
    if observed == 'private':
        assert (binding.parent/'LunelleCodex').is_dir()
    reopened = launch(uid, name + '-second', bundle)
    assert binding.read_text() == observed
    if with_group and bundle == BUNDLE:
        # Corrupt only our own freshly created disposable fixture. A new
        # sandbox must not be silently created over an inaccessible binding.
        invalid = 'group.invalid'
        binding.write_text(invalid)
        visible &= launch(uid, 'unavailable')
        assert binding.read_text() == invalid
        # A simulator can return a group URL even with no entitlement.
        # Independently model a previous app-only installation after a re-sign.
        binding.write_text('private')
        visible &= launch(uid, 'private')
        assert binding.read_text() == 'private' and (binding.parent/'LunelleCodex').is_dir()
        record('private: retained a previous private binding with group entitlement')
    return reopened and visible


def main():
    assert os.environ['GITHUB_REF'] == 'refs/heads/features/lunelle-codex'
    simulator_tools = Path('/Applications/Xcode_27.2.app/Contents/Developer')
    if simulator_tools.is_dir():
        os.environ['DEVELOPER_DIR'] = str(simulator_tools)
    with tempfile.TemporaryDirectory(dir=TEMP) as directory:
        tmp = Path(directory)
        run('ditto', '-x', '-k', ARTIFACT, tmp)
        app, = (tmp/'Payload').glob('*.app')
        info = plistlib.loads((app/'Info.plist').read_bytes())
        assert info['CFBundleIdentifier'] == BUNDLE and info['CFBundleDisplayName'] == 'Lunelle Codex'
        assert info['CFBundleSupportedPlatforms'] == ['iPhoneSimulator']
        exe = app/info['CFBundleExecutable']
        commands = subprocess.check_output(['xcrun', 'otool', '-l', exe], text=True)
        assert re.search(r'\bplatform\s+(?:7|IOSSIMULATOR|iOSSimulator)\b', commands, re.I)
        uid, model, version = create('Lunelle-Codex-Cold-Launch')
        record(f'{model} simulator iOS {version}. Full native diagnostic build. No account or API identity.')
        try:
            sim('boot', uid)
            sim('bootstatus', uid, '-b')
            sim('status_bar', uid, 'override', '--time', '9:41', '--batteryState', 'charged', '--batteryLevel', '100', check=False)
            result = install(uid, app, tmp, 'no-group', False)
            sim('uninstall', uid, BUNDLE)
            result &= install(uid, app, tmp, 'group', True)
            # Simulate the identifier and plist rewrite on a disposable copy,
            # keeping the original installed to verify distinct app sandboxes.
            alias = BUNDLE + '.A1B2C3D4E5'
            info['CFBundleIdentifier'] = alias
            info['ALTAppGroups'] = ['group.' + alias]
            (app/'Info.plist').write_bytes(plistlib.dumps(info, fmt=plistlib.FMT_BINARY))
            result &= install(uid, app, tmp, 'team', True, alias)
            assert sim('get_app_container', uid, BUNDLE, 'data') != sim('get_app_container', uid, alias, 'data')
            record('team: two separate Codex simulator containers after the identifier rewrite')
            if not result:
                raise RuntimeError('Inspect launch evidence')
        finally:
            sim('shutdown', uid, check=False)
            sim('delete', uid, check=False)


if __name__ == '__main__':
    main()
