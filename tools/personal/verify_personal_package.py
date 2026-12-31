#!/usr/bin/env python3
"""Verify packaged unsigned personal configuration route, not real Apple signing/login."""
import hashlib, plistlib, struct, sys, zipfile
from pathlib import Path
p=Path(sys.argv[1])
with zipfile.ZipFile(p) as z:
    assert z.testzip() is None
    roots=[n.rsplit('/',1)[0]+'/' for n in z.namelist() if n.startswith('Payload/') and n.endswith('.app/Info.plist') and n.count('/')==2]
    assert len(roots)==1
    root=roots[0]
    meta=plistlib.loads(z.read(root+'Info.plist'))
    assert meta['CFBundleIdentifier']=='app.lunelle.messenger'
    assert meta['CFBundleDisplayName']=='Lunelle'
    assert meta['CFBundleShortVersionString']=='13.5'
    exe=z.read(root+meta['CFBundleExecutable'])
    assert exe[:4]==bytes.fromhex('cffaedfe') and struct.unpack_from('<I',exe,4)[0]==0x0100000c
    assert b'lunelleShouldUseTelegramAtLaunch' in exe and b'LunellePersonalSetupDelegate' in exe and b'AppDelegate' in exe
    scenes=meta['UIApplicationSceneManifest']['UISceneConfigurations']['UIWindowSceneSessionRoleApplication']
    assert any(s.get('UISceneDelegateClassName')=='SceneDelegate' for s in scenes)
    assert not any(s.get('UISceneDelegateClassName')=='LunelleOfflineSceneDelegate' for s in scenes)
    settings=plistlib.loads(z.read(root+'Settings.bundle/Root.plist'))
    toggles=[x for x in settings['PreferenceSpecifiers'] if x.get('Key')=='Lunelle.PrivateAPI.ConfigureOnNextLaunch.v1']
    assert len(toggles)==1 and toggles[0].get('DefaultValue') is False and toggles[0].get('Type')=='PSToggleSwitchSpecifier'
    assert not any(n.startswith(root+'PlugIns/') and '.appex/' in n for n in z.namelist())
    assert not any(n.startswith(root+'Watch/') for n in z.namelist())
    frameworks=[n for n in z.namelist() if n.startswith(root+'Frameworks/') and n.endswith('/TelegramUIFramework')]
    assert len(frameworks)==1, frameworks
    ui=z.read(frameworks[0])
    for marker in (b'LunellePersonalSetupDelegate',b'lunelleShouldUseTelegramAtLaunch',b'.lunelle.api-config.v1',b'Lunelle.PrivateAPI.ConfigureOnNextLaunch.v1'):
        assert marker in ui, marker
print('Verified personal setup launch gate/scene/Settings bundle; no extensions; ARM64 IPA:',p.stat().st_size,'bytes; SHA256',hashlib.sha256(p.read_bytes()).hexdigest())
print('This is an unsigned candidate; no actual device signing, config input, server auth or message send verified.')
