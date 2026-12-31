# Баланс и подарки аккаунта

В **Настройки → Настройки Lunelle → Звёзды, GRAM и подарки** отображаются балансы текущего аккаунта. Строки открывают штатные экраны Telegram: «Мои звёзды» (история), «Мои GRAM» (доход в Telegram, не отдельный кошелёк), «Мои подарки» (включая коллекционные) и «Отправить подарок» (выбор получателя). Коллекционные подарки и операции доступны в рамках возможностей самого аккаунта и сервера. Не все функции покупок или внешнего кошелька доступны в самостоятельно подписанном приложении. Открытие строки само по себе ничего не отправляет и не списывает.

Ноль показывается лишь если он получен из подтверждённого состояния. Нет состояния или баланс ещё не подтверждён после операции — вместо числа отображается «Нет данных». Значения нельзя задать или сохранить в настройках. Форматирование и округление соответствуют главному экрану Telegram. Источник GRAM — собственный Telegram tonContext, не Ethereum или внешний кошелёк. Интерактивный «Лунный сад» в меню вошедшего пользователя заменён. Если отдельно собрать старый офлайн-предпросмотр, он по-прежнему обозначен DEMO и не получает контекст аккаунта.

## Reproduce/integrate

Base: TheNelfy/Lunelle-iOS release commit 1979dd9d384e8eee7a9c43659088c2401ac84bbd; Telegram-iOS 4334a025cfdfcbf10ed5d98d5f07914797e7c19f. Copy tools from this directory into the launcher repository. After existing apply_lunelle_demo.py --with-settings and test_v3_boundaries.py (which tests the historical preimage), before release prepare/configure/build:

    python3 tools/apply_native_assets.py upstream --check
    python3 tools/apply_native_assets.py upstream
    python3 tools/tests/native_assets/test_ui.py upstream
    sh tools/tests/native_assets/test.sh
    python3 tools/test_unified_settings.py upstream --with-archive

The native overlay modifies only the already-prepared SettingsUI/Sources/LunelleSettingsController.swift and creates SettingsUI/Sources/LunelleAccountAssets.swift. The release entry point and all authorization, balance, store and transfer implementations remain untouched. The target includes Sources/**/*.swift and already depends on TelegramCore, TelegramStringFormatting, TelegramPresentationData, AccountContext, Display and SwiftSignalKit. Missing or changed anchors, duplicate helper or IDs, and nonpinned upstream HEAD fail rather than overwriting existing code.

### Evidence and limitations

- Language file at the pin: Settings.MyTon = My GRAM. Native Settings distinguishes the unhosted wallet and GRAM earnings. This shortcut intentionally uses the earnings surface, not a wallet.
- Upstream SettingsActions.swift (.stars/.ton/.premiumGift) and SettingsSearchableItems.swift (my-profile/gifts, stars, ton) establish the navigation and current-account gifts mode. TelegramStringFormatting/TonFormat.swift provides both localized formatters. TelegramCore/.../Payments/Stars.swift provides separate per-account contexts and pending flags. TelegramUI/Sources/OpenResolvedUrl.swift supplies the recipient chooser when no recipient is preselected.
- Locally guarded apply, signed-in menu source assertions, native source cross-check, Swift syntax parse and routing tests using local doubles (including unknown/zero/fraction/pending, separate currency contexts, account selection, access limitations, freeze, leaving the menu). This is not an iOS SDK typecheck, in-device UI test or Telegram network test. No real account data, login, purchase, transfer, signature or new IPA were used. On a signed iPhone compare both balances and history against the official client, verify “My Gifts” and opening/cancelling “Send a Gift” without completing a transaction.
