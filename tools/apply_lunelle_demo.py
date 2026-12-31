#!/usr/bin/env python3
"""Install the Moon Garden on the prepared v2-r2 Telegram-iOS checkout, never its upstream originals."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess

PIN = "4334a025cfdfcbf10ed5d98d5f07914797e7c19f"
PANEL_SHA = "0430a6d1a2e8c6bbb150d86bd5e632d7a2107a59360443b132042251d276b0af"
SOURCE = Path(__file__).resolve().parent / "lunelle_demo"
NAMES = ("LunelleDemoState.swift", "LunelleDemoController.swift")

def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Expected exactly one pinned anchor: {old.strip()[:95]}")
    return text.replace(old, new)

def plan(root, settings):
    head = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    if head != PIN:
        raise ValueError("Unexpected upstream HEAD; review before adapting")
    module = root / "submodules/SettingsUI/Sources"
    panel = module / "Themes/LunelleAppearancePanel.swift"
    if hashlib.sha256(panel.read_bytes()).hexdigest() != PANEL_SHA:
        raise ValueError("Offline appearance panel differs from v2-r2 or demo was applied")
    files = {}
    for name in NAMES:
        dst = module / name
        if dst.exists():
            raise ValueError(f"Refusing to overwrite {name}")
        files[dst] = (SOURCE / name).read_bytes()
    base = panel.read_text()
    old = '''        if !offline {
            navigationItem.rightBarButtonItem = UIBarButtonItem(barButtonSystemItem: .done, target: self, action: #selector(closePanel))
        }'''
    new = '''        if offline {
            let item = UIBarButtonItem(title: "DEMO", style: .plain, target: self, action: #selector(openLunelleDemo))
            item.accessibilityLabel = text("Открыть демосад", "Open demo garden")
            item.accessibilityIdentifier = "lunelle.demo.open"
            navigationItem.rightBarButtonItem = item
        } else {
            navigationItem.rightBarButtonItem = UIBarButtonItem(barButtonSystemItem: .done, target: self, action: #selector(closePanel))
        }'''
    base = once(base, old, new)
    anchor = "    @objc private func closePanel() { dismiss(animated: true) }"
    base = once(base, anchor, '''    @objc private func openLunelleDemo() {
        guard offline else { return }
        navigationController?.pushViewController(LunelleDemoController(russian: russian), animated: true)
    }
''' + anchor)
    files[panel] = base.encode()
    if settings:
        menu = module / "LunelleSettingsController.swift"
        body = menu.read_text()
        if 'LunelleDemoController' in body or 'case demoGarden' in body:
            raise ValueError("Existing gift studio or conflicting unified menu")
        ids = [int(x) for x in re.findall(r"stableId: (\d+), section:",body)]
        sections = [int(x) for x in re.findall(r"section: (\d+), content:",body)]
        if not ids or not sections or max(ids) >= 700 or max(sections) >= 70:
            raise ValueError("Future menu IDs collide; review instead of overwriting")
        body = once(body, '        case footer(String)', '        case demoGarden(String, Bool, Bool)\n        case footer(String)')
        anchor = '        case let .footer(text):'
        body = once(body, anchor, '''        case let .demoGarden(title, russian, dark):
            return ItemListDisclosureItem(presentationData: presentationData, systemStyle: .glass, icon: nil, title: title, label: "", labelStyle: .text, sectionId: section, style: .blocks, disclosureStyle: .arrow, action: {
                let nav = LunelleDemoController.modal(russian: russian)
                nav.overrideUserInterfaceStyle = dark ? .dark : .light
                model.context.sharedContext.applicationBindings.presentNativeController(nav)
            })
''' + anchor)
        anchor = '        let controllerState = ItemListControllerState('
        body = once(body, anchor, '''        entries.append(LunelleSettingsEntry(stableId: 700, section: 70, content: .header(tr("ПЕСОЧНИЦА", "PLAYGROUND"))))
        entries.append(LunelleSettingsEntry(stableId: 701, section: 70, content: .demoGarden(tr("DEMO · Лунный сад", "DEMO · Moon Garden"), ru, pd.theme.overallDarkAppearance)))
        entries.append(LunelleSettingsEntry(stableId: 702, section: 70, content: .footer(tr("Только воображаемые подарки и числа. Ничего не отправляется и не списывается.", "Fictional gifts and figures only. Nothing is sent or charged."))))
''' + anchor)
        files[menu] = body.encode()
    return files

def apply(root, settings=False, check=False):
    # Preflight every preimage and destination before changing anything.
    files = plan(root.resolve(), settings)
    if not check:
        for path, data in files.items():
            path.write_bytes(data)
    print(("Checked" if check else "Installed"), len(files), "files; optional unified row:", settings)

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("upstream", type=Path)
    p.add_argument("--with-settings", action="store_true", help="Link an explicitly labeled DEMO row from both native settings variants")
    p.add_argument("--check", action="store_true", help="Check all inputs and make no changes")
    args = p.parse_args()
    apply(args.upstream, args.with_settings, args.check)
