# DEMO · Лунный сад / Moon Garden

Этот прототип сохранён для проверки прежнего этапа. Он исключён из приложения Lunelle Codex и не появляется в меню.

Автономная миниатюра в Lunelle. Два нарисованных на месте вымышленных подарка, «Лунный бутон» и «Орбитальный цветок», для двух вымышленных персонажей. Можно раскрыть цветок, сменить персонажа, ввести демонстрационные значения Stars и GRAM и сбросить всё одним нажатием. Ввод не требует аккаунта. Цветок не стоит денег и не меняет ни одного баланса. Закрытие экрана уничтожает его состояние.

**Это не Telegram-чат, настоящий NFT, подарок, транзакция или подтверждение.** Отдельная сцена, а не оформление настоящей переписки. Метка DEMO закреплена над прокруткой, включена в карточку, баланс и подпись каждого поля, дважды нарисована в самой иллюстрации. Никаких имён пользователей, произвольных адресатов, времени, чеков, идентификаторов транзакций, входа через Telegram, API кошелька, экспорта, переключателя маркировки или сохранения на диск. Как для любого интерфейса, внешнее редактирование снимка экрана предотвратить невозможно.

## Integration

For the pinned Telegram-iOS 13.5 checkout (`4334a025cfdfcbf10ed5d98d5f07914797e7c19f`) after Lunelle v2-r2 overlays (project baseline `3608e2d9e909ccf81ce712cfa99775834f3f9b6b`). Keep these sources in a feature folder, for example `addons/moon-garden/`; no changes to upstream repository history, CI, provisioning or credentials are required to stage the source.

On a **fresh prepared checkout**, after applying the existing appearance and native unified settings overlays:

```sh
python3 tools/apply_lunelle_demo.py upstream --with-settings --check
python3 tools/apply_lunelle_demo.py upstream --with-settings
```

Omit `--with-settings` to install only the offline entry. The existing public scene stays the boot path: `LunelleOfflineAppDelegate → LunelleOfflineSceneDelegate → UINavigationController → LunelleAppearancePanel → DEMO (right navigation item)`. The optional native row is `Settings → Lunelle Settings → Playground → DEMO · Moon Garden`. Native integration passes only the language and interface appearance; the feature's constructor takes a Boolean, no account, network or wallet object. No Telegram composer, chat history or actual gifts are touched. The settings row uses the same normal app binding to present a UIKit controller originally used by the appearance panel.

The project’s SettingsUI target already globs `Sources/**/*.swift`. Both files install side-by-side under `submodules/SettingsUI/Sources/`. The installer verifies the upstream pin, checks the exact baseline offline panel SHA-256, requires unique stable anchors/IDs for the optional menu, and checks all changed destinations first. Duplicate, drifted and partial installs are rejected. The strict installer generates the two entry-point changes.

**Other app/harness:** `LunelleDemoController(russian: Bool)` can be pushed on a UIKit navigation stack. When presenting modally, use `LunelleDemoController.modal(russian: Bool)` (includes a Close button). Direct standalone dependencies are UIKit and the Swift standard library.

## Verification

Run the following from this repository after applying the demo installer.

```sh
swiftc -swift-version 5 -warnings-as-errors tools/lunelle_demo/LunelleDemoState.swift tools/tests/demo/main.swift -o /tmp/lunelle-demo-model
/tmp/lunelle-demo-model
python3 tools/test_v3_boundaries.py /path/to/demo-installed-upstream
```

For Apple SDK compilation on macOS, point to a separate checkout **with the demo installed**:

```sh
sh tools/tests/demo/typecheck_apple.sh /path/to/demo-installed-upstream
```

Use the ordinary Lunelle build for the complete optional native settings row; the standalone Apple SDK script covers the demo, real offline appearance panel and scene but not Telegram dependencies.

**Verified on Linux:** Swift 6.1.2 compiled and executed 2,246 assertions, including valid ranges (0–999,999 Stars, 0–999,999.99 GRAM), ASCII integer/fixed-point grammar, comma/period input, oversized/invalid/overflow-like forms, reset, two-character scenes, replay idempotence and unchanged balances after opening gifts. Installer run against a separate prepared tree; route assertions, original source integrity, preimage drift rejection and existing v2-r2 settings regression suite (with archive) passed. The modified controllers parse with Swift; both entry-point diffs pass `git apply --check`.

**Not verified by these checks:** compiling/linking real UIKit against Xcode, rendered appearance, VoiceOver layout, signed installation or physical iPhone operation. No new IPA is produced by these sources/tests. A separate simulator run may supply this evidence.

### iOS acceptance checklist

1. On a simulator choose Russian, Light, then English, Dark. From the public appearance panel tap **DEMO** (accessibility ID `lunelle.demo.open`); press Back afterward to confirm the same panel is restored.
2. Hold a portrait iPhone 15 and rotate to landscape. Check that the fixed `lunelle.demo.banner` never disappears while scrolling/editing; the gift artwork and balance fields keep their own marks. Test the largest Accessibility Text setting, VoiceOver reading order, Reduce Motion and keyboard dismissal. At narrow heights scroll still reaches Reset.
3. At `lunelle.demo.plant` activate the flower; its caption says nothing was sent, no balances decrease, and the original flower design opens. Replay; then tap `lunelle.demo.cast` for the other fictional character/gift. Check artwork labels even in screenshots.
4. Type 12345 Stars and 12,34 GRAM, tap Done and expect canonical local formatting (12.34 in English). Negative, exponent, excessive precision and disallowed characters must never change committed figures; a longer paste is refused before commit. Try invalid Stars plus valid GRAM: neither should commit. Fix the text and retry.
5. Press Reset: expect 250 Stars, 7.50 GRAM (7,50 in Russian), first character and closed bud. Leave/reopen after editing: same defaults. No written disk state or undo to a real chat.
6. In a separate build with the optional native menu, test both main Settings variants, open the row, dismiss with Close or sheet swipe. Check that opening/replaying does not change Telegram chat/history, payments or balances. No account is necessary for the public entry.
