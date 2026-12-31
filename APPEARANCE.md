## Lunelle Appearance (iOS)

Install the files under `tools`. On a fresh official Telegram-iOS checkout at `4334a025cfdfcbf10ed5d98d5f07914797e7c19f`, using the original project preparation command and the same Python environment with Pillow:
```sh
python3 tools/prepare.py upstream --public-preview
python3 tools/apply_icons.py upstream
python3 tools/test_appearance_sources.py upstream
# Existing Bazel build, then verify the actual Apple-built IPA:
python3 tools/verify_appearance.py artifact/Lunelle-iOS-compile-only.ipa
```
For the project's locally prepared, non-preview path, omit `--public-preview` from the first command and append `--non-preview` to each verifier, not to the overlay. Neither verifier requires account data. Overlay intended for one application to a clean checkout. Old builds and keychains are unaffected.

**What changes.** Reference-matched crescent chat bubble, four-point white sparkle and warm gold dot in four full-bleed treatments: the violet Original (nil reset), Terracotta, Ink and Jade. One shared deterministic vector master generates the primary Composer artwork, all legacy fallbacks, alternate slots and preview PNGs; the icon files are opaque sRGB and the system applies the icon mask. The actual main app's target declares only the three alternates. Its pinned rules_apple tool generates `CFBundleAlternateIcons` on both iPhone and iPad from those folders; the old unused legacy standalone AlternateIcons.plist files are not edited. Primary icon previews and its Icon Composer master share pixels. The picker waits for iOS, reads its current selection, disables reentry, and shows an error on failure. Notification Center/Spotlight may refresh later than the Home Screen depending on iOS.

A local switch, off by default, adds a small noninteractive capsule to the existing chat-list title band. Never changes the clock, Dynamic Island, status bar, systemwide views or keyboard. On an ordinary online root Chats screen it can replace the plain text title; network activity, passcode/proxy controls, account status, other titles, accessibility text sizes and cramped layouts take precedence. The same capsule previews in the screen's native navigation title.

**Public vs private.** Public compile-only artifacts deliberately launch stock UIApplication with dedicated LunelleOfflineAppDelegate/LunelleOfflineSceneDelegate. The preview does not initialize Telegram, request login or write account settings. Its controls are real native local appearance operations; OS selection can persist across launches. Regular builds retain the original app and scene delegates and access the same picker via Settings → Appearance → Lunelle icon and badge. The preexisting public-only API guard remains untouched.

**Verification.** Linux: ran full original prepare + overlay against pinned source blobs for public and synthetic non-preview variants; actual pinned alticonstool generated both iPhone/iPad dictionaries; 42 alternate slots, eight preview PNGs, four distinct RGB thumbnails, primary-preview master, correct delegate paths, missing iPad alternate rejection all checked. A synthetic package is only a portable structural test. UIKit compilation, SpringBoard applying the icon, and visual fit on a real phone are separate checks. Use the verifier on the real IPA in CI; on a signed time-limited development build, test alternate → Home Screen → original, force quit/reopen, badge on/off, portrait/landscape/large text, narrow and wide windows, offline vs connected, and VoiceOver. Login is neither required nor supported in the public preview.

Reference (research; no Swiftgram assets, labels or logo copied): Swiftgram/Telegram-iOS AppDelegate.swift, ThemeSettingsController.swift, AlternateIcons.plist and WindowContent.swift; pinned Telegram-iOS and rules_apple; Apple's [alternate icon configuration](https://developer.apple.com/documentation/xcode/configuring-your-app-to-use-alternate-app-icons) and [UIApplication API](https://developer.apple.com/documentation/uikit/uiapplication/setalternateiconname(_:completionhandler:)). Follow the upstream notices; Lunelle's own changes follow the repository license.
