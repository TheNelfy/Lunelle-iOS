"""Independent SettingsUI hunk. Run on the prepared unified signed-in menu."""
import re


def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f'Missing or ambiguous streamer anchor ({source.count(old)}): {old[:95]}')
    return source.replace(old, new)


def install_menu(s):
    ids = [int(x) for x in re.findall(r'stableId: (\d+), section:', s)]
    if not ids or ids != sorted(set(ids)) or max(ids) >= 820 or re.search(r'section: 82, content:', s):
        raise ValueError('Streamer section 82 must follow current sections without an ID collision')
    if 'case deviceSessions(String)' not in s or 'case accountAsset(' not in s:
        raise ValueError('Install after native account assets/metadata, not into the offline shell')
    s = once(s, '    let changingIcon: Bool\n', '    let changingIcon: Bool\n    var streamerEnabled: Bool = LunelleStreamerPreferences.enabled\n')
    s = once(s, 'UIApplication.didBecomeActiveNotification]', 'LunelleStreamerPreferences.changed, UIApplication.didBecomeActiveNotification]')
    s = once(s, '        case footer(String)', '        case streamerSwitch(String, Bool)\n        case footer(String)')
    anchor = '        case let .footer(text):'
    s = once(s, anchor, '''        case let .streamerSwitch(title, enabled):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: title, value: enabled, sectionId: section, style: .blocks, updated: { value in
                LunelleStreamerPreferences.setEnabled(value)
                model.refresh()
            })
''' + anchor)
    start = '        let controllerState = ItemListControllerState('
    return once(s, start, '''        entries.append(LunelleSettingsEntry(stableId: 820, section: 82, content: .header(tr("КОНФИДЕНЦИАЛЬНОСТЬ ЭКРАНА", "SCREEN PRIVACY"))))
        entries.append(LunelleSettingsEntry(stableId: 821, section: 82, content: .streamerSwitch(tr("Режим стримера", "Streamer mode"), local.streamerEnabled)))
        entries.append(LunelleSettingsEntry(stableId: 822, section: 82, content: .footer(tr("При записи или трансляции iOS окно Lunelle закроется и на экране телефона. Чтобы вернуться к чатам, остановите трансляцию. Режим также закрывает окно при уходе из приложения. Не блокирует скриншоты, системные уведомления или звук.", "Lunelle covers its window on the phone as well as in the iOS screen recording or broadcast. Stop sharing to see your chats again. The window is also covered when you leave the app. Does not block screenshots, system notifications or audio."))))
''' + start)
