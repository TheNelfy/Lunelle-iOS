#!/bin/bash
set -euo pipefail
case "$1" in
  connected) file=Lunelle-Codex.ipa; flags="" ;;
  diagnostic) file=Lunelle-Codex-Diagnostic-NO-LOGIN.ipa; flags="--diagnostic" ;;
  *) exit 2 ;;
esac
mkdir -p candidate
python3 tools/codex/audit/verify.py upstream --output evidence/crates.txt
python3 tools/codex/audit/native.py upstream --output evidence/native.txt
sed -n '/^Copyright/,/^POSSIBILITY OF SUCH DAMAGE/p' tools/codex/audit/openh264.patch > evidence/OpenH264-LICENSE.txt
test -s evidence/OpenH264-LICENSE.txt
python3 tools/release/prepare_altstore_package.py upstream/bazel-bin/Telegram/Telegram.ipa "candidate/$file"
python3 tools/release/verify_release.py "candidate/$file" upstream/build-input/lunelle-configuration.json $flags
python3 tools/verify_appearance.py "candidate/$file" --non-preview
python3 tools/codex/ci/dependencies.py package "candidate/$file" evidence/mach-o.txt
(cd candidate && shasum -a 256 "$file" > SHA256SUMS)
cp evidence/*.txt candidate/
