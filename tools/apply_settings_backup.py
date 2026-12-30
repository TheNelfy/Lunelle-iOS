#!/usr/bin/env python3
"""Install the offline, local-only appearance backup in pinned Telegram-iOS."""
from pathlib import Path
import shutil
import subprocess

PIN = "4334a025cfdfcbf10ed5d98d5f07914797e7c19f"
SWIFT = ("LunelleAppearanceSnapshot.swift", "LunelleAppearanceVault.swift", "LunelleAppearanceBackupUI.swift")

def apply(root):
    root = Path(root).resolve()
    if subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip() != PIN:
        raise ValueError("Unexpected Telegram-iOS source revision")
    sources = root / "submodules/SettingsUI/Sources/Themes"
    if any((sources / file).exists() for file in SWIFT):
        raise RuntimeError("Settings backup overlay already present")
    path = sources / "ThemeSettingsController.swift"
    text = path.read_text()
    def insert(anchor, new):
        nonlocal text
        if text.count(anchor) != 1:
            raise RuntimeError("Settings backup: unexpected match count for " + repr(anchor))
        text = text.replace(anchor, new + anchor)
    insert("    let openBubbleSettings: () -> Void", "    let openLunelleBackup: () -> Void\n")
    insert("        openBubbleSettings: @escaping () -> Void,", "        openLunelleBackup: @escaping () -> Void,\n")
    insert("        self.openBubbleSettings = openBubbleSettings", "        self.openLunelleBackup = openLunelleBackup\n")
    insert("    case showNextMediaOnTapInfo(PresentationTheme, String)", "    case lunelleAppearanceBackup\n")
    insert("            case .otherHeader, .sendWithCmdEnter,", "            case .lunelleAppearanceBackup:\n                return ThemeSettingsControllerSection.other.rawValue\n")
    insert("        case .showNextMediaOnTapInfo:\n            return 18", "        case .lunelleAppearanceBackup:\n            return 8201\n")
    insert("            case let .showNextMediaOnTapInfo(lhsTheme,", "            case .lunelleAppearanceBackup:\n                if case .lunelleAppearanceBackup = rhs { return true }; return false\n")
    insert("            case let .showNextMediaOnTapInfo(_,", """            case .lunelleAppearanceBackup:
                return ItemListDisclosureItem(presentationData: presentationData, systemStyle: .glass, icon: nil, title: lunelleAppearanceBackupTitle(presentationData.strings), label: "", labelStyle: .text, sectionId: self.section, style: .blocks, disclosureStyle: .arrow, action: arguments.openLunelleBackup)
""")
    anchor = "    entries.append(.showNextMediaOnTapInfo(presentationData.theme, strings.Appearance_ShowNextMediaOnTapInfo))"
    if text.count(anchor) != 1:
        raise RuntimeError("Settings backup: missing entries anchor")
    text = text.replace(anchor, anchor + "\n    entries.append(.lunelleAppearanceBackup)")
    insert("    }, openBubbleSettings: {", """    }, openLunelleBackup: {
        lunelleShowAppearanceBackup(context: context, present: { c in presentControllerImpl?(c, nil) })
""")
    files = Path(__file__).resolve().parent / "lunelle_backup"
    if not all((files / file).is_file() for file in SWIFT):
        raise ValueError("Missing Lunelle backup sources")
    for file in SWIFT:
        shutil.copyfile(files / file, sources / file)
    path.write_text(text)

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    apply(parser.parse_args().source)
