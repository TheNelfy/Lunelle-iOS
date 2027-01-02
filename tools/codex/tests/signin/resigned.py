"""Re-sign a copy of the configured simulator app without ever exporting it."""
import json
import os
from pathlib import Path
import plistlib
import re
import subprocess
import tempfile
from connections import Observation, seeds

from PIL import Image, ImageChops, ImageStat

BUNDLE = 'app.lunelle.codex'
RIGHT = 'com.apple.security.application-groups'
FIRST = BUNDLE + '.A1B2C3D4E5'
SECOND = BUNDLE + '.F6G7H8J9K0'


def comparison_image(image):
    # Omit the system status bar and home indicator. Normalize by foreground
    # coverage rather than counting a large, shared white background.
    return image.convert('RGB').resize((196, 426)).crop((3, 32, 193, 408))


def similarity(image, reference):
    # XCUIApplication crops to whole app pixels, while simctl captures the
    # display. The iPhone 15 reports 1178x2556 and 1179x2556 respectively.
    # Reject other geometries before normalizing this one-pixel difference.
    if max(abs(x - y) for x, y in zip(image.size, reference.size)) > 1:
        return 0.0
    a, b = map(comparison_image, (image, reference))
    foreground = sum(sum(ImageStat.Stat(ImageChops.invert(i)).sum) for i in (a, b))
    return 1.0 - sum(ImageStat.Stat(ImageChops.difference(a, b)).sum) / foreground if foreground else 0


def verify_resigned(root, uid, version, directory):
    if os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted' or not re.fullmatch(r'[A-Fa-f0-9-]{36}', uid):
        raise RuntimeError('Disposable simulator required')
    if not re.fullmatch(r'[0-9.]+', version):
        raise RuntimeError('Unexpected simulator version')
    env = os.environ.copy()
    developer = Path(f'/Applications/Xcode_{version}.app/Contents/Developer')
    if developer.is_dir():
        env['DEVELOPER_DIR'] = str(developer)

    def command(*args, required=True):
        # All third-party command output stays in memory. Report only fixed
        # stages and the name of the executable on failure.
        completed = subprocess.run(args, env=env, capture_output=True, timeout=300)
        if completed.returncode and required:
            raise RuntimeError(f'Simulator check failed at {args[1] if args[0] == "xcrun" else args[0]}')
        return completed.stdout if completed.returncode == 0 else b''

    def sim(*args, required=True):
        return command('xcrun', 'simctl', *args, required=required).decode().strip()

    def note(message):
        print(message, flush=True)
        with (directory/'result.txt').open('a') as report:
            print(message, file=report)

    def data_path(bundle):
        path = Path(sim('get_app_container', uid, bundle, 'data')).resolve()
        if not path.is_dir() or uid not in path.parts or path.parent.name != 'Application':
            raise RuntimeError('Unexpected disposable data container')
        return path

    def install(app, tmp, bundle, group):
        if bundle not in (FIRST, SECOND):
            raise RuntimeError('Only disposable aliases can be installed')
        plist = app/'Info.plist'
        info = plistlib.loads(plist.read_bytes())
        if info['CFBundleSupportedPlatforms'] != ['iPhoneSimulator'] or info['CFBundleIdentifier'] not in (BUNDLE, FIRST):
            raise RuntimeError('Unexpected source for simulator re-sign')
        info['CFBundleIdentifier'] = bundle
        groups = ['group.' + bundle] if group else []
        if groups:
            info['ALTAppGroups'] = groups
        else:
            info.pop('ALTAppGroups', None)
        plist.write_bytes(plistlib.dumps(info, fmt=plistlib.FMT_BINARY))
        rights = tmp/'test.plist'
        rights.write_bytes(plistlib.dumps({RIGHT: groups} if groups else {}))
        flags = ['--entitlements', rights] if groups else []
        command('codesign', '--force', '--sign', '-', '--timestamp=none', '--identifier', bundle, *flags, app)
        command('codesign', '--verify', '--strict', app)
        signed = command('codesign', '-d', '--entitlements', ':-', app)
        if (plistlib.loads(signed) if signed else {}).get(RIGHT, []) != groups:
            raise RuntimeError('Unexpected simulator entitlement')
        sim('install', uid, app)
        return data_path(bundle)/'Library/Application Support/LunelleCodex.container'

    def screen(tmp, bundle, name, binding, expected=None):
        note(name + ' · launching')
        known = seeds(root)
        launch = sim('launch', uid, bundle, '-AppleLanguages', '(en)', '-AppleLocale', 'en_US')
        observation = Observation(bundle, launch, known)
        matches = []
        try:
            for delay in (12, 8, 15, 20, 35):
                observation.wait(delay)
                capture = tmp/f'{name}-{delay}.png'
                sim('io', uid, 'screenshot', capture)
                with Image.open(capture) as image:
                    scores = []
                    for target in ('welcome', 'phone', 'reopened'):
                        with Image.open(directory/(target + '.png')) as reference:
                            scores.append((similarity(image, reference), target))
                    score, view = max(scores, default=(0.0, 'unrecognized'))
                    matches.append(round(score * 100))
                    if score < 0.88:
                        continue
                    pixels = image.convert('RGB')
                    pixels.info.clear()
                    pixels.save(directory/(name + '.png'))
                    break
            else:
                note(name + ' · best login-screen match ' + str(max(matches)) + '%')
                raise RuntimeError('No matching login UI after re-signing')
        finally:
            note(observation.summary())
            sim('terminate', uid, bundle)
        observed = binding.read_text() if binding.is_file() else None
        if observed not in ('private', 'group.' + bundle) or (expected and observed != expected):
            raise RuntimeError('Missing or changed container selection')
        if observed == 'private' and not (binding.parent/'LunelleCodex').is_dir():
            raise RuntimeError('Expected app-only storage')
        note(f'{name} PASS · {view} {matches[-1]}% · {observed}')
        return observed

    note('Configured simulator re-signs. No accounts, phone numbers or physical device.')
    with tempfile.TemporaryDirectory(dir=os.environ['RUNNER_TEMP']) as scratch:
        tmp = Path(scratch)
        # A completed XCTest can leave the destination either booted or shut
        # down. Some versions of simctl return an error for an already live UDID.
        sim('bootstatus', uid, '-b', required=False)
        devices = json.loads(sim('list', 'devices', '-j'))['devices']
        if not any(d['udid'] == uid and d['state'] == 'Booted' for group in devices.values() for d in group):
            raise RuntimeError('iPhone test simulator not booted')
        sim('ui', uid, 'appearance', 'light')
        original = sim('get_app_container', uid, BUNDLE, 'app', required=False)
        if original and uid in Path(original).parts and Path(original).suffix == '.app':
            app = tmp/'Telegram.app'
            command('ditto', original, app)
        else:
            command('ditto', '-x', '-k', root/'bazel-bin/Telegram/Telegram.ipa', tmp)
            app, = (tmp/'Payload').glob('*.app')
        if plistlib.loads((app/'Info.plist').read_bytes())['CFBundleIdentifier'] != BUNDLE:
            raise RuntimeError('Unexpected original bundle')
        note('Signing the ungrouped alias')
        private = install(app, tmp, FIRST, False)
        # CoreSimulator can grant a synthetic group URL even without an
        # entitlement. Exercise a previous app-only install deterministically.
        private.parent.mkdir(parents=True, exist_ok=True)
        with private.open('x') as marker:
            marker.write('private')
        note('Ungrouped fixture starts with a private binding')
        screen(tmp, FIRST, 'private', private, 'private')
        note('Installing an update with ALTAppGroups over the private alias')
        updated = install(app, tmp, FIRST, True)
        screen(tmp, FIRST, 'updated', updated, 'private')
        note('Installing the fresh grouped alias alongside the prior one')
        grouped = install(app, tmp, SECOND, True)
        if grouped.exists() or data_path(FIRST) == data_path(SECOND):
            raise RuntimeError('Two simulator aliases did not get separate clean storage')
        observed = screen(tmp, SECOND, 'grouped', grouped)
        screen(tmp, SECOND, 'grouped-second', grouped, observed)
        note('Two distinct aliases coexist. Storage stayed stable across the grouped relaunch.')
