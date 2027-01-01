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
    selected = next(r for r in runtimes['runtimes'] if r['identifier'] == runtime)
    available = {row['name'] for row in types['devicetypes'] if row['name'].startswith('iPhone ')}
    supported = {d.get('name') for d in selected.get('supportedDeviceTypes', []) if isinstance(d, dict)}
    choices = sorted(available.intersection(supported))
    if choices:
        print('Runtime device types:', ', '.join(choices), file=sys.stderr)
    preferred = ['iPhone 15', 'iPhone 17', 'iPhone 18 Pro', 'iPhone 16', 'iPhone 17 Pro', 'iPhone 16 Pro', 'iPhone 15 Pro']
    candidates = [n for n in preferred if n in available] + names + choices
    candidates = [name for name in dict.fromkeys(candidates) if re.fullmatch(r'iPhone [A-Za-z0-9 ()-]+', name)]
    return sorted(candidates, key=lambda name: 'Duo' in name), version, runtime


def create(title):
    names, version, runtime = targets()
    for name in names:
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
