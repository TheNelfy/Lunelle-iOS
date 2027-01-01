# Ручной архив

В Codex откройте «Настройки → Lunelle Codex → Сохранённые вручную». Ниже описан только ручной архив. Автоматическая [история удалений](DELETION-HISTORY.md) включается отдельно и использует собственный каталог.

## Install

Base: official Telegram-iOS `4334a025cfdfcbf10ed5d98d5f07914797e7c19f`. Apply to the pinned checkout after branding/preparation and existing overlays:

```sh
patch="$OVERLAY/tools/patches/lunelle-local-archive.patch"
git -C "$SOURCE" apply --check "$patch"
git -C "$SOURCE" apply "$patch"
# Unified settings adds its Local copies row with --with-archive.
```

SettingsUI exports `lunelleArchiveController(context: AccountContext) -> ViewController`, for the unified settings menu's push route. Source file: `submodules/SettingsUI/Sources/LunelleArchiveController.swift`. The production message menu includes **Save local copy** (Russian: Сохранить локальную копию). Long-press one ordinary eligible message, select the action, and confirm. Saving is never automatic. The confirmation explicitly says copies stay on the device.

## Boundaries and privacy

- This is a local export archive, **not anti-delete, not a revocation bypass, and not post-deletion recovery**. No message history or cache is scanned; there is no deletion observer or Postbox write. Neither other participants' deletions nor the archive's delete/clear controls modify the Telegram conversation.
- Each action asks the native copy/forward policy and retrieves the still-existing message twice, checks version and active account, excludes secret chats, copy-restricted chats and messages, ephemeral messages, all autoremove/autoclear/TTL media, ads, service peers including Telegram notifications and verification codes, restricted content, paid and non-file media, rich-message attributes, pending/failed/non-cloud messages and multi-media groups. Protection policy is the upstream client's current locally known policy; no network refresh is introduced. The menu directly imports the real upstream API.
- The media file must be fully cached already. No resource fetch is requested. We copy original bytes, not a lower-resolution preview or thumbnail; the resource reader's complete size is checked against the cache and the declared size where known. We validate a bounded file's expected media container signature before persisting it. This is a format/signature check, not a general untrusted-file malware scanner.
- Ordinary text/caption, full JPEG/PNG/WebP photo, MP4/MOV video and video message, OGG/Opus/MP3/M4A voice/audio, and a small list of common file MIME types (PDF/ZIP/plain text/images) are supported. Plain text formatting/entities are not exported. Missing, partial, oversized, unsupported-format, edited or deleted-before-confirmation messages fail instead of creating an incomplete copy. Album export requires individual eligible messages; no bulk mode.
- Atomic entry directory under the current account's existing base path. Each account has its own archive; no source chat ID or person ID is saved. iOS directory/files receive complete file protection and are excluded from system backup. Upstream `removeUnusedAccountDirectories` deletes the account directory when its account record is removed, including this archive. An archive does not recreate an absent account directory. App-managed settings backup must not include the archive.
- 32 MiB maximum file, 128 KiB text, 256 MiB payload total, 128 entries. Open or share is a separate explicit action. The app opens supported files through Quick Look; for unsupported preview types (especially Telegram's OGG Opus voice), user may share the exact original file to a compatible app. No claim of native voice playback. Swipe-to-delete and a confirmation for Delete all remove local entries.
- No credentials or genuine account data used in development/test.

## Tests actually performed

Compiled real production Swift store (Swift 6.1.2/Linux), warnings treated as errors. 34 assertions: UTF-8 text and caption, byte-exact cached-media fixtures, independent accounts, reopen, deletion of individual media and clear-all, invalid sizes and signatures, missing media, quota, and no account recreation after logout. The fixture test is:

```sh
swiftc -warnings-as-errors "$SOURCE/submodules/SettingsUI/Sources/LunelleArchiveStorage.swift" \
    "$OVERLAY/tools/tests/archive-core.swift" -o "$TMPDIR/lunelle-archive-core"
"$TMPDIR/lunelle-archive-core"
```

Actual media check (requires ffmpeg, Swift and shell):

```sh
bash "$OVERLAY/tools/tests/archive-media-test.sh" "$SOURCE" swiftc
```

All five generated, real encoded files were read back byte-for-byte from the archive and fully decoded by ffmpeg: JPEG, H.264 MP4, square H.264 MP4, Ogg/Opus, AAC M4A. These are synthetic fixtures and no external music or user data is involved. Reproduced clean patch and reverse-check against pinned preimage; all three post-images byte-verified. Apple swift-frontend parsed all three patched files.

## Still requires Apple hardware / iOS testing

The app must build under the real unsigned IPA workflow. UIKit/Quick Look rendering, actual photo/video playback, Telegram chat menu/permissions in the app, actual device file protection, VoiceOver, layout on devices, and logout cleanup timing were reviewed against the source but **not run on iOS**. Run these manually using a dedicated consenting test account:

1. Save an ordinary text, downloaded photo, downloaded video, downloaded round video, and downloaded voice; inspect entries after app restart and open/share media.
2. Verify protected/secret/TTL/view-once/service/paid/restricted messages have no Save local copy action. Start saving a file then delete/modify it before final acceptance; no stale archive entry.
3. Confirm un-downloaded/partially downloaded or oversized files don't start downloads and don't create entries.
4. Switch account, reopen Local copies, verify isolation. Swipe-delete a copy and confirm clear-all; neither command deletes the original Telegram conversation.
5. Log out from a disposable account. Verify its archive directory disappears when normal account cleanup completes. Verify data cannot be read while device lock has rendered protected data unavailable.

Do not describe the offline fixture tests as proof of those iOS/device checks.
