"""Installation-local privacy switches applied to the reviewed Telegram-iOS code."""


def privacy(p, menu):
    p.copy('privacy/LunellePrivacy.swift', 'Display/Source')
    p.copy('privacy/LunellePrivacyCover.swift', 'TelegramUI/Sources')
    app = 'TelegramUI/Sources/AppDelegate.swift'
    start = '    func application(_ application: UIApplication, didFinishLaunchingWithOptions'
    p.replace(app, start, '''    func application(_ application: UIApplication, shouldAllowExtensionPointIdentifier extensionPointIdentifier: UIApplication.ExtensionPointIdentifier) -> Bool {
        return extensionPointIdentifier != .keyboard || !LunellePrivacy.isEnabled(.systemKeyboard)
    }

''' + start)
    scene = 'TelegramUI/Sources/SceneDelegate.swift'
    p.replace(scene, '    var window: UIWindow?', '''    var window: UIWindow?
    private let privacyCover = LunellePrivacyCover()

    func sceneDidDisconnect(_ scene: UIScene) {
        self.privacyCover.hide()
    }''')
    p.replace(scene, '        self.appDelegate?.handleDidBecomeActive()', '''        self.privacyCover.hide()
        self.appDelegate?.handleDidBecomeActive()''')
    for callback in ['handleWillResignActive', 'handleDidEnterBackground']:
        start = '        self.appDelegate?.' + callback + '()'
        p.replace(scene, start, '''        if let windowScene = scene as? UIWindowScene {
            self.privacyCover.show(in: windowScene)
        }
''' + start)
    # Keep the node's value in sync with UIKit. Otherwise VoiceOver's
    # accessibilityActivate reads false even for an initially enabled row.
    p.replace('ItemListUI/Sources/Items/ItemListSwitchItem.swift',
              '''if switchView.isOn != item.value {
                            switchView.setOn(item.value, animated: animated)''',
              '''if switchView.isOn != item.value || strongSelf.switchNode.isOn != item.value {
                            strongSelf.switchNode.setOn(item.value, animated: animated)''')
    phone(p)
    contacts(p)
    local_login(p)
    diagnostics(p, app)
    external_media(p)
    network(p)
    settings(p, menu)


def phone(p):
    base = 'TelegramUI/Components/PeerInfo/'
    settings = base + 'ProfileScreen/Sources/Settings/'
    legacy = base + 'PeerInfoScreen/Sources/'
    for file in ['SettingsScreenComponent.swift', 'SettingsHeaderTaps.swift']:
        p.replace(settings + file, 'if let phone = user.phone, !phone.isEmpty {',
                  'if !LunellePrivacy.isEnabled(.hidePhone), let phone = user.phone, !phone.isEmpty {')
    header = legacy + 'PeerInfoHeaderNode.swift'
    formatted = 'formatPhoneNumber(context: self.context, number: phone)'
    p.replace(header, 'title = ' + formatted, 'title = self.isSettings ? LunellePrivacy.settingsPhone(' + formatted + ') : ' + formatted)
    for file, prefix, expr in [
        (settings + 'SettingsRowViews.swift', 'let phoneNumber = ', 'formatPhoneNumber(context: context, number: phone)'),
        (header, 'var subtitle = ', 'formatPhoneNumber(context: self.context, number: user.phone ?? "")'),
        (legacy + 'PeerInfoSettingsItems.swift', 'let phoneNumber = ', 'formatPhoneNumber(context: context, number: peer.phone ?? "")'),
        (legacy + 'PeerInfoSettingsItems.swift', 'label: .text(', 'user.phone.flatMap({ formatPhoneNumber(context: context, number: $0) }) ?? ""')
    ]:
        p.replace(file, prefix + expr, prefix + 'LunellePrivacy.settingsPhone(' + expr + ')')
    screen = legacy + 'PeerInfoScreen.swift'
    p.replace(screen, 'if copyPhone, let phone = user.phone, !phone.isEmpty {',
              'if copyPhone, !LunellePrivacy.isEnabled(.hidePhone), let phone = user.phone, !phone.isEmpty {')
    p.replace(screen, '                let contextMenuController = makeContextMenuController(actions: actions)',
              '''                guard !actions.isEmpty else { return }
                let contextMenuController = makeContextMenuController(actions: actions)''')


def contacts(p):
    node = 'AuthorizationUI/Sources/AuthorizationSequencePhoneEntryControllerNode.swift'
    # Reuse Telegram's localized switch for the very first login too. The
    # change-number screen has no new account to configure.
    p.replace(node, '    private let hasOtherAccounts: Bool', '    private let showsContactChoice: Bool')
    p.replace(node, 'self.hasOtherAccounts = hasOtherAccounts', 'self.showsContactChoice = account != nil || hasOtherAccounts')
    p.replace(node, 'self.switchNode.isOn = true', 'self.switchNode.isOn = false')
    p.replace(node, '        if let switchView = self.switchNode.view as? UISwitch {',
              '''        if let switchView = self.switchNode.view as? UISwitch {
            switchView.isAccessibilityElement = true
            switchView.accessibilityLabel = self.titleNode.attributedText?.string
            switchView.accessibilityIdentifier = "lunelle.login.contacts"''')
    p.section(node, '    var syncContacts: Bool {', '    var selectCountryCode:', '''    var syncContacts: Bool {
        return self.showsContactChoice && self.contactSyncNode.switchNode.isOn
    }

''')
    p.replace(node, '        if self.hasOtherAccounts {', '        if self.showsContactChoice {')
    p.replace(node, '        insets.top = layout.statusBarHeight ?? 20.0',
              '        insets.top = self.showsContactChoice ? navigationBarHeight : (layout.statusBarHeight ?? 20.0)')
    p.replace(node, '        let tokenSignal = sharedContext.activeAccountContexts',
              '        let syncContacts = self.syncContacts\n        let tokenSignal = sharedContext.activeAccountContexts')
    p.replace(node, 'allProductionUserIds, syncContacts: true)', 'allProductionUserIds, syncContacts: syncContacts)')
    # Restoring a missing local database does not confer consent to import
    # the device address book. Never rewrite a saved setting on an update.
    p.copy('privacy/LunelleContactPrivacy.swift', 'TelegramCore/Sources/Utils')
    account = 'TelegramCore/Sources/Account/Account.swift'
    p.replace(account, '                            transaction.setState(backupState)',
              '''                            transaction.setState(backupState)
                            lunelleInitializeRestoredContacts(transaction: transaction)''')


def local_login(p):
    # Avoid an implicit cross-install login-token store even if a re-signer
    # adds iCloud KVS. Keep the bounded, application-local AccountManager
    # path used by Telegram's own authorization and code retry logic.
    auth = 'TelegramCore/Sources/Authorization.swift'
    p.section(auth, '        var cloudValue: [Data] = []', '        tokens.insert(token, at: 0)', '')
    p.section(auth, '        NSUbiquitousKeyValueStore.default.set(', '        transaction.setStoredLoginTokens(tokens)', '')
    p.section(auth, '    var cloudValue: [Data] = []', '    return accountManager.transaction { transaction -> [Data] in', '')
    p.section(auth, '        for data in cloudValue {', '        if disableAuthTokens {', '')


def diagnostics(p, app):
    # The upstream experimental URLSession upload and example download are
    # unrelated to MTProto delivery. No test transport in the installed app.
    shared = 'TelegramUI/Sources/SharedAccountContext.swift'
    hook = 'makeTelegramAccountAuxiliaryMethods(uploadInBackground: appDelegate?.uploadInBackround)'
    if p.read(shared).count(hook) != 3:
        raise ValueError('Unexpected background upload call sites')
    p.edits[shared] = p.read(shared).replace(hook, 'makeTelegramAccountAuxiliaryMethods(uploadInBackground: nil)')
    p.section(app, '    private var backgroundSessionSourceDataDisposables:', '    private func runCacheReindexTasks(', '')
    p.replace(app, '        //self.addBackgroundDownloadTask()\n', '')
    # A sandbox receipt after a personal re-sign must not implicitly enable
    # diagnostic files. Preserve explicit choices in Telegram's debug menu.
    p.section(app, '        var isDebugConfiguration = false', '        let isUITest = CommandLine.arguments.contains',
              '''        LoggingSettings.defaultSettings = LoggingSettings(logToFile: false, logToConsole: false, redactSensitiveData: true)

''')


def external_media(p):
    # Telegram's webDocumentNoProxy asks the client to contact a URL
    # directly. Do not touch ordinary documents or MTProto CDN downloads.
    fetch = 'TelegramCore/Sources/State/Fetch.swift'
    p.copy('privacy/LunelleWebMedia.swift', 'TelegramCore/Sources/Utils')
    anchor = '    } else if let httpReference = resource as? HttpReferenceMediaResource {'
    p.replace(fetch, anchor, anchor + '''
        guard lunelleAllowsWebMedia(httpReference.url) else {
            return .fail(.generic)
        }''')
    venue = 'LocationResources/Sources/VenueIconResources.swift'
    p.replace(venue, 'let data: Signal<Data?, NoError> = isBuiltinIcon ? .single(nil) : venueIconData',
              'let data: Signal<Data?, NoError> = (isBuiltinIcon || !LunellePrivacy.isEnabled(.directWebMedia)) ? .single(nil) : venueIconData')
    p.replace(venue, '                } else if isBuiltinIcon {', '                } else {')
    p.replace(venue, '                        default:\n                            image = nil',
              '                        default:\n                            image = UIImage(bundleImageName: "Chat/Message/LocationPinForeground")')
    # The legacy share converter embeds credentials for old third-party
    # location lookups. Keep local Apple Maps parsing. All other URLs stay URLs.
    share = 'ShareItems/Impl/Sources/TGShareLocationSignals.m'
    p.section(share, 'NSString *const TGShareFoursquareHost', '@implementation TGShareLocationResult', '')
    p.section(share, '@interface TGQueryStringComponent', '@implementation TGShareLocationSignals', '')
    p.section(share, '    else if ([self isFoursquareURL:url])', '    return [MTSignal single:nil];', '')
    p.section(share, '+ (MTSignal *)_foursquareLocationForURL:', '+ (bool)isLocationURL:', '')
    p.replace(share, 'return [self isAppleMapsURL:url] || [self isFoursquareURL:url];',
              'return [self isAppleMapsURL:url];')
    p.section(share, '+ (bool)isFoursquareURL:', '@end', '')
    # No call sites at the pin. Exclude the dormant GET-based alternative
    # translator, keeping the native and Telegram translation implementations.
    translation = 'TranslateUI/Sources/Translate.swift'
    beginning = '\nfunc alternativeTranslateText('
    text = p.read(translation)
    if text.count(beginning) != 1 or not text.rstrip().endswith('return userAgents.randomElement() ?? userAgents[0]\n}'):
        raise ValueError('Unexpected translation helpers')
    p.edits[translation] = text[:text.index(beginning)]


def network(p):
    # Keep normal App Transport Security for URL loading. MTProto uses
    # its own transport. The local player may use a loopback media server.
    p.replace('Telegram/BUILD', '        <key>NSAllowsArbitraryLoads</key>\n        <true/>',
              '        <key>NSAllowsArbitraryLoads</key>\n        <false/>\n        <key>NSAllowsLocalNetworking</key>\n        <true/>')
    operation = 'MtProtoKit/Sources/MTHttpRequestOperation.m'
    p.replace(operation, '        NSMutableURLRequest *request = [NSMutableURLRequest requestWithURL:url];',
              '''        if (![url.scheme.lowercaseString isEqualToString:@"https"] || url.host.length == 0 || url.user != nil || url.password != nil) {
            [subscriber putError:[NSError errorWithDomain:NSURLErrorDomain code:NSURLErrorUnsupportedURL userInfo:nil]];
            return nil;
        }
        NSMutableURLRequest *request = [NSMutableURLRequest requestWithURL:url];
        request.HTTPShouldHandleCookies = NO;
        NSURLSessionConfiguration *configuration = [NSURLSessionConfiguration ephemeralSessionConfiguration];
        configuration.HTTPShouldSetCookies = NO;
        configuration.HTTPCookieStorage = nil;
        configuration.URLCredentialStorage = nil;
        configuration.URLCache = nil;
        NSURLSession *session = [NSURLSession sessionWithConfiguration:configuration];''')
    p.replace(operation, '[[NSURLSession sharedSession] dataTaskWithRequest:request', '[session dataTaskWithRequest:request')
    p.replace(operation, '        [dataTask resume];', '        [dataTask resume];\n        [session finishTasksAndInvalidate];')
    # Check at subscription time. The discovery signal is cached on MTContext,
    # so deciding once during account startup would leave stale permissions.
    p.replace('MtProtoKit/Sources/MTBackupAddressSignals.m',
              '    [signals addObject:[self fetchBackupIpsResolveGoogle:isTestingEnvironment phoneNumber:phoneNumber currentContext:currentContext addressOverride:currentContext.apiEnvironment.accessHostOverride]];',
              '''    [signals addObject:[[MTSignal single:@true] mapToSignal:^MTSignal *(id unused) {
        __strong MTContext *context = weakCurrentContext;
        if (context == nil || ![[NSUserDefaults standardUserDefaults] boolForKey:@"app.lunelle.codex.privacy.networkFallback"]) {
            return [MTSignal complete];
        }
        return [self fetchBackupIpsResolveGoogle:isTestingEnvironment phoneNumber:phoneNumber currentContext:context addressOverride:context.apiEnvironment.accessHostOverride];
    }]];''')
    p.replace('MtProtoKit/Sources/MTConnectionProbing.m',
              '        MTMetaDisposable *disposable = [[MTMetaDisposable alloc] init];',
              '''        if (![[NSUserDefaults standardUserDefaults] boolForKey:@"app.lunelle.codex.privacy.networkFallback"]) {
            [subscriber putNext:@false];
            [subscriber putCompletion];
            return nil;
        }
        MTMetaDisposable *disposable = [[MTMetaDisposable alloc] init];''')


def settings(p, menu):
    p.replace(menu, '    let badge: Bool', '''    let badge: Bool
    let privacy = LunellePrivacy.Flag.allCases.map { LunellePrivacy.isEnabled($0) }''')
    p.replace(menu, 'LunellePreferences.formattingChanged, UIApplication.didBecomeActiveNotification',
              'LunellePreferences.formattingChanged, LunellePrivacy.changed, UIApplication.didBecomeActiveNotification')
    p.replace(menu, '        case badge(String, Bool)', '''        case badge(String, Bool)
        case privacy(LunellePrivacy.Flag, String, Bool)''')
    start = '        case let .badge(title, enabled):'
    p.replace(menu, start, '''        case let .privacy(option, title, enabled):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: title, value: enabled, sectionId: section, style: .blocks, updated: { value in
                LunellePrivacy.set(option, value)
                model.refresh()
            })
''' + start)
    start = '        entries.append(LunelleSettingsEntry(stableId: 700, section: 70,'
    p.replace(menu, start, '''        entries.append(LunelleSettingsEntry(stableId: 650, section: 65, content: .header(tr("ПРИВАТНОСТЬ НА УСТРОЙСТВЕ", "PRIVACY ON THIS DEVICE"))))
        for (index, option) in LunellePrivacy.Flag.allCases.enumerated() {
            let title: String
            switch option {
            case .hidePhone: title = tr("Скрывать мой номер", "Hide my phone number")
            case .shield: title = tr("Скрывать в обзоре приложений", "Hide in app switcher")
            case .systemKeyboard: title = tr("Только клавиатура iOS", "Only iOS keyboards")
            case .directWebMedia:
                entries.append(LunelleSettingsEntry(stableId: 655, section: 65, content: .footer(tr(
                    "Номер скрывается при следующем открытии настроек. Выбор клавиатуры применяется при её следующем вызове.",
                    "Your number is hidden the next time you open Settings. The keyboard option takes effect the next time the keyboard opens."
                ))))
                entries.append(LunelleSettingsEntry(stableId: 660, section: 66, content: .header(tr("ПРЯМЫЕ ПОДКЛЮЧЕНИЯ", "DIRECT CONNECTIONS"))))
                title = tr("Внешние медиа и значки", "External media and icons")
            case .networkFallback: title = tr("Резерв через Google", "Google connection fallback")
            }
            let external = option == .directWebMedia || option == .networkFallback
            let stableId = Int32(index) + (external ? 661 : 651)
            entries.append(LunelleSettingsEntry(stableId: stableId, section: external ? 66 : 65, content: .privacy(option, title, local.privacy[index])))
        }
        entries.append(LunelleSettingsEntry(stableId: 669, section: 66, content: .footer(tr(
            "Прямая загрузка значков Foursquare и медиа без прокси Telegram открывает сайтам ваш IP. Веб-страницы и мини-приложения работают отдельно.\\n\\nПри сбое связи Google может получить ваш IP при поиске адресов Telegram через Google DNS и проверке сети. Без этих запросов подключение иногда занимает больше времени.",
            "Loading Foursquare icons and media outside Telegram’s proxy reveals your IP to their hosts. Websites and mini apps work separately.\\n\\nDuring outages, looking up Telegram addresses via Google DNS and testing connectivity via Google may reveal your IP to Google. Reconnecting may take longer without these requests."
        ))))
''' + start)
