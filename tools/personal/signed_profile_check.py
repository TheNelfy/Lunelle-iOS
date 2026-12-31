#!/usr/bin/env python3
"""Local macOS signed app diagnostic; never emits certificate, team, bundle or device identifiers."""
import argparse, datetime, hmac, plistlib, subprocess, sys, tempfile
from pathlib import Path
def run(args,cwd=None): return subprocess.run(args,cwd=cwd,capture_output=True,check=True).stdout
def strings(items):
    return isinstance(items,list) and all(isinstance(s,str) and bool(s) for s in items) and len(items)==len(set(items))
def evaluate(bundle,e,profile,now,leaf,device=None):
    if not isinstance(bundle,str) or not bundle or not isinstance(e,dict) or not isinstance(profile,dict):
        raise ValueError('Missing signed bundle metadata')
    p=profile['Entitlements']; app=e.get('application-identifier'); team=e.get('com.apple.developer.team-identifier')
    if not isinstance(app,str) or app.partition('.')[2]!=bundle or '*' in app or not isinstance(team,str) or not team or team!=p.get('com.apple.developer.team-identifier'):
        raise ValueError('App ID or team does not match signed profile')
    prefix=app.partition('.')[0]
    if not prefix or prefix not in profile.get('ApplicationIdentifierPrefix',[]) or team not in profile.get('TeamIdentifier',[]):
        raise ValueError('Signed App ID prefix or team not authorized')
    if p.get('application-identifier') not in (app,prefix+'.*'): raise ValueError('App identifier not allowed by profile')
    devices=profile.get('ProvisionedDevices'); expires=profile.get('ExpirationDate')
    if not strings(devices) or not devices or profile.get('ProvisionsAllDevices') or not isinstance(expires,datetime.datetime) or expires<=now:
        raise ValueError('Not a valid, unexpired device-list profile')
    if device is not None and device.casefold() not in {d.casefold() for d in devices}: raise ValueError('Specified device is not listed in this profile')
    if e.get('get-task-allow') is True and p.get('get-task-allow') is not True: raise ValueError('Profile does not authorize development debugging')
    certs=profile.get('DeveloperCertificates')
    if not isinstance(leaf,bytes) or not leaf or not isinstance(certs,list) or not certs or not all(isinstance(c,bytes) and c for c in certs) or not any(hmac.compare_digest(leaf,c) for c in certs):
        raise ValueError('Actual signer leaf certificate is absent from profile DeveloperCertificates')
    group='group.'+bundle
    # Deliberately strict: one intended group only (no helper or other app groups).
    if e.get('com.apple.security.application-groups')!=[group] or p.get('com.apple.security.application-groups')!=[group]:
        raise ValueError('Exactly one required group not present in both signature and profile (extra or mismatched groups)')
    signed=e.get('keychain-access-groups')
    if signed is not None and signed!=[app]: raise ValueError('Extra or mismatched signed Keychain groups')
    allowed=p.get('keychain-access-groups')
    if not strings(allowed) or not allowed or any(x not in (app,prefix+'.*') for x in allowed):
        raise ValueError('Profile does not narrowly authorize intended private Keychain scope')
    # No claim that all platform entitlement/DER/trust checks have passed.
def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('app',type=Path)
    cli.add_argument('--device-udid-file',type=Path,help='Optional file on your own Mac; read privately and compare. Never upload it.')
    a=cli.parse_args(); app=a.app.resolve()
    if sys.platform!='darwin': raise SystemExit('Signed package diagnostic requires macOS.')
    try:
        if app.suffix!='.app' or any(app.glob('PlugIns/*.appex')) or (app/'Watch').exists(): raise ValueError('Expected personal single-app target')
        if not (app/'Settings.bundle/Root.plist').is_file(): raise ValueError('Personal correction setting not packaged')
        settings=plistlib.loads((app/'Settings.bundle/Root.plist').read_bytes())
        toggles=[x for x in settings['PreferenceSpecifiers'] if x.get('Key')=='Lunelle.PrivateAPI.ConfigureOnNextLaunch.v1']
        if len(toggles)!=1 or toggles[0].get('DefaultValue') is not False: raise ValueError('Missing or inconsistent correction setting')
        run(['codesign','--verify','--deep','--strict',str(app)])
        ent=plistlib.loads(run(['codesign','--display','--entitlements','-','--xml',str(app)]))
        profile=plistlib.loads(run(['security','cms','-D','-i',str(app/'embedded.mobileprovision')]))
        # Apple TN3161: codesign0 is the actual signed leaf. Temp directory
        # ephemeral; no private key and no extraction of app/container data.
        with tempfile.TemporaryDirectory() as t:
            run(['codesign','--display','--extract-certificates',str(app)],cwd=t)
            leaf=(Path(t)/'codesign0').read_bytes()
        bundle=plistlib.loads((app/'Info.plist').read_bytes())['CFBundleIdentifier']
        device=None
        if a.device_udid_file is not None:
            device=a.device_udid_file.read_text().strip()
            if not device or len(device)>128 or not all(c in '0123456789ABCDEFabcdef-' for c in device): raise ValueError('Invalid local device ID file')
        evaluate(bundle,ent,profile,datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None),leaf,device)
    except (OSError,ValueError,TypeError,KeyError,AttributeError,subprocess.CalledProcessError,plistlib.InvalidFileException) as err:
        raise SystemExit('Preflight failed: '+(str(err) if type(err) is ValueError else 'signature/profile data could not be validated')) from None
    print('Local signature verified; profile authorizes exact app/group/Keychain scope and actual signer certificate.')
    print('Device membership checked.' if device is not None else 'Specific device membership has not been checked (optional local device file).')
    print('This diagnostic does not establish CMS trust, DER profile consistency, current Apple service validity, successful installation, unlock behavior or login; iOS remains authoritative.')
if __name__=='__main__': main()
