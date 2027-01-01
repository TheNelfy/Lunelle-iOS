# SPDX-License-Identifier: GPL-2.0-or-later
# Adapted from user-owned Lunelle Codex branch cd199fa6fbd5c721900467a6d3326da182a48928 tools/codex/audit/verify.py, read-only lockfile verification.
"""Compare every Bazel Rust archive to its crate name, version and checksum."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import tomllib

LOCKS = {
    'wallet_engine_crates': ('third-party/wallet-engine/Cargo.Bazel.lock', 'dbc74ea26c9e3687afe25614888af1c555f3741b2b3527aefa706fa847503fd7'),
    'wallet_engine_bindgen_crates': ('third-party/wallet-engine/Bindgen.Cargo.Bazel.lock', '82fbc58a2835eab913bb4e9053a98d56d615be800b7ac0fc8580496f3cdce6cd'),
    'mtproto_engine_crates': ('third-party/mtproto-engine/Cargo.Bazel.lock', '14bad5d7c5df8aad8d2dce10a7aea6da292ec7a75e09033d9cd00e163ee230bc'),
}


def cargo(root):
    packages = {}
    for label, (path, expected) in LOCKS.items():
        data = (root/path).read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError('Unexpected Cargo resolution: ' + path)
        crates = set()
        for dep in tomllib.loads(data.decode())['package']:
            if dep['name'] == 'direct-cargo-bazel-deps':
                continue
            if dep.get('source') != 'registry+https://github.com/rust-lang/crates.io-index':
                raise ValueError('Unexpected Cargo registry')
            if not re.fullmatch(r'[0-9a-f]{64}', dep['checksum']):
                raise ValueError('Missing Cargo checksum')
            crates.add((dep['name'], dep['version'], dep['checksum']))
        packages[label] = crates
    return packages


def bazel(root):
    lock = json.loads((root/'MODULE.bazel.lock').read_bytes())
    extensions = [v['general']['generatedRepoSpecs'] for k, v in lock['moduleExtensions'].items() if 'crate_universe' in k]
    if len(extensions) != 1:
        raise ValueError('Unexpected crate_universe configuration')
    dependencies = defaultdict(set)
    for label, repo in extensions[0].items():
        if label in LOCKS:
            continue
        repo_name = label.split('__', 1)[0]
        data = repo['attributes']
        url, = data['urls']
        match = re.fullmatch(r'https://static\.crates\.io/crates/([a-zA-Z0-9_-]+)/([^/]+)/download', url)
        if not match or repo_name not in LOCKS or 'patches' in data:
            raise ValueError('Unexpected Rust download or local archive patch')
        dependencies[repo_name].add((*match.groups(), data['sha256']))
    return dict(dependencies)


def inventory(root, check_bazel=True):
    expected = cargo(root)
    if check_bazel and bazel(root) != expected:
        raise ValueError('Bazel archive versions or checksums differ from the locked Cargo inputs')
    all_crates = defaultdict(list)
    for source, records in expected.items():
        for item in records:
            all_crates[item].append(source)
    lines = [f'{key}: {len(value)} external crates' for key, value in expected.items()]
    lines.append(f'{len(all_crates)} distinct package versions. All three Cargo files pinned by SHA-256.')
    if check_bazel:
        lines.append('Each Bazel Rust URL and SHA-256 matches its Cargo lockfile.')
        lines.append('Resolved Bazel lock SHA-256 ' + hashlib.sha256((root/'MODULE.bazel.lock').read_bytes()).hexdigest())
    print('\n'.join(lines))
    for (name, version, checksum), labels in sorted(all_crates.items()):
        lines.append(f'{checksum}  {name} {version}  {",".join(sorted(labels))}')
    return '\n'.join(lines) + '\n'


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('root', type=Path)
    cli.add_argument('--before-resolution', action='store_true')
    cli.add_argument('--output', type=Path)
    args = cli.parse_args()
    contents = inventory(args.root, not args.before_resolution)
    if args.output:
        args.output.write_text(contents)
