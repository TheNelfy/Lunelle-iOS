"""Choose an available iPhone, including device types not pre-created by CI."""
import json
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from select_composer_simulator import query, select


def targets():
    sdk = subprocess.check_output(['xcrun', '--sdk', 'iphoneos', '--show-sdk-version'], text=True).strip()
    matches = json.loads(subprocess.check_output(['xcrun', 'simctl', 'runtime', 'match', 'list', '-j'], text=True))
    runtimes = query('runtimes')
    types = query('devicetypes')
    names, version, runtime = select(query('devices'), runtimes, types, sdk, matches)
    return ordered_targets(runtimes, types, names, runtime)


def ordered_targets(runtimes, types, names, mapped):
    # Direct simctl launches (unlike Bazel's SDK-mapped XCTest runner) can
    # use a different installed runtime. 27.1 is Duo-only on some images.
    available = {row['name'] for row in types['devicetypes'] if re.fullmatch(r'iPhone [A-Za-z0-9 ()-]+', row['name'])}
    preferred = ['iPhone 15', 'iPhone 15 Pro', 'iPhone 16', 'iPhone 17', 'iPhone 18 Pro', 'iPhone 17 Pro', 'iPhone 16 Pro']
    versions = ['27.3.1', '27.3', '27.2', '27.0', '27.1']
    options = []
    for record in runtimes['runtimes']:
        runtime, version = record['identifier'], record['version']
        if not record.get('isAvailable') or record.get('platform') != 'iOS':
            continue
        if version not in versions and runtime != mapped:
            continue
        supported = {d.get('name') for d in record.get('supportedDeviceTypes', []) if isinstance(d, dict)}
        candidates = preferred + names + sorted(available.intersection(supported))
        for index, name in enumerate(dict.fromkeys(candidates)):
            if name not in available:
                continue
            rank = (name != 'iPhone 15', 'Duo' in name, versions.index(version) if version in versions else 10,
                    index, bool(supported) and name not in supported, runtime != mapped)
            options.append((rank, (name, version, runtime)))
    return [target for _, target in sorted(options)]


def create(title):
    for name, version, runtime in targets():
        print('Trying', name, 'iOS', version, file=sys.stderr, flush=True)
        try:
            uid = subprocess.check_output(['xcrun', 'simctl', 'create', title, name, runtime], text=True).strip()
        except subprocess.CalledProcessError:
            continue
        if not re.fullmatch(r'[A-Fa-f0-9-]{36}', uid):
            raise RuntimeError('Unexpected simulator identifier')
        return uid, name, version
    raise RuntimeError('No compatible simulator available')


if __name__ == '__main__':
    out = Path(sys.argv[1])
    uid, model, version = create('Lunelle-Codex-Renderer')
    (out/'device.txt').write_text(f'{model} simulator iOS {version}. Standalone native UIKit components, synthetic data, no login.\n')
    print(uid)
