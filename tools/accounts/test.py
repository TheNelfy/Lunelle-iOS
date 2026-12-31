#!/usr/bin/env python3
"""Regression checks for installation and authentication/privacy boundaries."""
import re
import sys
from pathlib import Path
from apply import ASSETS, MENU, NAMES, ROWS, menu_text

root = Path(sys.argv[1])
menu = root / MENU
body = menu.read_text()
assert body.count('case let .accountPicker(')==1 and body.count('content: .accountPicker(')==1
assert body.count('lunelleShowAccountPicker(context: model.context')==1
assert all(menu.with_name(n).read_bytes()==(ASSETS/n).read_bytes() for n in NAMES)
swift = menu.with_name('LunelleAccountPicker.swift').read_text()
assert swift.count('context.sharedContext.activeAccountsWithInfo') == 2
assert swift.count('|> take(1) |> deliverOnMainQueue') == 2
assert 'fresh.primary?.int64' in swift and 'LunelleAccountChoices.canSwitch(target' in swift
assert 'switchToAccount(id: id, fromSettingsController: nil, withChatListController: nil)' in swift
for tok in ('beginNewAuth', 'isPremium', 'UserDefaults', 'SecItem', 'postbox', 'accountManager', '.phone', 'URLSession', 'UIPasteboard', 'print(', '.transaction', 'ensurePeer', 'logoutAccount', 'testingEnvironment: true'):
    assert tok not in swift, tok
assert 'firstName' in swift and 'lastName' in swift
old = root/'submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoScreenSettingsActions.swift'
new = root/'submodules/TelegramUI/Components/PeerInfo/ProfileScreen/Sources/Settings/SettingsActions.swift'
assert 'var maximumAvailableAccounts: Int = 3' in old.read_text() and 'maximumAvailableAccounts = 4' in old.read_text()
assert 'settingsAddAccountLimit(current: current, others: others)' in new.read_text()
for src in (old,new):
    assert 'PremiumLimitScreen(' in src.read_text() and '.beginNewAuth(testingEnvironment:' in src.read_text()
    assert 'case .lunelle:' in src.read_text()
ids = [int(x) for x in re.findall(r'stableId: (\d+), section:',body)]
assert ids==sorted(set(ids))
try:
    menu_text(body)
except ValueError:
    pass
else:
    raise AssertionError('duplicate application accepted')
print('Account chooser installed, sorted, no duplicate row; native entitlement, auth and account-session boundaries retained.')
