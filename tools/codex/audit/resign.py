"""Try two offline re-signs on temporary copies using a throwaway certificate.

No Apple login, existing identity, real provisioning profile, timestamp server
or network service is used. The output is a test result, never a modified IPA.
"""
import argparse
from pathlib import Path
import plistlib
import subprocess
import tempfile
import zipfile

from receipt import BUNDLE, GROUPS, PREFIX, BINARIES, binary, check, files, sha256


TEAM = 'A1B2C3D4E5'


def resign(archive, tool, include_group):
    def run(*args):
        # No inherited user config and no certificate data in diagnostics.
        result = subprocess.run([tool, '-C', '/dev/null', *args], capture_output=True, stdin=subprocess.DEVNULL)
        check(result.returncode == 0, f'rcodesign {args[0]} failed (exit {result.returncode})')

    with tempfile.TemporaryDirectory(prefix='lunelle-test-') as folder:
        root = Path(folder)
        app = root / PREFIX
        archive.extractall(root)
        for binary_path in BINARIES:
            (app/binary_path).chmod(0o755)
        info_path = app / 'Info.plist'
        info = plistlib.loads(info_path.read_bytes())
        check(info['CFBundleIdentifier'] == BUNDLE, 'Expected unmodified Codex bundle')
        original, _ = binary((app/'Telegram').read_bytes(), True)
        check(original == (BUNDLE, {GROUPS: ['group.' + BUNDLE]}), 'Expected original group')
        renamed = BUNDLE + '.' + TEAM
        info['CFBundleIdentifier'] = renamed
        rights = {
            'application-identifier': TEAM + '.' + renamed,
            'com.apple.developer.team-identifier': TEAM,
            'keychain-access-groups': [TEAM + '.' + renamed]
        }
        if include_group:
            info['ALTAppGroups'] = rights[GROUPS] = ['group.' + renamed]
        else:
            info.pop('ALTAppGroups', None)
        info_path.write_bytes(plistlib.dumps(info, fmt=plistlib.FMT_BINARY))
        entitlements = root / 'entitlements.plist'
        entitlements.write_bytes(plistlib.dumps(rights))
        identity = root / 'ephemeral.pem'
        run('generate-self-signed-certificate', '--person-name', 'Local QA Test', '--validity-days', '1',
            '--team-id', TEAM, '--pem-unified-file', identity)
        run('sign', '--timestamp-url', 'none', '--pem-file', identity, '-e', entitlements, app)
        identity.unlink()
        for path in BINARIES:
            item = app / path
            run('verify', item)
            signature, _ = binary(item.read_bytes(), path == 'Telegram')
            check(signature is not None, 'Unsigned code after re-signing')
            if path == 'Telegram':
                check(signature == (renamed, rights), 'Entitlements or signed identifier changed')
            else:
                check(not signature[1], 'Framework inherited app entitlements')
            check((item.parent/'_CodeSignature/CodeResources').is_file(), 'Missing resource envelope')
        mode = 'team-suffixed ALTAppGroups' if include_group else 'no group entitlement'
        print(f'OK {mode}, app and {len(BINARIES) - 1} nested frameworks re-signed and verified')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('ipa', type=Path)
    cli.add_argument('--rcodesign', type=Path, required=True)
    cli.add_argument('--sha256', required=True)
    args = cli.parse_args()
    digest = args.sha256.removeprefix('sha256:')
    check(sha256(args.ipa) == digest, 'Unexpected source IPA')
    tool = args.rcodesign.resolve(strict=True)
    version = subprocess.check_output([tool, '-C', '/dev/null', '--version'], text=True).strip()
    check(version == 'apple-codesign 0.29.0', 'Check the signing tool version before use')
    print(version, 'local self-signed certificate, no Apple trust or device installation tested')
    with zipfile.ZipFile(args.ipa) as archive:
        files(archive)
        for include_group in [True, False]:
            resign(archive, tool, include_group)
    check(sha256(args.ipa) == digest, 'Source archive unexpectedly changed')
    print('Original IPA unchanged, SHA-256', digest)


if __name__ == '__main__':
    main()
