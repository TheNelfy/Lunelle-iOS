#!/usr/bin/env python3
"""Run schema tests with the host Swift compiler plus pinned-tree integration checks.

Use after prepare.py: python3 tools/test_settings_backup.py upstream.
Linux without swiftc can pass --structure-only (NOT a runtime test).
"""
import argparse
import pathlib
import re
import subprocess
import tempfile

def check(root, structure_only):
    tools = pathlib.Path(__file__).resolve().parent
    expected = tools / 'lunelle_backup'
    dest = root / 'submodules/SettingsUI/Sources/Themes'
    names = ['LunelleAppearanceSnapshot.swift', 'LunelleAppearanceVault.swift', 'LunelleAppearanceBackupUI.swift']
    for filename in names:
        assert (dest / filename).read_bytes() == (expected / filename).read_bytes(), filename
    t = (dest / 'ThemeSettingsController.swift').read_text()
    vault = (dest / names[1]).read_text()
    ui = (dest / names[2]).read_text()
    assert 'entries.append(.lunelleAppearanceBackup)' in t and 'action: arguments.openLunelleBackup' in t
    assert 'lunelleShowAppearanceBackup(context: context' in t
    assert 'ApplicationSpecificSharedDataKeys.presentationThemeSettings' in ui
    assert set(re.findall(r'updated\.([a-zA-Z0-9.]+)\s*=',ui)) == {'useSystemFont', 'fontSize', 'listsFontSize', 'chatBubbleSettings.serifMessageFont'}
    assert 'UserDefaults.standard.set(saved.badge, forKey: LunelleAppearanceVault.badgeKey)' in ui
    assert 'Lunelle.Appearance.ChatTitleBadge.v1' in vault and 'Lunelle.Appearance.ChatTitleBadge.changed' in vault
    assert 'kSecAttrAccessibleWhenPasscodeSetThisDeviceOnly, .userPresence' in vault
    assert 'kSecAttrAccessGroup as String: try appGroup(bundle: bundle)' in vault
    assert 'kSecAttrSynchronizable as String: true' not in vault and 'kSecAttrSynchronizable as String: false' in vault
    assert 'kSecMatchLimitAll' not in vault and 'kSecMatchLimitOne' in vault
    assert 'kSecUseAuthenticationContext as String: auth' in vault
    assert 'evaluatePolicy(.deviceOwnerAuthentication' in vault
    assert 'SecItemUpdate(query as CFDictionary' in vault
    assert 'status == errSecDuplicateItem' in vault
    assert 'LunelleAppearanceSnapshot(data: data)' in vault
    assert 'case let .failure(error): fail(error)' in ui and 'case let .success(value):' in ui
    for forbidden in ('MTProto', 'Postbox', 'SecKeyCopy', 'authKey', 'network.', 'URLSession', 'FileManager', 'kSecClassInternetPassword', 'kSecClassKey', 'sharedContainerURL', 'dictionaryRepresentation(', 'getRecords('):
        assert forbidden not in (ui + vault), forbidden
    print('Verified applied UI path, file copies, Keychain constraints and presentation-field whitelist')
    if not structure_only:
        with tempfile.TemporaryDirectory() as work:
            exe = pathlib.Path(work) / 'schema-test'
            subprocess.run(['swiftc', str(dest / names[0]), str(tools / 'backup_tests/main.swift'), '-o', str(exe)], check=True)
            subprocess.run([str(exe)], check=True)

if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('source', type=pathlib.Path)
    parser.add_argument('--structure-only',action='store_true')
    args=parser.parse_args()
    check(args.source,args.structure_only)
