#!/usr/bin/env python3
"""Checks source integration and explicit data boundaries, not a live iPhone runtime."""
from pathlib import Path
import re
import sys
from apply import DATA,LEGACY,PROFILE,MENU,NAMES,SRC,plan

root=Path(sys.argv[1])
for n in NAMES:
    assert (root/DATA/n).read_bytes()==(SRC/n).read_bytes()
helper=(root/DATA/NAMES[1]).read_text()
for tok in ('URLSession','UserDefaults','postbox','accountManager','phoneCountry','accessHash','SecItem','UIPasteboard','network.request','beginNewAuth','FileManager'):
    assert tok not in helper,tok
assert 'peer.id == chatPeer.id' in helper and 'data.savedMessagesPeer == nil' in helper
assert 'peer.id == accountPeerId, let dc = LunelleMetadataCore.dc(ownNetworkDC)' in helper
assert 'photo.resource as? CloudPeerPhotoSizeMediaResource' in helper and 'LunelleMetadataCore.dc(resource.datacenterId)' in helper
assert 'Avatar DC (file)' in helper and 'Connection DC' in helper
assert 'default:' in helper and 'return []' in helper
assert 'isMonoforum' in helper
legacy=(root/LEGACY).read_text()
profile=(root/PROFILE).read_text()
menu=(root/MENU).read_text()
assert legacy.count('lunelleVisibleProfileMetadata(')==1 and profile.count('lunelleVisibleProfileMetadata(')==1
assert legacy.count('lunelleVisibleRegistrationMonth(')==1 and profile.count('lunelleVisibleRegistrationMonth(')==1
assert 'items[.peerInfo]!.append(PeerInfoScreenLabeledValueItem(' in legacy and 'id: row.id, label: row.label, text: row.value, action: nil' in legacy
assert 'if !snapshot.isMediaOnly {' in profile and 'id: row.id, label: row.label' in profile
assert profile.index('lunelleVisibleProfileMetadata(') < profile.index('measure(rows: visibleInfoRows,')
assert 'content: .deviceSessions(' in menu and 'case let .deviceSessions(title):' in menu
assert 'model.push?(recentSessionsController(context: context, activeSessionsContext: context.engine.privacy.activeSessions(), webSessionsContext: context.engine.privacy.webSessions(), websitesOnly: false))' in menu
assert 'beginNewAuth(' not in menu and 'accountManager.transaction' not in menu
assert menu.count('let ownProfileId = context.account.peerId.id._internalGetInt64Value()')==1
assert menu.count('let ownDC = context.account.network.datacenterId')==1
ids=[int(i) for i in re.findall(r'stableId: (\d+), section:',menu)]
assert ids==sorted(set(ids)) and all(i in ids for i in [640,641,642,643,644,645])
try:
    plan(root)
except ValueError:
    pass
else:
    raise AssertionError('duplicate application accepted')
print("Metadata source integration checked: both profile routes, registration preserved, own-only DC, avatar DC not location, native Devices shortcut.")
