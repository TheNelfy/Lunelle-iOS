#!/usr/bin/env python3
"""Apply the unified settings menu on top of Lunelle v1 features."""
import argparse
from pathlib import Path
import shutil
import subprocess

PIN="4334a025cfdfcbf10ed5d98d5f07914797e7c19f"
ASSETS=Path(__file__).resolve().parent/"unified"

def read(p): return p.read_bytes().decode("utf-8")
def write(p,s): p.write_bytes(s.encode("utf-8"))
def replace(p,old,new):
    s=read(p)
    if s.count(old)!=1: raise ValueError(f"Unexpected anchor in {p}: {old[:80]!r}, found {s.count(old)}")
    write(p,s.replace(old,new))
def segment(p,start,end,new=""):
    s=read(p)
    if s.count(start)!=1 or s.find(end,s.index(start)+len(start))<0: raise ValueError(f"Unexpected anchors in {p}: {start!r}, {end!r}")
    replace(p,s[s.index(start):s.index(end,s.index(start))],new)

def apply(root,with_archive=False):
    if subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()!=PIN:
        raise RuntimeError("Unexpected upstream version")
    sm=root/"submodules/TelegramUI/Components/Settings/SettingsModel"
    old=root/"submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources"
    new=root/"submodules/TelegramUI/Components/PeerInfo/ProfileScreen/Sources/Settings"
    settings=root/"submodules/SettingsUI/Sources"
    themes=settings/"Themes"
    composer=root/"submodules/TelegramUI/Components/Chat/ChatTextInputPanelNode/Sources/ChatTextInputPanelNode.swift"

    if not (themes/"LunelleAppearanceBackupUI.swift").is_file() or not (themes/"LunelleAppearancePanel.swift").is_file() or not (composer.parent/"LunelleFormattingToolbar.swift").is_file():
        raise ValueError("Apply v1 original icons, backup and formatting overlays first")
    menu=settings/"LunelleSettingsController.swift"
    prefs=root/"submodules/Display/Source/LunellePreferences.swift"
    if menu.exists() or prefs.exists():
        raise ValueError("Unified settings already applied; use fresh checkout")
    menu_source=read(ASSETS/menu.name)
    if with_archive:
        archive=settings/"LunelleArchiveController.swift"
        if not archive.is_file() or "public func lunelleArchiveController(context: AccountContext) -> ViewController" not in read(archive):
            raise ValueError("Archive not installed: cannot add non-working menu row")
        menu_source=menu_source.replace("// ARCHIVE_CONTENT_INSERT","case archive(String)")
        menu_source=menu_source.replace("// ARCHIVE_ACTION_INSERT",'''case let .archive(title):
            return ItemListDisclosureItem(presentationData: presentationData, systemStyle: .glass, icon: nil, title: title, label: "", labelStyle: .text, sectionId: section, style: .blocks, disclosureStyle: .arrow, action: {
                model.push?(lunelleArchiveController(context: model.context))
            })''')
        menu_source=menu_source.replace("// ARCHIVE_ROWS_INSERT",'''entries.append(LunelleSettingsEntry(stableId: 33, section: 4, content: .header(tr("ЛОКАЛЬНЫЕ КОПИИ", "LOCAL COPIES"))))
        entries.append(LunelleSettingsEntry(stableId: 34, section: 4, content: .archive(tr("Локальные копии", "Local copies"))))
        entries.append(LunelleSettingsEntry(stableId: 35, section: 4, content: .footer(tr("Только вручную сохранённое.", "Manually saved only."))))''')
    else:
        for marker in ("// ARCHIVE_CONTENT_INSERT","// ARCHIVE_ACTION_INSERT","// ARCHIVE_ROWS_INSERT"):
            menu_source=menu_source.replace(marker,"")
    write(menu,menu_source)
    shutil.copyfile(ASSETS/prefs.name,prefs)

    # Actual main settings paths: v2 is a feature flag, so expose the same
    # destination from both legacy Settings and SettingsScreen.
    replace(sm/"Sources/SettingsRows.swift","    case appearance\n","    case appearance\n    case lunelle\n")
    replace(sm/"Sources/SettingsRows.swift",".dataAndStorage, .appearance, .powerSaving",".dataAndStorage, .appearance, .lunelle, .powerSaving")
    replace(sm/"Tests/SettingsModelTests.swift",".dataAndStorage, .appearance, .powerSaving",".dataAndStorage, .appearance, .lunelle, .powerSaving")
    replace(new/"SettingsActions.swift","    case appearance\n","    case appearance\n    case lunelle\n")
    replace(new/"SettingsActions.swift","        case .appearance:\n            self.trimPush(themeSettingsController(context: context))","        case .appearance:\n            self.trimPush(themeSettingsController(context: context))\n        case .lunelle:\n            self.trimPush(lunelleSettingsController(context: context))")
    p=new/"SettingsRowViews.swift"
    a='                    cardRows.append(disclosure("appearance", icon: PresentationResourcesSettings.appearance, title: strings.Settings_Appearance, destination: .appearance))'
    replace(p,a,a+'''
                case .lunelle:
                    let title = strings.baseLanguageCode.lowercased().hasPrefix("ru") ? "Настройки Lunelle" : "Lunelle Settings"
                    cardRows.append(disclosure("lunelle", icon: PresentationResourcesSettings.appearance, title: title, destination: .lunelle))''')
    replace(old/"PeerInfoScreen.swift","    case appearance\n","    case appearance\n    case lunelle\n")
    replace(old/"PeerInfoScreenSettingsActions.swift","        case .appearance:\n            push(themeSettingsController(context: self.context))","        case .appearance:\n            push(themeSettingsController(context: self.context))\n        case .lunelle:\n            push(lunelleSettingsController(context: self.context))")
    a='''    items[.advanced]!.append(PeerInfoScreenDisclosureItem(id: 3, text: presentationData.strings.Settings_Appearance, icon: PresentationResourcesSettings.appearance, action: {
        interaction.openSettings(.appearance)
    }))'''
    replace(old/"PeerInfoSettingsItems.swift",a,a+'''
    let lunelleTitle = presentationData.strings.baseLanguageCode.lowercased().hasPrefix("ru") ? "Настройки Lunelle" : "Lunelle Settings"
    items[.advanced]!.append(PeerInfoScreenDisclosureItem(id: 8202, text: lunelleTitle, icon: PresentationResourcesSettings.appearance, action: {
        interaction.openSettings(.lunelle)
    }))''')

    # Remove only the overlays' former entries and stale icon-specific data.
    # Retain the upstream public .icon focus tag as an alias for deep links.
    p=themes/"ThemeSettingsController.swift"
    for line in (
        "    let openLunelleBackup: () -> Void\n",
        "        openLunelleBackup: @escaping () -> Void,\n",
        "        self.openLunelleBackup = openLunelleBackup\n",
        "    case iconHeader(PresentationTheme, String)\n",
        "    case iconItem(PresentationTheme, PresentationStrings, [PresentationAppIcon], Bool, String?)\n",
        "    case lunelleAppearanceBackup\n",
        "            case .iconHeader, .iconItem:\n                return ThemeSettingsControllerSection.icon.rawValue\n",
        "            case .lunelleAppearanceBackup:\n                return ThemeSettingsControllerSection.other.rawValue\n",
        "        case .iconHeader:\n            return 13\n",
        "        case .iconItem:\n            return 14\n",
        "        case .lunelleAppearanceBackup:\n            return 8201\n",
        "            case .lunelleAppearanceBackup:\n                if case .lunelleAppearanceBackup = rhs { return true }; return false\n",
        '            case .lunelleAppearanceBackup:\n                return ItemListDisclosureItem(presentationData: presentationData, systemStyle: .glass, icon: nil, title: lunelleAppearanceBackupTitle(presentationData.strings), label: "", labelStyle: .text, sectionId: self.section, style: .blocks, disclosureStyle: .arrow, action: arguments.openLunelleBackup)\n',
        "    availableAppIcons: [PresentationAppIcon],\n",
        "    currentAppIconName: String?,\n",
        "    isPremium: Bool,\n",
        "    entries.append(.iconHeader(presentationData.theme, strings.Appearance_AppIcon.uppercased()))\n",
        "    entries.append(.iconItem(presentationData.theme, presentationData.strings, availableAppIcons, isPremium, currentAppIconName))\n",
        "    entries.append(.lunelleAppearanceBackup)\n",
        "    }, openLunelleBackup: {\n        lunelleShowAppearanceBackup(context: context, present: { c in presentControllerImpl?(c, nil) })\n",
        "        availableAppIcons,\n",
        "        currentAppIconName.get(),\n",
        "        context.account.postbox.peerView(id: context.account.peerId),\n",
        "        let isPremium = peerView.peers[peerView.peerId]?.isPremium ?? false\n",
    ): replace(p,line,"")
    segment(p,"            case let .iconHeader(lhsTheme, lhsText):","            case .powerSaving:")
    segment(p,"            case let .iconHeader(_, text):","            case .powerSaving:")
    segment(p,"    let currentAppIcon: PresentationAppIcon?","    let cloudThemes = Promise<[TelegramTheme]>()")
    replace(p,"cloudThemes, availableAppIcons, currentAppIconName, removedThemeIndexes, animatedEmojiStickers, peerView, accountPeer","cloudThemes, removedThemeIndexes, animatedEmojiStickers, accountPeer")
    replace(p,", availableAppIcons: availableAppIcons, currentAppIconName: currentAppIconName, isPremium: isPremium","")
    replace(p,"public func themeSettingsController(context: AccountContext, focusOnItemTag: ThemeSettingsEntryTag? = nil) -> ViewController {","public func themeSettingsController(context: AccountContext, focusOnItemTag: ThemeSettingsEntryTag? = nil) -> ViewController {\n    if focusOnItemTag == .icon { return lunelleSettingsController(context: context) }")
    # The appearance peerView was removed: shrink the upstream access allowlist.
    # Never bypass or expand the pinned PostboxImportCheck.
    replace(root/"submodules/Postbox/AllowedPostboxAccess.txt", "submodules/SettingsUI/Sources/Themes/ThemeSettingsController.swift\n", "")
    # Search itself includes a named result for Lunelle; legacy icon result
    # now opens the same screen instead of a removed item.
    p=settings/"Search/SettingsSearchableItems.swift"
    a='''        SettingsSearchableItem(
            id: "appearance/app-icon",
            title: strings.Appearance_AppIcon.capitalized,
            alternate: [],
            icon: icon,
            breadcrumbs: [strings.Settings_Appearance],
            present: { context, _, present in
                presentAppearanceSettings(context, present, .icon)
            }
        ),'''
    replace(p,a,'''        SettingsSearchableItem(
            id: "appearance/app-icon",
            title: strings.Appearance_AppIcon.capitalized,
            alternate: [],
            icon: icon,
            breadcrumbs: [lunelleSettingsTitle(strings)],
            present: { context, _, present in
                present(.push, lunelleSettingsController(context: context))
            }
        ),
        SettingsSearchableItem(
            id: "lunelle/settings",
            title: lunelleSettingsTitle(strings),
            alternate: ["Lunelle", "форматирование", "formatting", "плашка", "badge"],
            icon: icon,
            breadcrumbs: [],
            present: { context, _, present in
                present(.push, lunelleSettingsController(context: context))
            }
        ),''')
    # One preference controls height reservation, visibility and action dispatch;
    # notification uses the composer's existing parent updateHeight path.
    replace(composer,"let showsLunelleToolbar = lunelleIsTextMode && self.isFocused","let showsLunelleToolbar = LunellePreferences.formattingToolbarEnabled && lunelleIsTextMode && self.isFocused")
    replace(composer,"guard self.lunelleToolbar?.isHidden == false, self.lunelleAvailableCommands().contains(command), let node = self.richTextInputNode else { return }","guard LunellePreferences.formattingToolbarEnabled, self.lunelleToolbar?.isHidden == false, self.lunelleAvailableCommands().contains(command), let node = self.richTextInputNode else { return }")
    replace(composer,"    deinit {\n        self.statusDisposable.dispose()","    deinit {\n        NotificationCenter.default.removeObserver(self, name: LunellePreferences.formattingChanged, object: nil)\n        self.statusDisposable.dispose()")
    replace(composer,"    override public func didLoad() {\n        super.didLoad()","    override public func didLoad() {\n        super.didLoad()\n        NotificationCenter.default.addObserver(self, selector: #selector(self.lunelleFormattingPreferenceChanged), name: LunellePreferences.formattingChanged, object: nil)")
    replace(composer,"    @objc private func emptyAreaTap(_ recognizer: UITapGestureRecognizer) {","    @objc private func lunelleFormattingPreferenceChanged() {\n        if !LunellePreferences.formattingToolbarEnabled { self.lunelleToolbar?.isHidden = true }\n        self.updateHeight(false)\n    }\n\n    @objc private func emptyAreaTap(_ recognizer: UITapGestureRecognizer) {")
    print("One Lunelle Settings destination installed for v1/v2, old rows removed, formatting toggle connected, archive enabled:",with_archive)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("upstream",type=Path)
    p.add_argument("--with-archive",action="store_true")
    a=p.parse_args()
    apply(a.upstream.resolve(),a.with_archive)
