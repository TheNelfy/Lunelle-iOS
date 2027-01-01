"""Inventory exact source gitlinks and validate the final device's dynamic links."""
import argparse
import hashlib
from pathlib import Path
import plistlib
import re
import subprocess
import tempfile
import zipfile

def output(*args):
    return subprocess.check_output(args, text=True, stderr=subprocess.PIPE)

def sources(root, dest):
    status = output('git', '-C', root, 'submodule', 'status', '--recursive').splitlines()
    links = []
    for line in status:
        match = re.fullmatch(r' ([0-9a-f]{40}) (.+?)(?: \([^)]+\))?', line)
        if not match:
            raise SystemExit('Uninitialized or mismatched Telegram submodule.')
        links.append(match.group(1)+'  '+match.group(2))
    if not links:
        raise SystemExit('No gitlinks checked')
    evidence = ['Telegram-iOS '+output('git', '-C', root, 'rev-parse', 'HEAD').strip(), *sorted(links)]
    evidence.append('Pre-Bazel build inputs (resolved archive hashes in crates.txt)')
    for filename in ['versions.json', 'MODULE.bazel', 'MODULE.bazel.lock', 'third-party/opus/opus-1.6.1.tar.gz',
                     'third-party/wallet-engine/Cargo.Bazel.lock', 'third-party/wallet-engine/Bindgen.Cargo.Bazel.lock',
                     'third-party/mtproto-engine/Cargo.Bazel.lock']:
        if (root/filename).is_file():
            evidence.append(hashlib.sha256((root/filename).read_bytes()).hexdigest()+'  '+filename)
    dest.write_text('\n'.join(evidence)+'\n')
    print('All recursive submodules match the pinned gitlinks:', len(links))

def package(ipa, dest):
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(['ditto', '-x', '-k', ipa, tmp], check=True, capture_output=True)
        app, = (Path(tmp)/'Payload').glob('*.app')
        info = plistlib.loads((app/'Info.plist').read_bytes())
        main = app / info['CFBundleExecutable']
        groups = 'com.apple.security.application-groups'
        ent = plistlib.loads(subprocess.check_output(['codesign', '-d', '--entitlements', ':-', app], stderr=subprocess.PIPE))
        if ent.get(groups) != ['group.app.lunelle.codex']:
            raise SystemExit('Missing or ambiguous signed App Group')
        output('codesign', '--verify', '--strict', app)
        audit = [f"{groups} = group.app.lunelle.codex"]
        for item in app.rglob('*'):
            if item.is_symlink() and app.resolve() not in item.resolve().parents:
                raise SystemExit('Bundle symlink leaves app')
        binaries = [main]
        for item in (app/'Frameworks').glob('*'):
            if item.suffix == '.framework':
                fw = plistlib.loads((item/'Info.plist').read_bytes())
                exe = item / fw['CFBundleExecutable']
                if not exe.is_file() or exe.parent != item:
                    raise SystemExit('Invalid embedded framework')
                binaries.append(exe)
            elif item.suffix == '.dylib':
                binaries.append(item)
        for binary in binaries:
            if output('xcrun', 'lipo', '-archs', binary).strip() != 'arm64':
                raise SystemExit('Non-ARM64 embedded code')
            commands = output('xcrun', 'otool', '-l', binary)
            if binary == main and not re.search(r'\bplatform\s+(?:2|IOS|iOS)\b', commands):
                raise SystemExit('Not a device Mach-O')
            audit.append('\n'+str(binary.relative_to(app))+' [arm64]')
            for line in output('xcrun', 'otool', '-L', binary).splitlines()[1:]:
                dep = line.strip().split(' (compatibility version')[0]
                if dep.startswith(('/usr/lib/', '/System/Library/Frameworks/')) and '..' not in dep.split('/'):
                    pass
                elif re.fullmatch(r'@rpath/libswift[A-Za-z0-9_]+\.dylib', dep):
                    # System Swift runtime ships with iOS 15+.
                    pass
                elif dep.startswith(('@rpath/', '@executable_path/', '@loader_path/')):
                    prefix, path = dep.split('/', 1)
                    base = {'@rpath': app/'Frameworks', '@executable_path': app, '@loader_path': binary.parent}[prefix]
                    if (base/path).resolve() not in {p.resolve() for p in binaries}:
                        raise SystemExit('Unresolved embedded dependency: '+Path(path).name[:80])
                else:
                    raise SystemExit('Unexpected library origin: '+Path(dep).name[:80])
                audit.append('  '+dep)
        dest.write_text('\n'.join(audit)+'\n')
        print('Verified device architecture, exact signed App Group and dynamic links for', len(binaries), 'Mach-O binaries.')

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('stage', choices=['sources', 'package'])
    p.add_argument('input', type=Path)
    p.add_argument('output', type=Path)
    options = p.parse_args()
    (sources if options.stage == 'sources' else package)(options.input, options.output)
