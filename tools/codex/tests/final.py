"""Check the assembled tree, including interactions between independently tested stages."""
from pathlib import Path
import re
import sys


def verify_privacy(load):
    menu = load('SettingsUI/Sources/LunelleSettingsController.swift')
    assert 'case let .privacy(option, title, enabled):' in menu
    for key in ['shield', 'hidePhone', 'systemKeyboard', 'directWebMedia', 'networkFallback']:
        assert menu.count('case .' + key + ':') == 1
    app = load('TelegramUI/Sources/AppDelegate.swift')
    for token in ['addBackgroundUploadTask', 'addBackgroundDownloadTask', 'uploadInBackround', 'localhost:', 'https://example.com', 'LoggingSettings(logToFile: true']:
        assert token not in app, token
    assert 'uploadInBackround' not in load('TelegramUI/Sources/SharedAccountContext.swift')
    assert app.count('shouldAllowExtensionPointIdentifier') == 1
    assert 'extensionPointIdentifier != .keyboard || !LunellePrivacy.isEnabled(.systemKeyboard)' in app
    scene = load('TelegramUI/Sources/SceneDelegate.swift')
    for event, operation in [('sceneWillResignActive', 'show'), ('sceneDidEnterBackground', 'show'),
                             ('sceneDidBecomeActive', 'hide'), ('sceneDidDisconnect', 'hide')]:
        assert 'privacyCover.' + operation + '(' in scene.split('func ' + event + '(')[1].split('\n    }')[0]
    profile = 'TelegramUI/Components/PeerInfo/'
    for filename in ['SettingsScreenComponent', 'SettingsHeaderTaps', 'SettingsRowViews']:
        assert 'LunellePrivacy.' in load(profile + 'ProfileScreen/Sources/Settings/' + filename + '.swift')
    for filename in ['PeerInfoScreen', 'PeerInfoHeaderNode', 'PeerInfoSettingsItems']:
        assert 'LunellePrivacy.' in load(profile + 'PeerInfoScreen/Sources/' + filename + '.swift')
    assert 'LunellePrivacy' not in load('AuthorizationUI/Sources/AuthorizationSequencePhoneEntryController.swift')
    auth = load('TelegramCore/Sources/Authorization.swift')
    assert 'NSUbiquitousKeyValueStore' not in auth and 'cloudValue' not in auth
    assert 'transaction.setStoredLoginTokens(tokens)' in auth and 'transaction.getStoredLoginTokens()' in auth
    assert 'if disableAuthTokens {' in auth
    form = load('AuthorizationUI/Sources/AuthorizationSequencePhoneEntryControllerNode.swift')
    assert 'self.switchNode.isOn = false' in form and 'lunelle.login.contacts' in form
    assert 'self.showsContactChoice && self.contactSyncNode.switchNode.isOn' in form
    assert 'self.showsContactChoice = account != nil' in form and 'syncContacts: true' not in form
    assert 'lunelleInitializeRestoredContacts(transaction: transaction)' in load('TelegramCore/Sources/Account/Account.swift').split('transaction.setState(backupState)')[1]
    restore = load('TelegramCore/Sources/Utils/LunelleContactPrivacy.swift')
    assert restore.index('PreferencesKeys.contactsSettings) == nil') < restore.index('ContactsSettings(synchronizeContacts: false)')
    gate = 'boolForKey:@"app.lunelle.codex.privacy.networkFallback"'
    discovery = load('MtProtoKit/Sources/MTBackupAddressSignals.m').split('fetchBackupIps:(bool)')[1]
    ping = load('MtProtoKit/Sources/MTConnectionProbing.m').split('+ (MTSignal *)pingAddress {')[1]
    assert discovery.index('mapToSignal:') < discovery.index(gate) < discovery.index('return [MTSignal complete]') < discovery.index('[self fetchBackupIpsResolveGoogle:')
    assert ping.index('initWithGenerator:') < ping.index(gate) < ping.index('[subscriber putNext:@false]') < ping.index('[MTPingHelper dispatchOnRunLoopThread:')
    operation = load('MtProtoKit/Sources/MTHttpRequestOperation.m')
    assert 'sharedSession' not in operation
    for marker in ['ephemeralSessionConfiguration', 'URLCredentialStorage = nil', 'HTTPCookieStorage = nil',
                   'HTTPShouldSetCookies = NO', 'URLCache = nil', 'isEqualToString:@"https"']:
        assert operation.index(marker) < operation.index('dataTaskWithRequest:')
    direct = load('TelegramCore/Sources/State/Fetch.swift')
    assert direct.index('guard lunelleAllowsWebMedia(httpReference.url)') < direct.index('fetchHttpResource(url: httpReference.url)')
    assert 'LunellePrivacy.isEnabled(.directWebMedia)' in load('LocationResources/Sources/VenueIconResources.swift')
    assert 'alternativeTranslateText(' not in load('TranslateUI/Sources/Translate.swift')
    assert 'MTHttpRequestOperation dataForHttpUrl' not in load('ShareItems/Impl/Sources/TGShareLocationSignals.m')
    build = load('Telegram/BUILD')
    assert '<key>NSAllowsArbitraryLoads</key>\n        <false/>' in build
    # Review any new outbound API, input capture, logging or credential use
    # before allowing it in these local features. This is a regression guard,
    # not static analysis of every dependency or of Telegram's transport.
    restricted = re.compile(r'\b(?:URLSession\w*|NSURLConnection|NWConnection|CFStream\w*|WKWebView|UIPasteboard|'
                            r'UIKeyInput|UIInputViewController|CGEventTap\w*|IOHID\w*|sendEvent|'
                            r'dlopen|dlsym|socket|sendto|NSLog|print|debugPrint|os_log|Logger)\b|\bconnect\s*\(|https?://')
    groups = {
        'Display/Source': ['Privacy'],
        'AccountContext/Sources': ['AccountBackup', 'AccountKeychain', 'AccountRecovery', 'AccountsViewController'],
        'SettingsUI/Sources': ['HistoryBubble', 'HistoryPresenter', 'HistoryViewController', 'HistoryVoiceController'],
        'TelegramCore/Sources/Utils': ['Capture', 'HistoryStore', 'MediaTypes', 'WebMedia', 'ContactPrivacy'],
        'TelegramUI/Sources': ['Container', 'LaunchNotice', 'PrivacyCover', 'Timeline', 'TimelineItem']
    }
    for directory, names in groups.items():
        for name in names:
            code = load(directory + '/Lunelle' + name + '.swift')
            if name == 'HistoryVoiceController':
                code = code.replace('self.engine.connect(self.player, to: self.engine.mainMixerNode,', '')
            assert not restricted.search(code), name
            if name != 'AccountKeychain':
                assert 'SecItem' not in code, name
    print('Privacy defaults wired to the native menu, scene, settings views, keyboard and both Google fallbacks.')


def verify(load):
    verify_privacy(load)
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
    verify(lambda path: ((root.parent if path.startswith('Telegram/') else root)/path).read_text())
