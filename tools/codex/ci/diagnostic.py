"""Compile the native app on a clean host without any Telegram application credentials."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys

src = Path('upstream').resolve()
sys.path.insert(0, 'tools/release')
from prepare_release import config_placeholder
from build_redacted import progress_bucket, ANSI

cli = argparse.ArgumentParser()
cli.add_argument('--simulator', action='store_true')
targets = cli.add_mutually_exclusive_group()
targets.add_argument('--wallet', action='store_true')
targets.add_argument('--menu', action='store_true')
args = cli.parse_args()
mode = 'debug_sim_arm64' if args.simulator else 'release_arm64'
config_placeholder(src)
assert not any('API_ID' in key or 'API_HASH' in key for key in os.environ)
command = [sys.executable, '-u', 'build-system/Make/Make.py', '--bazelUserRoot='+os.environ['RUNNER_TEMP']+'/codex-bazel',
           'build', '--xcodeManagedCodesigning', '--configurationPath=build-input/lunelle-configuration.json',
           '--configuration='+mode, '--buildNumber='+os.environ['GITHUB_RUN_NUMBER'], '--continueOnError']
if args.wallet:
    command.append('--target=//third-party/wallet-engine:wallet_engine_apple_bindgen')
if args.menu:
    if not args.simulator:
        raise SystemExit('Test-only menu host requires a simulator')
    command.append('--target=//Tests/ComposerHarness:ComposerHarness')
last = None
diagnostics = set()
warnings = set()
with subprocess.Popen(command, cwd=src, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as proc:
    for raw in proc.stdout:
        bucket = progress_bucket(raw)
        if bucket is not None and bucket != last:
            print('ARM64 build progress', bucket, '%', flush=True)
            last = bucket
        line = ANSI.sub(b'', raw).decode('utf-8', errors='replace').strip()
        # The SDK can emit hundreds of deprecation warnings before it gets
        # to our target. Reserve an independent quota for compiler errors.
        if re.search(r'(?i)(api.?(id|hash)|credential|token|passwor[d]|auth.?key|[0-9a-f]{32}|://\S+\?)', line):
            continue
        if re.search(r'(?i)\b(fatal error|error|failed|undefined symbols|ld):|^Undefined symbols for |^Target .+ failed to build', line):
            message = line[:700]
            if message not in diagnostics and len(diagnostics) < 100:
                diagnostics.add(message)
                print('Diagnostic:', message, flush=True)
        elif 'warning:' in line.lower() and len(warnings) < 10 and line not in warnings:
            warnings.add(line)
            print('Warning:', line[:240], flush=True)
    code = proc.wait()
if code:
    sys.exit('Unconfigured ARM64 diagnostic failed (exit %d).' % code)
