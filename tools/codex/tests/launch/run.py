"""Cold launch the complete simulator build, independently of the UIKit component fixtures."""
import json
import os
from pathlib import Path
import plistlib
import re
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from select_composer_simulator import query, select

ARTIFACT = Path('upstream/bazel-bin/Telegram/Telegram.ipa').resolve()
BUNDLE = 'app.lunelle.codex'
GROUP = 'group.' + BUNDLE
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


def create():
    sdk = subprocess.check_output(['xcrun', '--sdk', 'iphoneos', '--show-sdk-version'], text=True).strip()
    matches = json.loads(sim('runtime', 'match', 'list', '-j'))
    names, version, runtime = select(query('devices'), query('runtimes'), query('devicetypes'), sdk, matches)
    for name in names:
        try:
            uid = sim('create', 'Lunelle-Codex-Cold-Launch', name, runtime)
        except subprocess.CalledProcessError:
            continue
        if not re.fullmatch(r'[A-Fa-f0-9-]{36}', uid):
            raise RuntimeError('Unexpected simulator identifier')
        record(f'{name} simulator iOS {version}. Full native diagnostic build. No account or API identity.')
        return uid
    raise RuntimeError('No compatible simulator available')


def launch(uid, name, expected):
    sim('ui', uid, 'appearance', 'dark' if name in ('group', 'unavailable') else 'light')
    response = sim('launch', uid, BUNDLE, '-AppleLanguages', '(en)', '-AppleLocale', 'en_US')
    if not re.fullmatch(re.escape(BUNDLE) + r': \d+', response):
        raise RuntimeError('Unexpected launch result')
    image = OUTPUT/(name + '.png')
    for pause in (5, 6, 10):
        time.sleep(pause)
        sim('io', uid, 'screenshot', image)
        if subprocess.run([TEMP/'recognize', image, expected]).returncode == 0:
            # An OS fallback to the home screen or a transient launch screen
            # cannot pass OCR, and a process that already exited fails terminate.
            sim('terminate', uid, BUNDLE)
            record(name + ': full scene rendered, title and message read by Vision')
            return True
    sim('terminate', uid, BUNDLE, check=False)
    record(name + ': notice not recognized')
    return False


def install(uid, app, tmp, name, with_group):
    args = ['codesign', '--force', '--sign', '-', '--timestamp=none']
    if with_group:
        profile = tmp/'group.plist'
        profile.write_bytes(plistlib.dumps({ENTITLEMENT: [GROUP]}))
        args += ['--entitlements', profile]
    run(*args, app)
    run('codesign', '--verify', '--strict', app)
    data = subprocess.check_output(['codesign', '-d', '--entitlements', ':-', app], stderr=subprocess.PIPE)
    groups = plistlib.loads(data).get(ENTITLEMENT, []) if data else []
    if groups != ([GROUP] if with_group else []):
        raise RuntimeError('Unexpected test entitlements')
    sim('install', uid, app)
    root = Path(sim('get_app_container', uid, BUNDLE, 'data'))
    if not root.is_absolute() or uid not in str(root) or not root.is_dir():
        raise RuntimeError('Not the isolated simulator data path')
    binding = root/'Library/Application Support/LunelleCodex.container'
    if binding.exists():
        raise RuntimeError('First launch must use a fresh app sandbox')
    visible = launch(uid, name, 'diagnostic')
    observed = binding.read_text() if binding.is_file() else None
    if observed not in ('private', GROUP):
        record(name + ': expected storage binding absent')
        return False
    record(name + ': selected ' + observed)
    # Some CoreSimulator versions vend group URLs even without a signed grant.
    # Report the actual branch exercised and keep the deterministic nil test.
    if observed == 'private':
        assert (binding.parent/'LunelleCodex').is_dir()
    reopened = launch(uid, name + '-second', 'diagnostic')
    assert binding.read_text() == observed
    if with_group:
        # Corrupt only our own freshly created disposable fixture. A new
        # sandbox must not be silently created over an inaccessible binding.
        invalid = 'group.invalid'
        binding.write_text(invalid)
        visible &= launch(uid, 'unavailable', 'storage')
        assert binding.read_text() == invalid
    return reopened and visible


def main():
    assert os.environ['GITHUB_REF'] == 'refs/heads/features/lunelle-codex'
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
        uid = create()
        try:
            sim('boot', uid)
            sim('bootstatus', uid, '-b')
            sim('status_bar', uid, 'override', '--time', '9:41', '--batteryState', 'charged', '--batteryLevel', '100', check=False)
            result = install(uid, app, tmp, 'group', True)
            sim('uninstall', uid, BUNDLE)
            result &= install(uid, app, tmp, 'no-group', False)
            if not result:
                raise RuntimeError('Inspect launch evidence')
        finally:
            sim('shutdown', uid, check=False)
            sim('delete', uid, check=False)


if __name__ == '__main__':
    main()
