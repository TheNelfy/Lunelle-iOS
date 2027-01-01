#!/usr/bin/env python3
"""Validation for the actual post-installation source tree (can run with --sdk on the Mac runner)."""
import argparse
from pathlib import Path
import subprocess
import tempfile
import re
from apply import APP, MENU, PREFS, SHIELD, ASSETS
from menu import install_menu


def check(root, sdk=False):
    app,menu,pref,shield = [(root/x).read_text() for x in (APP,MENU,PREFS,SHIELD)]
    assert shield == (ASSETS/SHIELD.name).read_text()
    assert pref == (ASSETS/PREFS.name).read_text()
    assert 'Source/**/*.swift' in (root/'submodules/Display/BUILD').read_text()
    assert 'Sources/**/*.swift' in (root/'submodules/TelegramUI/BUILD').read_text()
    assert 'import Display' in app and 'import Display' in menu
    assert app.count('self.lunelleStreamer.attach(to: self.window)') == 1
    assert app.index('self.window?.windowScene = scene') < app.index('self.lunelleStreamer.attach(to: self.window)') < app.index('self.window?.makeKeyAndVisible()')
    for callback, active in [('handleWillResignActive','false'),('handleDidEnterBackground','false'),('handleDidBecomeActive','true')]:
        assert f'func {callback}() {{\n        self.lunelleStreamer.setSceneActive({active})' in app
    delegate = (root/'submodules/TelegramUI/Sources/SceneDelegate.swift').read_text()
    for method in ['handleWillResignActive','handleDidEnterBackground','handleDidBecomeActive']:
        assert method+'()' in delegate
    assert 'LunelleStreamerPreferences.setEnabled(value)' in menu
    assert 'local.streamerEnabled)' in menu
    ids=[int(v) for v in re.findall(r'stableId: (\d+), section:', menu)]
    assert ids==sorted(set(ids)) and {820,821,822}.issubset(ids)
    try: install_menu(menu)
    except ValueError: pass
    else: raise AssertionError("Reapplying would duplicate the switch")
    assert 'UITraitSceneCaptureState.self' in shield and 'sceneCaptureState == .active' in shield
    assert 'UIScreen.capturedDidChangeNotification' in shield and 'scene.screen.isCaptured' in shield
    assert 'source.endEditing(true)' in shield and 'source.accessibilityElementsHidden = true' in shield
    assert 'accessibilityElementsHidden = previous' in shield
    assert 'cover.isHidden = true' in shield and 'cover.isHidden = false' in shield
    assert '.black' in shield and 'isOpaque = true' in shield
    # The added body never handles messages, auth, media, analytics, external URLs, or a private capture-flag hack.
    for forbidden in ['https:', 'http:', 'URLSession', 'Pasteboard','AVAudio', 'UIApplication.shared','UserDefaults(suiteName', 'TelegramCore', 'WebKit', 'SecItem','isSecureTextEntry', 'setValue(', 'makeKeyAndVisible']:
        assert forbidden not in shield+pref, forbidden
    print('PASS: actual scene and menu entry points, overlay order, unique sorted IDs, no outbound code in new sources')
    if sdk:
        sdkpath=subprocess.check_output(['xcrun','--sdk','iphonesimulator','--show-sdk-path'],text=True).strip()
        swift=subprocess.check_output(['xcrun','-f','swiftc'],text=True).strip()
        common=[swift,'-swift-version','5','-warnings-as-errors','-sdk',sdkpath,'-target','arm64-apple-ios15.0-simulator']
        with tempfile.TemporaryDirectory() as output:
            dst=Path(output)
            subprocess.run(common+['-parse-as-library','-emit-module','-module-name','Display',str(root/PREFS),'-emit-module-path',str(dst/'Display.swiftmodule')],check=True)
            subprocess.run(common+['-I',str(dst),'-parse-as-library','-typecheck',str(root/SHIELD)],check=True)
            host_sdk=subprocess.check_output(['xcrun','--sdk','macosx','--show-sdk-path'],text=True).strip()
            subprocess.run([swift,'-sdk',host_sdk,'-swift-version','5','-warnings-as-errors',str(root/PREFS),str(ASSETS/'tests.swift'),'-o',str(dst/'streamer-tests')],check=True)
            subprocess.run([str(dst/'streamer-tests')],check=True)
        print('PASS: simulator SDK typecheck and host executable')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('--sdk',action='store_true');a=p.parse_args()
    check(a.source.resolve(),a.sdk)
