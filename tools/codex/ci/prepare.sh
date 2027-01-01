#!/bin/bash
set -euo pipefail
python3 tools/codex/tests/policy.py
python3 tools/codex/tests/environment.py
bash tools/codex/prepare.sh
mkdir -p evidence
python3 tools/codex/ci/dependencies.py sources upstream evidence/sources.txt
python3 tools/release/prepare_release.py upstream apply
python3 tools/codex/apply.py upstream --check
python3 tools/codex/apply.py upstream
python3 upstream/build-system/Make/PostboxImportCheck.py upstream
bash tools/codex/tests/test.sh upstream
bash tools/codex/tests/settings.sh upstream
git rev-parse HEAD > evidence/lunelle-commit.txt
python3 tools/codex/tests/final.py upstream
