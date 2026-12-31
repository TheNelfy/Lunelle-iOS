#!/usr/bin/env python3
"""Add read-only profile metadata in both native profile variants and own account controls."""
from pathlib import Path
import argparse
import subprocess
import re

PIN = '4334a025cfdfcbf10ed5d98d5f07914797e7c19f'
SRC = Path(__file__).resolve().parent
DATA = Path('submodules/TelegramUI/Components/PeerInfo/PeerInfoData/Sources')
LEGACY = Path('submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoProfileItems.swift')
PROFILE = Path('submodules/TelegramUI/Components/PeerInfo/ProfileScreen/Sources/ProfileScreenComponent.swift')
MENU = Path('submodules/SettingsUI/Sources/LunelleSettingsController.swift')
NAMES = ('LunelleMetadataCore.swift', 'LunelleProfileMetadata.swift')

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('Missing/unexpected overlay anchor: ' + old[:100])
    return s.replace(old,new)

def plan(root):
    if subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'], text=True).strip() != PIN:
        raise ValueError('Review a different upstream before installation')
    files = {}
    for name in NAMES:
        dst = root/DATA/name
        if dst.exists():
            raise ValueError('Refusing to overwrite '+name)
        files[dst] = (SRC/name).read_bytes()
    legacy = root/LEGACY
    body = legacy.read_text()
    if 'lunelleVisibleProfileMetadata(' in body:
        raise ValueError('Legacy metadata already applied')
    # The complete info-items function has one result anchor. Do not inject
    # into the editing/settings branches or any request path.
    old = '''    var result: [(AnyHashable, [PeerInfoScreenItem])] = []
    for section in InfoSection.allCases {
'''
    body = once(body, old, '''    let metadataRows = lunelleVisibleProfileMetadata(data: data, accountPeerId: context.account.peerId, ownNetworkDC: context.account.network.datacenterId, testing: context.account.testingEnvironment, russian: presentationData.strings.baseLanguageCode.lowercased().hasPrefix("ru"))
    for row in metadataRows {
        items[.peerInfo]!.append(PeerInfoScreenLabeledValueItem(
            id: row.id, label: row.label, text: row.value, action: nil,
            requestLayout: { animated in interaction.requestLayout(animated) }
        ))
    }

''' + old)
    files[legacy] = body.encode()
    profile = root/PROFILE
    body = profile.read_text()
    if 'lunelleVisibleProfileMetadata(' in body:
        raise ValueError('Modern metadata already applied')
    # The registration feature already switched this measure to visibleInfoRows.
    # Retain it, and append the information before the shared measurement call.
    old = '                let infoRowHeights = self.infoCardView.measure(rows: visibleInfoRows,'
    if body.count(old) != 1:
        raise ValueError('Apply the existing registration-month overlay first')
    body = once(body, old, '''                if !snapshot.isMediaOnly {
                    let metadataRows = lunelleVisibleProfileMetadata(data: component.data, accountPeerId: component.context.account.peerId, ownNetworkDC: component.context.account.network.datacenterId, testing: component.context.account.testingEnvironment, russian: environment.strings.baseLanguageCode.lowercased().hasPrefix("ru"))
                    for row in metadataRows {
                        visibleInfoRows.append(ProfileInfoCardView.Row(
                            id: row.id, label: row.label,
                            value: NSAttributedString(string: row.value, attributes: ProfileInfoCardView.valueAttributes(color: ProfileInfoCardView.Colors.textSentinels.value)),
                            accessibilityLabel: "\\(row.label), \\(row.value)"
                        ))
                    }
                }
''' + old)
    files[profile] = body.encode()
    menu = root/MENU
    body = menu.read_text()
    if 'case deviceSessions' in body or 'case accountPicker(String)' not in body:
        raise ValueError('Apply account chooser once before this overlay')
    ids = [int(i) for i in re.findall(r'stableId: (\d+), section:',body)]
    if ids != sorted(set(ids)) or any(i in (642,643,644,645) for i in ids):
        raise ValueError('Menu row ID/order collision')
    if 'import TelegramCore\n' not in body:
        body = once(body, 'import Display\n', 'import Display\nimport TelegramCore\n')
    body = once(body, '        case footer(String)', '        case deviceSessions(String)\n        case footer(String)')
    old = '        case let .footer(text):'
    body = once(body, old, '''        case let .deviceSessions(title):
            return ItemListDisclosureItem(presentationData: presentationData, systemStyle: .glass, icon: nil, title: title, label: "", labelStyle: .text, sectionId: section, style: .blocks, disclosureStyle: .arrow, action: {
                let context = model.context
                guard model.push != nil else { return }
                model.push?(recentSessionsController(context: context, activeSessionsContext: context.engine.privacy.activeSessions(), webSessionsContext: context.engine.privacy.webSessions(), websitesOnly: false))
            })
''' + old)
    old = '        entries.append(LunelleSettingsEntry(stableId: 641, section: 64, content: .accountPicker(tr("Переключить аккаунт", "Switch account"))))\n'
    body = once(body,old,old+'''        let ownProfileId = context.account.peerId.id._internalGetInt64Value()
        if (1...1_099_511_627_775).contains(ownProfileId) {
            entries.append(LunelleSettingsEntry(stableId: 642, section: 64, content: .footer(tr("Ваш ID: ", "Your ID: ") + String(ownProfileId))))
        }
        let ownDC = context.account.network.datacenterId
        if (1...Int(Int32.max)).contains(ownDC) {
            let label = context.account.testingEnvironment ? tr("DC подключения (тест): ", "Connection DC (test): ") : tr("DC подключения: ", "Connection DC: ")
            entries.append(LunelleSettingsEntry(stableId: 643, section: 64, content: .footer(label + String(ownDC))))
        }
        entries.append(LunelleSettingsEntry(stableId: 644, section: 64, content: .deviceSessions(tr("Устройства и сеансы", "Devices and sessions"))))
        entries.append(LunelleSettingsEntry(stableId: 645, section: 64, content: .footer(tr("При обновлении с той же подписью и сохранённым контейнером обычный вход, как правило, сохраняется, пока сеанс действителен. После удаления приложения или смены подписи может требоваться повторный вход.", "Normal sign-in is usually retained on updates with the same signing identity and retained container while the session remains valid. App removal or a signing identity change may require a new sign-in."))))
''')
    ids=[int(i) for i in re.findall(r'stableId: (\d+), section:',body)]
    if ids != sorted(set(ids)):
        raise ValueError('Resulting menu IDs out of order')
    files[menu] = body.encode()
    return files

def run(root,check=False):
    files=plan(root.resolve())
    if not check:
        for p,s in files.items():
            p.write_bytes(s)
    print(('Checked' if check else 'Installed'),len(files),'profile/settings files; no changes to storage or authorization.')

if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('--check',action='store_true')
    a=p.parse_args()
    run(a.source,a.check)
