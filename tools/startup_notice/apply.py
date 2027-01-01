#!/usr/bin/env python3
"""Install only after the existing native release and Streamer overlays (no credentials or network)."""
import argparse
from pathlib import Path
import subprocess

PIN = "4334a025cfdfcbf10ed5d98d5f07914797e7c19f"
DIR = Path("submodules/TelegramUI/Sources")
APP = DIR / "AppDelegate.swift"
SCENE = DIR / "SceneDelegate.swift"
NEW = ("LunelleStartupStorage.swift", "LunelleStorageNoticeController.swift")
ASSETS = Path(__file__).resolve().parent
OWNER = "    private let lunelleStreamer = LunelleStreamerShield()\n"
FLAG = "    private(set) var lunelleStorageStartupFailure: LunelleStartupFailure?\n"
GROUP = r'''        let appGroupName = "group.\(baseAppBundleId)"'''
ORIGINAL = GROUP + '''
        try! PasscodeEnvironment.shared.configure(PasscodeConfiguration(appGroupIdentifier: appGroupName, processRole: .mainApp, biometricKeychainService: walletBiometricKeychainService), privateAccessGroup: {
            BuildConfig.keychainAccessGroup(baseAppBundleId: baseAppBundleId)
        })
        let maybeAppGroupUrl = FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: appGroupName)'''
GUARD = GROUP + '''
        let appGroupUrl: URL
        switch LunelleStartupStorage.prepare(configureProtection: {
            try PasscodeEnvironment.shared.configure(PasscodeConfiguration(appGroupIdentifier: appGroupName, processRole: .mainApp, biometricKeychainService: walletBiometricKeychainService), privateAccessGroup: {
                BuildConfig.keychainAccessGroup(baseAppBundleId: baseAppBundleId)
            })
        }, resolveGroup: {
            FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: appGroupName)
        }) {
        case let .success(group):
            appGroupUrl = group
        case let .failure(failure):
            self.lunelleStorageStartupFailure = failure
            return true // UIKit must connect the scene so it can display the diagnostic.
        }'''
LEGACY = '''        guard let appGroupUrl = maybeAppGroupUrl else {
            self.mainWindow?.presentNative(UIAlertController(title: nil, message: "Error 2", preferredStyle: .alert))
            return true
        }
'''
SCENE_ACTIVE = '''        self.isPrimaryScene = true
        appDelegate.attach(scene: windowScene, connectionOptions: connectionOptions)
        self.window = appDelegate.window'''
SCENE_NOTICE = '''        if let failure = appDelegate.lunelleStorageStartupFailure {
            // A diagnostic scene contains no account data. It must not deliver deep links or run account life-cycle handlers.
            let diagnosticWindow = UIWindow(windowScene: windowScene)
            diagnosticWindow.rootViewController = LunelleStorageNoticeController(failure: failure)
            self.window = diagnosticWindow
            diagnosticWindow.makeKeyAndVisible()
            return
        }
'''


def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Unknown or duplicate startup anchor; refusing to install")
    return s.replace(old, new)


def adapt(app, scene):
    for source, anchors in ((app, (OWNER, "        self.lunelleStreamer.attach(to: self.window)\n        self.window?.makeKeyAndVisible()", 'title: "Lunelle — вход не запущен"', 'Сборка не настроена для подключения к Telegram.', 'if apiId == 0 {', 'UnauthorizedApplicationContext(apiId: buildConfig.apiId, apiHash: buildConfig.apiHash')), (scene, (SCENE_ACTIVE,))):
        if any(source.count(a) != 1 for a in anchors):
            raise ValueError("Apply only to reviewed native release + Streamer")
    if any(flag in app + scene for flag in ("lunelleStorageStartupBlocked", "lunelleStorageStartupFailure")):
        raise ValueError("Startup diagnostic already installed")
    app = once(once(once(app, OWNER, OWNER + FLAG), ORIGINAL, GUARD), LEGACY, "")
    scene = once(scene, SCENE_ACTIVE, SCENE_NOTICE + SCENE_ACTIVE)
    return app, scene


def plan(root):
    sha = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    if sha != PIN:
        raise ValueError("Unreviewed Telegram iOS revision")
    return compute(root)


def compute(root):
    for name in NEW:
        if (root / DIR / name).exists():
            raise ValueError("Refusing to overwrite an existing startup source")
    app, scene = adapt((root / APP).read_text(), (root / SCENE).read_text())
    return {root / APP: app.encode(), root / SCENE: scene.encode(),
            **{root / DIR / name: (ASSETS / name).read_bytes() for name in NEW}}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    changes = plan(args.source.resolve())
    if not args.check:
        for path, data in changes.items():
            path.write_bytes(data)
    print("Validated native startup diagnostic." if args.check else "Installed native startup diagnostic.")
