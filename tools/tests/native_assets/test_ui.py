"""Check installed menu binding and guarded overlay behavior; no private data/network."""
from pathlib import Path
import os
import re
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import apply_native_assets as assets

def run(root):
    menu = (root/assets.MENU).read_text()
    helper = (root/assets.HELPER).read_text()
    assert helper == (assets.BASE/'native_assets'/assets.HELPER.name).read_text()
    assert len(re.findall(r'case let \.accountAsset\(', menu)) == 1
    assert 'lunelleAssetBalances(context: context))' in menu
    assert 'model.openAssets?(destination)' in menu and 'guard enabled else { return }' in menu
    assert 'await lunelleOpenAccountAsset(destination, context: context, from: controller)' in menu
    assert 'context.starsContext?.load(force: false)' in menu and 'context.tonContext?.load(force: false)' in menu
    for route, row_id in [('stars',701),('gram',702),('myGifts',703),('sendGift',704)]:
        assert menu.count('content: .accountAsset(.' + route + ',') == 1
        assert re.search(r'stableId: '+str(row_id)+r', section: 70, content: \.accountAsset\(\.'+route+r',',menu)
    ids = [int(i) for i in re.findall(r'stableId: (\d+), section:', menu)]
    assert ids == sorted(set(ids)), ids
    for forbidden in ['.add(balance:', 'updateBalance(', 'UserDefaults', 'StoreKit', 'withdrawStarGift', 'transferStarGift(', 'sendStars', 'sendMessage(', 'URLSession', 'UUID()', 'UIPasteboard']:
        assert forbidden not in helper
    assert all(t not in menu for t in ('demoGarden', 'LunelleDemoController', 'Moon Garden','Лунный сад'))
    for row in ('stars: lunelleConfirmedBalance(starsState)', 'gram: lunelleConfirmedBalance(gramState)', '!state.flags.contains(.isPendingBalance)'):
        assert row in helper
    for f in ('makeStarsTransactionsScreen(context: context, starsContext: stars)', 'makeStarsTransactionsScreen(context: context, starsContext: gram)', 'mode: .myProfileGifts, source: host', 'makePremiumGiftController(context: context, source: .settings(nil), completion: nil)', 'makeAccountFreezeInfoScreen(context: context)'):
        assert f in helper
    try:
        assets.plan(root)
    except ValueError:
        pass
    else:
        raise AssertionError('duplicate apply did not fail')
    print('PASS: four native entries, separate contexts, account-only navigation, no signed-in demo/transaction mutation or duplicate IDs; duplicate apply prevented.')

if __name__ == '__main__':
    run(Path(sys.argv[1]).resolve())
