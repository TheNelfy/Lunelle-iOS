"""Verify isolation on a fresh CoreSimulator using two synthetic signing identities."""
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import time


def build(source, destination):
    # Only the temporary marker and group checks are included. No account
    # service query or session data is needed to exercise the scope check.
    code = source.read_text()
    start = '        let marker: [String: Any] = ['
    end = '        self.query = ['
    assert code.count(start) == code.count(end) == 1
    marker = code[code.index(start):code.index(end)]
    assert 'SecItemAdd(' in marker and 'SecItemDelete(' in marker and '.codex.scope' in marker
    assert 'account-backup' not in marker and 'SecItemCopyMatching' not in marker
    template = Path(__file__).with_name('KeychainScope.swift').read_text()
    assert template.count('        // INSERT_INSTALLATION_MARKER') == 1
    with destination.open('x') as out:
        out.write(template.replace('        // INSERT_INSTALLATION_MARKER', marker.rstrip()))


def check(uid, original, out):
    if os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted' or not re.fullmatch('[A-Fa-f0-9-]{36}', uid):
        raise RuntimeError('Disposable simulator required')

    def run(*args):
        return subprocess.check_output(args, stderr=subprocess.PIPE)

    def sim(*args):
        return run('xcrun', 'simctl', *args).decode().strip()

    def launch(bundle, mode):
        data = Path(sim('get_app_container', uid, bundle, 'data')).resolve()
        if uid not in data.parts or data.parent.name != 'Application' or not data.is_dir():
            raise RuntimeError('Unexpected simulator location')
        result = data/'Documents/scope-check'
        if mode == 'reopened':
            result.unlink()
        assert not result.exists()
        for delay in (0, 2, 5, 12):
            if delay:
                time.sleep(delay)
            try:
                sim('launch', uid, bundle, 'keychain-scope', mode)
                break
            except subprocess.CalledProcessError as e:
                error = e.stderr.decode(errors='replace').lower()
                reasons = [item for item in ('fbsopenapplicationserviceerrordomain', 'rbsrequesterrordomain',
                           'nsposix', 'denied', 'launchd', 'no such process', 'invalid', 'untrusted',
                           'not installed', 'not found', 'entitlement', 'refused', 'busy') if item in error]
                print('Test launch', mode, delay, e.returncode, *reasons, flush=True)
        else:
            raise RuntimeError('Simulator could not launch the isolated Keychain host')
        try:
            for _ in range(120):
                if result.is_file():
                    break
                time.sleep(0.5)
            lines = result.read_text().splitlines()
            if not all(re.fullmatch(r"(PASS|OBSERVE|FAIL) [A-Za-z0-9 ,.'-]{1,125}", line) for line in lines):
                raise RuntimeError('Unexpected simulator output')
            with out.open('a') as report:
                print(bundle.rsplit('.', 1)[1], mode, file=report)
                for line in lines:
                    print(line, file=report)
                    print(line, flush=True)
            if sum(line.startswith('PASS ') for line in lines) != 2 or any('FAIL' in ln for ln in lines):
                raise RuntimeError('Keychain isolation check failed')
        finally:
            sim('terminate', uid, bundle)

    assert not out.exists() and original.name == 'CodexRenderer.app'
    info = plistlib.loads((original/'Info.plist').read_bytes())
    assert info['CFBundleIdentifier'] == 'app.lunelle.codex.renderer'
    assert info['CFBundleSupportedPlatforms'] == ['iPhoneSimulator']
    bundles = []
    with tempfile.TemporaryDirectory(dir=os.environ['RUNNER_TEMP']) as scratch:
        for team in ('QAABCD1234', 'QAWXYZ5678'):
            app = Path(scratch)/team/original.name
            app.parent.mkdir()
            shutil.copytree(original, app)
            bundle = 'app.lunelle.codex.scope-test.' + team.lower()
            info['CFBundleIdentifier'] = bundle
            (app/'Info.plist').write_bytes(plistlib.dumps(info, fmt=plistlib.FMT_BINARY))
            identity = team + '.' + bundle
            rights = {'application-identifier': identity, 'keychain-access-groups': [identity],
                      'com.apple.developer.team-identifier': team}
            profile = Path(scratch)/(team + '.plist')
            profile.write_bytes(plistlib.dumps(rights))
            run('codesign', '--force', '--sign', '-', '--timestamp=none', '--identifier', bundle,
                '--entitlements', profile, app)
            run('codesign', '--verify', '--strict', app)
            assert plistlib.loads(run('codesign', '-d', '--entitlements', ':-', app)) == rights
            sim('install', uid, app)
            launch(bundle, 'initial')
            bundles.append(bundle)
        # Leave both records in place until the second app has written its
        # own copy. Then require distinct values after the two relaunches.
        for bundle in bundles:
            launch(bundle, 'reopened')


if __name__ == '__main__':
    if sys.argv[1] == 'build':
        build(Path(sys.argv[2]), Path(sys.argv[3]))
    elif sys.argv[1] == 'check':
        check(sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4]))
    else:
        raise SystemExit('Unknown simulator test stage')
