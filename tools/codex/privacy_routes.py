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


def network(p):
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
            case .networkFallback: title = tr("Резервная связь через Google", "Google connection fallback")
            }
            entries.append(LunelleSettingsEntry(stableId: 651 + Int32(index), section: 65, content: .privacy(option, title, local.privacy[index])))
        }
        entries.append(LunelleSettingsEntry(stableId: 659, section: 65, content: .footer(tr(
            "Номер скрывается при следующем открытии настроек. Выбор клавиатуры применяется при её следующем вызове.\\n\\nПри сбоях связи можно разрешить запрос адресов Telegram через Google DNS и проверку сети через Google. Google увидит ваш IP. Без этих запросов подключение иногда занимает больше времени.",
            "Your number is hidden the next time you open Settings. The keyboard option takes effect the next time the keyboard opens.\\n\\nDuring outages you can allow Telegram address lookup via Google DNS and a connectivity check via Google. Google will see your IP address. Reconnecting may take longer without these requests."
        ))))
''' + start)
