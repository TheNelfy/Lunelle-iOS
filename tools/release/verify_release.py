#!/usr/bin/env python3
"""Verify the actual distribution package without printing its API values."""
import argparse, hashlib, json, plistlib, struct, zipfile
from pathlib import Path
from prepare_release import checked_pair

def verify(ipa, config, diagnostic=False):
    c=json.loads(config.read_text())
    if diagnostic:
        if str(c['api_id']) != '0' or c['api_hash'] != '0'*32: raise ValueError('Unexpected credentials in diagnostic')
    elif not checked_pair(str(c['api_id']), c['api_hash']):
        raise ValueError('Configured application pair is absent')
    with zipfile.ZipFile(ipa) as z:
        if z.testzip() is not None: raise ValueError('IPA integrity check failed')
        roots=[n for n in z.namelist() if n.startswith('Payload/') and n.endswith('.app/Info.plist') and n.count('/')==2]
        if len(roots)!=1: raise ValueError('Expected one main package')
        root=roots[0].rsplit('/',1)[0]+'/'
        m=plistlib.loads(z.read(roots[0]))
        if (m.get('CFBundleDisplayName'),m.get('CFBundleIdentifier'),m.get('CFBundleShortVersionString')) != ('Lunelle Codex','app.lunelle.codex','13.5'):
            raise ValueError('Package metadata mismatch')
        if m.get('CFBundleName') != 'Lunelle Codex':
            raise ValueError('Unexpected bundle name')
        for path in z.namelist():
            if path.startswith(root) and path.endswith('.lproj/InfoPlist.strings') and path.count('/') == 3:
                strings = plistlib.loads(z.read(path))
                if any(strings.get(k, 'Lunelle Codex') != 'Lunelle Codex' for k in ['CFBundleName', 'CFBundleDisplayName']):
                    raise ValueError('Localized name conflicts with Codex')
        if not any('lunellecodex' in x.get('CFBundleURLSchemes', []) for x in m.get('CFBundleURLTypes', [])):
            raise ValueError('Missing independent app return URL')
        scenes=m['UIApplicationSceneManifest']['UISceneConfigurations']['UIWindowSceneSessionRoleApplication']
        if not any(s.get('UISceneDelegateClassName')=='SceneDelegate' for s in scenes):
            raise ValueError('Native scene not found')
        if any(s.get('UISceneDelegateClassName')=='LunelleOfflineSceneDelegate' for s in scenes):
            raise ValueError('Offline entry present')
        if any(n.startswith(root+'PlugIns/') or n.startswith(root+'Settings.bundle/') for n in z.namelist()):
            raise ValueError('Unexpected extension or personal setup bundle')
        exe=z.read(root+m['CFBundleExecutable'])
        if exe[:4]!=bytes.fromhex('cffaedfe') or struct.unpack_from('<I',exe,4)[0]!=0x0100000c:
            raise ValueError('Not ARM64')
        if b'LunellePersonalSetupDelegate' in exe:
            raise ValueError('Personal first-run API prompt present')
        candidates=[root+m['CFBundleExecutable']]+[n for n in z.namelist() if '/Frameworks/' in n and n.endswith('/TelegramUIFramework')]
        if not diagnostic and not any(c['api_hash'].encode('ascii') in z.read(n) for n in candidates):
            raise ValueError('Configured API identity absent from expected executable')
    print('Verified no-login ARM64 diagnostic, size' if diagnostic else 'Verified native distribution ARM64 IPA, configured identity, size',ipa.stat().st_size,'SHA256',hashlib.sha256(ipa.read_bytes()).hexdigest())

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('ipa',type=Path);p.add_argument('config',type=Path);p.add_argument('--diagnostic', action='store_true');a=p.parse_args()
    try: verify(a.ipa,a.config,a.diagnostic)
    except (ValueError,KeyError,TypeError,zipfile.BadZipFile,OSError,struct.error,plistlib.InvalidFileException):
        raise SystemExit('Distribution IPA verification failed; no configuration values printed.') from None
