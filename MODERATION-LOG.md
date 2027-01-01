# Журнал удалений для администраторов супергруппы

Этот документ описывает серверный журнал Telegram. Для опциональных локальных копий Codex есть [отдельная история удалений](DELETION-HISTORY.md).

**Где найти.** В самой супергруппе удерживайте её аватар в шапке и выберите «Недавние действия · Удалённые сообщения» (названия берутся из активного языка Telegram). Открывается отдельный нативный экран журнала. Это **не** история переписки. В журнале ниже пометки об удалении виден обычный пузырь текста или нативная карточка фотографии, видео, голосового или кружка, которую вернул Telegram. Значок 🗑 стоит в заголовке события, не у времени публикации; карточка приглушена до 65% (при включённом повышенном контрасте/снижении прозрачности — без приглушения). Для деталей о 48 часах есть штатная кнопка информации. Удержание названия чата, в отличие от удержания аватара, по-прежнему включает поиск.

**Границы.** Только супергруппы, только участник-создатель или пользователь с админскими правами. Проверяется именно открытая супергруппа при выборе команды; сервер Telegram подтверждает доступ к журналу, клиент следит за изменениями локально известных прав. Вещательные каналы, monoforum / личные сообщения каналам, защищённые группы, старые обычные группы, личные и секретные чаты не получают эту команду. Обычные сообщения никогда не вставляются обратно в живую переписку. Штатный полный журнал, доступный через профиль, не устанавливает и не использует наш новый режим.

Только тип удаления из серверного журнала (не любое исчезновение в чате). Из записей текущей группы исключаются события с будущей датой и возрастом **48 ч и более** по серверным часам, составные, защищённые, секретные, одноразовые, с автоудалением, рекламные/платные, пересланные, ответы с цитированием или связью на другой материал, неизвестные вложения. Время считается от удаления, не отправки. Открытый список пересчитывается таймером следующего истечения и при возвращении приложения; деактивация приложения или локальное снятие прав убирают строки из выдачи. Это не гарантирует мгновенную доставку сервером данных об изменившихся правах на офлайн-устройство. Если Telegram не выдаёт запись или ресурс, мы не восстанавливаем его из локального кэша или другой истории.

Нет собственного хранилища медиа, перехватчика удалений, автосохранения, выдачи прав, экспорта, переноса сессии, фонового опроса или новых сетевых API. Работают штатный сетевой журнал и штатный рендерер Telegram (включая его обычное использование кэша изображений). В новом экране отключены отделяемая полноэкранная галерея, меню по долгому нажатию и изменение фильтра на другие действия; не обещается воспроизведение всех типов или сохранение медиа. «Локальные копии», если установлены, остаются отдельной явной функцией. Ни в общих настройках, ни в их копии никаких новых флагов или ID нет.

## Подключение в overlay-репозиторий

Base Telegram-iOS: `4334a025cfdfcbf10ed5d98d5f07914797e7c19f`. Overlay base: `1979dd9d384e8eee7a9c43659088c2401ac84bbd`. Добавьте файлы из этой папки к overlay-репозиторию. После существующих наложений (после V3/demo, перед подготовкой release) прогоните:

```bash
patch="$OVERLAY/tools/patches/lunelle-moderation-log.patch"
git -C "$SOURCE" apply --check --whitespace=error-all "$patch"
git -C "$SOURCE" apply --whitespace=error-all "$patch"
python3 "$OVERLAY/tools/tests/test_moderation_log.py" "$SOURCE"
# Optional: execute source-extracted production guards against synthetic Swift objects.
python3 "$OVERLAY/tools/tests/test_moderation_log.py" "$SOURCE" --swift-frontend "$(xcrun -f swift-frontend)"
```

No new settings keys. Reuses existing TelegramUI dependency on ChatRecentActionsController and its `Sources/**/*.swift` glob. The deletion-only route is not available in the standalone offline preview (no peers or server log). Verification on pinned, unmodified upstream files: git apply --check with strict added-whitespace lint, actual apply, seven byte-for-byte post-images, reverse check, seven Swift parser passes, 26 installed-source isolation assertions and **133 interpreted Swift predicate checks** (rights matrix, protected peer/media types, text, photos, videos, voice, video messages, membership, age boundaries). No full Telegram, Xcode, simulator or IPA build run for this patch. No real accounts, groups, chats, messages, or credentials accessed.

Before claiming device support: compile against the actual pinned modules; in a consenting disposable supergroup test avatar menu, standard versus focused log, media groups still excluded as documented, light/dark, VoiceOver, mode changes, group-rights change while open, unavailable media, foregrounding and expiry with test data. Native media playback is unverified. Do not describe this patch as an installed or signed version.

## Why this route differs from AyuGram

The independent [AyuGram-iOS fork dims flagged rows to 50%](https://github.com/mapix3/AyuGram-iOS/blob/c1656d06bbc9cac433a98ea98e1bac47b74d1ad6/submodules/TelegramUI/Components/Chat/ChatMessageItemView/Sources/ChatMessageItemView.swift#L764-L782) and [prefixes the timestamp with a trash marker](https://github.com/mapix3/AyuGram-iOS/blob/c1656d06bbc9cac433a98ea98e1bac47b74d1ad6/submodules/TelegramUI/Components/Chat/ChatMessageDateAndStatusNode/Sources/StringForMessageTimestampStatus.swift#L262). Lunelle does not reuse its retention mechanism or its assets. The [Telegram FAQ](https://telegram.org/faq#q-can-i-delete-my-messages) describes deletion without leaving a mark. [API terms §§1.3–1.4](https://core.telegram.org/api/terms) require expected behavior and explicitly forbid preventing self-destruct; ordinary anti-revoke is not named separately. [Telegram's explicit 48-hour admin exception](https://telegram.org/blog/admin-revolution#recent-admin-actions) and [the official admin log API](https://core.telegram.org/api/recent-actions) support this separate moderation view.
