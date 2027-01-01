#!/usr/bin/env python3
"""Check the actually patched upstream tree. Optional Swift fixture tests do not build Telegram."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

def run(source, swift):
    chat = source / 'submodules/TelegramUI/Components/Chat'
    recent = chat / 'ChatRecentActionsController/Sources'
    node = (recent/'ChatRecentActionsControllerNode.swift').read_text()
    screen = (recent/'ChatRecentActionsController.swift').read_text()
    core = (recent/'LunelleModerationLog.swift').read_text()
    view = (chat/'ChatMessageItemView/Sources/ChatMessageItemView.swift').read_text()
    item = (chat/'ChatMessageItemImpl/Sources/ChatMessageItemImpl.swift').read_text()
    history = (recent/'ChatRecentActionsHistoryTransition.swift').read_text()
    route = (source/'submodules/TelegramUI/Sources/ChatController.swift').read_text()
    checks = [
        'import Postbox' not in core and 'import TelegramCore' in core,
        'ChatRecentActionsController.lunelleAllowsModeration(EnginePeer(peer))' in route,
        'currentId == peer.id' in route and 'current.id == currentId' in route,
        'ChatRecentActionsController.lunelleModeration(context: self.context, peer: EnginePeer(current))' in route,
        'guard lunelleAllowsModeration(peer) else { return nil }' in screen,
        'lunelleIsModerationLog: false)' in screen and 'private init(context:' in screen,
        'guard !self.lunelleIsModerationLog else { return }' in screen,
        'self.filter = ChannelAdminEventLogFilter(events: .deleteMessages)' in node,
        'self.eventLogContext.setFilter(self.filter)' in node,
        'let historyViewUpdate: Signal<LunelleModerationBatch, NoError>' in node,
        'guard allowed && active else { return .single(([], false, .generic, true)) }' in core,
        'context.engine.data.subscribe(TelegramEngine.EngineData.Item.Peer.Peer(id: peerId))' in core,
        'peer?.id == peerId && ChatRecentActionsController.lunelleAllowsModeration(peer)' in core,
        'context.sharedContext.applicationBindings.applicationIsActive' in core,
        'guard case let .deleteMessage(message) = entry.event.action' in core,
        'lunelleVisibleDeletion(date: entry.event.date, now: now)' in core,
        'let now = Int64(context.account.network.context.globalTime())' in core,
        'earliest + lunelleModerationWindow - now' in core and 'timer.invalidate()' in core,
        'if strongSelf.controller?.lunelleIsModerationLog == true { return false }' in node,
        node.count('guard self?.controller?.lunelleIsModerationLog != true') >= 2,
        'if lunelleIsModerationLog { text.append("  🗑") }' in history,
        history.count('lunelleModerationDeletion: lunelleIsModerationLog)') == 1,
        item.count('lunelleSetModerationDimmed(self.lunelleModerationDeletion)') == 2,
        'lunelleModerationDeletion && associatedData.isRecentActions' in item,
        'self.lunelleSetModerationDimmed(false)' in view,
        'isDarkerSystemColorsEnabled' in view and 'isReduceTransparencyEnabled' in view,
        all(token not in core for token in ['.transaction', 'getMessage(', 'FileManager', 'URLSession', 'UserDefaults', 'UIPasteboard', 'write(', '.addMessages', '.putMessages', 'fetchMediaResource', 'MediaBox', 'NSKeyedArchiver']),
    ]
    assert all(checks), [i+1 for i,x in enumerate(checks) if not x]
    print(f'{len(checks)} installed-route and isolation assertions passed')
    if not swift: return
    start = screen.index('    public static func lunelleAllowsModeration')
    end = screen.index('    public static func lunelleModeration(context:', start)
    access = screen[start:end].replace('public static func', 'static func')
    start = core.index('private let lunelleModerationWindow')
    end = core.index('// Only wrap',start)
    policy = core[start:end]
    # Real production gate, date, and media predicates; only Telegram data types
    # are synthetic adapters. No Telegram credentials, binary, IPC, or API used.
    stub = """
struct F: OptionSet {
 let rawValue: Int
 static let isCreator = F(rawValue: 1)
 static let isMonoforum = F(rawValue: 2)
 static let copyProtectionEnabled = F(rawValue: 4)
}
enum Participation { case member, left, kicked }
enum Info { case group,broadcast }
struct Channel { let info: Info; let participationStatus: Participation; let flags: F; let adminRights: Int? }
enum EnginePeer { typealias Id = Int; case channel(Channel), user, secret }
enum Namespaces { enum Message { static let Cloud=2 } }
struct ID { var peerId=100; var namespace=2 }
class Resource {}; final class SecretFileMediaResource: Resource {}
struct Rep { var resource: Resource = Resource() }
class Media {}; class TelegramMediaImage: Media { var representations = [Rep()] }
class TelegramMediaFile: Media { var resource: Resource=Resource(); var isSticker=false; var isVoice=false; var isVideo=false; var isInstantVideo=false }
class Attribute {}; class EphemeralMessageAttribute:Attribute {}; class EphemeralReplacementMessageAttribute:Attribute {}; class EphemeralOutgoingMessageAttribute:Attribute {}; class RestrictedContentMessageAttribute:Attribute {}; class RichTextMessageAttribute:Attribute {}; class ReplyMessageAttribute:Attribute {}
struct EngineRawMessage {
 var id=ID(); var groupingKey:Int?; var forwardInfo:Int?; var adAttribute:Int?
 var protected=false; func isCopyProtected()->Bool { protected }
 var containsSecretMedia=false; var minAutoremoveOrClearTimeout:Int?
 var attributes:[Attribute]=[]; var media:[Media]=[]; var text="тест 🎈"
}
"""
    cases = """
var passed = 0
func check(_ condition: Bool) { precondition(condition); passed += 1 }
for p: EnginePeer? in [nil, .user, .secret] { check(!Gate.lunelleAllowsModeration(p)) }
for group in [false,true] { for status: Participation in [.member,.left,.kicked] {
 for mask in 0..<8 { for admin in [false,true] {
   let channel = Channel(info: group ? .group : .broadcast, participationStatus: status, flags: F(rawValue: mask), adminRights: admin ? 0 : nil)
   let eligible = group && status == .member && (mask == 1 || (mask == 0 && admin))
   check(Gate.lunelleAllowsModeration(.channel(channel)) == eligible)
 }} }}
let now:Int64 = 1_800_000_000
for age in [-1,0,1,172799,172800,172801,604800] {
 check(lunelleVisibleDeletion(date: Int32(now-Int64(age)), now: now) == (age>=0 && age<172800))
}
func accept(_ edit: (inout EngineRawMessage)->Void) -> Bool {
 var msg = EngineRawMessage(); edit(&msg); return lunelleEligibleModerationMessage(msg, peerId:100)
}
check(accept({_ in})); check(!accept({$0.text=""})); check(!accept({$0.id.peerId=200})); check(!accept({$0.id.namespace=4}))
check(!accept({$0.groupingKey=1})); check(!accept({$0.protected=true})); check(!accept({$0.forwardInfo=1})); check(!accept({$0.adAttribute=1})); check(!accept({$0.containsSecretMedia=true})); check(!accept({$0.minAutoremoveOrClearTimeout=90}))
for a in [EphemeralMessageAttribute(),EphemeralReplacementMessageAttribute(),EphemeralOutgoingMessageAttribute(),RestrictedContentMessageAttribute(),ReplyMessageAttribute(),RichTextMessageAttribute()] as [Attribute] { check(!accept({$0.attributes=[a]})) }
let photo=TelegramMediaImage(); check(accept({$0.media=[photo]})); photo.representations=[]; check(!accept({$0.media=[photo]})); photo.representations=[Rep(),Rep(resource:SecretFileMediaResource())]; check(!accept({$0.media=[photo]}))
let file=TelegramMediaFile()
check(!accept({$0.media=[file]}))
file.isVoice=true; check(accept({$0.media=[file]})); file.isVoice=false
file.isInstantVideo=true; check(accept({$0.media=[file]})); file.isInstantVideo=false
file.isVideo=true; check(accept({$0.media=[file]}))
file.isSticker=true; check(!accept({$0.media=[file]})); file.isSticker=false
file.resource=SecretFileMediaResource(); check(!accept({$0.media=[file]}))
check(!accept({$0.media=[Media()]})); check(!accept({$0.media=[Media(),Media()]}))
print("\\(passed) synthetic Swift predicate checks passed")
"""
    program = stub+'\nenum Gate {\n'+access+'}\n'+policy+'\n'+cases
    if sys.platform == 'darwin':
        # The bare Swift frontend on macOS does not discover the SDK/stdlib.
        # Use the same Xcode swiftc driver as other native fixture tests.
        sdk = subprocess.check_output(['xcrun','--sdk','macosx','--show-sdk-path'], text=True).strip()
        with tempfile.TemporaryDirectory(prefix='lunelle-moderation-') as tmp:
            src = Path(tmp) / 'main.swift'
            exe = Path(tmp) / 'fixture'
            src.write_text(program)
            subprocess.run(['xcrun','--sdk','macosx','swiftc','-sdk',sdk,str(src),'-o',str(exe)], check=True)
            subprocess.run([str(exe)],check=True)
    else:
        subprocess.run([swift,'-interpret','-'],input=program,text=True,check=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('source', type=Path); p.add_argument('--swift-frontend')
    a=p.parse_args(); run(a.source,a.swift_frontend)


