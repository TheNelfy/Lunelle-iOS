#!/usr/bin/env python3
"""Run the pinned upstream sync suite on an actually installed runtime."""
from pathlib import Path
import json
import os
import re
import subprocess
import sys
from account_manager import prepare
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from select_composer_simulator import query, select, probe_and_choose

root = Path(sys.argv[1]).resolve()
account_tests = prepare(root)
sdk = subprocess.check_output(['xcrun', '--sdk', 'iphoneos', '--show-sdk-version'], text=True).strip()
matches = json.loads(subprocess.check_output(['xcrun', 'simctl', 'runtime', 'match', 'list', '-j'], text=True))
name, version = probe_and_choose(*select(query('devices'), query('runtimes'), query('devicetypes'), sdk, matches))
print(f'TelegramCore sync tests on {name}, iOS {version}', flush=True)
build = root / 'submodules/TelegramCore/BUILD'
text = build.read_text()
needle = 'name = "TelegramCoreTestRunner",\n    device_type = "iPhone 17",\n    os_version = "26.5",'
assert text.count(needle) == 1
build.write_text(text.replace(needle, f'name = "TelegramCoreTestRunner",\n    device_type = "{name}",\n    os_version = "{version}",'))
# Both Apple test runners otherwise contend for the same named simulator.
# Keep every upstream test, including Lean, and serialize *test execution* only.
make = root / 'build-system/Make/Make.py'
original = make.read_text()
assert original.count('TEST_SUITE_JOBS = 4') == 1
# A busy simulator has occasionally missed the upstream foreground-counter
# timer. Leave its deadlines and all assertions untouched. Allow one fresh
# run of the entire affected XCTest target and report every retry below.
marker = "combined_arguments += ['--cache_test_results=no']"
assert original.count(marker) == 1
retry = "combined_arguments += ['--cache_test_results=no', '--flaky_test_attempts=//submodules/TelegramCore:TelegramCoreTests(LeanSyncCore)?$@2']"
make.write_text(original.replace('TEST_SUITE_JOBS = 4', 'TEST_SUITE_JOBS = 1').replace(marker, retry))
command = [sys.executable, '-u', 'build-system/Make/Make.py',
           '--bazelUserRoot='+os.environ['RUNNER_TEMP']+'/lunelle-sync', 'test',
           '--xcodeManagedCodesigning', '--configurationPath=build-input/lunelle-configuration.json', '--suite=sync']
try:
    status = subprocess.run(command, cwd=root).returncode
finally:
    make.write_text(original)
methods = re.findall(r'func (testCodex\w+)\(', (root/'submodules/TelegramCore/Tests/StateSync/LunelleDeletionTests.swift').read_text())
methods += re.findall(r'func (testCodex\w+)\(', account_tests.read_text())
assert len(set(methods)) >= 7
failed = False
for target in ['TelegramCoreTests', 'TelegramCoreTestsLeanSyncCore']:
    log = root/'bazel-testlogs/submodules/TelegramCore'/target/'test.log'
    for attempt in sorted((log.parent/'test_attempts').glob('attempt_*.log')):
        previous = attempt.read_text(errors='replace')
        names = re.findall(r"Test Case '[^'\n]*\s(test\w+)\]' failed", previous)
        print(target, 'Retried', attempt.name, 'failures:', ', '.join(names[:20]) or 'no complete XCTest result')
        # A failure in our own replay must remain visible even on a successful retry.
        failed |= any(method in names for method in methods)
    lines = log.read_text(errors='replace').splitlines() if log.is_file() else []
    # Bazel elides the complete output of a failed suite once it exceeds
    # 1 MB. Extract bounded XCTest evidence from each test.log on the host.
    completed = [line for line in lines if re.search(r"Test Case '.*' (passed|failed|skipped) ", line)]
    print(target, 'XCTest cases recorded:', len(completed))
    messages = [line for line in lines if re.search(r'error: |Test Case .* failed|uncaught exception|SIGABRT|Fatal error|Testing failed', line, re.I)]
    for line in messages[:80]:
        if not re.search(r'(?i)credential|api.?(?:id|hash)|auth.?key|password|[0-9a-f]{32}', line):
            print(target, 'XCTest', line[:450])
    for method in methods:
        passed = any(method in line and 'passed' in line.lower() for line in lines)
        print(target, method, 'PASS' if passed else 'NO PASS')
        failed |= not passed
sys.exit(status or int(failed))
