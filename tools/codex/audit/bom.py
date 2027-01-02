"""Write two offline CycloneDX inventories for a verified Lunelle Codex build.

Separate the files actually present in the IPA from upstream sources, tools
and Cargo resolution. Never infer static linkage from a lockfile.
"""
import argparse
import hashlib
import json
from pathlib import Path
import plistlib
import re
import subprocess
import tomllib
from urllib.parse import quote
import zipfile

import native
import receipt
import verify
from receipt import check


def hashes(value):
    check(re.fullmatch('[a-f0-9]{64}', value), 'Invalid SHA-256')
    return [{'alg': 'SHA-256', 'content': value}]


def document(phase, subject, components, edges):
    ids = {c['bom-ref'] for c in [subject, *components]}
    check(len(ids) == len(components) + 1, 'Duplicate component')
    for source, targets in edges.items():
        check(source in ids and targets <= ids and source not in targets, 'Invalid dependency edge')
    return {
        'bomFormat': 'CycloneDX', 'specVersion': '1.6', 'version': 1,
        'metadata': {'lifecycles': [{'phase': phase}], 'component': subject},
        'components': components,
        'dependencies': [{'ref': key, 'dependsOn': sorted(edges[key])} for key in sorted(edges)],
        'compositions': [{'aggregate': 'incomplete', 'assemblies': [subject['bom-ref']]}],
    }


def binaries(ipa):
    components, platform = [], set()
    edges = {'ipa': {'Telegram'}}
    with zipfile.ZipFile(ipa) as archive:
        info = plistlib.loads(archive.read(receipt.PREFIX + 'Info.plist'))
        subject = {'type': 'application', 'bom-ref': 'ipa', 'name': info['CFBundleDisplayName'],
                   'version': info['CFBundleShortVersionString'] + '+' + str(info['CFBundleVersion']),
                   'hashes': hashes(receipt.sha256(ipa)),
                   'description': 'Original arm64 IPA. Mach-O files and direct load commands only.'}
        for path in receipt.BINARIES:
            data = archive.read(receipt.PREFIX + path)
            _, links = receipt.binary(data, path == 'Telegram')
            components.append({'type': 'file', 'bom-ref': path, 'name': receipt.PREFIX + path,
                               'hashes': hashes(hashlib.sha256(data).hexdigest())})
            targets = edges[path] = set()
            for link in links:
                if link.startswith('@rpath/'):
                    target = 'Frameworks/' + link.removeprefix('@rpath/')
                    if target != path:  # Skip the framework's own LC_ID_DYLIB.
                        targets.add(target)
                else:
                    platform.add(link)
                    targets.add(link)
    for path in sorted(platform):
        components.append({'type': 'library', 'bom-ref': path, 'name': path,
                           'description': 'Provided by the operating system. Not bundled in the IPA.'})
    print(len(receipt.BINARIES), 'device files,', len(platform), 'distinct iOS library paths')
    return document('post-build', subject, components, edges)


def rust(root, components, edges):
    # A name without a version is unique within its own Cargo.lock only.
    # Keep one node per crate/version, with the union of each lock's edges.
    known = {}
    for label, (path, checksum) in verify.LOCKS.items():
        raw = (root / path).read_bytes()
        check(hashlib.sha256(raw).hexdigest() == checksum, 'Cargo resolution changed')
        packages = tomllib.loads(raw.decode())['package']
        components.append({'type': 'file', 'bom-ref': label, 'name': path, 'hashes': hashes(checksum)})
        refs = {}
        for item in packages:
            name, version = item['name'], item['version']
            if name == 'direct-cargo-bazel-deps':
                ref = label
            else:
                ref = f'pkg:cargo/{quote(name, safe="")}@{quote(version, safe="")}'
                digest = item['checksum']
                if ref not in known:
                    components.append({'type': 'library', 'bom-ref': ref, 'purl': ref, 'name': name,
                                       'version': version, 'hashes': hashes(digest)})
                    known[ref] = digest
                check(known[ref] == digest, 'Conflicting crate checksums')
            refs[(name, version)] = ref
        check(len(refs) == len(packages) and label in refs.values(), 'Missing or duplicate Cargo root')
        for item in packages:
            key = refs[item['name'], item['version']]
            targets = edges.setdefault(key, set())
            for token in item.get('dependencies', []):
                name, *version = token.split()
                matches = [ref for (n, v), ref in refs.items() if n == name and (not version or [v] == version)]
                check(len(matches) == 1, 'Ambiguous Cargo dependency')
                targets.add(matches[0])
    print(len(known), 'pinned crate versions,', sum(map(len, edges.values())), 'distinct Cargo edges')


def inputs(root, evidence):
    subject = {'type': 'application', 'bom-ref': 'sources', 'name': 'Lunelle Codex build inputs',
               'version': (evidence / 'lunelle-commit.txt').read_text().strip(),
               'description': 'Partial source inventory. Build-time inputs may be absent from the IPA.'}
    components, edges = [], {}
    rust(root, components, edges)
    check(subprocess.check_output(['git', '-C', root, 'rev-parse', 'HEAD'], text=True).strip() == receipt.OFFICIAL,
          'Unexpected Telegram-iOS revision')
    listing = subprocess.check_output(['git', '-C', root, 'ls-tree', '-r', 'HEAD'], text=True)
    links = sorted(re.findall(r'^160000 commit ([a-f0-9]{40})\t(.+)$', listing, re.M))
    expected = (evidence / 'sources.txt').read_text().splitlines()[1:15]
    check([sha + '  ' + path for sha, path in links] == expected, 'Unexpected Telegram gitlinks')
    components.append({'type': 'application', 'bom-ref': 'upstream', 'name': 'Telegram-iOS',
                       'version': receipt.OFFICIAL})
    edges['sources'] = {'upstream', *verify.LOCKS}
    edges['upstream'] = set()
    for sha, path in links:
        ref = 'git:' + path
        edges['upstream'].add(ref)
        components.append({'type': 'library', 'bom-ref': ref, 'name': path, 'version': sha})
    report = (evidence / 'native.txt').read_text()
    for name, sha, url in re.findall(r'^(\S+)  ([a-f0-9]{64})  (https://github\.com/\S+)$', report, re.M):
        edges['sources'].add('archive:' + name)
        components.append({'type': 'file', 'bom-ref': 'archive:' + name, 'name': name, 'hashes': hashes(sha),
                           'description': 'Declared Bazel download. Actual use depends on the target.',
                           'externalReferences': [{'type': 'distribution', 'url': url}]})
    for path, digest in [(native.DECODER, native.PATCHED), ('third-party/opus/opus-1.6.1.tar.gz', native.OPUS),
                         ('MODULE.bazel', native.MODULE)]:
        edges['sources'].add(path)
        components.append({'type': 'file', 'bom-ref': path, 'name': path, 'hashes': hashes(digest)})
    print(len(links), 'verified submodule commits and', len(components), 'build inventory entries')
    return document('build', subject, components, edges)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ipa', type=Path)
    parser.add_argument('evidence', type=Path)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--overlay', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    receipt.validate(args.ipa, args.evidence, args.sha256, args.overlay)
    results = {'device': binaries(args.ipa), 'inputs': inputs(args.overlay, args.evidence)}
    args.output.mkdir(parents=True, exist_ok=True)
    for name, data in results.items():
        with (args.output / (name + '.cdx.json')).open('x') as out:
            json.dump(data, out, indent=2)
            out.write('\n')
