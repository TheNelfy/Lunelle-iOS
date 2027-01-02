"""Reproduce the privacy review offline. Never print user data or code literals.

The source pass compares the fully prepared app sources against the pinned
Telegram checkout. The IPA pass reports fixed, reviewed markers in Mach-O
files and the transport/extension settings. Neither pass proves the absence
of malicious behavior. See PRIVACY.md for the precise limits.
"""
import argparse
from collections import Counter
import difflib
import hashlib
from pathlib import Path
import plistlib
import re
import subprocess
import sys
import zipfile

from receipt import BINARIES, BUNDLE, GROUPS, OFFICIAL, PREFIX, binary, check, files, sha256

SOURCE_TYPES = {'.c', '.m', '.h', '.mm', '.cpp', '.cc', '.cxx', '.hpp', '.rs', '.swift', '.js', '.S'}
SIGNALS = {
    'url': r'(?i)https?://|wss?://',
    'transport': r'\b(?:NSURLConnection\w*|NS?URLSession\w*|URLSession\w*|URLRequest|NWConnection\w*|'
                 r'CFStream\w*|CFSocket\w*|WKWebView\w*|sendto|socket|dataTask|uploadTask|downloadTask|'
                 r'openURL|openUrl|httpData|fetchHttpResource)\b|\bconnect\s*\(',
    'event': r'\b(?:UIKeyInput|UIPasteboard|UIInputViewController|CGEventTap\w*|IOHID\w*|sendEvent|'
             r'pressesBegan|addGlobalMonitor\w*|UIKeyCommand|insertText|deleteBackward)\b',
    'tracking': r'\b(?:ASIdentifierManager|requestTrackingAuthorization|ATTrackingManager|advertisingIdentifier|'
                r'identifierForVendor|Analytics|trackEvent|captureEvent|Amplitude|AppCenter|FIRApp|FIRAnalytics|Crashlytics|SentrySDK)\b',
    'logging': r'\b(?:NSLog|print|debugPrint|os_log|log|trace|trace1|trace2|dump)\s*\(',
    'keychain': r'\b(?:SecItem\w+|SecAccessControlCreateWithFlags|SecKey\w*|LAContext|kSecAttrAccessGroup|NSUbiquitousKeyValueStore)\b',
    'dynamic': r'\b(?:dlopen|dlsym|objc_msgSend|method_exchangeImplementations|NSClassFromString|class_addMethod|'
               r'object_setClass|performSelector|evaluateJavaScript|runJavaScript|NSInvocation|system|posix_spawn|execve|popen)\s*\(',
    'share': r'\b(?:UIActivityViewController|UIDocumentPickerViewController|NSItemProvider|MFMailComposeViewController|'
             r'UIDocumentInteractionController|openURL|sendMessage|sendFile|FileSharing|shareText)\b'
}

# Each exception has a narrow purpose. Include its location in the report
# rather than suppressing it. Re-review any new location or detector.
REVIEWED = {
    'transport': {
        'MTHttpRequestOperation.m': r'NSURLSession(?:Configuration|DataTask)?\b',
        'LunelleHistoryVoiceController.swift': r'self\.engine\.connect\(self\.player, to: self\.engine\.mainMixerNode,'
    },
    'event': {
        'RichTextEditorChatInputNode.swift': r'self\.editorView\.insertText\("\\n"\)',
        'ChatTextInputPanelNode.swift': r'legacy\.insertText\("\\n"\)'
    },
    'logging': {'Log.swift': r'^public func trace[12]\(.*\) \{\}$'},
    'keychain': {
        'LunelleAccountKeychain.swift': r'SecItem|kSecAttrAccessGroup|LAContext|SecAccessControlCreateWithFlags',
        'LunelleAppearanceVault.swift': r'SecItem|kSecAttrAccessGroup|LAContext|SecAccessControlCreateWithFlags'
    },
    'share': {'LunelleArchiveController.swift': r'UIActivityViewController\(activityItems: items,'}
}


def git(root, *args):
    return subprocess.run(['git', '-C', root, *args], check=True, capture_output=True).stdout


def additions(root, plan):
    check(git(root, 'rev-parse', 'HEAD').decode().strip() == OFFICIAL, 'Unreviewed base')
    planned = {}
    if plan:
        # Local option for a disposable tree immediately before apply.py.
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from apply import prepare
        prepared = prepare(root)
        planned = {prepared.target(name).relative_to(root).as_posix(): data for name, data in prepared.edits.items()}
    def paths(*args):
        return set(git(root, *args).decode().split('\0')) - {''}
    tracked = paths('ls-tree', '-r', '-z', '--name-only', 'HEAD')
    changed = paths('diff', '--name-only', '-z', '--no-renames', 'HEAD')
    changed.update(paths('ls-files', '-z', '--others', '--exclude-standard'))
    for name in sorted(changed | set(planned)):
        file = root/name
        if file.suffix not in SOURCE_TYPES or 'Tests' in Path(name).parts:
            continue
        check(file.resolve().is_relative_to(root) and '\t' not in name and '\n' not in name, 'Unexpected source path')
        before = git(root, 'show', 'HEAD:' + name) if name in tracked else b''
        after = planned[name].encode() if name in planned else file.read_bytes() if file.exists() else b''
        if before == after:
            continue
        a = before.decode().splitlines()
        b = after.decode().splitlines()
        indices = [n for op, _, _, i, j in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes()
                   if op in ('insert', 'replace') for n in range(i, j)]
        yield name, after, [(n + 1, b[n]) for n in indices]


def sources(root, plan, report):
    inventory = ['File\tResult SHA256\tAdded or changed lines\tMatched categories and line numbers']
    totals = Counter()
    unreviewed = []
    count = 0
    for name, content, new in additions(root, plan):
        count += len(new)
        labels = []
        for kind, pattern in SIGNALS.items():
            lines = []
            for number, line in new:
                if not re.search(pattern, line):
                    continue
                totals[kind] += 1
                lines.append(str(number))
                allowed = REVIEWED.get(kind, {}).get(Path(name).name)
                if not allowed or not re.search(allowed, line):
                    unreviewed.append((name, number, kind))
            if lines:
                labels.append(kind + '=' + ','.join(lines))
        inventory.append('\t'.join([name, hashlib.sha256(content).hexdigest(), str(len(new)), ' '.join(labels)]))
    check(len(inventory) > 60 and count > 3000 and totals['event'] >= 2 and totals['keychain'] >= 10,
          'Incomplete local source tree')
    print('Compared runtime source changes against', OFFICIAL)
    print(len(inventory)-1, 'files,', count, 'added or replaced lines, excluding Tests directories')
    for key in SIGNALS:
        print(key, totals[key], 'matched lines')
    for item in unreviewed:
        print('REVIEW', *item)
    if report:
        report.write_text('\n'.join(inventory) + '\n')
    check(not unreviewed, 'Review each new match before distribution')
    print('Every match has a reviewed purpose. See the location inventory. No source literals exported.')
    print('Scope excludes unchanged code, generated objects and external dependencies.')


MARKERS = {
    'keyboard/event monitoring': ['CGEventTapCreate', 'IOHIDEventSystemClient', 'IOHIDManagerRegisterInputValueCallback',
                                  'addGlobalMonitorForEvents', 'UIInputViewController', 'com.apple.keyboard-service'],
    'advertising identifier': ['ASIdentifierManager', 'ATTrackingManager'],
    'analytics/crash SDK': ['FIRAnalytics', 'FIRCrashlytics', 'AppCenterAnalytics', 'AppCenterCrashes', 'AppsFlyerLib',
                            'FBSDKCoreKit', 'AdjustSdk', 'MixpanelInstance', 'AmplitudeSwift', 'PostHogSDK', 'DatadogCore',
                            'NewRelicAgent', 'SentrySDK', 'FlurryAnalytics'],
    'unexpected collection endpoint': ['webhook.site', 'ngrok.io', 'discord.com/api/webhooks', 'api.telegram.org/bot',
                                       'nicegram.app', 'swiftgram.app', 'ayugram.one'],
    'removed legacy path': ['api.foursquare.com', 'translate.goo', 'localhost:25478', 'NSUbiquitousKeyValueStore', 'T_SLTokens']
}
EXPECTED = ['RecaptchaEnterprise', 'UIPasteboard', 'registerForRemoteNotifications', 'dns.google.com', '8.8.8.8']
# Only these public URL hosts may be written to a report. A literal may be
# documentation, a test string, a link opened by the user or a service.
HOSTS = set('''aomedia.org aomediacodec.github.io apps.apple.com cocoon.org crbug.com fragment.com
getdesktop.telegram.org instagram.com itunes.apple.com maps.apple.com ph.telegra.telegraph player.vimeo.com
ss3.4sqi.net streams.videolan.org t.me telegram.org tgb-playground.smart-glocal.com tgb.smart-glocal.com
toncenter.com tonscan.org tonviewer.com translations.telegram.org twitter.com weather.apple.com web.telegram.org
webrtc.googlesource.com www.apple.com www.google.com www.googleapis.com www.gstatic.com www.ietf.org
www.recaptcha.net www.w3.org www.webrtc.org www.ibm.com'''.split())


def package(path, digest):
    check(re.fullmatch('[a-f0-9]{64}', digest) and sha256(path) == digest, 'IPA digest mismatch')
    print('Original IPA SHA-256', digest)
    seen = Counter()
    unreviewed = 0
    with zipfile.ZipFile(path) as archive:
        names = files(archive)
        info = plistlib.loads(archive.read(PREFIX + 'Info.plist'))
        check(info['CFBundleIdentifier'] == BUNDLE and not info.get('UIFileSharingEnabled'), 'Check file sharing or bundle')
        check(not info.get('NSExtension') and not info.get('RequestsOpenAccess'), 'Unexpected extension configuration')
        check(not info.get('NSUserTrackingUsageDescription'), 'Check tracking permission')
        policy = info.get('NSAppTransportSecurity', {})
        check(not policy.get('NSAllowsArbitraryLoads') and not policy.get('NSExceptionDomains'), 'Check ATS exceptions')
        print('No application extension, tracking prompt, file sharing or global ATS override.')
        print('NSAllowsLocalNetworking', bool(policy.get('NSAllowsLocalNetworking')))
        executables = []
        indicators = EXPECTED + sum(MARKERS.values(), [])
        for name in names:
            with archive.open(name) as stream:
                if stream.read(4) != b'\xcf\xfa\xed\xfe':
                    continue
            item = name.removeprefix(PREFIX)
            check(item in BINARIES, 'Unexpected executable')
            executables.append(item)
            data = archive.read(name)
            signature, _ = binary(data, item == 'Telegram')
            if item == 'Telegram':
                check(signature == (BUNDLE, {GROUPS: ['group.' + BUNDLE]}), 'Unexpected app access group or rights')
            for indicator in indicators:
                if indicator.encode() in data or indicator.encode('utf-16le') in data:
                    seen[indicator] += 1
            hosts = {value.decode('ascii').lower() for value in re.findall(
                rb'(?i)\b(?:https?|wss?)://([a-z0-9.-]{3,76})(?=[/?:\x00# ])', data) if b'.' in value}
            unreviewed += len(hosts - HOSTS)
            print(item.split('/')[-1], 'reviewed URL host literals', ', '.join(sorted(hosts & HOSTS)) or '(none)')
        check(sorted(executables) == sorted(BINARIES), 'Incomplete executable inventory')
    for category, values in MARKERS.items():
        hits = sorted(set(values) & seen.keys())
        print(category, len(values), 'markers, matches', ', '.join(hits) or '(none)')
        unreviewed += len(hits)
    print('Expected capabilities or optional services', ', '.join(k for k in EXPECTED if seen[k]))
    print('Unknown markers or host literals', unreviewed)
    print('String checks cannot rule out dynamically supplied endpoints, stripped identifiers or malicious behavior.')
    check(unreviewed == 0, 'Review static indicators before distribution')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_subparsers(dest='mode', required=True)
    scan = mode.add_parser('sources')
    scan.add_argument('root', type=Path)
    scan.add_argument('--plan', action='store_true')
    scan.add_argument('--report', type=Path)
    ipa = mode.add_parser('ipa')
    ipa.add_argument('path', type=Path)
    ipa.add_argument('--sha256', required=True)
    args = parser.parse_args()
    if args.mode == 'sources':
        sources(args.root.resolve(), args.plan, args.report)
    else:
        package(args.path, args.sha256)
