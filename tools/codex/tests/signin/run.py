"""Exercise only the unsigned-in UI. No application logs or raw XCTest output leave the runner."""
from io import BytesIO
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile

from PIL import Image, ImageStat

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from devices import targets
from resigned import verify_resigned
from select_composer_simulator import query, select, probe_and_choose
from release.build_redacted import progress_bucket, note_failure
from release.prepare_release import CONFIG, checked_pair

TEST = 'testFreshPhoneFormAndLockedRecovery'
NAMES = ('welcome', 'phone', 'recovery', 'reopened')
OUT = Path('signin-evidence')
PHONE_TOOLS = Path('/Applications/Xcode_27.2.app/Contents/Developer')


def boot_phone(uid, version, primary):
    # Boot outside Bazel's test timeout. A cold start on the shared macOS
    # runner can take ten minutes or more, especially with a second device.
    name = 'BAZEL_TEST_' + primary[0] + '_' + primary[1]
    for devices in query('devices')['devices'].values():
        for device in devices:
            if device.get('name') == name and device.get('state') == 'Booted':
                subprocess.run(['xcrun', 'simctl', 'shutdown', device['udid']], capture_output=True, timeout=180)
    env = os.environ.copy()
    if version == '27.2' and PHONE_TOOLS.is_dir():
        env['DEVELOPER_DIR'] = str(PHONE_TOOLS)
    print('Preparing the iPhone 15 runtime before XCTest.', flush=True)
    try:
        result = subprocess.run(['xcrun', 'simctl', 'bootstatus', uid, '-b'],
                                env=env, capture_output=True, timeout=1500)
    except subprocess.TimeoutExpired:
        raise SystemExit('Cold boot timed out before the iPhone test.') from None
    # Some simctl versions report a nonzero status for an already booted phone.
    if result.returncode:
        state = query('devices')['devices']
        if not any(d['udid'] == uid and d['state'] == 'Booted' for rows in state.values() for d in rows):
            raise SystemExit('Could not boot the iPhone 15 test runtime.')
    print('iPhone 15 boot complete.', flush=True)


def extra_phone():
    # A newer installed runtime can support the requested iPhone even when
    # Xcode's default SDK-runtime pair only supports the compact Duo.
    for model, version, runtime in targets():
        if model != 'iPhone 15':
            continue
        try:
            uid = subprocess.check_output(['xcrun', 'simctl', 'create', 'Lunelle-Codex-Phone',
                                           model, runtime], text=True, stderr=subprocess.PIPE).strip()
        except subprocess.CalledProcessError:
            continue
        if not re.fullmatch(r'[A-Fa-f0-9-]{36}', uid):
            raise ValueError('Unexpected simulator id')
        return model, version, uid
    return None


def append_tests(root, plans):
    build = root/'Telegram/BUILD'
    code = build.read_text()
    if 'name = "CodexSignInTests"' in code or 'name = "CodexSignInLib"' in code:
        raise ValueError('Unexpected simulator test configuration')
    test = root/'Telegram/CodexSignIn.swift'
    with test.open('x') as stream:
        stream.write(Path(__file__).with_name(test.name).read_text())
    # The regular test host is the same Telegram target as our device build.
    # This isolated test library contains no upstream login or cleanup tests.
    code += '''
swift_library(
    name = "CodexSignInLib",
    testonly = True,
    srcs = ["CodexSignIn.swift"],
)
'''
    for label, (model, version, uid) in plans.items():
        if not re.fullmatch(r'iPhone [A-Za-z0-9 ()-]+', model) or not re.fullmatch(r'\d+\.\d+(\.\d+)?', version):
            raise ValueError('Unexpected simulator model or version')
        creator = ''
        if uid:
            script = root/'Telegram/codex-test-device.sh'
            with script.open('x') as stream:
                stream.write(f'#!/bin/bash\nset -euo pipefail\necho {uid}\n')
            script.chmod(0o755)
            code += 'sh_binary(name = "CodexTestDevice", srcs = ["codex-test-device.sh"])\n'
            creator = '    create_simulator_action = ":CodexTestDevice",\n'
            if version == '27.2' and PHONE_TOOLS.is_dir():
                # The app, libraries and test are still compiled by pinned
                # Xcode 27.1. Only the second test process uses the developer
                # tools matched to iOS 27.2, just like our direct simctl tests.
                template = root/'build-system/bazel-rules/rules_apple/apple/testing/default_runner/ios_test_runner.template.sh'
                body = template.read_text()
                anchor = 'test_exit_code=0\ncmd=('
                if body.count(anchor) != 1:
                    raise ValueError('Unexpected upstream XCTest launcher')
                before = '''if [[ "%(device_type)s" = "iPhone 15" && "%(os_version)s" = "27.2" ]]; then
  export DEVELOPER_DIR=/Applications/Xcode_27.2.app/Contents/Developer
  unset XCODE_VERSION_OVERRIDE SDKROOT
fi
'''
                template.write_text(body.replace(anchor, before + anchor))
        code += f'''
ios_test_runner(
    name = "{label}Runner",
    device_type = "{model}",
    os_version = "{version}",
{creator})
ios_ui_test(
    name = "{label}Tests",
    bundle_id = "app.lunelle.codex.uitests",
    minimum_os_version = minimum_os_version,
    env = {{"REUSE_GLOBAL_SIMULATOR": "1"}},
    size = "large",
    timeout = "eternal",
    runner = ":{label}Runner",
    test_host = ":Telegram",
    deps = [":CodexSignInLib"],
    tags = ["manual"],
)
'''
    build.write_text(code)


def save_png(name, raw, dest):
    if name not in NAMES or len(raw) > 24 * 1024 * 1024:
        return False
    with Image.open(BytesIO(raw), formats=['PNG']) as source:
        w, h = source.size
        if w < 300 or h < 500 or w*h > 15_000_000:
            return False
        image = source.convert('RGB')
        if max(ImageStat.Stat(image.crop((w//9, h//6, w*8//9, h*5//6))).stddev) < 4:
            return False
        # Re-encode pixels only. No simulator metadata, paths or attachments.
        image.info.clear()
        image.save(dest/(name+'.png'))
    return True


def collect(logs, directory, uid):
    files = logs/'test.outputs'
    missing = set(NAMES)
    for name in NAMES:
        dest = files/f'codex-{name}.png'
        if dest.is_file() and save_png(name, dest.read_bytes(), directory):
            missing.remove(name)
    if missing and (files/'outputs.zip').is_file():
        with ZipFile(files/'outputs.zip') as archive:
            for name in sorted(missing):
                image = f'codex-{name}.png'
                if image in archive.namelist() and save_png(name, archive.read(image), directory):
                    missing.remove(name)
    # Some Xcode versions propagate the Bazel output variable only to the
    # target application. Read only the named files the test itself wrote.
    if missing:
        sims = Path.home()/'Library/Developer/CoreSimulator/Devices'
        for name in sorted(missing):
            pattern = f'{uid or "*"}/data/Containers/Data/Application/*/Documents/codex-{name}.png'
            for dest in sims.glob(pattern):
                if not dest.is_symlink() and save_png(name, dest.read_bytes(), directory):
                    missing.remove(name)
                    break
    return missing


def run(root):
    if os.environ.get('GITHUB_REF') != 'refs/heads/features/lunelle-codex' or os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted':
        raise SystemExit('Requires a disposable Codex runner')
    if any(key.endswith(('_API_ID', '_API_HASH')) for key in os.environ):
        raise SystemExit('Do not pass environment secrets to the test runner')
    try:
        config = json.loads((root/CONFIG).read_text())
        if config['bundle_id'] != 'app.lunelle.codex' or not checked_pair(config['api_id'], config['api_hash']):
            raise ValueError()
    except (KeyError, OSError, ValueError):
        raise SystemExit('Protected simulator configuration missing') from None
    sdk = subprocess.check_output(['xcrun', '--sdk', 'iphoneos', '--show-sdk-version'], text=True).strip()
    matches = json.loads(subprocess.check_output(['xcrun', 'simctl', 'runtime', 'match', 'list', '-j'], text=True))
    model, version = probe_and_choose(*select(query('devices'), query('runtimes'), query('devicetypes'), sdk, matches))
    plans = {'CodexSignIn': (model, version, None)}
    extra = extra_phone() if model != 'iPhone 15' else None
    try:
        if extra:
            plans['CodexSignInPhone'] = extra
        append_tests(root, plans)
        outcomes = []
        for label, (device, runtime, uid) in plans.items():
            directory = OUT/'iphone15' if uid else OUT
            directory.mkdir()
            if uid:
                boot_phone(uid, runtime, (model, version))
            outcomes.append(exercise(root, label, device, runtime, uid, directory))
        if not all(outcomes):
            raise SystemExit('Incomplete full client sign-in test')
        if extra:
            verify_resigned(root, extra[2], extra[1], OUT/'iphone15')
    finally:
        if extra:
            for action in ('shutdown', 'delete'):
                subprocess.run(['xcrun', 'simctl', action, extra[2]], capture_output=True)


def exercise(root, label, model, version, uid, directory):
    print('Full client simulator:', model, 'iOS', version, flush=True)
    command = [sys.executable, '-u', 'build-system/Make/Make.py',
               '--bazelUserRoot='+os.environ['RUNNER_TEMP']+'/codex-ui', 'test',
               '--xcodeManagedCodesigning', '--configurationPath='+CONFIG, '--target=//Telegram:'+label+'Tests']
    last = None
    failures = set()
    with subprocess.Popen(command, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as proc:
        for raw in proc.stdout:
            note_failure(raw, failures)
            progress = progress_bucket(raw)
            if progress is not None and progress != last:
                print('Build progress', progress, '%', flush=True)
                last = progress
        status = proc.wait()
    logdir = root/'bazel-testlogs/Telegram'/(label+'Tests')
    log = logdir/'test.log'
    lines = log.read_text(errors='replace').splitlines() if log.exists() else []
    passed = any(TEST in line and 'passed' in line.lower() for line in lines)
    checkpoints = [key for key in NAMES if any('CODEX_UI_CAPTURE_'+key in line for line in lines)]
    report = [f'{model} simulator iOS {version}', 'Full configured app, no phone number or code submitted.',
              'Reached: '+', '.join(checkpoints), 'XCTest: '+('PASS' if not status and passed else 'NO PASS')]
    if any('CODEX_CONTACTS_CHOICE_OK' in line for line in lines):
        report.append('First-login contact sync switch starts off, toggles on and off.')
    if any('CODEX_FOREGROUND_OK' in line for line in lines):
        report.append('Phone entry, contact switch and recovery remain usable after Home and a foreground return.')
    if not passed or status:
        # Log only known categories. Never export a command, path or raw line.
        if not lines:
            failures.add('test log absent')
        for phrase, category in (
            ('Unable to find a destination', 'destination unavailable'),
            ('not a valid device', 'invalid destination'),
            ('Failed to boot', 'simulator boot failed'),
            ('Failed to install', 'installation failed'),
            ('Timed out', 'timeout'), ('TIMEOUT', 'timeout'),
            ('Failed to launch', 'launch failed'),
            ('Test Suite', 'XCTest suite started'),
            ('test runner exited', 'runner terminated'),
            ('Testing failed', 'xcodebuild failure'),
        ):
            if any(phrase in line for line in lines):
                failures.add(category)
        report.append('Diagnostic categories: ' + (', '.join(sorted(failures)) or 'unclassified'))
    for line in lines:
        match = re.search(r'CodexSignIn\.swift:(\d{1,4}): error:', line)
        if match:
            report.append('Sign-in test assertion at line '+match[1])
    missing = collect(logdir, directory, uid)
    if missing:
        report.append('Missing images: '+', '.join(sorted(missing)))
    if 'welcome' not in missing:
        with Image.open(directory/'welcome.png') as cover:
            area = cover.resize((100, 180)).crop((15, 20, 85, 84))
            if sum(b > 160 and b-r > 40 and b-g > 45 for r, g, b in area.get_flattened_data()) < 120:
                report.append('Missing violet welcome icon')
                passed = False
    (directory/'result.txt').write_text('\n'.join(report)+'\n')
    print('\n'.join(report))
    return not status and passed and not missing


if __name__ == '__main__':
    run(Path('upstream').resolve())
