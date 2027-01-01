"""Install the app-local user account flows on Telegram's native entry points."""
from pathlib import Path


def accounts(p, menu):
    for file in sorted((Path(__file__).parent/'accounts').glob('*.swift')):
        p.copy('accounts/'+file.name, 'AccountContext/Sources')
    utilities = 'AccountUtils/Sources/AccountUtils.swift'
    p.replace(utilities, 'public let maximumNumberOfAccounts = 3\npublic let maximumPremiumNumberOfAccounts = 4',
              '''// These two constants are used for row visibility, never for allocation.
public let maximumNumberOfAccounts = Int.max
public let maximumPremiumNumberOfAccounts = Int.max''')
    settings = 'TelegramUI/Components/Settings/SettingsModel/'
    p.section(settings + 'Sources/SettingsRows.swift', "/// Today's Add Account limit", "/// The Settings tab's badge",
              '''/// Account capacity is determined by the device and Telegram authorization.
public func settingsAddAccountLimit(current: SettingsAccountKind, others: [SettingsAccountKind]) -> (count: Int, limit: Int, reached: Bool) {
    let count = others.lazy.filter { !$0.isTest }.count + 1
    return (count, Int.max, false)
}

''')
    p.section(settings + 'Tests/SettingsModelTests.swift', '    func testAccountLimitThreeOrFour', '    func testTabBadge',
              '''    func testCodexAddAccountHasNoFixedCeiling() {
        let free = SettingsAccountKind(isPremium: false, isTest: false)
        let test = SettingsAccountKind(isPremium: true, isTest: true)
        for count in [0, 2, 3, 4, 6, 499, 500, 501, 9999] {
            let result = settingsAddAccountLimit(current: free, others: Array(repeating: free, count: count) + [test])
            XCTAssertEqual(result.count, count + 1)
            XCTAssertFalse(result.reached)
        }
    }

''')
    profiles = 'TelegramUI/Components/PeerInfo/'
    p.section(profiles + 'PeerInfoScreen/Sources/PeerInfoScreenSettingsActions.swift', '        case .addAccount:\n',
              '        case .logout:', '''        case .addAccount:
            self.context.sharedContext.beginNewAuth(testingEnvironment: self.context.account.testingEnvironment)
''')
    p.section(profiles + 'ProfileScreen/Sources/Settings/SettingsActions.swift', "    /// Today's Add Account", '    func setupFaqIfNeeded()',
              '''    func addAccount() {
        self.context.sharedContext.beginNewAuth(testingEnvironment: self.context.account.testingEnvironment)
    }

''')
    for path, start, end in (
        ('LogoutOptionsController.swift', '    let arguments = LogoutOptionsItemArguments(addAccount: {', '    }, setPasscode: {'),
        ('DeleteAccountOptionsController.swift', '    }, addAccount: {', '    }, setupPrivacy: {')
    ):
        suffix = ''
        if path.startswith('Delete'):
            suffix = '        context.engine.accountData.addAppLogEvent(type: "deactivate.options_add_account_tap")\n'
        p.section('SettingsUI/Sources/' + path, start, end, start + '\n' + suffix + '''        context.sharedContext.beginNewAuth(testingEnvironment: context.account.testingEnvironment)
        dismissImpl?()
''')

    p.replace(menu, '        case accountPicker(String)', '''        case addAccount(String)
        case accountsBackup(String)
        case accountPicker(String)''')
    p.replace(menu, '        case let .accountPicker(title):', '''        case let .addAccount(title):
            return ItemListDisclosureItem(presentationData: presentationData, systemStyle: .glass, icon: UIImage(systemName: "person.badge.plus"), title: title, label: "", labelStyle: .text, sectionId: section, style: .blocks, disclosureStyle: .arrow, action: {
                model.context.sharedContext.beginNewAuth(testingEnvironment: model.context.account.testingEnvironment)
            })
        case let .accountsBackup(title):
            return ItemListDisclosureItem(presentationData: presentationData, systemStyle: .glass, icon: UIImage(systemName: "key.fill"), title: title, label: "", labelStyle: .text, sectionId: section, style: .blocks, disclosureStyle: .arrow, action: {
                lunellePresentAccountBackup(shared: model.context.sharedContext)
            })
        case let .accountPicker(title):''')
    p.section(menu, '        entries.append(LunelleSettingsEntry(stableId: 640,', '        entries.append(LunelleSettingsEntry(stableId: 700,',
              '''        entries.append(LunelleSettingsEntry(stableId: 640, section: 64, content: .header(tr("АККАУНТЫ", "ACCOUNTS"))))
        entries.append(LunelleSettingsEntry(stableId: 641, section: 64, content: .addAccount(pd.strings.Settings_AddAccount)))
        entries.append(LunelleSettingsEntry(stableId: 642, section: 64, content: .accountPicker(tr("Переключить аккаунт", "Switch account"))))
        if !context.account.testingEnvironment {
            entries.append(LunelleSettingsEntry(stableId: 643, section: 64, content: .accountsBackup(tr("Копии аккаунтов", "Accounts Backup"))))
        }
        entries.append(LunelleSettingsEntry(stableId: 644, section: 64, content: .deviceSessions(tr("Устройства и сеансы", "Devices and sessions"))))
        let ownProfileId = context.account.peerId.id._internalGetInt64Value()
        let ownDC = context.account.network.datacenterId
        var details: [String] = []
        if (1...1_099_511_627_775).contains(ownProfileId) {
            details.append(tr("Ваш ID", "Your ID") + " " + String(ownProfileId))
        }
        if (1...Int(Int32.max)).contains(ownDC) {
            let label = context.account.testingEnvironment ? tr("DC подключения (тест)", "Connection DC (test)") : tr("DC подключения", "Connection DC")
            details.append(label + " " + String(ownDC))
        }
        if !details.isEmpty {
            entries.append(LunelleSettingsEntry(stableId: 645, section: 64, content: .footer(details.joined(separator: "  ·  "))))
        }
''')
    # Reinstallation can leave no signed-in account. The phone flow and its
    # back/next buttons stay intact. No automatic reading of Keychain.
    phone = 'AuthorizationUI/Sources/AuthorizationSequencePhoneEntryController.swift'
    # The keyboard can take away room for the illustration while IntroPhone
    # is playing. Preserve the latest layout decision at handover.
    p.replace('AuthorizationUI/Sources/AuthorizationSequencePhoneEntryControllerNode.swift',
              '''            self?.animationNode.removeFromSupernode()
            self?.managedAnimationNode.isHidden = false''',
              '''            guard let self else { return }
            self.animationNode.removeFromSupernode()
            self.managedAnimationNode.isHidden = self.animationNode.isHidden''')
    p.replace(phone, '        if let countriesConfiguration {\n            AuthorizationSequenceCountrySelectionController.setupCountryCodes', '''        if !isTestingEnvironment && otherAccountPhoneNumbers.0 == nil && otherAccountPhoneNumbers.1.isEmpty && account != nil {
            let restore = UIButton(type: .system)
            let ru = presentationData.strings.baseLanguageCode.lowercased().hasPrefix("ru")
            restore.setTitle(ru ? "Из Связки ключей" : "From Keychain", for: .normal)
            restore.setTitleColor(presentationData.theme.rootController.navigationBar.accentTextColor, for: .normal)
            restore.accessibilityIdentifier = "lunelle.login.recovery"
            restore.addAction(UIAction { [weak self] _ in
                guard let self, !self.inProgress, let id = self.account?.id else { return }
                self.view.endEditing(true)
                lunellePresentAccountBackup(shared: self.sharedContext, login: id)
            }, for: .touchUpInside)
            restore.sizeToFit()
            self.navigationItem.titleView = restore
        }
        if let countriesConfiguration {
            AuthorizationSequenceCountrySelectionController.setupCountryCodes''')
