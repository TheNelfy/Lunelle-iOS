#!/usr/bin/env python3
"""Source preimage/route checks; real extracted launch-policy C tests; synthetic signature fixtures."""
import argparse, datetime, os, plistlib, subprocess, tempfile, unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
from apply_personal import transform, MAIN, BUILD, APP, SCENE, SWIFT, CONFIG, SETTINGS, KEY, LOG
from signed_profile_check import evaluate
G='group.dev.example.Lunelle'; A='PREFIX.dev.example.Lunelle'; B='dev.example.Lunelle'; LEAF=b'synthetic-leaf-cert'
T=datetime.datetime(2025,1,1)
E={'application-identifier':A,'com.apple.developer.team-identifier':'TEAM','com.apple.security.application-groups':[G],'keychain-access-groups':[A]}
P={'ExpirationDate':T+datetime.timedelta(days=1),'ProvisionedDevices':['ABCDEF012345'],'ApplicationIdentifierPrefix':['PREFIX'],'TeamIdentifier':['TEAM'],'DeveloperCertificates':[LEAF],
   'Entitlements':{'application-identifier':'PREFIX.*','com.apple.developer.team-identifier':'TEAM','com.apple.security.application-groups':[G],'keychain-access-groups':['PREFIX.*']}}
class TestProfile(unittest.TestCase):
    def test_scoped_valid(self): evaluate(B,E,P,T,LEAF)
    def test_device_membership(self):
        evaluate(B,E,P,T,LEAF,'abcdef012345')
        with self.assertRaises(ValueError):evaluate(B,E,P,T,LEAF,'000000000000')
    def test_implicit_default_keychain(self):
        e=deepcopy(E);del e['keychain-access-groups'];evaluate(B,e,P,T,LEAF)
    def test_wrong_and_missing_leaf(self):
        for cert in (b'other-leaf',b'',None):
            with self.subTest(cert=bool(cert)),self.assertRaises(ValueError):evaluate(B,E,P,T,cert)
    def test_negative_mutations(self):
        cases=[
            ('e','application-identifier','OTHER.dev.example.Lunelle'),('e','application-identifier','PREFIX.dev.example.Other'),
            ('e','com.apple.developer.team-identifier','OTHER'),('e','com.apple.security.application-groups',[]),('e','com.apple.security.application-groups',[G,'group.other']),
            ('e','com.apple.security.application-groups',['group.dev.example.Other']),('e','keychain-access-groups',['PREFIX.other']),('e','keychain-access-groups',[A,'PREFIX.other']),
            ('e','get-task-allow',True),('p','ProvisionedDevices',[]),('p','ProvisionsAllDevices',True),('p','ExpirationDate',T),('p','ApplicationIdentifierPrefix',['OTHER']),('p','TeamIdentifier',['OTHER']),
            ('p','DeveloperCertificates',[b'other']),('p','DeveloperCertificates',[]),('p','DeveloperCertificates',[LEAF,None]),
            ('pe','application-identifier','PREFIX.other'),('pe','keychain-access-groups',['OTHER.*']),('pe','keychain-access-groups',['PREFIX.*','OTHER.*']),
            ('pe','com.apple.security.application-groups',[]),('pe','com.apple.security.application-groups',[G,'group.other'])]
        for source,key,value in cases:
            with self.subTest(source=source,key=key),self.assertRaises(ValueError):
                e,p=deepcopy(E),deepcopy(P);{'e':e,'p':p,'pe':p['Entitlements']}[source][key]=value
                evaluate(B,e,p,T,LEAF)
class TestSource(unittest.TestCase):
    def test_exact_transformation(self):
        out=transform(SRC);self.assertEqual(len(out),10)
        m=out[MAIN];self.assertLess(m.index('lunelleShouldUseTelegramAtLaunch])'),m.index('@"AppDelegate"'));self.assertNotIn('LunelleOfflineAppDelegate',m)
        self.assertIn('Class config = NSClassFromString(@"BuildConfig");',m)
        self.assertNotIn('submodules/BuildConfig:BuildConfig',out[BUILD].split('name = "Main"')[1].split('swift_library(')[0])
        bc=out[CONFIG];self.assertNotIn('_apiHash = @(APP_CONFIG_API_HASH)',bc);self.assertIn('_apiHash = state == 0 ? pair[@"hash"]',bc)
        self.assertIn('lunelleLaunchDecided && !lunelleIsSetupLaunch',bc)
        app=out[APP];self.assertLess(app.index('if apiId == 0'),app.index('let networkArguments = NetworkInitializationArguments('))
        self.assertIn('guard let appGroupUrl = maybeAppGroupUrl',app);self.assertIn('UnauthorizedApplicationContext(apiId: buildConfig.apiId, apiHash: buildConfig.apiHash',app)
        sd=out[SCENE];self.assertLess(sd.index('is LunellePersonalSetupDelegate'),sd.index('appDelegate.attach('));self.assertIn('private var isPrimaryScene = false',sd)
        added=out[SWIFT+'LunellePersonalSetup.swift'];self.assertIn('field.isSecureTextEntry = true',added)
        self.assertIn('@objc(LunelleOfflineSceneDelegate)',added)
        self.assertLess(added.index('confirmation.addAction'),added.index('confirmOwnerAndSave(replacing: replacing)'))
        self.assertLess(added.index('context.evaluatePolicy(.deviceOwnerAuthentication'),added.index('BuildConfig.lunelleSave(id:'))
        self.assertIn('guard accepted, self.permitsInput',added)
        self.assertIn('generation == self.backgroundGeneration',added)
        self.assertIn('UIApplication.shared.applicationState == .active',added)
        store=(Path(__file__).parent/'personal-storage.inc').read_text()
        for word in ('kSecAttrAccessibleWhenUnlockedThisDeviceOnly','kSecMatchLimitOne','kSecAttrAccessGroup','@synchronized','@"owner-application"','kSecAttrSynchronizable: @NO','INT32_MAX','errSecItemNotFound','SecItemAdd(','SecItemUpdate(','persistentDomainForName:bundle','lunelleSaveAllowed(lunelleLaunchDecided'):
            self.assertIn(word,store)
        for word in ('SecItemDelete','kSecMatchLimitAll','NSLog','pasteboard','URLSession','UIPasteboard','authorizedSession','AccountManager('):
            self.assertNotIn(word,store+added)
        self.assertEqual(store.count('SecItemUpdate('),1)
        self.assertIn('NSDictionary *attributes = @{(__bridge id)kSecValueData: value};',store)
        self.assertEqual(store.count('NSUserDefaults'),1)
        settings=plistlib.loads(out[SETTINGS].encode());spec=settings['PreferenceSpecifiers']
        self.assertEqual(len(spec),2);self.assertEqual(spec[1]['Key'],KEY);self.assertIs(spec[1]['DefaultValue'],False)
        self.assertIn(KEY,store);self.assertIn('settings_bundle = ":LunellePersonalSettings"',out[BUILD])
        self.assertIn('apple_bundle_import(',out[BUILD])
        logger=out[LOG];self.assertIn('setTelegramApiLogger({ _ in })',logger)
        self.assertIn('NetworkSetLoggingEnabled(false)',logger)
        self.assertEqual(logger.count('get { false }'),2);self.assertEqual(logger.count('get { true }'),1)
        self.assertIn('guard self.logToFile || self.logToConsole else { return }',logger)
    def test_denies_credential_variables(self):
        with patch.dict(os.environ,{'LUNELLE_API_HASH':'dummy-marker'}),self.assertRaises(ValueError):transform(SRC)
    def test_denies_wrong_config_and_changed_preimage(self):
        from apply_personal import HASHES
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)
            for f in [*HASHES,'build-input/lunelle-configuration.json','.bazelrc']:
                (p/f).parent.mkdir(exist_ok=True,parents=True);(p/f).write_bytes((SRC/f).read_bytes())
            config=p/'build-input/lunelle-configuration.json';original=config.read_bytes();config.write_text('{"api_id":"1","api_hash":"dummy"}')
            with self.assertRaises(ValueError):transform(p)
            config.write_bytes(original);(p/MAIN).write_text('drift')
            with self.assertRaises(ValueError):transform(p)
    def test_pure_policy_exhaustive(self):
        c=(Path(__file__).parent/'personal-storage.inc').read_text().split('// PURE POLICY BEGIN\n')[1].split('// PURE POLICY END')[0]
        body=r'''
        int main(void) {
            int tested=0;
            for(int g=0;g<2;g++)for(int r=-3;r<5;r++)for(int s=-3;s<8;s++){
                int resolved=lunelleResolvedLaunchState(g,r,s);
                int expect=!g?3:((r!=0&&r!=1)||(s!=0&&s!=1))?2:(s==0&&r==1)?4:s;
                assert(resolved==expect);
                for(int l=0;l<2;l++)for(int m=0;m<2;m++)for(int rep=0;rep<2;rep++){
                    bool expectSave=l&&m&&((rep&&expect==4)||(!rep&&expect==1));
                    assert(lunelleSaveAllowed(l,m,rep,resolved)==expectSave);
                    tested++;
                }
            }
            printf("Actual C gate passed %d launch/write combinations.\n",tested);
            return 0;
        }
        '''
        with tempfile.TemporaryDirectory() as t:
            src=Path(t)/'gate.c';exe=Path(t)/'gate'
            src.write_text('#include <stdbool.h>\n#include <assert.h>\n#include <stdio.h>\n'+c+body)
            subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror',str(src),'-o',str(exe)],check=True)
            print(subprocess.check_output([str(exe)],text=True).strip())
if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__);cli.add_argument('source',type=Path);SRC=cli.parse_args().source.resolve();unittest.main(argv=['self'],verbosity=2)
