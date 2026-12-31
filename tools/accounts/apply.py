#!/usr/bin/env python3
"""Install a native existing-account picker in the signed-in Lunelle menu only."""
import argparse
import re
import subprocess
from pathlib import Path

PIN = '4334a025cfdfcbf10ed5d98d5f07914797e7c19f'
ASSETS = Path(__file__).resolve().parent
NAMES = ('LunelleAccountChoices.swift', 'LunelleAccountPicker.swift')
MENU = 'submodules/SettingsUI/Sources/LunelleSettingsController.swift'
ROWS = '''        entries.append(LunelleSettingsEntry(stableId: 640, section: 64, content: .header(tr("АККАУНТЫ", "ACCOUNTS"))))
        entries.append(LunelleSettingsEntry(stableId: 641, section: 64, content: .accountPicker(tr("Переключить аккаунт", "Switch account"))))
'''

def once(body, old, new):
    if body.count(old) != 1:
        raise ValueError('Missing or ambiguous reviewed anchor: ' + old[:80])
    return body.replace(old, new)

def menu_text(text):
    if 'case accountPicker' in text or 'lunelleShowAccountPicker' in text:
        raise ValueError('Already installed')
    ids = [int(x) for x in re.findall(r'stableId: (\d+), section:', text)]
    if ids != sorted(set(ids)) or any(x in (640, 641) for x in ids) or re.search(r'section: 64, content:', text):
        raise ValueError('Unreviewed settings row ordering or ID collision')
    result = once(text, '        case footer(String)', '        case accountPicker(String)\n        case footer(String)')
    key = '        case let .footer(text):'
    result = once(result, key, '''        case let .accountPicker(title):
            return ItemListDisclosureItem(presentationData: presentationData, systemStyle: .glass, icon: nil, title: title, label: "", labelStyle: .text, sectionId: section, style: .blocks, disclosureStyle: .arrow, action: { [model] in
                lunelleShowAccountPicker(context: model.context, present: { [weak model] controller in model?.present?(controller) })
            })
''' + key)
    # Both variants (with/without demo) use the same controller state. Insert
    # before the next top-level section, not inside another feature's condition.
    next_id = next((x for x in ids if x > 641), None)
    if next_id is not None:
        pat = r'^        entries\.append\(LunelleSettingsEntry\(stableId: ' + str(next_id) + r', section:'
        matches = list(re.finditer(pat, result, re.M))
        if len(matches) != 1:
            raise ValueError('Later settings section does not have an unconditional start')
        at = matches[0].start()
        result = result[:at] + ROWS + result[at:]
    else:
        key = '        let controllerState = ItemListControllerState('
        result = once(result, key, ROWS + key)
    found = [int(x) for x in re.findall(r'stableId: (\d+), section:', result)]
    if found != sorted(set(found)):
        raise ValueError('Settings rows not sorted')
    return result

def run(root, check=False):
    if subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip() != PIN:
        raise ValueError('Unreviewed upstream commit')
    menu = root / MENU
    updates = {menu: menu_text(menu.read_text()).encode()}
    for name in NAMES:
        dst = menu.with_name(name)
        if dst.exists():
            raise ValueError('Refusing to replace ' + name)
        updates[dst] = (ASSETS/name).read_bytes()
    if not check:
        for file, data in updates.items():
            file.write_bytes(data)
    print(('Verified' if check else 'Installed') + ' signed-in menu and optional existing-account choice; no other files touched.')

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('--check',action='store_true')
    a = p.parse_args()
    run(a.source.resolve(),a.check)
