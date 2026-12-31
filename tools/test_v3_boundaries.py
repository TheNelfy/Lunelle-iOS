#!/usr/bin/env python3
"""Check installed source routes and demo isolation; no user data or network requests."""
import sys
from pathlib import Path
root=Path(sys.argv[1])
settings=root/'submodules/SettingsUI/Sources'
scene=root/'submodules/TelegramUI/Sources/LunelleIconSystem.swift'
main=root/'Telegram/Telegram-iOS/main.m'
assert 'nil, @"LunelleOfflineAppDelegate"' in main.read_text()
assert 'offline: true' in scene.read_text()
panel=(settings/'Themes/LunelleAppearancePanel.swift').read_text()
assert 'lunelle.demo.open' in panel and 'guard offline else { return }' in panel
assert 'pushViewController(LunelleDemoController(russian: russian)' in panel
menu=(settings/'LunelleSettingsController.swift').read_text()
assert menu.count('content: .demoGarden(')==1 and menu.count('case let .demoGarden(')==1
assert 'applicationBindings.presentNativeController(nav)' in menu
core='\n'.join((settings/name).read_text() for name in ['LunelleDemoState.swift','LunelleDemoController.swift'])
assert [l for l in core.splitlines() if l.startswith('import ')]==['import UIKit']
for t in ('URLSession','UserDefaults','UIPasteboard','UIActivityViewController','FileManager','StoreKit','TelegramCore','TelegramEngine','AccountContext','Postbox','SecItem','WebKit','PHPhoto','UIImageWrite','UIDocumentPicker','UIImagePicker','.restorationIdentifier'):
    assert t not in core,t
assert 'DEMO  ·  ВЫМЫШЛЕННАЯ СЦЕНА' in core
assert 'DEMO  /  Воображаемый баланс' in core
assert 'let mark: NSString = "D E M O"' in core and 'mark.draw(' in core
archive=(root/'submodules/TelegramUI/Sources/ChatInterfaceStateContextMenus.swift').read_text()
assert 'let peer = message.peers[message.id.peerId], !isServicePeer(peer),' in archive
print('V3 source boundaries: offline entry, isolated demo routes and labels, service peer archive guard.')
