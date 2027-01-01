#!/usr/bin/env python3
"""Install the local-only Streamer UI overlay after native assets/metadata; no network."""
import argparse
from pathlib import Path
import subprocess
from menu import install_menu, once

PIN = '4334a025cfdfcbf10ed5d98d5f07914797e7c19f'
ASSETS = Path(__file__).resolve().parent
APP = Path('submodules/TelegramUI/Sources/AppDelegate.swift')
MENU = Path('submodules/SettingsUI/Sources/LunelleSettingsController.swift')
PREFS = Path('submodules/Display/Source/LunelleStreamerPreferences.swift')
SHIELD = APP.with_name('LunelleStreamerShield.swift')


def install_host(s):
    if 'lunelleStreamer.' in s or 'private let lunelleStreamer' in s:
        raise ValueError('Streamer scene owner already installed')
    s = once(s, '    @objc var window: UIWindow?\n', '    @objc var window: UIWindow?\n    private let lunelleStreamer = LunelleStreamerShield()\n')
    a = '        self.window?.makeKeyAndVisible()'
    s = once(s, a, '        self.lunelleStreamer.attach(to: self.window)\n' + a)
    for m, active in [('handleWillResignActive', 'false'), ('handleDidEnterBackground', 'false'), ('handleDidBecomeActive', 'true')]:
        a = '    func ' + m + '() {\n'
        s = once(s, a, a + '        self.lunelleStreamer.setSceneActive(' + active + ')\n')
    return s


def plan(root):
    if subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'], text=True).strip() != PIN:
        raise ValueError('Unknown Telegram iOS base; review before installing')
    for new in (PREFS, SHIELD):
        if (root/new).exists() or not (root/new.parent).is_dir():
            raise ValueError('Missing target or refusing to replace ' + str(new))
    return {
        root/PREFS: (ASSETS/PREFS.name).read_bytes(),
        root/SHIELD: (ASSETS/SHIELD.name).read_bytes(),
        root/APP: install_host((root/APP).read_text()).encode(),
        root/MENU: install_menu((root/MENU).read_text()).encode(),
    }


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('--check',action='store_true')
    args = p.parse_args()
    changes = plan(args.source.resolve())
    if not args.check:
        for f, data in changes.items():
            f.write_bytes(data)
    print(('Validated' if args.check else 'Installed') + ' local-only Lunelle Streamer scene shield and settings switch')
