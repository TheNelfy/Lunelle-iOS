## Lunelle iOS composer formatting

Base: Telegram-iOS `4334a025cfdfcbf10ed5d98d5f07914797e7c19f`. Run before the normal Bazel build, immediately after the existing Lunelle preparation:

```sh
overlay="$PWD"
python3 tools/prepare.py "$SOURCE" --public-preview  # or the existing private build flow
patch="$overlay/tools/patches/lunelle-formatting.patch"
git -C "$SOURCE" apply --check "$patch"
git -C "$SOURCE" apply "$patch"
```

The regular chat text composer displays a single horizontal row while focused in text mode, including when editing a sent message. It reserves its own height; it is not an overlay on the message field or the OS keyboard. It hides during media input/recording, voice drafts, dictation, inline search, and restricted/bot-start states. Narrow screens scroll. Every action has a localized VoiceOver label (Telegram language strings; custom English/Russian for new line and clear) and a 44-point minimum hit area.

New line inserts directly at the live selection, never via Return-to-send. Select text to use the native actions: quote, spoiler, bold, italic, monospace, underline, strikethrough and a code block. Link opens Telegram's own URL editor. Clear removes inline presentation without deleting text or entities. The legacy editor also offers Telegram's date picker; the rich editor has no timestamp entity, so it hides Date. Secret chats never offer date and disable quote and spoiler. No network or account access was added. The shared Lunelle Settings toggle still controls whether the row is displayed and whether commands can run.

The formatting overlay matches the same repository's Codex branch file at `cd199fa6fbd5c721900467a6d3326da182a48928` (blob `ed1777126f23f878e6bf186ccb431a3ca18f2371`). Previous visual CI at `07e9ff6d54c9c72c28828152d8778226360cc86a` used the same file, not the combined release binary.

### Tests

1. Standalone Foundation test against the exact helper used in the production legacy editor:

```sh
swiftc "$SOURCE/submodules/TelegramUI/Components/Chat/ChatTextInputPanelNode/Sources/LunelleInlineFormatting.swift" \
  "$overlay/tools/tests/formatting-core.swift" -o "$TMPDIR/lunelle-format-test"
"$TMPDIR/lunelle-format-test"
```

2. On a configured Apple Silicon Mac with the pinned upstream toolchain and iOS Simulator, run the production composer hosted tests. The upstream runner specifies an iPhone 17 + iOS 26.5. Use a simulator-signing configuration supported by that Mac, not an unsigned on-device install. From the upstream root:

```sh
"$BAZEL" test --test_output=all --test_filter='HarnessLunelleFormattingToolbarTests' \
  //Tests/ComposerHarness:ComposerHarnessTests
```

Verify **five tests actually executed**. They send actual UIKit button actions to the mounted Telegram composer and inspect the document it serializes, including Unicode selection, link preservation, undo, a rich heading, quote, underline, strikethrough, code block, newline, and blur. The URL prompt uses a test answer; no login or network is necessary. The upstream harness does not reproduce all keyboard/safe-area behavior from the real chat controller. Manual device QA should include portrait/landscape, small width, interactive keyboard dismissal, light/dark theme, long/multiline drafts, VoiceOver, custom emoji and undo; no account or device results are claimed by this patch.

The production input node, formatting controls and harness parse with Swift 6.0.3 on Linux. The Foundation test passes and the patch applies to the actual pinned 13.5 sources. These checks do not run UIKit or establish tap behavior in the integrated iPhone build. No IPA or device screenshot is implied.
