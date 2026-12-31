#!/usr/bin/env python3
"""Portable source/route checks for the pinned Settings and Lunelle overlays."""
import argparse, pathlib, re
def test(root, archive=False):
    sub=root/"submodules"
    old=sub/"TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources"
    new=sub/"TelegramUI/Components/PeerInfo/ProfileScreen/Sources/Settings"
    model=sub/"TelegramUI/Components/Settings/SettingsModel"
    settings=sub/"SettingsUI/Sources"
    def get(p):return p.read_text()
    legacy=get(old/"PeerInfoSettingsItems.swift")
    assert legacy.count('interaction.openSettings(.lunelle)')==1
    assert legacy.count('interaction.openSettings(.appearance)')==1
    assert legacy.count('interaction.openSettings(.addAccount)')>=1
    assert legacy.count('id: 8202')==1
    row_text=get(new/"SettingsRowViews.swift")
    assert row_text.count('destination: .lunelle')==1
    assert row_text.count('destination: .appearance')==1
    assert row_text.count('action: .open(.addAccount)')>=1
    assert 'case .lunelle:' in get(old/"PeerInfoScreenSettingsActions.swift")
    assert 'push(lunelleSettingsController(context: self.context))' in get(old/"PeerInfoScreenSettingsActions.swift")
    assert 'self.trimPush(lunelleSettingsController(context: context))' in get(new/"SettingsActions.swift")
    assert re.search(r'rows\[\.advanced\] = \[[^\n]*\.appearance, \.lunelle, \.powerSaving',get(model/"Sources/SettingsRows.swift"))
    assert '.appearance, .lunelle, .powerSaving' in get(model/"Tests/SettingsModelTests.swift")
    appearance=get(settings/"Themes/ThemeSettingsController.swift")
    assert 'entries.append(.iconHeader' not in appearance and 'entries.append(.iconItem' not in appearance and 'entries.append(.lunelleAppearanceBackup' not in appearance
    for name in ['.themes(', '.chatTheme(', '.wallpaper(', '.nameColor(', '.autoNight(', '.textSize(', '.bubbleSettings(', '.powerSaving)', '.stickersAndEmoji)', '.otherHeader(', '.showNextMediaOnTap(']:
        assert 'entries.append('+name in appearance,name
    assert 'if focusOnItemTag == .icon { return lunelleSettingsController(context: context) }' in appearance
    assert '.postbox' not in appearance
    assert 'submodules/SettingsUI/Sources/Themes/ThemeSettingsController.swift' not in get(sub/"Postbox/AllowedPostboxAccess.txt").splitlines()
    if archive:
        menu_source=get(sub/"TelegramUI/Sources/ChatInterfaceStateContextMenus.swift")
        assert 'import Postbox' not in menu_source and '.postbox' not in menu_source
        assert 'context.engine.resources.completedResourceStoragePath(id: EngineMediaResource(resource).id)' in menu_source
        assert 'currentReader.contentSize <= Int64(LunelleArchiveStore.maxMediaBytes)' in menu_source
        assert 'let peer = message.peers[message.id.peerId], !isServicePeer(peer),' in menu_source
    search=get(settings/"Search/SettingsSearchableItems.swift")
    assert search.count('id: "lunelle/settings"')==1 and search.count('id: "appearance/app-icon"')==1
    assert search.count('present(.push, lunelleSettingsController(context: context))')==2
    menu=get(settings/"LunelleSettingsController.swift")
    assert 'ItemListController(context: context, state: signal)' in menu
    assert 'lunelleShowAppearanceBackup(context: model.context' in menu
    assert 'action: { [model] in\n                lunelleShowAppearanceBackup' in menu
    if archive:
        archive_ui=get(settings/"LunelleArchiveController.swift")
        assert archive_ui.count('required init(coder: NSCoder)')==2
        assert 'required init?(coder:' not in archive_ui
    assert 'beginNewAuth' not in menu and 'Accounts Backup' not in menu
    assert 'LunellePreferences.setFormattingToolbarEnabled(value)' in menu
    assert 'LunelleAppearance.setBadge(value)' in menu
    assert 'LunelleAppearance.icons.enumerated()' in menu
    assert 'bindings.requestSetAlternateIconName(name' in menu and 'bindings.getAlternateIconName()' in menu
    assert re.search(r'local\.supportsIcons && !local\.changingIcon',menu)
    assert 'self.iconRequestInFlight = false' in menu and 'if !success' in menu
    assert 'ARCHIVE_' not in menu and 'preconditionFailure' not in menu
    assert ('lunelleArchiveController(context: model.context)' in menu)==archive
    assert ('case archive(String)' in menu)==archive
    assert ('Manually saved only.' in menu)==archive
    ids=[int(s) for s in re.findall(r'stableId: (\d+), section:',menu)]
    assert ids==sorted(set(ids)),ids
    prefs=get(sub/"Display/Source/LunellePreferences.swift")
    assert 'guard defaults.object(forKey: formattingKey) != nil else { return true }' in prefs
    assert 'UserDefaults.standard.set(enabled, forKey: formattingKey)' in prefs
    assert 'NotificationCenter.default.post(name: formattingChanged' in prefs
    composer=get(sub/"TelegramUI/Components/Chat/ChatTextInputPanelNode/Sources/ChatTextInputPanelNode.swift")
    assert 'showsLunelleToolbar = LunellePreferences.formattingToolbarEnabled &&' in composer and 'self.lunelleToolbarSpace = showsLunelleToolbar ?' in composer
    assert 'guard LunellePreferences.formattingToolbarEnabled, self.lunelleToolbar?.isHidden == false' in composer
    assert 'selector: #selector(self.lunelleFormattingPreferenceChanged)' in composer
    assert re.search(r'func lunelleFormattingPreferenceChanged\(\) \{\s*if !LunellePreferences\.formattingToolbarEnabled \{ self\.lunelleToolbar\?\.isHidden = true \}\s*self\.updateHeight\(false\)',composer)
    assert 'NotificationCenter.default.removeObserver(self, name: LunellePreferences.formattingChanged' in composer
    # Existing public preview delegates must not route to the account-context menu.
    engine=get(sub/"TelegramUI/Sources/LunelleIconSystem.swift")
    assert 'LunelleAppearancePanel(' in engine and 'offline: true' in engine and 'lunelleSettingsController(' not in engine and 'TelegramEngine(' not in engine
    print('Unified routes verified for Settings v1 and v2, original settings retained, no duplicate Lunelle rows, search redirected, local preference wiring and offline separation. Archive:',archive)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("source",type=pathlib.Path);p.add_argument("--with-archive",action="store_true")
    a=p.parse_args();test(a.source,a.with_archive)
