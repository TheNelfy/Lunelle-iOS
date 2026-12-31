#!/usr/bin/env python3
"""Replace only the signed-in V3 garden with account-native assets. Offline previews stay offline."""
import argparse
from pathlib import Path
import re
import subprocess

PIN = "4334a025cfdfcbf10ed5d98d5f07914797e7c19f"
BASE = Path(__file__).resolve().parent
MENU = Path("submodules/SettingsUI/Sources/LunelleSettingsController.swift")
HELPER = MENU.with_name("LunelleAccountAssets.swift")

def once(body, before, after):
    if body.count(before) != 1:
        raise ValueError("Changed/missing/ambiguous anchor: " + before[:96])
    return body.replace(before, after)

OLD_ACTION = '''        case let .demoGarden(title, russian, dark):
            return ItemListDisclosureItem(presentationData: presentationData, systemStyle: .glass, icon: nil, title: title, label: "", labelStyle: .text, sectionId: section, style: .blocks, disclosureStyle: .arrow, action: {
                let nav = LunelleDemoController.modal(russian: russian)
                nav.overrideUserInterfaceStyle = dark ? .dark : .light
                model.context.sharedContext.applicationBindings.presentNativeController(nav)
            })'''

NEW_ACTION = '''        case let .accountAsset(destination, title, detail, enabled):
            return ItemListDisclosureItem(presentationData: presentationData, systemStyle: .glass, title: title, enabled: enabled, label: detail, labelStyle: .text, sectionId: section, style: .blocks, disclosureStyle: .arrow, action: {
                guard enabled else { return }
                model.openAssets?(destination)
            })'''

OLD_ROWS = '''        entries.append(LunelleSettingsEntry(stableId: 700, section: 70, content: .header(tr("ПЕСОЧНИЦА", "PLAYGROUND"))))
        entries.append(LunelleSettingsEntry(stableId: 701, section: 70, content: .demoGarden(tr("DEMO · Лунный сад", "DEMO · Moon Garden"), ru, pd.theme.overallDarkAppearance)))
        entries.append(LunelleSettingsEntry(stableId: 702, section: 70, content: .footer(tr("Только воображаемые подарки и числа. Ничего не отправляется и не списывается.", "Fictional gifts and figures only. Nothing is sent or charged."))))'''
NEW_ROWS = '''        let missing = tr("Нет данных", "Unavailable")
        let premiumDisabled = PremiumConfiguration.with(appConfiguration: context.currentAppConfiguration.with { $0 }).isPremiumDisabled
        entries.append(LunelleSettingsEntry(stableId: 700, section: 70, content: .header(tr("ЗВЁЗДЫ, GRAM И ПОДАРКИ", "STARS, GRAM AND GIFTS"))))
        entries.append(LunelleSettingsEntry(stableId: 701, section: 70, content: .accountAsset(.stars, pd.strings.Settings_Stars, balances.starsLabel(pd, missing: missing), balances.canOpenStars(premiumDisabled: premiumDisabled))))
        entries.append(LunelleSettingsEntry(stableId: 702, section: 70, content: .accountAsset(.gram, pd.strings.Settings_MyTon, balances.gramLabel(pd, missing: missing), balances.gram != nil)))
        entries.append(LunelleSettingsEntry(stableId: 703, section: 70, content: .accountAsset(.myGifts, pd.strings.Gift_Options_Gift_Filter_MyGifts, "", true)))
        entries.append(LunelleSettingsEntry(stableId: 704, section: 70, content: .accountAsset(.sendGift, pd.strings.Settings_SendGift, "", balances.canSendGift(premiumDisabled: premiumDisabled))))
        entries.append(LunelleSettingsEntry(stableId: 705, section: 70, content: .footer(tr("Баланс и подарки текущего аккаунта Telegram. GRAM здесь — доход в Telegram, а не баланс отдельного кошелька.", "Balances and gifts of the current Telegram account. GRAM here means Telegram earnings, not the balance of a separate wallet."))))'''

def transform(menu):
    if any(s in menu for s in ("case accountAsset(", "var openAssets:")) or re.search(r'stableId: 70[3-5]\b', menu):
        raise ValueError("Assets were already applied or stable IDs collide")
    body = once(menu, '    private var iconRequestInFlight = false', '    var openAssets: ((LunelleAssetDestination) -> Void)?\n    private var iconRequestInFlight = false')
    body = once(body, '        case demoGarden(String, Bool, Bool)', '        case accountAsset(LunelleAssetDestination, String, String, Bool)')
    body = once(body, OLD_ACTION, NEW_ACTION)
    body = once(body, OLD_ROWS, NEW_ROWS)
    body = once(body, 'context.sharedContext.presentationData, model.state.get())', 'context.sharedContext.presentationData, model.state.get(), lunelleAssetBalances(context: context))')
    body = once(body, '|> map { pd, local -> (ItemListControllerState,', '|> map { pd, local, balances -> (ItemListControllerState,')
    body = once(body, '    model.present = { [weak controller] item in', '''    model.openAssets = { [weak controller] destination in
        Task { @MainActor [weak controller] in
            guard let controller else { return }
            await lunelleOpenAccountAsset(destination, context: context, from: controller)
        }
    }
    // Refresh through Telegram's existing read-only contexts, including when entered via search.
    context.starsContext?.load(force: false)
    context.tonContext?.load(force: false)
    model.present = { [weak controller] item in''')
    if any(s in body for s in ('demoGarden', 'LunelleDemoController', 'Moon Garden', 'Лунный сад')):
        raise ValueError("Unexpected signed-in demo reference remains")
    return body

def plan(root):
    if subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip() != PIN:
        raise ValueError('Unexpected Telegram checkout')
    if (root/HELPER).exists():
        raise ValueError('Will not overwrite helper')
    return {MENU: transform((root/MENU).read_text()), HELPER: (BASE/'native_assets'/HELPER.name).read_text()}

if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('upstream', type=Path)
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()
    root = args.upstream.resolve()
    files = plan(root)
    if not args.check:
        for path, value in files.items():
            (root/path).write_text(value)
    print(('Validated' if args.check else 'Installed'), 'native Telegram account assets; no payment action invoked.')
