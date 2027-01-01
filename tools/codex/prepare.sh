#!/bin/bash
# Disposable macOS runner. No secrets, profiles, or private Bazel cache.
set -euo pipefail
[[ "$GITHUB_REPOSITORY" == TheNelfy/Lunelle-iOS && "$GITHUB_REF" == refs/heads/features/lunelle-codex ]]
[[ "$(git rev-parse HEAD)" == "$GITHUB_SHA" ]]
export PYTHONDONTWRITEBYTECODE=1
sw_vers
df -h
sysctl hw.memsize hw.ncpu
# Capture complete stdout before testing, to avoid early pipe closure.
xcode_version="$(xcodebuild -version)"
if [[ "${xcode_version%%$'\n'*}" != 'Xcode 27.1' ]]; then
  test -d /Applications/Xcode_27.1.app/Contents/Developer
  sudo xcode-select -s /Applications/Xcode_27.1.app/Contents/Developer
  xcode_version="$(xcodebuild -version)"
fi
printf '%s\n' "$xcode_version"
[[ "${xcode_version%%$'\n'*}" == 'Xcode 27.1' ]]
# Hosted runners occasionally lose the connection during an anonymous Git
# fetch. Keep the pinned origin and all commit checks intact across retries.
fetch_sources() {
  local attempt
  for attempt in 1 2 3; do
    if "$@"; then return 0; fi
    if [[ "$attempt" == 3 ]]; then return 1; fi
    echo "Source download interrupted. Retrying the same GitHub origin."
    sleep "$((attempt * 15))"
  done
}
test ! -e upstream
git init --quiet upstream
git -C upstream remote add origin https://github.com/TelegramMessenger/Telegram-iOS.git
fetch_sources git -C upstream fetch --depth=1 --no-tags origin refs/tags/release-13.5:refs/tags/release-13.5
test "$(git -C upstream rev-parse 'refs/tags/release-13.5^{}')" = 4334a025cfdfcbf10ed5d98d5f07914797e7c19f
git -C upstream checkout --detach 4334a025cfdfcbf10ed5d98d5f07914797e7c19f
test "$(git -C upstream rev-parse HEAD)" = 4334a025cfdfcbf10ed5d98d5f07914797e7c19f
fetch_sources git -C upstream submodule update --init --recursive --jobs 4
python3 -m venv "$RUNNER_TEMP/lunelle-venv"
"$RUNNER_TEMP/lunelle-venv/bin/python" -m pip install --require-hashes --only-binary=:all: -r tools/release/icons-requirements.txt
"$RUNNER_TEMP/lunelle-venv/bin/python" tools/prepare.py upstream --public-preview
"$RUNNER_TEMP/lunelle-venv/bin/python" tools/prepare_features.py upstream
"$RUNNER_TEMP/lunelle-venv/bin/python" tools/test_appearance_sources.py upstream
"$RUNNER_TEMP/lunelle-venv/bin/python" tools/test_settings_backup.py upstream
swiftc upstream/submodules/TelegramUI/Components/Chat/ChatTextInputPanelNode/Sources/LunelleInlineFormatting.swift tools/tests/formatting-core.swift -o "$RUNNER_TEMP/lunelle-format-test"
"$RUNNER_TEMP/lunelle-format-test"
sh tools/typecheck_appearance_macos.sh
python3 tools/release/test_altstore_package.py
git -C upstream apply --check "$GITHUB_WORKSPACE/tools/patches/lunelle-local-archive.patch"
git -C upstream apply "$GITHUB_WORKSPACE/tools/patches/lunelle-local-archive.patch"
python3 tools/apply_unified_settings.py upstream --with-archive
git -C upstream apply --check --whitespace=error-all "$GITHUB_WORKSPACE/tools/patches/lunelle-registration-month.patch"
git -C upstream apply --whitespace=error-all "$GITHUB_WORKSPACE/tools/patches/lunelle-registration-month.patch"
sh tools/tests/registration/test.sh upstream
python3 tools/apply_lunelle_demo.py upstream --with-settings --check
python3 tools/apply_lunelle_demo.py upstream --with-settings
swiftc -warnings-as-errors tools/lunelle_demo/LunelleDemoState.swift tools/tests/demo/main.swift -o "$RUNNER_TEMP/lunelle-demo-model"
"$RUNNER_TEMP/lunelle-demo-model"
sh tools/tests/demo/typecheck_apple.sh upstream
python3 tools/test_v3_boundaries.py upstream
python3 tools/apply_native_assets.py upstream --check
python3 tools/apply_native_assets.py upstream
python3 tools/tests/native_assets/test_ui.py upstream
sh tools/tests/native_assets/test.sh
python3 tools/accounts/apply.py upstream --check
python3 tools/accounts/apply.py upstream
python3 tools/accounts/test.py upstream
swiftc -warnings-as-errors tools/accounts/LunelleAccountChoices.swift tools/accounts/tests.swift -o "$RUNNER_TEMP/lunelle-account-tests"
"$RUNNER_TEMP/lunelle-account-tests"
git -C upstream apply --check --whitespace=error-all "$GITHUB_WORKSPACE/tools/patches/lunelle-moderation-log.patch"
git -C upstream apply --whitespace=error-all "$GITHUB_WORKSPACE/tools/patches/lunelle-moderation-log.patch"
python3 tools/tests/test_moderation_log.py upstream --swift-frontend "$(xcrun -f swift-frontend)"
python3 tools/peer_metadata/apply.py upstream --check
python3 tools/peer_metadata/apply.py upstream
python3 tools/peer_metadata/test.py upstream
swiftc -warnings-as-errors tools/peer_metadata/LunelleMetadataCore.swift tools/peer_metadata/tests.swift -o "$RUNNER_TEMP/lunelle-metadata-tests"
"$RUNNER_TEMP/lunelle-metadata-tests"
python3 tools/test_unified_settings.py upstream --with-archive
python3 upstream/build-system/Make/PostboxImportCheck.py upstream
sh tools/test_unified_preferences_macos.sh
swiftc -warnings-as-errors upstream/submodules/SettingsUI/Sources/LunelleArchiveStorage.swift tools/tests/archive-core.swift -o "$RUNNER_TEMP/lunelle-archive-core"
"$RUNNER_TEMP/lunelle-archive-core"
if command -v ffmpeg >/dev/null; then
  bash tools/tests/archive-media-test.sh upstream
else
  echo 'FFmpeg unavailable on runner; standalone media decode tests skipped here.'
fi
python3 tools/release/test_release.py upstream
python3 tools/release/prepare_release.py upstream check
# Bump only compatible patch releases within the official wallet dependency graph.
git -C upstream apply --check --whitespace=error-all "$GITHUB_WORKSPACE/tools/codex/audit/wallet.patch"
git -C upstream apply --whitespace=error-all "$GITHUB_WORKSPACE/tools/codex/audit/wallet.patch"
python3 tools/codex/audit/verify.py upstream --before-resolution
python3 tools/codex/audit/native.py upstream --patch
