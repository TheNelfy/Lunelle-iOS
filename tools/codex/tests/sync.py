#!/usr/bin/env python3
"""Run the pinned upstream sync suite on an actually installed runtime."""
from pathlib import Path
import json
import os
import re
import subprocess
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from select_composer_simulator import query, select, probe_and_choose

root = Path(sys.argv[1]).resolve()
sdk = subprocess.check_output(['xcrun', '--sdk', 'iphoneos', '--show-sdk-version'], text=True).strip()
matches = json.loads(subprocess.check_output(['xcrun', 'simctl', 'runtime', 'match', 'list', '-j'], text=True))
name, version = probe_and_choose(*select(query('devices'), query('runtimes'), query('devicetypes'), sdk, matches))
print(f'TelegramCore sync tests on {name}, iOS {version}', flush=True)
build = root / 'submodules/TelegramCore/BUILD'
text = build.read_text()
needle = 'name = "TelegramCoreTestRunner",\n    device_type = "iPhone 17",\n    os_version = "26.5",'
assert text.count(needle) == 1
build.write_text(text.replace(needle, f'name = "TelegramCoreTestRunner",\n    device_type = "{name}",\n    os_version = "{version}",'))
command = [sys.executable, '-u', 'build-system/Make/Make.py',
           '--bazelUserRoot='+os.environ['RUNNER_TEMP']+'/lunelle-sync', 'test',
           '--xcodeManagedCodesigning', '--configurationPath=build-input/lunelle-configuration.json', '--suite=sync']
status = subprocess.run(command, cwd=root).returncode
methods = re.findall(r'func (testCodex\w+)\(', (root/'submodules/TelegramCore/Tests/StateSync/LunelleDeletionTests.swift').read_text())
assert len(methods) >= 4
failed = False
for target in ['TelegramCoreTests', 'TelegramCoreTestsLeanSyncCore']:
    log = root/'bazel-testlogs/submodules/TelegramCore'/target/'test.log'
    lines = log.read_text(errors='replace').splitlines() if log.is_file() else []
    for method in methods:
        passed = any(method in line and 'passed' in line.lower() for line in lines)
        print(target, method, 'PASS' if passed else 'NO PASS')
        failed |= not passed
sys.exit(status or int(failed))
