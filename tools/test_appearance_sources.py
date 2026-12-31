#!/usr/bin/env python3
"""Portable end-to-end source preflight. Not a substitute for running UIKit."""
import argparse, hashlib, json, pathlib, plistlib, subprocess, sys, tempfile, zipfile
from PIL import Image
from verify_appearance import IDS, DESIGNS, SIZES, verify
from test_icon_art import verify as verify_art

def test(root, tool, preview):
    verify_art(root)
    app=root/'Telegram/Telegram-iOS'
    bundle="Payload/Telegram.app/"
    template={"CFBundleIdentifier":"app.lunelle.messenger","CFBundleIcons":{"CFBundlePrimaryIcon":{"CFBundleIconName":"Telegram"}},"CFBundleIcons~ipad":{"CFBundlePrimaryIcon":{"CFBundleIconName":"Telegram"}},"UIApplicationSceneManifest":{"UISceneConfigurations":{"UIWindowSceneSessionRoleApplication":[{"UISceneDelegateClassName":"LunelleOfflineSceneDelegate" if preview else "SceneDelegate"}]}}}
    with tempfile.TemporaryDirectory() as tmp:
        tmp=pathlib.Path(tmp)
        inp=tmp/'input.plist';outp=tmp/'out.plist';inp.write_bytes(plistlib.dumps(template))
        cmd=[sys.executable,str(tool),'--input_plist',str(inp),'--output_plist',str(outp),'--families','iphone,ipad']
        for key in IDS: cmd.extend(['--alticon',str(app/(key+'.alticon'))])
        subprocess.run(cmd,check=True) # Real rules_apple utility used by the pinned Bazel target
        ipa=tmp/'fixture.ipa'
        with zipfile.ZipFile(ipa,'w') as z:
            z.write(outp,bundle+'Info.plist')
            for name in IDS:
                for p in (app/(name+'.alticon')).glob('*.png'): z.write(p,bundle+p.name)
            for p in (app/'LunelleIconPreviews').glob('*.png'): z.write(p,bundle+p.name)
        verify(ipa,preview)
        # Deliberately corrupt a reference and make sure verification rejects it.
        modified=plistlib.loads(outp.read_bytes()); del modified['CFBundleIcons~ipad']['CFBundleAlternateIcons'][IDS[-1]]
        from verify_appearance import check
        try: check(modified, lambda n: b'', preview)
        except ValueError as e: assert 'CFBundleIcons~ipad' in str(e)
        else: raise AssertionError("missing iPad alternate unexpectedly accepted")
    hashset=set()
    for name in DESIGNS:
        thumb=app/'LunelleIconPreviews'/f'{name}Preview@2x.png'
        with Image.open(thumb) as im:
            assert im.mode=='RGB'
            hashset.add(hashlib.sha256(im.tobytes()).hexdigest())
    assert len(hashset)==4
    info=json.loads((app/'Telegram.icon/icon.json').read_text())
    assert info['groups'][0]['layers'][0]['image-name']=='LunelleRoast.png'
    with Image.open(app/'Telegram.icon/Assets/LunelleRoast.png') as master, Image.open(app/'LunelleIconPreviews/LunelleRoastPreview@2x.png') as thumb:
        assert master.resize(thumb.size,Image.Resampling.LANCZOS).tobytes()==thumb.tobytes()
    assert ('nil, @"LunelleOfflineAppDelegate"' in (app/'main.m').read_text())==preview
    build=(root/'Telegram/BUILD').read_text()
    assert ('<string>LunelleOfflineSceneDelegate</string>' in build)==preview
    engine=(root/'submodules/TelegramUI/Sources/LunelleIconSystem.swift').read_text()
    assert 'application.supportsAlternateIcons' in engine and 'application.setAlternateIconName(name)' in engine
    assert 'application.applicationState == .active' in engine
    assert all(word not in engine for word in ['NetworkArguments(', 'TelegramEngine(', 'Keychain','URLSession','apiHash'])
    badge=(root/'submodules/TelegramUI/Components/ChatListHeaderComponent/Sources/ChatListTitleComponent.swift').read_text()
    for item in ['component.title.allowsLunelleBadge','!component.title.activity','!component.title.isPasscodeSet','!component.title.hasProxy','maxTitleX - minTitleX >= fit.width','isAccessibilityCategory']:
        assert item in badge
    print("Source preflight passed: actual upstream plist tool; negative iPad case; four distinct opaque previews; matching primary master; bounded badge and startup routing. Synthetic fixture, not an Apple build.")
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=pathlib.Path);p.add_argument('--alticonstool',type=pathlib.Path);p.add_argument('--non-preview',action='store_true');args=p.parse_args()
    test(args.source,args.alticonstool or args.source/'build-system/bazel-rules/rules_apple/tools/alticonstool/alticonstool.py',not args.non_preview)
