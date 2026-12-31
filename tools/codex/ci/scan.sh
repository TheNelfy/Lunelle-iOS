#!/bin/bash
# Signatures come in. Neither samples nor hashes go out to malware services.
set -euo pipefail
cd candidate
sha256sum --check SHA256SUMS
packages=(*.ipa)
test "${#packages[@]}" = 1
sudo apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq clamav clamav-freshclam
sudo systemctl stop clamav-freshclam || true
updated=0
for attempt in 1 2 3; do
  if sudo timeout 300 freshclam; then updated=1; break; fi
  sleep "$((attempt * 15))"
done
test "$updated" = 1
clamscan --version | tee clamav.txt
mkdir "$RUNNER_TEMP/ipa-payload"
unzip -q "$packages" -d "$RUNNER_TEMP/ipa-payload"
test -z "$(find "$RUNNER_TEMP/ipa-payload" -type f -size +512M -print -quit)"
test -z "$(find "$RUNNER_TEMP/ipa-payload" -type l -print -quit)"
clamscan --recursive --infected --max-filesize=512M --max-scansize=1536M --max-scantime=600000 \
  --max-files=100000 --alert-exceeds-max=yes "$packages" "$RUNNER_TEMP/ipa-payload" 2>&1 | tee -a clamav.txt
grep -q '^Infected files: 0$' clamav.txt
if grep -Ei 'WARNING:|^Total errors: [1-9]|exceeded|^ERROR:' clamav.txt; then exit 1; fi
sha256sum --check SHA256SUMS
cat SHA256SUMS
