#!/usr/bin/env python3
"""Package a compiled Lunelle IPA with its own App Group for legitimate re-signing.
No certificate, credentials, provisioning profile, or external network required.
"""
import argparse
import plistlib
import subprocess
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

BUNDLE = 'app.lunelle.messenger'
APP_GROUP = 'group.' + BUNDLE
ENTITLEMENT = 'com.apple.security.application-groups'


def requested_entitlements(original):
    if not isinstance(original, dict):
        raise ValueError('Unsupported entitlement format')
    groups = original.get(ENTITLEMENT, [])
    if groups not in ([], [APP_GROUP]):
        raise ValueError('Unexpected application group: review manually')
    result = dict(original)
    result[ENTITLEMENT] = [APP_GROUP]
    return result


def inspect_zip(path):
    with zipfile.ZipFile(path) as archive:
        seen = set()
        for info in archive.infolist():
            name = info.filename
            if name in seen or name.startswith('/') or '..' in PurePosixPath(name).parts:
                raise ValueError('Invalid ZIP layout')
            seen.add(name)
        if archive.testzip() is not None:
            raise ValueError('IPA archive integrity failed')
        roots = [n for n in seen if n.startswith('Payload/') and n.endswith('.app/Info.plist') and n.count('/') == 2]
        if len(roots) != 1:
            raise ValueError('Expected one application')
        info = plistlib.loads(archive.read(roots[0]))
        if info.get('CFBundleIdentifier') != BUNDLE:
            raise ValueError('Wrong bundle ID')
        if any(n.endswith('/embedded.mobileprovision') for n in seen):
            raise ValueError('Unexpected embedded provisioning profile')
        return roots[0].rsplit('/', 1)[0]


def run(input_ipa, output_ipa):
    root = inspect_zip(input_ipa)
    if output_ipa.exists() or input_ipa == output_ipa:
        raise ValueError('Output must be a new path')
    with tempfile.TemporaryDirectory(prefix='lunelle-packaging-') as tmp:
        tmp = Path(tmp)
        subprocess.run(['ditto', '-x', '-k', str(input_ipa), str(tmp)], check=True, capture_output=True)
        app = tmp / root
        current = subprocess.run(['codesign', '-d', '--entitlements', ':-', str(app)], capture_output=True)
        old = plistlib.loads(current.stdout) if current.stdout else {}
        required = requested_entitlements(old)
        if current.returncode != 0 or old != required:
            ent = tmp / 'lunelle.entitlements'
            ent.write_bytes(plistlib.dumps(required))
            subprocess.run(['codesign', '--force', '--sign', '-', '--timestamp=none', '--entitlements', str(ent), str(app)], check=True, capture_output=True)
        subprocess.run(['codesign', '--verify', '--strict', str(app)], check=True, capture_output=True)
        final = subprocess.run(['codesign', '-d', '--entitlements', ':-', str(app)], check=True, capture_output=True)
        if plistlib.loads(final.stdout) != required:
            raise ValueError('Entitlement readback failed')
        subprocess.run(['ditto', '-c', '-k', '--keepParent', str(tmp / 'Payload'), str(output_ipa)], check=True, capture_output=True)
    if inspect_zip(output_ipa) != root:
        raise ValueError('Repackaged application mismatch')
    print('Verified re-signable IPA and exact Lunelle App Group; personal development signing still required.')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('input', type=Path)
    p.add_argument('output', type=Path)
    args = p.parse_args()
    try:
        run(args.input.resolve(), args.output.resolve())
    except (ValueError, OSError, subprocess.CalledProcessError, zipfile.BadZipFile, plistlib.InvalidFileException) as err:
        raise SystemExit('AltStore package preparation failed; no private data emitted.') from None
