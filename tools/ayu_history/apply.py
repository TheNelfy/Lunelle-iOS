#!/usr/bin/env python3
"""Install the reviewed administrator edit feed and native privacy shortcuts.

Run after Lunelle's existing release overlays. Fail before writing if any anchor
has drifted; no credentials, network, generated binary or third-party SDK.
"""
import argparse
import re
import subprocess
from pathlib import Path

PIN = "4334a025cfdfcbf10ed5d98d5f07914797e7c19f"
FILES = Path(__file__).resolve().parent
CHAT = "submodules/TelegramUI/Components/Chat/ChatRecentActionsController/Sources/"
CORE = CHAT + "LunelleModerationLog.swift"
SCREEN = CHAT + "ChatRecentActionsController.swift"
NODE = CHAT + "ChatRecentActionsControllerNode.swift"
ROUTE = "submodules/TelegramUI/Sources/ChatController.swift"
SEARCH = "submodules/SettingsUI/Sources/Search/SettingsSearchableItems.swift"
MENU = "submodules/SettingsUI/Sources/LunelleSettingsController.swift"

def once(text, anchor, replacement):
    if text.count(anchor) != 1:
        raise ValueError("Unreviewed or repeated anchor: " + anchor[:120])
    return text.replace(anchor, replacement, 1)

def addon(name):
    return (FILES / name).read_text(encoding="utf-8")

def menu(text):
    if "case lunellePrivacy(" in text or "LunellePrivacyRoute" in text:
        raise ValueError("Privacy routes already installed")
    ids = [int(n) for n in re.findall(r"stableId: (\d+), section:", text)]
    if ids != sorted(set(ids)) or max(ids) >= 840 or "section: 84," in text:
        raise ValueError("Settings IDs no longer match (install 840-844 last)")
    text = once(text, "    let state: ValuePromise<LunelleLocalSettings>", "    let lunellePrivacyRequest = MetaDisposable()\n    let state: ValuePromise<LunelleLocalSettings>")
    text = once(text, "        for observer in observers {", "        lunellePrivacyRequest.dispose()\n        for observer in observers {")
    text = once(text, "        case footer(String)", "        case lunellePrivacy(String, LunellePrivacyRoute)\n        case footer(String)")
    key = "        case let .footer(text):"
    text = once(text, key, addon("menu-action.inc") + key)
    key = "        let controllerState = ItemListControllerState("
    return once(text, key, addon("menu-rows.inc") + key)

def build(root):
    if subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip() != PIN:
        raise ValueError("Unreviewed upstream revision")
    paths = (CORE, SCREEN, NODE, ROUTE, SEARCH, MENU)
    text = {p: (root / p).read_text(encoding="utf-8") for p in paths}
    # Keep old deletion filter/API untouched, with independent fail-closed mode.
    v = text[SCREEN]
    v = once(v, "    let lunelleIsModerationLog: Bool\n", "    let lunelleIsModerationLog: Bool\n    let lunelleEditsOnly: Bool\n")
    v = once(v, "        self.lunelleIsModerationLog = lunelleIsModerationLog", "        self.lunelleEditsOnly = lunelleEditsOnly && lunelleIsModerationLog\n        self.lunelleIsModerationLog = lunelleIsModerationLog")
    v = once(v, "starsState: StarsRevenueStats?, lunelleIsModerationLog: Bool) {", "starsState: StarsRevenueStats?, lunelleIsModerationLog: Bool, lunelleEditsOnly: Bool = false) {")
    key = "    required public init(coder aDecoder:"
    v = once(v, key, """    public static func lunelleModerationEdits(context: AccountContext, peer: EnginePeer) -> ChatRecentActionsController? {
        guard lunelleAllowsModeration(peer) else { return nil }
        return ChatRecentActionsController(context: context, peer: peer, adminPeerId: nil, starsState: nil, lunelleIsModerationLog: true, lunelleEditsOnly: true)
    }

""" + key)
    title = 'subtitle = self.presentationData.strings.Group_Info_AdminLog + " · " + self.presentationData.strings.Channel_AdminLogFilter_EventsDeletedMessages'
    v = once(v, title, '''let strings = self.presentationData.strings
            subtitle = strings.Group_Info_AdminLog + " · " + (self.lunelleEditsOnly ? strings.Channel_AdminLogFilter_EventsEditedMessages : strings.Channel_AdminLogFilter_EventsDeletedMessages)''')
    text[SCREEN] = v

    v = text[NODE]
    key = "            self.filter = ChannelAdminEventLogFilter(events: .deleteMessages)"
    v = once(v, key, """            if controller.lunelleEditsOnly {
                self.filter = ChannelAdminEventLogFilter(events: .editMessages)
            } else {
    """ + key + """
            }""")
    v = once(v, "peerId: peer.id, upstream: upstreamHistory)", "peerId: peer.id, editsOnly: controller.lunelleEditsOnly, upstream: upstreamHistory)")
    key = "        self.filter = self.filter.withEvents(events).withAdminPeerIds(adminPeerIds)"
    v = once(v, key, "        guard self.controller?.lunelleIsModerationLog != true else { return }\n" + key)
    text[NODE] = v

    v = text[CORE]
    v = once(v, "peerId: EnginePeer.Id, upstream: Signal<LunelleModerationBatch", "peerId: EnginePeer.Id, editsOnly: Bool, upstream: Signal<LunelleModerationBatch")
    key = "            guard case let .deleteMessage(message) = entry.event.action"
    v = once(v, key, """            if editsOnly {
                guard case let .editMessage(previous, updated) = entry.event.action else { return false }
                return lunelleEligibleModerationEdit(previous: previous, updated: updated, peerId: peerId)
            }
""" + key)
    # Below the existing test fixture's extracted source segment, to keep its original checks intact.
    key = "func lunelleModerationBatches(context:"
    v = once(v, key, """private func lunelleEligibleModerationEdit(previous: EngineRawMessage, updated: EngineRawMessage, peerId: EnginePeer.Id) -> Bool {
    return previous.id == updated.id
        && lunelleEligibleModerationMessage(previous, peerId: peerId)
        && lunelleEligibleModerationMessage(updated, peerId: peerId)
}

""" + key)
    text[CORE] = v

    # Add to the same checked group overflow block as the existing delete route.
    # Check current account's peer, chat and privileges again when tapped.
    key = "                                self.push(controller)\n                            })))\n                        }\n\n                        if canViewStats {"
    v = once(text[ROUTE], key, """                                self.push(controller)
                            })))
""" + addon("edit-action.inc") + """                        }

                        if canViewStats {""")
    text[ROUTE] = v

    key = "private func privacySearchableItems(context:"
    text[SEARCH] = once(text[SEARCH], key, addon("privacy-routes.inc") + "\n" + key)
    text[MENU] = menu(text[MENU])
    return text

def apply(root, check=False):
    updates = build(root)
    if not check:
        for path, value in updates.items():
            (root / path).write_bytes(value.encode("utf-8"))
    print(("Validated" if check else "Installed") + " edit audit log and native privacy routes on six source files.")

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    apply(args.source.resolve(), args.check)

