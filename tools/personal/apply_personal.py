#!/usr/bin/env python3
"""Opt-in personal variant for the pinned, prepared 13.5 v2-r2 or V3 checkout."""
import argparse, hashlib, json, os, plistlib, subprocess
from pathlib import Path
BASE = Path(__file__).resolve().parent
PIN = '4334a025cfdfcbf10ed5d98d5f07914797e7c19f'
SWIFT='submodules/TelegramUI/Sources/'
MAIN='Telegram/Telegram-iOS/main.m'; BUILD='Telegram/BUILD'
ICON=SWIFT+'LunelleIconSystem.swift'; SCENE=SWIFT+'SceneDelegate.swift'; APP=SWIFT+'AppDelegate.swift'
HEADER='submodules/BuildConfig/PublicHeaders/BuildConfig/BuildConfig.h'; CONFIG='submodules/BuildConfig/Sources/BuildConfig.m'
LOG='submodules/TelegramCore/Sources/Utils/Log.swift'
SETTINGS='Telegram/Telegram-iOS/LunellePersonalSettings.bundle/Root.plist'
KEY='Lunelle.PrivateAPI.ConfigureOnNextLaunch.v1'
HASHES={
    BUILD:'b1170316f1ca12ab18a69b3a34b0375a364726bec33ecff7375d8dabe149a993',
    MAIN:'a91fd49f87bd9c0e892bc7dd9cb8795b0bc9faa45cf187dae99313eac6a18db6',
    CONFIG:'ef5d94e109857c7830082d10a9d3e019a23453ee44f36eb3b2a085558b21f028',
    HEADER:'88e4f50eee2a931e341bd1c47b95131b1e7c531c656d2148b16d9db1368b65b6',
    APP:'295d1fa0ecbf9842031966a5dcead53252be1b24d1a9c3c802ff5444be38a364',
    ICON:'28b28c5bcf59a2916244e515d022c86124ed6c8e79b8adb4faeca33788031b67',
    SCENE:'06b72795e36bfa935df9bd4734805e433710841785664e37bc1f865bee5a45a6',
    LOG:'e9178355bb3c7bfff0053de5695a58f410c0e42526514a3ab6d949b38c77f471',
}
def change(text, old, new):
    if text.count(old)!=1: raise ValueError(f'Unexpected source for {old[:50]!r}; nothing applied')
    return text.replace(old,new)
def transform(source):
    files={}
    for path, digest in HASHES.items():
        data=(source/path).read_bytes()
        if hashlib.sha256(data).hexdigest()!=digest: raise ValueError(f'Unexpected reviewed preimage: {path}')
        files[path]=data.decode('utf-8')
    c=json.loads((source/'build-input/lunelle-configuration.json').read_text())
    if str(c['api_id'])!='0' or c['api_hash']!='0'*32 or c['bundle_id']!='app.lunelle.messenger' or c['enable_icloud'] is not False:
        raise ValueError('Personal variant requires the reviewed placeholder configuration')
    if 'build --//Telegram:disableExtensions' not in (source/'.bazelrc').read_text(): raise ValueError('This variant is main-app-only')
    if any(k in os.environ for k in ('LUNELLE_API_ID','LUNELLE_API_HASH')): raise ValueError('Do not supply credentials to this build')
    for f in (SWIFT+'LunellePersonalSetup.swift',SETTINGS):
        if (source/f).exists(): raise ValueError(f'Refusing to overwrite {f}')
    files[MAIN]=change(files[MAIN], '#import <UIKit/UIKit.h>', '''#import <UIKit/UIKit.h>
// BuildConfig already resides in the loaded TelegramUI framework. Avoid
// linking a second Objective-C implementation into the app's Main target.
@interface NSObject (LunellePersonalLaunch)
+ (BOOL)lunelleShouldUseTelegramAtLaunch;
@end''')
    files[MAIN]=change(files[MAIN], 'return UIApplicationMain(argc, argv, nil, @"LunelleOfflineAppDelegate");',
        '''// No Telegram app delegate is constructed before this one-time gate.
        Class config = NSClassFromString(@"BuildConfig");
        if (config && [config respondsToSelector:@selector(lunelleShouldUseTelegramAtLaunch)] &&
            [config lunelleShouldUseTelegramAtLaunch]) {
            return UIApplicationMain(argc, argv, @"Application", @"AppDelegate");
        }
        return UIApplicationMain(argc, argv, nil, @"LunellePersonalSetupDelegate");''')
    # The pinned rules_apple fork supplies apple_bundle_import and ios_application.settings_bundle.
    first='''    "swift_intent_library",\n)\n\nload("@build_bazel_rules_swift'''
    files[BUILD]=change(files[BUILD],first,'''    "swift_intent_library",\n    "apple_bundle_import",\n)\n\nload("@build_bazel_rules_swift''')
    files[BUILD]=change(files[BUILD],'''ios_application(
    name = "Telegram",
    bundle_id''','''apple_bundle_import(
    name = "LunellePersonalSettings",
    bundle_imports = glob(["Telegram-iOS/LunellePersonalSettings.bundle/**"]),
)

ios_application(
    name = "Telegram",
    settings_bundle = ":LunellePersonalSettings",
    bundle_id''')
    files[BUILD]=change(files[BUILD],'<string>LunelleOfflineSceneDelegate</string>', '<string>SceneDelegate</string>')
    files[HEADER]=change(files[HEADER],'@interface BuildConfig : NSObject','''@interface BuildConfig : NSObject
+ (NSInteger)lunellePersonalLaunchState NS_SWIFT_NAME(lunelleLaunchState());
+ (BOOL)lunellePairValid:(id _Nonnull)apiId hash:(id _Nonnull)hash NS_SWIFT_NAME(lunelleValidate(id:hash:));
+ (BOOL)lunellePersonalSaveId:(NSString * _Nonnull)apiId hash:(NSString * _Nonnull)hash replacing:(BOOL)replacing NS_SWIFT_NAME(lunelleSave(id:hash:replacing:));''')
    marker='- (instancetype _Nonnull)initWithBaseAppBundleId:(NSString * _Nonnull)baseAppBundleId {'
    snippet=(BASE/'personal-storage.inc').read_text()
    declarations, methods=snippet.split('+ (BOOL)lunellePairValid:',1)
    files[CONFIG]=change(files[CONFIG],'@implementation BuildConfig',declarations+'\n@implementation BuildConfig')
    files[CONFIG]=change(files[CONFIG],marker,'+ (BOOL)lunellePairValid:'+methods+'\n'+marker)
    files[CONFIG]=change(files[CONFIG],'''        _apiId = APP_CONFIG_API_ID;
        _apiHash = @(APP_CONFIG_API_HASH);''','''        NSInteger state = 2;
        NSDictionary *pair = nil;
        if (lunelleLaunchDecided && !lunelleIsSetupLaunch &&
            [baseAppBundleId isEqualToString:NSBundle.mainBundle.bundleIdentifier]) {
            pair = [BuildConfig lunelleApplicationPair:&state];
        }
        _apiId = state == 0 ? [pair[@"id"] intValue] : 0;
        _apiHash = state == 0 ? pair[@"hash"] : @"";''')
    if 'if apiId == 0 {' not in files[APP] or 'UnauthorizedApplicationContext(apiId: buildConfig.apiId, apiHash: buildConfig.apiHash' not in files[APP]:
        raise ValueError('Unrecognized AppDelegate authentication entry')
    files[APP]=change(files[APP],'Lunelle — сборочная проверка','Lunelle — вход не запущен')
    files[ICON]=change(files[ICON],'@objc(LunelleOfflineSceneDelegate) final class LunelleOfflineSceneDelegate:',
                       '@objc(LunelleUnusedOfflineSceneDelegate) final class LunelleOfflineSceneDelegate:')
    files[SCENE]=change(files[SCENE],'@objc(SceneDelegate) final class SceneDelegate:', '@objc(SceneDelegate) class SceneDelegate:')
    files[SCENE]=change(files[SCENE],'''        guard let appDelegate = self.appDelegate else {
            return
        }
        #if targetEnvironment(macCatalyst)''','''        if UIApplication.shared.delegate is LunellePersonalSetupDelegate {
            let window = UIWindow(windowScene: windowScene)
            window.rootViewController = UINavigationController(rootViewController: LunellePersonalSetup(style: .insetGrouped))
            self.window = window
            window.makeKeyAndVisible()
            return
        }
        guard let appDelegate = self.appDelegate else {
            return
        }
        #if targetEnvironment(macCatalyst)''')
    # The personal production target deliberately suppresses upstream request
    # diagnostic sinks as well as added-form logging. No existing log is read,
    # modified or deleted. This cannot prove other third-party/OS logs absent.
    log=files[LOG]
    first='public func trace2(_ what: @autoclosure() -> String) {'
    end='private var sharedLogger: Logger?'
    i,j=log.index(first),log.index(end)
    log=change(log,log[i:j], '''// No diagnostic request payloads in the personal production target.
public func trace2(_ what: @autoclosure() -> String) {}
public func trace1(_ domain: String, what: @autoclosure() -> String) {}
public func registerLoggingFunctions() {
    NetworkSetLoggingEnabled(false)
    setBridgingTraceFunction({ _, _ in })
    setBridgingShortTraceFunction({ _, _ in })
    setTelegramApiLogger({ _ in })
}

''')
    i=log.index('    public var logToFile: Bool = true {')
    j=log.index('    public static func setSharedLogger',i)
    log=change(log,log[i:j], '''    // Debug preferences cannot enable a request diagnostic sink here.
    public var logToFile: Bool {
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
    log=change(log,'    public func shortLog(_ tag: String, _ what: @autoclosure () -> String) {',
        '    public func shortLog(_ tag: String, _ what: @autoclosure () -> String) {\n        guard self.logToFile || self.logToConsole else { return }')
    files[LOG]=log
    files[SWIFT+'LunellePersonalSetup.swift']=(BASE/'LunellePersonalSetup.swift').read_text()
    files[SETTINGS]=plistlib.dumps({'PreferenceSpecifiers':[
        {'Type':'PSGroupSpecifier','Title':'Локальная настройка','FooterText':'При включении полностью закройте Lunelle. Следующий холодный запуск откроет форму без сети. Сохранение требует подтверждения владельца iPhone. Никакие данные входа сюда не вводятся. После коррекции выключите переключатель и снова полностью закройте приложение.'},
        {'Type':'PSToggleSwitchSpecifier','Title':'Коррекция API при следующем запуске','Key':KEY,'DefaultValue':False},
    ]}).decode()
    return files
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path);parser.add_argument('--apply',action='store_true')
    a=parser.parse_args();src=a.source.resolve()
    git=subprocess.check_output(['git','-C',str(src),'rev-parse','HEAD'],text=True).strip()
    if git!=PIN:raise SystemExit('Not the reviewed official 13.5 checkout')
    plan=transform(src)
    if a.apply:
        for name,value in plan.items():
            dest=src/name;dest.parent.mkdir(exist_ok=True,parents=True);dest.write_bytes(value.encode('utf-8'))
    print(('Applied' if a.apply else 'Validated (dry run)'),len(plan),'personal build files; no credentials required or printed.')
