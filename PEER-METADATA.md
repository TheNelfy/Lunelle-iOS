# ID, DC и устройства в Lunelle

## Что добавлено

- В обычных профилях Telegram (оба варианта интерфейса) без переключателя показан числовой ID уже загруженного профиля. Формат соответствует Bot API: пользователь положительный, обычная группа отрицательная, канал/супергруппа и monoforum используют числовое смещение 10¹² с отрицательным знаком. Тип указан в подписи. Неизвестные/несовпадающие профили, отдельные секретные чаты и псевдопрофили Saved Messages не получают таких строк.
- Если Telegram уже предоставил ресурс аватара с DC, рядом показан «DC аватара (файл)». При отсутствии данных строка отсутствует. Это DC хранения фото, **не место жительства и не текущий DC аккаунта другого человека**.
- В собственном профиле дополнительно показан «DC подключения» по собственному `context.account.network.datacenterId`. Для тестовой среды есть отдельная метка. В меню Lunelle, в секции «Аккаунты», по умолчанию также показываются собственные ID и DC подключения.
- «Устройства и сеансы» в этой же секции по явному нажатию открывает обычный экран Telegram. Можно проверить действующие сеансы, использовать его штатный путь подключения устройства и завершать сеансы с родными диалогами подтверждения. Lunelle не инициирует вход, не читает/копирует ключи, не сохраняет дополнительную копию сеансов и не меняет права или сроки авторизации.

## Откуда значения

- [Swiftgram 13.5, SGPeerInfoRows.swift](https://github.com/swiftgram/Telegram-iOS/blob/25c6e3b6c59b5cbb08cbcfbc848c3bdc62e0008f/Swiftgram/SGPeerInfoRows/Sources/SGPeerInfoRows.swift): использует ID из peer и DC ресурса аватара; в отличие от Lunelle также выводит страну номера из дополнительных полей. Не используем эти поля, конкатенацию "-100" или внешние запросы.
- [Telegram Bot API dialog IDs](https://core.telegram.org/api/bots/ids): правила и диапазоны ID, включая monoforum.
- [Telegram userProfilePhoto](https://core.telegram.org/constructor/userProfilePhoto): dc_id обозначает DC хранения фото.
- [Telegram iOS Network.swift](https://github.com/TelegramMessenger/Telegram-iOS/blob/4334a025cfdfcbf10ed5d98d5f07914797e7c19f/submodules/TelegramCore/Sources/Network/Network.swift): native public let datacenterId; используется только собственный Network.
- [Telegram API terms](https://core.telegram.org/api/terms): конфиденциальность и сохранение обычных свойств клиента.

## Сохранение входа

Штатная авторизация Telegram-iOS сохраняется в существующем хранилище приложения. Закреплённый AppDelegate выбирает обычный App Group и путь аккаунтов; Account.swift открывает существующий AuthorizedAccountState и строит подключение с его штатным DC. Эти пути не изменены. Следовательно, при обычном обновлении с совместимыми App ID, подписью, entitlements и сохранённым контейнером действующий вход **обычно** сохраняется. SideStore/AltStore могут изменять идентификаторы/entitlements при повторной подписи; сохранение контейнера нельзя гарантировать. Удаление приложения, переустановка или отзыв сеанса могут потребовать повторной авторизации. Не удаляйте рабочее приложение только ради обновления. Проверяйте сохранение входа на подписанном iPhone перед переходом на новую сборку; не используйте внешний экспорт секретов.

Копия настроек оформления Lunelle не является копией активных сеансов. Сеансы разных подписей/устройств не импортируются.

## Integration (after registration + account picker + other settings overlays)

    python3 tools/peer_metadata/apply.py upstream --check
    python3 tools/peer_metadata/apply.py upstream
    python3 tools/peer_metadata/test.py upstream
    swiftc -warnings-as-errors tools/peer_metadata/LunelleMetadataCore.swift tools/peer_metadata/tests.swift -o "$RUNNER_TEMP/lunelle-metadata-tests"
    "$RUNNER_TEMP/lunelle-metadata-tests"

Only generated PeerInfoData/Sources/{LunelleMetadataCore,LunelleProfileMetadata}.swift, PeerInfoScreen/Sources/PeerInfoProfileItems.swift, ProfileScreen/Sources/ProfileScreenComponent.swift, and SettingsUI/Sources/LunelleSettingsController.swift are written. Existing module imports/globs are used. No modifications to authorization, AccountManager, Keychain, AppDelegate or signing. No changes to the existing balance/appearance signal in unified settings.

**Verified:** checked pinned upstream and exact Swiftgram branch; applied to isolated copy of fully integrated archive/registration/account/balance menu; syntax-parsed changed Swift sources; static source boundary checks; Swift 6.1.2 pure numeric tests including 10,000 namespace samples; mocked profile adapter tests for own/other/group/channel/monoforum/secret/missing/mismatched profiles, avatar-only DC and bilingual labels.

**Not verified:** Xcode/UIKit layout, runtime session retention, actual signed iPhone installation or Telegram service interaction. No actual credentials, session records or user data were read.
