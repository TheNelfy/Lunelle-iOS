# AyuGram-inspired native features in Lunelle iOS

Independent implementations for the pinned official Telegram-iOS 13.5 source
(4334a025cfdfcbf10ed5d98d5f07914797e7c19f). This is not an AyuGram port or a
copy of an unofficial fork. No changes to bundle identity, API configuration,
session storage, or existing account limits.

* [Typography](AYU-TYPOGRAPHY.md): system, Menlo and Courier New for monospace code, New York for message text; native text size and bubble appearance.
* [Streamer](tools/streamer/README.md): an optional opaque app-window cover on screen recording/mirroring and while the main scene is inactive. Not a guarantee against screenshots or system notifications.
* [Quick translation](tools/quick_translate/README.md): explicit user-selected Telegram message-ID translation; Russian, English, German and Turkish. Default off. No direct external translation endpoint or copied fork HTTP fallback. Telegram itself may forward content to translation providers under its privacy policy.
* [Admin edit history and privacy controls](tools/ayu_history/README.md): a separate server-authorized admin edit log, alongside deletions, plus native phone-number, read-time and last-seen privacy settings. No private-chat anti-revoke, ghost-mode spoofing, hidden read/typing suppression or reusable view-once content.

All settings appear under the Lunelle section; previous options remain.
The original desktop source was reviewed, including Windows-only capture
mechanisms and external translation clients. No third-party runtime/dependency
or credential relay was imported. Apple's public APIs and Telegram's own
documented functionality are used. Reference: https://core.telegram.org/api/terms
and https://telegram.org/privacy#8-4-translation-of-chats-channels-and-specific-messages-at-the-request-of-the-user

Development verification: pinned source fixtures and merged menu, source
regressions, Swift parse, 480 translation eligibility combinations, 64 paired
admin edit cases, and 8 capture states. The release workflow runs native SDK
verification and full ARM64 build, checks the App Group and scans the exact
IPA locally. Real iPhone sign-in, actual context menu rendering, long strings,
screen recording behavior, and real translation/admin-history operation
require on-device verification. Do not claim they were tested by fixture tests.
