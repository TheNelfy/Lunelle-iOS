#!/usr/bin/env python3
"""Select an actually installed iPhone simulator for the upstream composer harness."""
import argparse
import json
import re
import subprocess
from pathlib import Path


def select(data, runtimes, device_types):
    runtime_versions = {r['identifier']: r['version'] for r in runtimes['runtimes'] if r.get('isAvailable', False) and r['identifier'].startswith('com.apple.CoreSimulator.SimRuntime.iOS-')}
    names = {d['identifier']: d['name'] for d in device_types['devicetypes']}
    choices = set()
    for runtime, devices in data['devices'].items():
        if runtime not in runtime_versions:
            continue
        version = runtime_versions[runtime]
        if not re.fullmatch(r'\d+\.\d+(?:\.\d+)?', version):
            continue
        for device in devices:
            name = names.get(device.get('deviceTypeIdentifier'), device.get('name', ''))
            if device.get('isAvailable', False) and re.fullmatch(r'iPhone [A-Za-z0-9 ()-]+', name):
                choices.add((name, version))
    if not choices:
        raise RuntimeError('No available iPhone iOS simulator on this runner')
    return max(choices, key=lambda c: (c == ('iPhone 17', '26.5'), tuple(map(int, c[1].split('.'))), c[0] == 'iPhone 17', c[0]))


def query(kind):
    return json.loads(subprocess.check_output(['xcrun', 'simctl', 'list', kind, '-j'], text=True))


def apply(root, name, version):
    file = root / 'Tests/ComposerHarness/BUILD'
    code = file.read_text()
    anchor = '    name = "HarnessTestRunner",\n    pre_action = ":UninstallHarnessFromTestSims",\n    device_type = "iPhone 17",\n    os_version = "26.5",'
    marker = '"HARNESS_TEST_SIMULATOR": "BAZEL_TEST_iPhone 17_26.5",'
    # Only the actual target under test, not the unrelated full/hostless suites.
    if code.count(anchor) != 1:
        raise RuntimeError('Unexpected pinned harness runner block')
    begin = code.index('    name = "ComposerHarnessTests",')
    end = code.index('\n)', begin)
    target = code[begin:end]
    if target.count(marker) != 1:
        raise RuntimeError('Unexpected pinned ComposerHarnessTests simulator name')
    code = code[:begin] + target.replace(marker, f'"HARNESS_TEST_SIMULATOR": "BAZEL_TEST_{name}_{version}",') + code[end:]
    code = code.replace(anchor, f'    name = "HarnessTestRunner",\n    pre_action = ":UninstallHarnessFromTestSims",\n    device_type = "{name}",\n    os_version = "{version}",')
    file.write_text(code)
    print(f'Composer harness simulator: {name}, iOS {version}')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('source', type=Path)
    args = p.parse_args()
    apply(args.source, *select(query('devices'), query('runtimes'), query('devicetypes')))
