"""Offline consistency check of the original IPA and its Actions evidence.

Supply the SHA-256 obtained independently from the GitHub raw artifact.
The checks cover this specific release layout. They do not establish Apple
trust, provision a phone, or run an antivirus scan.
"""
import argparse
import hashlib
from pathlib import Path, PurePosixPath
import plistlib
import re
import stat
import struct
import zipfile


BUNDLE = 'app.lunelle.codex'
GROUPS = 'com.apple.security.application-groups'
PREFIX = 'Payload/Telegram.app/'
OFFICIAL = '4334a025cfdfcbf10ed5d98d5f07914797e7c19f'
FRAMEWORKS = {'TelegramUI', 'TelegramCore', 'Postbox', 'SwiftSignalKit', 'WidgetRuntime', 'MtProtoKit'}
BINARIES = ['Telegram'] + [f'Frameworks/{n}Framework.framework/{n}Framework' for n in sorted(FRAMEWORKS)]


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha256(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def parse_signature(blob):
    # Embedded SuperBlob, CodeDirectory slot and XML entitlements slot.
    magic, size, count = struct.unpack_from('>III', blob)
    check(magic == 0xfade0cc0 and 12 + count * 8 <= size <= len(blob), 'Invalid signature header')
    slots = {}
    for i in range(count):
        slot, offset = struct.unpack_from('>II', blob, 12 + 8 * i)
        _, length = struct.unpack_from('>II', blob, offset)
        check(slot not in slots and 8 <= length <= size - offset, 'Invalid signature slot')
        slots[slot] = blob[offset:offset + length]
    directory = slots[0]
    check(directory[:4] == b'\xfa\xde\x0c\x02', 'Missing CodeDirectory')
    offset, = struct.unpack_from('>I', directory, 20)
    identifier = directory[offset:directory.index(b'\0', offset)].decode()
    entitlements = {}
    if 5 in slots:
        check(slots[5][:4] == b'\xfa\xde\x71\x71', 'Invalid entitlement slot')
        entitlements = plistlib.loads(slots[5][8:])
    return identifier, entitlements


def binary(data, main):
    magic, cpu, _, kind, commands, size = struct.unpack_from('<6I', data)
    check((magic, cpu, kind) == (0xfeedfacf, 0x0100000c, 2 if main else 6), 'Unexpected Mach-O architecture or type')
    end = 32 + size
    check(end <= len(data), 'Truncated Mach-O')
    cursor, target, signature, links = 32, None, None, []
    for _ in range(commands):
        cmd, length = struct.unpack_from('<II', data, cursor)
        check(8 <= length <= end - cursor, 'Invalid Mach-O load command')
        if cmd == 0x32:  # LC_BUILD_VERSION
            target = struct.unpack_from('<III', data, cursor + 8)
        if cmd == 0x1d:  # LC_CODE_SIGNATURE
            offset, length_in_file = struct.unpack_from('<II', data, cursor + 8)
            check(signature is None and offset + length_in_file <= len(data), 'Ambiguous signature')
            signature = parse_signature(data[offset:offset + length_in_file])
        if cmd in (0xc, 0xd, 0x80000018, 0x8000001f, 0x20, 0x80000023):
            start, = struct.unpack_from('<I', data, cursor + 8)
            value = data[cursor + start:cursor + length].split(b'\0', 1)[0].decode()
            system = value.startswith(('/usr/lib/', '/System/Library/Frameworks/'))
            embedded = value.startswith('@rpath/') and 'Frameworks/' + value[7:] in BINARIES
            check('..' not in value.split('/') and (embedded or system), 'Unrecognized dynamic dependency')
            links.append(value)
        cursor += length
    check(cursor == end and target == (2, 15 << 16, (27 << 16) | (1 << 8)), 'Expected iOS device, minimum 15.0, SDK 27.1')
    return signature, links


def files(archive):
    names = set()
    total = 0
    for item in archive.infolist():
        name = item.filename
        path = PurePosixPath(name)
        check(name == 'Payload/' or name.startswith(PREFIX), 'Unexpected package root')
        check(path.as_posix() == name.rstrip('/') and '..' not in path.parts and '\\' not in name, 'Invalid archive path')
        check(name.casefold() not in names and not stat.S_ISLNK(item.external_attr >> 16), 'Duplicate path or symlink')
        names.add(name.casefold())
        check(not any(x.endswith(('.appex', '.mobileprovision', '.dylib')) for x in path.parts), 'Unexpected bundled code or profile')
        total += item.file_size
    check(total <= 512 * 1024 * 1024 and archive.testzip() is None, 'Size limit or CRC failure')
    return [p.filename for p in archive.infolist() if not p.is_dir()]


def inspect(archive, report):
    names = files(archive)
    info = plistlib.loads(archive.read(PREFIX + 'Info.plist'))
    check(info['CFBundleIdentifier'] == BUNDLE and info['CFBundleExecutable'] == 'Telegram', 'Unexpected bundle')
    check(info['CFBundleShortVersionString'] == '13.5', 'Unexpected Telegram version')
    check(info['CFBundleName'] == info['CFBundleDisplayName'] == 'Lunelle Codex', 'Incorrect name')
    check(bool(info.get('NSFaceIDUsageDescription', '').strip()), 'Missing Face ID usage description')
    schemes = {scheme for item in info.get('CFBundleURLTypes', []) for scheme in item['CFBundleURLSchemes']}
    check('lunellecodex' in schemes, 'Missing dedicated return scheme')
    scenes = info['UIApplicationSceneManifest']['UISceneConfigurations']['UIWindowSceneSessionRoleApplication']
    check(any(item.get('UISceneDelegateClassName') == 'SceneDelegate' for item in scenes), 'Unexpected scene')
    check(set(info['CFBundleIcons']['CFBundleAlternateIcons']) == {'LunelleInk', 'LunelleTerra', 'LunelleJade'}, 'Alternate icons')
    strings = [name for name in names if name.endswith('.lproj/InfoPlist.strings')]
    for name in strings:
        localized = plistlib.loads(archive.read(name))
        for key in ('CFBundleName', 'CFBundleDisplayName'):
            check(localized.get(key, 'Lunelle Codex') == 'Lunelle Codex', 'Incorrect localized app name')
    print(f'ZIP CRC and layout OK, {len(names)} files, {len(strings)} localized InfoPlist.strings')
    print('Lunelle Codex 13.5, build', int(info['CFBundleVersion']), BUNDLE)
    print('Native SceneDelegate, Face ID usage description and dedicated return scheme present')
    expected = {}
    for section in report.strip().split('\n\n')[1:]:
        header, *dependencies = section.splitlines()
        check(header.endswith(' [arm64]'), 'Unexpected CPU in CI report')
        expected[header.removesuffix(' [arm64]')] = [line.strip() for line in dependencies]
    check(set(expected) == set(BINARIES), 'Missing or unexpected code in CI report')
    found = set()
    for name in names:
        with archive.open(name) as stream:
            if stream.read(4) in (b'\xcf\xfa\xed\xfe', b'\xce\xfa\xed\xfe', b'\xca\xfe\xba\xbe', b'\xca\xfe\xba\xbf'):
                found.add(name.removeprefix(PREFIX))
    check(found == set(BINARIES), 'Missing or extra embedded executable')
    for path in BINARIES:
        signature, links = binary(archive.read(PREFIX + path), path == 'Telegram')
        check(links == expected[path], 'Dynamic links differ from CI report')
        if path == 'Telegram':
            check(signature == (BUNDLE, {GROUPS: ['group.' + BUNDLE]}), 'Signed ID or group mismatch')
        else:
            fw = plistlib.loads(archive.read(PREFIX + path.rsplit('/', 1)[0] + '/Info.plist'))
            check(path.endswith('/' + fw['CFBundleExecutable']), 'Framework name mismatch')
            check(fw['CFBundleIdentifier'].startswith(BUNDLE + '.'), 'Unexpected framework identifier')
    print(f'{len(BINARIES)} arm64 iOS device Mach-O, minimum 15.0, SDK 27.1, dynamic links match otool')
    print('Signed group.app.lunelle.codex, no embedded profile or app extensions')
    return len(names)


def validate(ipa, evidence, digest, overlay=None):
    digest = digest.removeprefix('sha256:')
    check(sha256(ipa) == digest, 'Raw Actions artifact digest mismatch')
    print('SHA-256', digest)
    check((evidence/'SHA256SUMS').read_text().strip() == digest + '  Lunelle-Codex.ipa', 'Scan input mismatch')
    commit = (evidence/'lunelle-commit.txt').read_text().strip()
    check(re.fullmatch('[a-f0-9]{40}', commit), 'Missing Lunelle source revision')
    sources = (evidence/'sources.txt').read_text().splitlines()
    check(sources[0] == 'Telegram-iOS ' + OFFICIAL, 'Unrecognized Telegram revision')
    check(sum(bool(re.match(r'^[a-f0-9]{40}  ', line)) for line in sources) == 14, 'Missing Git submodules')
    print('Lunelle', commit, 'Telegram-iOS', OFFICIAL)
    with zipfile.ZipFile(ipa) as archive:
        count = inspect(archive, (evidence/'mach-o.txt').read_text())
    scan = (evidence/'clamav.txt').read_text().splitlines()
    check(scan[0].startswith('ClamAV ') and 'Infected files: 0' in scan and f'Scanned files: {count + 1}' in scan,
          'Incomplete or failed ClamAV scan report')
    check(not any(re.search(r'WARNING:|ERROR:|^Total errors: [1-9]|exceeded', line) for line in scan), 'ClamAV reported errors')
    print('CI ClamAV report matches package file count and records zero detections')
    if overlay:
        import native
        import verify
        check(native.report(overlay) == (evidence/'native.txt').read_text(), 'Native dependency inventory differs')
        crates = verify.inventory(overlay, check_bazel=False).splitlines()
        ci = (evidence/'crates.txt').read_text().splitlines()
        check(crates == ci[:4] + ci[6:], 'Cargo checksums differ from the post-build inventory')
        print('Native inputs and all locked crates match the build reports')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ipa', type=Path)
    parser.add_argument('evidence', type=Path)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--overlay', type=Path, help='Same prepared upstream root, for source inventory comparison')
    args = parser.parse_args()
    validate(args.ipa, args.evidence, args.sha256, args.overlay)
