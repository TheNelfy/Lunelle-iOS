#!/usr/bin/env python3
"""Run Bazel without publishing build command lines, environment, or raw logs."""
import argparse, os, re, subprocess, sys
from pathlib import Path

# Only print coarse percentage from recognized Bazel action progress. No raw lines,
# traces, paths, compiler options, API parameters, checksums of API parameters or raw log upload.
PROGRESS = re.compile(rb'^\s*\[([0-9,]+)\s*/\s*([0-9,]+)\]')
ANSI = re.compile(rb'\x1b\[[0-9;]*[A-Za-z]')
def progress_bucket(line):
    match = PROGRESS.match(ANSI.sub(b'', line))
    if not match: return None
    try:
        n, total = [int(x.replace(b',', b'')) for x in match.groups()]
        if total <= 0 or n < 0 or n > total: return None
        return (n*100//total)//5*5
    except ValueError: return None

def run(source, bazel_root, build_number):
    command = [sys.executable, '-u', 'build-system/Make/Make.py',
               '--bazelUserRoot='+str(bazel_root), 'build', '--xcodeManagedCodesigning',
               '--configurationPath=build-input/lunelle-configuration.json',
               '--configuration=release_arm64','--buildNumber='+build_number]
    env = os.environ.copy()
    for name in ('LUNELLE_RELEASE_API_ID','LUNELLE_RELEASE_API_HASH','LUNELLE_API_ID','LUNELLE_API_HASH'):
        env.pop(name,None)
    last = None
    with subprocess.Popen(command, cwd=source, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env) as proc:
        for raw in proc.stdout:
            b = progress_bucket(raw)
            if b is not None and b != last:
                print('Build action progress:', b, '%', flush=True)
                last = b
        result = proc.wait()
    # The real configured build never publishes full logs. Debug compile issues
    # with a separate no-secret placeholder candidate, never by exposing values.
    if result != 0:
        print('Release build failed; use isolated no-secret diagnostic build.', flush=True)
        return 1
    print('Release build finished.', flush=True)
    return 0

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('source', type=Path)
    p.add_argument('bazel_root', type=Path)
    p.add_argument('build_number')
    a = p.parse_args()
    if not re.fullmatch(r'[1-9][0-9]{0,9}', a.build_number):
        raise SystemExit('Invalid build number')
    sys.exit(run(a.source.resolve(), a.bazel_root.resolve(), a.build_number))
