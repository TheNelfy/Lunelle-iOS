# Pinned dependency check (inspired by Lunelle Codex)

Before the native build, compare the three official, pinned Cargo.Bazel.lock
files against the Rust crate repository specs in Telegram-iOS MODULE.bazel.lock.
The check is read-only and does not download, compile or modify dependencies.

Pinned Telegram-iOS 4334a025cfdfcbf10ed5d98d5f07914797e7c19f and mtproto-engine
39ca2bc4f531202babfa572d5012ff7b37075c48: wallet 217, wallet bindgen 79,
MTProto 46 repository records; 238 distinct package-version-checksum triples.
All 342 records matched the official crates.io download URL, version and SHA256;
no unexpected repository or patch in those generated Rust archive specs.
The exact three lockfile SHA-256 values are checked before comparing.
One intentionally changed Cargo lock and one intentionally changed Bazel checksum
were rejected in temporary offline fixtures.

This verifies locked Rust archive provenance consistency, not every dependency,
binary behavior or absence of vulnerabilities. The existing isolated IPA scan
and package verification remain mandatory. No Codex wallet patches are copied.

Adapted by permission from the user's Lunelle Codex branch,
cd199fa6fbd5c721900467a6d3326da182a48928 tools/codex/audit/verify.py,
GPL-2.0-or-later. The two wallet lock hashes are updated to the unmodified
official upstream bytes used by this separate release.
