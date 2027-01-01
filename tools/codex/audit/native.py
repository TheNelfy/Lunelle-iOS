"""Check the pinned Telegram 13.5 inputs before and after the native build."""
import argparse
import ast
import hashlib
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit


CODEC = 'third-party/openh264/third_party/openh264/src'
DECODER = CODEC + '/codec/decoder/core/src/decoder.cpp'
ORIGINAL = 'd292dda855c709bdb29aa173fff775a6e631e218ea9ff8610ed8ff8341e6ca64'
PATCHED = '25d860c1b5b2518c08210b72b276592aeae16c0fc631a5d628e3c5d4e5a4bbb2'
FIX = '63db555e30986e3a5f07871368dc90ae78c27449'
MODULE = '2b1c09cb99627b371219ee70c0fe1ead93c06b6d18f3a8147791185ed806b016'
OPUS = '6ffcb593207be92584df15b32466ed64bbec99109f007c82205f0194572411a1'


def check_hash(root, name, expected):
    if hashlib.sha256((root / name).read_bytes()).hexdigest() != expected:
        raise ValueError('Unexpected SHA-256 for ' + name)
    return expected + '  ' + name


def patch_decoder(root):
    check_hash(root, DECODER, ORIGINAL)
    diff = Path(__file__).resolve().with_name('openh264.patch')
    command = ['git', '-C', root, 'apply', '--whitespace=error-all', '--directory=' + CODEC]
    subprocess.run([*command, '--check', diff], check=True)
    subprocess.run([*command, diff], check=True)
    check_hash(root, DECODER, PATCHED)


def report(root):
    lines = ['OpenH264 2.4.1 + Cisco ' + FIX + ' (CVE-2025-27091)',
             check_hash(root, DECODER, PATCHED),
             check_hash(root, 'third-party/opus/opus-1.6.1.tar.gz', OPUS),
             check_hash(root, 'MODULE.bazel', MODULE)]
    # The pinned Starlark subset is also valid Python syntax. Inspect only
    # declarations, never execute an upstream build file in the verifier.
    files, modules = {}, {}
    for node in ast.parse((root / 'MODULE.bazel').read_text()).body:
        if not isinstance(node, ast.Expr) or not isinstance(node.value, ast.Call):
            continue
        call = node.value
        if not isinstance(call.func, ast.Name) or call.func.id not in ('http_archive', 'http_file', 'bazel_dep'):
            continue
        args = {k.arg: ast.literal_eval(k.value) for k in call.keywords
                if k.arg in ('name', 'version', 'sha256', 'urls')}
        name = args['name']
        if call.func.id == 'bazel_dep':
            modules[name] = args.get('version', 'local override')
            continue
        url, = args['urls']
        parts = urlsplit(url)
        if parts.scheme != 'https' or parts.netloc != 'github.com' or parts.query or parts.fragment:
            raise ValueError('Unexpected direct archive URL for ' + name)
        if not re.fullmatch(r'[a-f0-9]{64}', args['sha256']):
            raise ValueError('Missing direct archive SHA-256 for ' + name)
        files[name] = args['sha256'] + '  ' + url
    if len(files) != 7 or len(modules) != 13:
        raise ValueError('Recheck the direct Bazel declarations')
    lines.append('Declared http_file and http_archive pins (Bazel verifies fetched files)')
    lines.extend(f'{k}  {v}' for k, v in sorted(files.items()))
    lines.append('Direct bazel_dep requests, prior to transitive resolution')
    lines.extend(f'{k}  {v}' for k, v in sorted(modules.items()))
    lines.append('Upstream third-party trees and gitlinks, before overlays')
    lines.extend(subprocess.check_output(['git', '-C', root, 'ls-tree', 'HEAD:third-party'], text=True).splitlines())
    return '\n'.join(lines) + '\n'


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    parser.add_argument('--patch', action='store_true')
    parser.add_argument('--output', type=Path)
    options = parser.parse_args()
    if options.patch:
        patch_decoder(options.root)
    contents = report(options.root)
    if options.output:
        options.output.write_text(contents)
    print('Verified the Cisco decoder backport, Opus, 7 direct download pins and 13 Bazel dependencies.')
