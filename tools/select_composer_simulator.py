#!/usr/bin/env python3
"""Select an actually installed iPhone simulator for the upstream composer harness."""
import argparse
import json
import re
import subprocess
from pathlib import Path


def select(data, runtimes, device_types, sdk_version, sdk_matches):
    # The pinned rules_apple simulator_creator.py selects the SDK-mapped
    # runtime on its first matching iteration, even if a different OS was
    # requested. Choose that exact runtime, not the newest available device.
    available = [r for r in runtimes['runtimes'] if r.get('isAvailable', False)
                 and r.get('platform') == 'iOS']
    match = sdk_matches.get(f'iphoneos{sdk_version}', {}).get('chosenRuntimeBuild')
    if not match:
        raise RuntimeError(f'No simctl runtime mapping for iPhoneOS SDK {sdk_version}')
    runtime = next((r for r in available if r.get('buildversion') == match), None)
    if runtime is None:
        runtime = next((r for r in available if r['version'] == sdk_version
                        or r['version'].startswith(sdk_version + '.')), None)
    if runtime is None:
        raise RuntimeError(f'No available SDK-compatible iOS runtime for {sdk_version}')
    version = runtime['version']
    if not re.fullmatch(r'\d+\.\d+(?:\.\d+)?', version):
        raise RuntimeError(f'Unexpected runtime version {version}')
    names = {d['identifier']: d['name'] for d in device_types['devicetypes']}
    # New Xcode images may have a single pre-created device. simctl create
    # also supports older available device types for this installed runtime.
    choices = {name for name in names.values() if name in {"iPhone 15", "iPhone 17"}}
    for device in data['devices'].get(runtime['identifier'], []):
        name = names.get(device.get('deviceTypeIdentifier'), device.get('name', ''))
        if device.get('isAvailable', False) and re.fullmatch(r'iPhone [A-Za-z0-9 ()-]+', name):
            choices.add(name)
    if not choices:
        raise RuntimeError(f'No available iPhone device for {runtime["identifier"]}')
    return sorted(choices, key=lambda n: (n != 'iPhone 15', n != 'iPhone 17', 'Duo' in n, 'Max' in n, n)), version, runtime['identifier']


def query(kind):
    return json.loads(subprocess.check_output(['xcrun', 'simctl', 'list', kind, '-j'], text=True))


def probe_and_choose(names, version, runtime):
    # Try the exact simctl creation command before the expensive Bazel compile.
    # Delete only the newly created probe (never an existing simulator).
    for name in names:
        try:
            probe_id = subprocess.check_output(['xcrun', 'simctl', 'create',
                                                 f'LUNELLE_PROBE_{name}_{version}',
                                                 name, runtime], text=True).strip()
        except subprocess.CalledProcessError:
            continue
        subprocess.check_call(['xcrun', 'simctl', 'delete', probe_id])
        return name, version
    raise RuntimeError(f'No compatible iPhone simulator could be created for {runtime}')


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
    sdk = subprocess.check_output(['xcrun', '--sdk', 'iphoneos', '--show-sdk-version'], text=True).strip()
    matches = json.loads(subprocess.check_output(['xcrun', 'simctl', 'runtime', 'match', 'list', '-j'], text=True))
    choices = select(query('devices'), query('runtimes'), query('devicetypes'), sdk, matches)
    apply(args.source, *probe_and_choose(*choices))
