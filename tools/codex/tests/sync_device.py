"""Run Telegram's two sync targets serially on one already booted phone."""
from contextlib import contextmanager
import os
from pathlib import Path
import re
import subprocess

from devices import create


def launcher(source, model, version, uid, developer):
    """Use rules_apple's explicit destination path, never its default Duo."""
    if not re.fullmatch(r'[a-zA-Z0-9 ()-]+', model) or not re.fullmatch(r'[0-9.]+', version):
        raise ValueError('Unexpected device type or version')
    if not re.fullmatch(r'[0-9a-fA-F-]{36}', uid):
        raise ValueError('Unexpected simulator id')
    marker = 'target_flags=()\nif [[ -n "${REUSE_GLOBAL_SIMULATOR:-}" ]]'
    assert source.count(marker) == 1 and 'elif [[ -n "$device_id" ]]' in source
    before = f'''if [[ "%(device_type)s" = "{model}" && "%(os_version)s" = "{version}" ]]; then
  device_id="{uid}"
  platform=ios_simulator
'''
    if developer:
        before += f'  export DEVELOPER_DIR="/Applications/Xcode_{version}.app/Contents/Developer"\n'
        before += '  unset XCODE_VERSION_OVERRIDE SDKROOT\n'
    return source.replace(marker, before + 'fi\n' + marker)


def test_targets(text, model, version):
    original = 'name = "TelegramCoreTestRunner",\n    device_type = "iPhone 17",\n    os_version = "26.5",'
    assert text.count(original) == 1
    text = text.replace(original, f'name = "TelegramCoreTestRunner",\n    device_type = "{model}",\n    os_version = "{version}",')
    # local_test_jobs limits concurrent tests, not concurrent compiler actions.
    # Run both iOS suites after the CPU-intensive native and Lean builds.
    for name in ('TelegramCoreTests', 'TelegramCoreTestsLeanSyncCore'):
        marker = f'ios_unit_test(\n    name = "{name}",'
        assert text.count(marker) == 1
        text = text.replace(marker, marker + '\n    tags = ["exclusive"],')
    return text


@contextmanager
def phone(root):
    if os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted':
        raise RuntimeError('A disposable simulator is required')
    build = root / 'submodules/TelegramCore/BUILD'
    template = root / 'build-system/bazel-rules/rules_apple/apple/testing/default_runner/ios_test_runner.template.sh'
    original_target, original_runner = build.read_text(), template.read_text()
    # Test fixture only. Enqueue a serial barrier before each timed wait,
    # otherwise a loaded host can spend the entire sleep waiting to even
    # schedule the preceding operation. Preserve all delays and assertions.
    counters = root / 'submodules/TelegramCore/Tests/StateSync/MessageCounterScreensTests.swift'
    original_counters = counters.read_text()
    wait = '    private func wait(_ seconds: Double) {\n        Thread.sleep(forTimeInterval: seconds)'
    assert original_counters.count(wait) == 1
    uid, model, version = create('Lunelle-Codex-Sync')
    developer = Path(f'/Applications/Xcode_{version}.app/Contents/Developer')
    env = os.environ.copy()
    if developer.is_dir():
        env['DEVELOPER_DIR'] = str(developer)
    try:
        # Keep pinned Xcode 27.1 for compilation. Only CoreSimulator and its
        # XCTest process use the developer tools paired to the selected phone.
        template.write_text(launcher(original_runner, model, version, uid, developer.is_dir()))
        build.write_text(test_targets(original_target, model, version))
        counters.write_text(original_counters.replace(wait, wait.replace('Thread.sleep', 'self.queue.sync {}\n        Thread.sleep')))
        print('MessageCounterScreensTests: drain prior queue work before starting each timer wait', flush=True)
        subprocess.run(['xcrun', 'simctl', 'bootstatus', uid, '-b'], env=env, check=True,
                       timeout=1500, stdout=subprocess.DEVNULL)
        print(f'TelegramCore sync tests on {model}, iOS {version}, prebooted and exclusive', flush=True)
        yield
    finally:
        counters.write_text(original_counters)
        build.write_text(original_target)
        template.write_text(original_runner)
        for action in ('shutdown', 'delete'):
            subprocess.run(['xcrun', 'simctl', action, uid], env=env, capture_output=True, timeout=180)
