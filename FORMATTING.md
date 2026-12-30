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

New line inserts directly at the live editor selection, not via Return-to-send. Select text to use the other seven controls: quote, spoiler, bold, italic and monospace use Telegram's formatting commands; link opens Telegram's own URL editor; clear removes inline styles without deleting text, mentions, links, custom emoji or quote structure. The quote button toggles the block quote through the editor command. Secret chats disable quote and spoiler. There is no Swiftgram source dependency or copied artwork.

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

Verify **four tests actually executed**. They send actual UIKit button actions to the mounted Telegram composer and inspect the document it serializes, including Unicode selection, link preservation, undo, a rich heading, quote, newline, and blur. The URL prompt uses a test answer; no login or network is necessary. The upstream harness does not reproduce all keyboard/safe-area behavior from the real chat controller. Manual device QA should include portrait/landscape, small width, interactive keyboard dismissal, light/dark theme, long/multiline drafts, VoiceOver, custom emoji and undo; no account or device results are claimed by this patch.

Verified on Linux: Apple Swift 6.1.2 compiler parsed all 5 patched Swift files; Foundation test executable passed; git apply, reverse check and all five post-image byte comparisons passed against the pinned upstream source. UIKit cannot be type-checked/rendered on Linux. This is not an IPA or a device screenshot.
