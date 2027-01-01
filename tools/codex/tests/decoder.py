"""Portable, offline OpenH264 equivalence check. Requires C++17 and FFmpeg with libx264."""
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'audit'))
from native import check_hash, DECODER, PATCHED


def test(root):
    check_hash(root, DECODER, PATCHED)
    dep = root / 'third-party/openh264'
    codec = dep / 'third_party/openh264/src/codec'
    names = re.findall(r'"third_party/openh264/src/codec/((?:common|decoder)/[\w/]+\.cpp)"', (dep / 'BUILD').read_text())
    if len(set(names)) != 37:
        raise ValueError('Recheck the vendored decoder sources')
    include = [dep] + [codec / part for part in ('decoder/core/inc', 'decoder/plus/inc', 'common/inc', 'api/wels')]
    with tempfile.TemporaryDirectory() as folder:
        def run(*args):
            subprocess.run(args, cwd=folder, check=True)
        run(os.getenv('CXX', 'c++'), '-std=c++17', '-pthread', '-Os', *['-I' + str(p) for p in include],
            Path(__file__).resolve().with_suffix('.cpp'), *(codec / n for n in names), '-o', 'smoke')
        run('ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=size=128x128:rate=1', '-c:v', 'libx264',
            '-profile:v', 'baseline', '-g', '1', '-bf', '0', '-frames:v', '1', '-threads', '1', '-f', 'h264', 'test.h264')
        run('ffmpeg', '-v', 'error', '-i', 'test.h264', '-f', 'rawvideo', '-pix_fmt', 'yuv420p', 'ffmpeg.yuv')
        run('./smoke')
        pixels = (Path(folder) / 'decoded.yuv').read_bytes()
        if len(pixels) != 128 * 128 * 3 // 2 or pixels != (Path(folder) / 'ffmpeg.yuv').read_bytes():
            raise ValueError('OpenH264 output differs from FFmpeg')
        print('OpenH264 and FFmpeg match. Pixel SHA-256', hashlib.sha256(pixels).hexdigest())


if __name__ == '__main__':
    test(Path(sys.argv[1]).resolve())
