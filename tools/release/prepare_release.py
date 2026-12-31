#!/usr/bin/env python3
"""Separate, explicitly configured distribution overlay; no credential fallback."""
import argparse, hashlib, json, os, re, subprocess
from pathlib import Path

PIN = '4334a025cfdfcbf10ed5d98d5f07914797e7c19f'
MAIN = 'Telegram/Telegram-iOS/main.m'
BUILD = 'Telegram/BUILD'
APP = 'submodules/TelegramUI/Sources/AppDelegate.swift'
ICON = 'submodules/TelegramUI/Sources/LunelleIconSystem.swift'
LOG = 'submodules/TelegramCore/Sources/Utils/Log.swift'
CONFIG = 'build-input/lunelle-configuration.json'
HASHES = {
    MAIN: 'a91fd49f87bd9c0e892bc7dd9cb8795b0bc9faa45cf187dae99313eac6a18db6',
    BUILD: '92814e7a70257020af7a9df91209bd760d5b521014e0ce110c446f803b3f1ee1',
    APP: '295d1fa0ecbf9842031966a5dcead53252be1b24d1a9c3c802ff5444be38a364',
    ICON: '28b28c5bcf59a2916244e515d022c86124ed6c8e79b8adb4faeca33788031b67',
    LOG: 'e9178355bb3c7bfff0053de5695a58f410c0e42526514a3ab6d949b38c77f471',
}
def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError('Unexpected reviewed source; no changes made')
    return text.replace(old, new)

def checked_pair(api_id, api_hash):
    # Reject absent, dummy, public Telegram sample, malformed, or out-of-range pairs.
    return (isinstance(api_id, str) and re.fullmatch(r'[1-9][0-9]{0,9}', api_id)
            and 0 < int(api_id) < 2**31 and api_id != '8'
            and isinstance(api_hash, str) and re.fullmatch(r'[0-9a-fA-F]{32}', api_hash)
            and api_hash != '0'*32)

def config_placeholder(source):
    c = json.loads((source/CONFIG).read_text())
    if str(c['api_id']) != '0' or c['api_hash'] != '0'*32 or c['bundle_id'] != 'app.lunelle.codex' or c['enable_icloud'] is not False or c.get('app_specific_url_scheme') != 'lunellecodex':
        raise ValueError('Expected reviewed placeholder configuration')
    if 'build --//Telegram:disableExtensions' not in (source/'.bazelrc').read_text():
        raise ValueError('Expected main-app-only variant')
    return c

def transform(source):
    files = {}
    for path, digest in HASHES.items():
        data = (source/path).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError('Unexpected reviewed preimage: '+path)
        files[path] = data.decode('utf-8')
    config_placeholder(source)
    files[MAIN] = replace(files[MAIN], 'return UIApplicationMain(argc, argv, nil, @"LunelleOfflineAppDelegate");',
                          'return UIApplicationMain(argc, argv, @"Application", @"AppDelegate");')
    files[BUILD] = replace(files[BUILD], '<string>LunelleOfflineSceneDelegate</string>', '<string>SceneDelegate</string>')
    if 'if apiId == 0 {' not in files[APP] or 'UnauthorizedApplicationContext(apiId: buildConfig.apiId, apiHash: buildConfig.apiHash' not in files[APP]:
        raise ValueError('Unexpected native authorization route')
    # Preserve upstream compiled BuildConfig, original AppDelegate and SceneDelegate.
    files[APP] = replace(files[APP], 'Lunelle — сборочная проверка', 'Lunelle — вход не запущен')
    files[APP] = replace(files[APP], 'Вход отключён. Для личной сборки требуется собственный Telegram API ID.', 'Сборка не настроена для подключения к Telegram.')
    files[ICON] = replace(files[ICON], '@objc(LunelleOfflineSceneDelegate) final class LunelleOfflineSceneDelegate:', '@objc(LunelleUnusedOfflineSceneDelegate) final class LunelleOfflineSceneDelegate:')
    log = files[LOG]
    first = 'public func trace2(_ what: @autoclosure() -> String) {'
    end = 'private var sharedLogger: Logger?'
    i, j = log.index(first), log.index(end)
    log = replace(log, log[i:j], '''// Suppress request diagnostic payloads in distribution builds.
public func trace2(_ what: @autoclosure() -> String) {}
public func trace1(_ domain: String, what: @autoclosure() -> String) {}
public func registerLoggingFunctions() {
    NetworkSetLoggingEnabled(false)
    setBridgingTraceFunction({ _, _ in })
    setBridgingShortTraceFunction({ _, _ in })
    setTelegramApiLogger({ _ in })
}

''')
    i, j = log.index('    public var logToFile: Bool = true {'), log.index('    public static func setSharedLogger')
    log = replace(log, log[i:j], '''    public var logToFile: Bool {
        get { false }
        set {}
    }
    public var logToConsole: Bool {
        get { false }
        set {}
    }
    public var redactSensitiveData: Bool {
        get { true }
        set {}
    }

''')
    files[LOG] = replace(log, '    public func shortLog(_ tag: String, _ what: @autoclosure () -> String) {',
                         '    public func shortLog(_ tag: String, _ what: @autoclosure () -> String) {\n        guard self.logToFile || self.logToConsole else { return }')
    return files

def configure(source, api_id, api_hash):
    c = config_placeholder(source)
    if not checked_pair(api_id, api_hash):
        raise ValueError('Lunelle release API parameters are missing or invalid. Use your own registered application pair; no fallback.')
    # Confirm native entry and exact reviewed transformed sources before accepting secrets.
    if '@"Application", @"AppDelegate"' not in (source/MAIN).read_text() or '<string>SceneDelegate</string>' not in (source/BUILD).read_text():
        raise ValueError('Native release overlay not applied')
    c.update(api_id=api_id, api_hash=api_hash)
    p = source/CONFIG
    # Only the isolated runner build input contains these parameters. Never commit or upload it.
    os.chmod(p, 0o600)
    with p.open('w', encoding='utf-8') as f:
        json.dump(c, f, indent=2)
        f.write('\n')
    return True

def main():
    p = argparse.ArgumentParser()
    p.add_argument('source', type=Path)
    p.add_argument('mode', choices=['check','apply','configure'])
    a = p.parse_args()
    source = a.source.resolve()
    if subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'], text=True).strip() != PIN:
        raise SystemExit('Unexpected pinned upstream')
    if a.mode == 'configure':
        try:
            configure(source, os.environ.get('LUNELLE_CODEX_API_ID'), os.environ.get('LUNELLE_CODEX_API_HASH'))
        except (ValueError, KeyError, OSError, json.JSONDecodeError):
            raise SystemExit('Release configuration rejected; check own environment secrets and approved source. No values printed.') from None
        print('Release configuration ready, values not printed.')
    else:
        plan = transform(source)
        if a.mode == 'apply':
            for path, value in plan.items():
                (source/path).write_bytes(value.encode('utf-8'))
        print('Validated' if a.mode == 'check' else 'Applied',len(plan),'reviewed native release files.')
if __name__ == '__main__':
    main()
