#!/usr/bin/env python3
"""Install the audited quick translator into a pinned, already overlaid Telegram-iOS checkout."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
PIN = "4334a025cfdfcbf10ed5d98d5f07914797e7c19f"
MENU = Path("submodules/SettingsUI/Sources/LunelleSettingsController.swift")
CONTEXT = Path("submodules/TelegramUI/Sources/ChatInterfaceStateContextMenus.swift")
LEGACY = Path("submodules/TranslateUI/Sources/Translate.swift")
PREF = MENU.parent / "LunelleQuickTranslationTarget.swift"
VIEW = CONTEXT.parent / "LunelleQuickTranslationScreen.swift"

def once(source, anchor, replacement):
    if source.count(anchor) != 1: raise ValueError("Unexpected overlay anchor: " + anchor[:80])
    return source.replace(anchor, replacement)

def menu_source(s):
    if "case quickTranslationTarget" in s: raise ValueError("Translation menu already installed")
    ids = [int(x) for x in re.findall(r"stableId: (\d+), section:", s)]
    if any(830 <= x <= 839 for x in ids): raise ValueError("Menu id collision")
    s = once(s, "        case footer(String)", "        case quickTranslationTarget(String)\n        case quickExcluded(String)\n        case footer(String)")
    anchor = "        case let .footer(text):"
    s = once(s, anchor, (HERE/"menu-cases.inc").read_text() + anchor)
    anchor = "        let controllerState = ItemListControllerState("
    return once(s, anchor, (HERE/"menu-rows.inc").read_text() + anchor)

def context_source(s):
    anchor = "                if isSpeakSelectionEnabled() && !messageText.isEmpty {"
    if "LunelleQuickTranslationScreen(" in s or "import SettingsUI\n" not in s or "import TelegramCore\n" not in s:
        raise ValueError("Unexpected context menu version")
    return once(s,anchor,(HERE/"context-action.inc").read_text()+"\n"+anchor)

def legacy_source(s):
    # This dormant legacy helper in the official tree constructs a direct external URL from raw message text;
    # a fork can call it on .tryAlternative. Fail closed even if a caller appears in an overlay. Preserve unrelated code.
    begin = "func alternativeTranslateText(text: String, fromLang: String?, toLang: String) -> Signal<(String, [MessageTextEntity])?, TelegramCore.TranslationError> {"
    end = "func getRandomUserAgent() -> String {"
    if s.count(begin) != 1 or s.count(end) != 1:
        raise ValueError("Unexpected TranslateUI version")
    head, rest = s.split(begin)
    old, last = rest.split(end)
    if "URLSession.shared.dataTask" not in old or 'var uri = "https://translate.goo"' not in old:
        raise ValueError("Unexpected TranslateUI fallback")
    return head + begin + "\n    // Lunelle never sends this text to an external fallback.\n    return .fail(.generic)\n}\n\n" + end + last

def install(root):
    root=Path(root).resolve()
    if subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()!=PIN:
        raise ValueError("Unexpected upstream commit")
    if any((root/p).exists() for p in [PREF, VIEW]):
        raise ValueError("Quick translation already installed or target exists")
    changes = {root/MENU:menu_source((root/MENU).read_text()),
               root/CONTEXT:context_source((root/CONTEXT).read_text()),
               root/LEGACY:legacy_source((root/LEGACY).read_text()),
               root/PREF:(HERE/PREF.name).read_text(), root/VIEW:(HERE/VIEW.name).read_text()}
    for p,v in changes.items(): p.write_text(v)

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("root",type=Path)
    install(ap.parse_args().root)
