"""Inspect the actual loose PNGs in an Xcode-built Codex IPA without changing it."""
import argparse
from io import BytesIO
from pathlib import Path
import struct
import sys
import zipfile
import zlib

from PIL import Image, ImageChops, ImageStat

from receipt import PREFIX, check, sha256

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from appearance.icon_art import DESIGNS, master
from verify_appearance import SIZES


def chunk(tag, data):
    return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data))


def decode(data, size):
    header = b'\x89PNG\r\n\x1a\n'
    check(data.startswith(header), 'Invalid PNG')
    pos = len(header)
    chunks = {}
    while pos + 12 <= len(data):
        count, tag = struct.unpack_from('>I4s', data, pos)
        value = data[pos + 8:pos + 8 + count]
        check(zlib.crc32(tag + value) == struct.unpack_from('>I', data, pos + 8 + count)[0], 'Bad PNG CRC')
        chunks[tag] = chunks.get(tag, b'') + value
        pos += 12 + count
    check(chunks.get(b'sRGB') == b'\0' and struct.unpack_from('>II', chunks[b'IHDR']) == (size, size),
          'Expected a square sRGB resource')
    if b'CgBI' not in chunks:
        image = Image.open(BytesIO(data))
        check(image.mode == 'RGB' and 'transparency' not in image.info, 'Non-opaque source icon')
        return image
    # Xcode uses raw deflate and premultiplied BGRA. Reuse Pillow's PNG
    # unfiltering on the wrapped scanlines, and require every pixel opaque.
    check(chunks[b'IHDR'][8:] == bytes([8, 6, 0, 0, 0]), 'Unexpected iOS PNG encoding')
    expected = size * (4 * size + 1)
    stream = zlib.decompressobj(-15)
    raw = stream.decompress(chunks[b'IDAT'], expected + 1)
    check(len(raw) == expected and stream.eof, 'Truncated or oversized iOS PNG')
    payload = header + chunk(b'IHDR', chunks[b'IHDR']) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')
    image = Image.open(BytesIO(payload))
    check(image.getchannel('A').getextrema() == (255, 255), 'Compiled icon has transparent pixels')
    return Image.frombytes('RGB', image.size, image.tobytes(), 'raw', 'BGRX')


def compare(archive):
    exact = 0
    for style in DESIGNS:
        name = 'Lunelle' + style
        source = master(style)
        files = {f'{name}Preview@{scale}x.png': 60 * scale for scale in (2, 3)}
        if style == 'Roast':
            files.update({f'LunelleWelcome@{scale}x.png': 144 * scale for scale in (2, 3)})
            files.update({'Telegram60x60@2x.png': 120, 'Telegram76x76@2x~ipad.png': 152})
        else:
            files.update({name + suffix + '.png': side for suffix, side in SIZES.items()})
        for key, side in files.items():
            image = decode(archive.read(PREFIX + key), side)
            reference = source.resize((side, side), Image.Resampling.LANCZOS)
            if key.startswith('Telegram'):
                # The two Icon Composer fallbacks receive system edge highlights.
                delta = ImageStat.Stat(ImageChops.difference(image, reference)).mean
                check(max(delta) < 8, 'Primary fallback differs substantially from Violet')
                print(key, 'opaque, mean absolute RGB differences', *(round(v, 2) for v in delta))
            else:
                check(image.tobytes() == reference.tobytes(), 'Incorrect artwork in ' + key)
                exact += 1
    print(exact, 'pixel-exact alternate icons, previews and welcome resources')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ipa', type=Path)
    parser.add_argument('--sha256', required=True)
    args = parser.parse_args()
    check(sha256(args.ipa) == args.sha256.removeprefix('sha256:'), 'Source digest mismatch')
    with zipfile.ZipFile(args.ipa) as ipa:
        compare(ipa)
