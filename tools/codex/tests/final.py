"""Check the assembled tree, including interactions between independently tested stages."""
from pathlib import Path
import re
import sys

def verify(load):
    menu = load('SettingsUI/Sources/LunelleSettingsController.swift')
    for token in ['let missing = tr(', 'let premiumDisabled = PremiumConfiguration.', 'case let .archive(',
                  'case let .deviceSessions(', 'case let .accountAsset(', 'case let .accountPicker(',
                  'lunellePresentHistory(context:', 'lunellePresentAccountBackup(shared:', '.beginNewAuth(',
                  'case let .icon(', 'case let .toolbar(', 'return "Lunelle Codex"']:
        assert menu.count(token) == 1, token
    stable = [int(x) for x in re.findall(r'LunelleSettingsEntry\(stableId: (\d+),', menu)]
    assert stable == sorted(set(stable)) and {31, 32, 33, 641, 642, 643, 644, 645, 701, 704}.issubset(stable)
    assert 'func lunellePresentHistory(' in load('SettingsUI/Sources/LunelleHistoryPresenter.swift')
    assert 'func lunellePresentAccountBackup(' in load('AccountContext/Sources/LunelleAccountRecovery.swift')
    app = load('TelegramUI/Sources/AppDelegate.swift')
    for token in ['LunelleContainer.resolve(', 'LunelleLaunchNotice(storageFailed: true)',
                  'UnauthorizedApplicationContext(apiId: buildConfig.apiId, apiHash: buildConfig.apiHash',
                  'configuration.sharedContainerIdentifier = self.lunelleSharedContainer']:
        assert token in app, token
    phone = load('AuthorizationUI/Sources/AuthorizationSequencePhoneEntryController.swift')
    assert 'lunelle.login.recovery' in phone and 'self.account?.id' in phone
    # The public phone and passkey routes must both reach Telegram's own
    # engine. Never supply a fixed relying party for this independent bundle.
    sequence = load('AuthorizationUI/Sources/AuthorizationSequenceController.swift')
    assert 'sendAuthorizationCode(accountManager:' in sequence and 'resendAuthorizationCode(accountManager:' in sequence
    assert 'controller.loginWithPasskey =' in sequence and 'authorizeWithPasskey(' in sequence
    assert 'engine.auth.requestPasskeyLoginData(' in phone and 'pkDict["rpId"]' in phone
    assert 'ASAuthorizationPlatformPublicKeyCredentialProvider(relyingPartyIdentifier: relyingPartyIdentifier)' in phone
    layout = load('AuthorizationUI/Sources/AuthorizationSequencePhoneEntryControllerNode.swift')
    assert 'self.managedAnimationNode.isHidden = self.animationNode.isHidden' in layout
    assert 'self?.managedAnimationNode.isHidden = false' not in layout
    intro = load('RMIntro/Sources/platform/ios/RMIntroViewController.m')
    assert 'englishStrings[@"Tour.Title1"] = @"Lunelle Codex";' in intro
    assert 'imageNamed:@"LunelleWelcome"' in intro and '[_pageScrollView setPage:0]' in intro
    replay = load('TelegramCore/Sources/State/Sync/StateReplay+Messages.swift')
    assert replay.count('lunelleCaptureDeletions(') == 2
    for boundary, deletion in [('applyDeleteMessagesWithGlobalIds(', 'transaction.deleteMessagesWithGlobalIds('),
                               ('applyDeleteMessages(', '_internal_deleteMessages(')]:
        section = replay.split('func ' + boundary)[1].split('\n    func ')[0]
        assert section.index('lunelleCaptureDeletions(') < section.index(deletion)
    assert 'lunelleReadLeft:' in load('OpusBinding/Sources/OggOpusReader.m')
    assert '//submodules/OpusBinding:OpusBinding' in load('SettingsUI/BUILD')
    timeline = load('TelegramUI/Sources/ChatHistoryListNode.swift')
    items = load('TelegramUI/Sources/LunelleTimelineItem.swift')
    assert timeline.count('case let .LunelleDeletion(') == 2
    assert 'class LunelleTimelineItem: ListViewItem, ChatHistoryItemWithHeaders' in items
    assert 'class LunelleTimelineItem: ChatMessageItem' not in items
    assert 'import Postbox' not in items
    assert 'public final class LunelleHistoryBubbleView' in load('SettingsUI/Sources/LunelleHistoryBubble.swift')
    assert 'LunelleOfflineAppDelegate' not in load('TelegramUI/Sources/LunelleIconSystem.swift')
    assert 'Lunelle Codex' in load('Display/Source/LunelleAppearance.swift')
    print('Final overlay routes, protected storage, native login, deletion order and retained balance features verified.')

if __name__ == '__main__':
    root = Path(sys.argv[1])/'submodules'
    verify(lambda path: (root/path).read_text())
