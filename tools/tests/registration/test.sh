#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
set -eu
[ "$#" -eq 1 ] || { echo "usage: $0 PATCHED_TELEGRAM_ROOT" >&2; exit 2; }
tests=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
root=$(CDPATH= cd -- "$1" && pwd)
p="$root/submodules/TelegramUI/Components/PeerInfo"
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
compiler=${SWIFTC:-swiftc}
"$compiler" -frontend -parse "$p/PeerInfoScreen/Sources/PeerInfoProfileItems.swift"
"$compiler" -frontend -parse "$p/ProfileScreen/Sources/ProfileScreenComponent.swift"
"$compiler" -warnings-as-errors -module-cache-path "$out/cache" -module-name TelegramCore -emit-module -emit-module-path "$out/TelegramCore.swiftmodule" -emit-object -parse-as-library "$tests/TelegramCoreFixture.swift" -o "$out/TelegramCore.o"
"$compiler" -warnings-as-errors -module-cache-path "$out/cache" -I "$out" "$out/TelegramCore.o" "$p/PeerInfoData/Sources/LunelleRegistrationMonth.swift" "$p/PeerInfoData/Sources/LunelleRegistrationProfile.swift" "$tests/PeerDataFixture.swift" "$tests/main.swift" -o "$out/check"
"$out/check"
python3 - "$p" <<'PY'
from pathlib import Path
import sys
p=Path(sys.argv[1])
core=(p/'PeerInfoData/Sources/LunelleRegistrationMonth.swift').read_text() + (p/'PeerInfoData/Sources/LunelleRegistrationProfile.swift').read_text()
assert all(x not in core for x in ('URLSession','UserDefaults','Keychain','SGAPI','phoneCountry','postbox','FileManager','print(','accessHash','getPeer','DateFormatter'))
assert '"Sources/**/*.swift"' in (p/'PeerInfoData/BUILD').read_text()
for f in [p/'PeerInfoScreen/Sources/PeerInfoProfileItems.swift',p/'ProfileScreen/Sources/ProfileScreenComponent.swift']:
    t=f.read_text()
    assert t.count('id: "lunelle.registrationMonth"') == 1
    assert t.count('lunelleVisibleRegistrationMonth(') == 1
    assert 'Chat_NonContactUser_Registration' in t
print('PASS: both native profile rows, Swift parser, source gates, Bazel glob')
PY
