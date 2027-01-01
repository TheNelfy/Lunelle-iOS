#!/usr/bin/env python3
"""Check actual installed routes and optionally execute the production paired-edit predicate."""
import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from apply import CORE, SCREEN, NODE, ROUTE, SEARCH, MENU, CHAT, addon, menu

def check(source, swiftc=None):
    data = {path: (source / path).read_text() for path in (CORE, SCREEN, NODE, ROUTE, SEARCH, MENU)}
    screen, node, core, route, search, settings = (data[p] for p in (SCREEN, NODE, CORE, ROUTE, SEARCH, MENU))
    history = (source / CHAT / "ChatRecentActionsHistoryTransition.swift").read_text()
    engine = (source / "submodules/TelegramCore/Sources/TelegramEngine/Peers/ChannelAdminEventLogs.swift").read_text()
    n = 0
    def expect(yes, why):
        nonlocal n
        if not yes: raise ValueError(why)
        n += 1
    expect("public static func lunelleModerationEdits(context:" in screen and "lunelleIsModerationLog: true, lunelleEditsOnly: true" in screen, "new mode is scoped")
    expect("self.lunelleEditsOnly = lunelleEditsOnly && lunelleIsModerationLog" in screen, "only restricted route may opt in")
    expect("guard lunelleAllowsModeration(peer) else { return nil }" in screen.split("public static func lunelleModerationEdits(context:")[1].split("required public init")[0], "constructor rechecks entitlement")
    expect("let editsLabel =" in route and addon("edit-action.inc") in route, "actual overflow uses checked peer")
    expect('ChatRecentActionsController.lunelleModeration(context: self.context, peer: EnginePeer(current))' in route, "original delete-only route remains")
    expect("lunelleEditsOnly ? strings.Channel_AdminLogFilter_EventsEditedMessages" in screen, "correct edit screen title")
    expect("if controller.lunelleEditsOnly" in node and "ChannelAdminEventLogFilter(events: .editMessages)" in node, "request edits separately")
    expect("let historyViewUpdate:" in node and "editsOnly: controller.lunelleEditsOnly, upstream: upstreamHistory)" in node, "edit scope passed to data gate")
    branch = node.split("let lunelleIsModerationLog = controller.lunelleIsModerationLog",1)[1].split("let previousView",1)[0]
    expect(branch.index(".editMessages)") < branch.index("setFilter(self.filter)") < branch.index("loadMoreEntries()"), "filter before network page")
    expect("guard self.controller?.lunelleIsModerationLog != true else { return }\n        self.filter = self.filter.withEvents" in node, "lock category changes in scoped journal")
    expect("guard case let .editMessage(previous, updated)" in core and "else { return false }" in core, "reject non-edits")
    expect("return previous.id == updated.id" in core, "versions share exact message id")
    for version in ("previous", "updated"):
        expect("lunelleEligibleModerationMessage(" + version + ", peerId: peerId)" in core, version + " separately filtered")
    for text in ("guard allowed && active", "applicationIsActive", "globalTime()", "age >= 0 && age < lunelleModerationWindow", "48 * 60 * 60", "containsSecretMedia", "minAutoremoveOrClearTimeout", "isCopyProtected()", "EphemeralMessageAttribute"):
        expect(text in core, "policy: " + text)
    expect("case let .editMessage(prev, message):" in history and ".eventLogPreviousMessage(filterOriginalMessageFlags(prev))" in history, "reuse native previous text/caption and current content")
    expect("channelAdminLogEventActionEditMessage" in engine and ".editMessage(prev: prevRendered, new: newRendered)" in engine, "server supplies actual versions")
    expect(all(t not in core for t in ("postbox.transaction", "FileManager", "URLSession", "UserDefaults", "UIPasteboard", "Keychain", "fetchMediaResource", "SQLite")), "no additional storage/download path")
    expect(addon("privacy-routes.inc") in search, "native route adapter installed")
    expect("case let .lunellePrivacy(title, route):" in settings and "lunelleOpenPrivacy(context: model.context" in settings, "user menu opens adapter")
    ids = [int(x) for x in re.findall(r"stableId: (\d+), section:",settings)]
    expect(ids == sorted(set(ids)) and set(range(840,845)) <= set(ids), "unique ids and order")
    for route_id, native in (("privacy/last-seen", ".presence, nil"), ("privacy/last-seen/hide-read-time", ".presence, .lastSeenHideReadTime"), ("privacy/phone-number", ".phoneNumber, nil")):
        entry = search.split('id: "' + route_id + '"',1)[1].split("items.append(",1)[0]
        expect("presentSelectivePrivacySettings(context, " + native + ", present)" in entry, "native " + route_id)
    for name in (".lastSeen", ".readTime", ".phoneNumber"):
        expect(name+")" in settings, "settings destination " + name)
    router = addon("privacy-routes.inc")
    expect("current: info.presence, globalSettings: info.globalSettings" in router, "respect actual saved read-time setting")
    expect("current: info.phoneNumber, phoneDiscoveryEnabled: info.phoneDiscoveryEnabled" in router, "use real phone discovery setting")
    expect("route == .readTime ? .lastSeenHideReadTime : nil" in router and "lunellePrivacyRequest.dispose()" in settings, "focus read-time and dispose pending load")
    expect("weak model" in addon("menu-action.inc") and "take(1)" in router, "guard native asynchronous presentation")
    expect(not any(t in addon("privacy-routes.inc") + addon("edit-action.inc") for t in ("URLSession", "URL(string:", "requestUrl", "UserDefaults", "SecItem", "updateAccount", "readHistory", "typingActivity")), "no custom network, credentials or protocol hooks")
    try:
        menu(settings)
    except ValueError:
        pass
    else:
        raise ValueError("Repeat installation would duplicate rows")
    print(str(n) + " installed-source checks passed; duplicate menu installation rejected")
    if not swiftc: return
    # The actual predicate from LunelleModerationLog, compiled against minimal
    # stand-ins for Telegram id and pre-existing per-message policy (which has
    # its own independent 133-case fixture). No account/network required.
    decl = core[core.index("private func lunelleEligibleModerationEdit("):core.index("func lunelleModerationBatches(")]
    fixture = """
struct EnginePeer { typealias Id = Int }
struct RawID: Equatable { let peer: Int; let index: Int }
struct EngineRawMessage { let id: RawID; let eligible: Bool }
func lunelleEligibleModerationMessage(_ m: EngineRawMessage, peerId: Int) -> Bool {
    return m.id.peer == peerId && m.eligible
}
""" + decl + """
var passed = 0
for oldPeer in [42,43] { for newPeer in [42,43] {
    for oldNumber in [1,2] { for newNumber in [1,2] {
        for oldAllowed in [false,true] { for newAllowed in [false,true] {
            let a = EngineRawMessage(id: RawID(peer: oldPeer, index: oldNumber), eligible: oldAllowed)
            let b = EngineRawMessage(id: RawID(peer: newPeer, index: newNumber), eligible: newAllowed)
            let actual = lunelleEligibleModerationEdit(previous: a, updated: b, peerId: 42)
            precondition(actual == (oldPeer == 42 && newPeer == 42 && oldNumber == newNumber && oldAllowed && newAllowed))
            passed += 1
        }}
    }}
}}
print("\\(passed) paired-edit cases passed")
"""
    with tempfile.TemporaryDirectory(prefix="lunelle-admin-edit-") as d:
        p = Path(d) / "main.swift"; out = Path(d) / "test"
        p.write_text(fixture)
        host_sdk = ['-sdk', subprocess.check_output(['xcrun','--sdk','macosx','--show-sdk-path'],text=True).strip()] if sys.platform == 'darwin' else []
        subprocess.run([swiftc, *host_sdk, "-warnings-as-errors", str(p), "-o", str(out)], check=True)
        subprocess.run([str(out)], check=True)

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("--swiftc", default=shutil.which("swiftc"))
    a = p.parse_args()
    check(a.source, a.swiftc)
