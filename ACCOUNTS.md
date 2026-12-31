# Аккаунты на этом устройстве

**Настройки → Настройки Lunelle → Аккаунты → Переключить аккаунт.** Текущий аккаунт подписан отдельно; нажатие имени другого уже подключённого аккаунта запускает штатное переключение Telegram. С одинаковыми именами показывается номер позиции. В списке нет номеров телефонов и профилей из другой (тестовой или рабочей) среды. Если аккаунт удалён или активный профиль изменился, пока был открыт выбор, переключение не выполняется. Если аккаунт единственный, показана подсказка о штатном пункте «Добавить аккаунт».

**Это не безлимитные аккаунты.** Telegram публично относит четвёртый аккаунт к Premium. В закреплённом Telegram-iOS 13.5 штатные настройки проверяют право на дополнительный слот (3/4 в этой версии), прежде чем начать вход, либо показывают экран ограничения. Хотя проверки находятся в клиенте, это не независимый от подписки предел. Swiftgram рекламирует unlimited и заменяет проверку количества в своей версии исходника; это не подтверждение разрешения Telegram. Условия API прямо не устанавливают число слотов. Lunelle не меняет подписку, проверку лимита, функцию входа, существующие сессии, уведомления или серверные ограничения. Новая кнопка переключает только по явному нажатию, без внешнего запроса и без записи персональных данных собственным кодом Lunelle.

- [Telegram: Doubled Limits](https://telegram.org/blog/700-million-and-premium#doubled-limits)
- [Telegram API Terms, §§1.2–1.4](https://core.telegram.org/api/terms)
- [Swiftgram: features](https://swiftgram.app/)
- [Telegram iOS: pinned native check](https://github.com/TelegramMessenger/Telegram-iOS/blob/4334a025cfdfcbf10ed5d98d5f07914797e7c19f/submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoScreenSettingsActions.swift)
- [Swiftgram: corresponding file](https://github.com/swiftgram/Telegram-iOS/blob/25c6e3b6c59b5cbb08cbcfbc848c3bdc62e0008f/submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoScreenSettingsActions.swift)

### Integration

Run after the existing menu and any other optional menu overlays:

    python3 tools/accounts/apply.py upstream --check
    python3 tools/accounts/apply.py upstream
    python3 tools/accounts/test.py upstream
    swiftc -warnings-as-errors tools/accounts/LunelleAccountChoices.swift tools/accounts/tests.swift -o "$RUNNER_TEMP/lunelle-account-tests"
    "$RUNNER_TEMP/lunelle-account-tests"

Targets: generated SettingsUI/Sources/LunelleSettingsController.swift and two new files alongside it. SettingsUI already includes Sources/**/*.swift, TelegramCore, AccountContext and AlertComponent. The installer checks upstream HEAD, uniqueness and ordering, and never modifies native Add Account or authorization code. Entry is not added to the public offline scene.

**Verified locally:** connector SHA of the baseline settings template matched; installation and source checks on a copy at the pinned upstream HEAD, Swift syntax parse for all changed Swift files, Swift policy tests on synthetic snapshots, menu callback exercised with Telegram UI/service stand-ins (successful explicit switch, names handled as text, stale selection rejected, production/test environment isolation, RU/EN copy), no-demo anchor fallback and row-ID collision failures. **Not verified:** full Xcode build, real sign-in, installed iPhone 15 layout, real account transition, push delivery. No real profiles or API credentials were used.
