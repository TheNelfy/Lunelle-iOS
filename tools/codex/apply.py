#!/usr/bin/env python3
"""Last, audited stage on the native 13.5 overlay, always before CI configuration."""
import argparse
import json
from pathlib import Path
import subprocess
from account_routes import accounts
from history_routes import history_core, history_ui
from timeline_routes import timeline
from identity import identity
from privacy_routes import privacy

BASE = Path(__file__).resolve().parent
PIN = '4334a025cfdfcbf10ed5d98d5f07914797e7c19f'
APP = 'TelegramUI/Sources/AppDelegate.swift'
PASSCODE = 'PasscodeCore/Sources/Passcode.swift'
MENU = 'SettingsUI/Sources/LunelleSettingsController.swift'


class Plan:
    def __init__(self, root):
        if subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip() != PIN:
            raise ValueError('Unreviewed source')
        config = json.loads((root/'build-input/lunelle-configuration.json').read_text())
        if config['bundle_id'] != 'app.lunelle.codex' or str(config['api_id']) != '0' or config['api_hash'] != '0'*32:
            raise ValueError('Expected a fresh, unconfigured Codex source tree')
        if '@"Application", @"AppDelegate"' not in (root/'Telegram/Telegram-iOS/main.m').read_text():
            raise ValueError('Apply the native overlay first')
        self.sub = root / 'submodules'
        self.edits = {}

    def target(self, path):
        return (self.sub.parent if path.startswith('Telegram/') else self.sub) / path

    def read(self, path):
        if path not in self.edits:
            self.edits[path] = self.target(path).read_bytes().decode()
        return self.edits[path]

    def copy(self, src, destination):
        target = destination + '/' + Path(src).name
        if target in self.edits or (self.sub/target).exists():
            raise ValueError('Refusing to overwrite ' + target)
        self.edits[target] = (BASE/src).read_text()

    def replace(self, path, anchor, replacement):
        text = self.read(path)
        if text.count(anchor) != 1:
            raise ValueError(f'{path}: expected one match for {anchor[:70]!r}')
        self.edits[path] = text.replace(anchor, replacement)

    def section(self, path, start, end, replacement):
        text = self.read(path)
        if text.count(start) != 1:
            raise ValueError(f'{path}: missing or ambiguous start {start[:70]!r}')
        a = text.index(start)
        self.replace(path, text[a:text.index(end, a + len(start))], replacement)

    def write(self):
        for path, contents in self.edits.items():
            self.target(path).parent.mkdir(parents=True, exist_ok=True)
            self.target(path).write_bytes(contents.encode())


def launch(p):
    p.copy('launch/LunelleContainer.swift', 'TelegramUI/Sources')
    p.copy('launch/LunelleLaunchNotice.swift', 'TelegramUI/Sources')
    p.replace(APP, '    private var urlSessions: [URLSession] = []',
              '    private var lunelleSharedContainer: String?\n    private var urlSessions: [URLSession] = []')
    p.section(APP, '        let baseAppBundleId = Bundle.main.bundleIdentifier!\n        let appGroupName = "group.\\(baseAppBundleId)"\n\n        let configuration = URLSessionConfiguration.background',
              '        configuration.isDiscretionary', '''        let configuration = URLSessionConfiguration.background(withIdentifier: identifier)
        configuration.sharedContainerIdentifier = self.lunelleSharedContainer
''')
    p.section(APP, '        let appGroupName = "group.\\(baseAppBundleId)"\n        try! PasscodeEnvironment',
              '        let buildConfig = BuildConfig(baseAppBundleId:', r'''        let appGroupName = "group.\(baseAppBundleId)"
        let appGroupUrl: URL
        do {
            let support = try FileManager.default.url(for: .applicationSupportDirectory, in: .userDomainMask, appropriateFor: nil, create: true)
            let storage = try LunelleContainer.resolve(bundle: baseAppBundleId, advertised: Bundle.main.object(forInfoDictionaryKey: "ALTAppGroups") as? [String] ?? [], support: support, container: { candidate in
                FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: candidate)
            })
            appGroupUrl = storage.url
            self.lunelleSharedContainer = storage.group
            try PasscodeEnvironment.shared.configure(PasscodeConfiguration(appGroupIdentifier: appGroupName, processRole: .mainApp, biometricKeychainService: walletBiometricKeychainService, localStorageOnly: storage.group != appGroupName), privateAccessGroup: {
                BuildConfig.keychainAccessGroup(baseAppBundleId: baseAppBundleId)
            })
        } catch {
            window.rootViewController = LunelleLaunchNotice(storageFailed: true)
            return true
        }

''')
    p.section(APP, '        guard let appGroupUrl = maybeAppGroupUrl else {', '        var isDebugConfiguration = false', '')
    p.section(APP, '        if apiId == 0 {', '        let languagesCategory = "ios"', '''        if apiId == 0 {
            window.rootViewController = LunelleLaunchNotice(storageFailed: false)
            return true
        }
''')
    # A private installation must keep passcodes in the app's own signed Keychain
    # access group. The upstream suffix and biometric group checks stay in force.
    p.replace(PASSCODE, '    public let appGroupIdentifier: String', '''    public let localStorageOnly: Bool
    public let appGroupIdentifier: String''')
    p.replace(PASSCODE, 'keychainScope: String? = nil) {\n        self.appGroupIdentifier', '''keychainScope: String? = nil, localStorageOnly: Bool = false) {
        self.localStorageOnly = localStorageOnly
        self.appGroupIdentifier''')
    p.replace(PASSCODE, '''    public func sharedAccessGroup() throws -> String {
        self.mutex.lock()
        defer { self.mutex.unlock() }
        guard let configuration = self.configuration else { throw PasscodeError.unavailable }
        return configuration.appGroupIdentifier
    }''', '''    public func sharedAccessGroup() throws -> String {
        self.mutex.lock()
        let current = self.configuration
        self.mutex.unlock()
        guard let current else { throw PasscodeError.unavailable }
        if current.localStorageOnly {
            return try self.privateAccessGroup()
        }
        return current.appGroupIdentifier
    }''')


def prepare(root):
    p = Plan(root)
    launch(p)
    accounts(p, MENU)
    history_core(p)
    history_ui(p, MENU)
    timeline(p)
    identity(p, MENU)
    privacy(p, MENU)
    return p


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    plan = prepare(args.root.resolve())
    if not args.check:
        plan.write()
    print('Validated' if args.check else 'Applied', len(plan.edits), 'native Codex files')
