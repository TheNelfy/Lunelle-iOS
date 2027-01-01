# Lunelle iOS: native privacy shortcuts and administrator edit history
Targets official Telegram-iOS 4334a025cfdfcbf10ed5d98d5f07914797e7c19f after Lunelle release overlays (tested against release e47db8e0463679a11277b3a7b9fef4d05d81f3b1). All additions were written for this client; no AyuGram/Swiftgram binaries, dependencies, URLs, telemetry or runtime services are added.

## What to open
- Lunelle Settings → Telegram Privacy: Last Seen & Online, exact read time, phone number. Each opens the corresponding existing Telegram settings editor for the active account; availability/reciprocity continue to follow Telegram's rules. No fake offline state, no typing/read receipt interception. The read-time shortcut can only expose options offered to this account by the upstream editor.
- As an authorized administrator or creator of an ordinary supergroup, open the chat's menu → Recent Actions · Edited Messages (separate from Deleted Messages). The native log supplies the current message and the previous version; old text/captions use Telegram's previous-message block. A media-only edit without text does **not** promise a second gallery of old media. Deletions keep the existing muted native style with the trash symbol.
- No ordinary peer/chat history interception. Rows expire after 48 hours by Telegram server time; both versions must belong to the same eligible group and message. Policy checks are applied to **both** versions. No additional disk archive. No view-once preview: normal open-once behavior, read receipts and expiry are unchanged.

## Install and check
Apply after existing release overlays including the original moderation patch and signed-in settings, after new optional sections up through 830. No need to edit plist, targets, entitlements, build configuration or secrets. Use section 84 and stable IDs 840–844. Preflight all source anchors before editing files.

    python3 tools/ayu_history/apply.py upstream --check
    python3 tools/ayu_history/apply.py upstream
    python3 tools/tests/test_moderation_log.py upstream --swift-frontend "$(xcrun -f swift-frontend)"
    python3 tools/ayu_history/test.py upstream --swiftc "$(xcrun -f swiftc)"

Our installer, individual menu hunks and privacy router are here. Xcode and staging accounts are required to verify the entire binary and runtime/device behavior. Never use the user's main account for automated checks, and never expose API credentials in logs.

Source comparison: [AyuGram Desktop](https://github.com/AyuGram/AyuGramDesktop) describes anti-recall and ghost as separate features; [its Windows build guide](https://github.com/AyuGram/AyuGramDesktop/blob/dev/docs/building-win.md) builds the C++ desktop client, not iOS. An [independent iOS fork](https://github.com/mapix3/AyuGram-iOS) is not an official AyuGram iOS release. No code from either is included. See [Recent Actions](https://core.telegram.org/api/recent-actions), the official [edit event](https://core.telegram.org/constructor/channelAdminLogEventActionEditMessage) and [Telegram API terms](https://core.telegram.org/api/terms).
