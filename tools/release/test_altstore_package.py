#!/usr/bin/env python3
import plistlib, tempfile, zipfile
from pathlib import Path
from prepare_altstore_package import APP_GROUP, BUNDLE, ENTITLEMENT, requested_entitlements, inspect_zip
assert requested_entitlements({}) == {ENTITLEMENT: [APP_GROUP]}
assert requested_entitlements({ENTITLEMENT: [APP_GROUP], 'get-task-allow': False}) == {ENTITLEMENT: [APP_GROUP], 'get-task-allow': False}
for bad in ([APP_GROUP,'group.other.app'], ['group.other.app'], APP_GROUP, None):
    try: requested_entitlements({ENTITLEMENT: bad})
    except ValueError: pass
    else: raise AssertionError('Unexpected ownership mapping accepted')
with tempfile.TemporaryDirectory() as d:
    p = Path(d) / 'sample.ipa'
    def make(bundle, extra=None):
        with zipfile.ZipFile(p,'w') as z:
            z.writestr('Payload/Lunelle.app/Info.plist', plistlib.dumps({'CFBundleIdentifier':bundle}))
            if extra: z.writestr(extra,b'test')
    make(BUNDLE)
    assert inspect_zip(p) == 'Payload/Lunelle.app'
    for b, extra in [('app.other.app',None),(BUNDLE,'Payload/Lunelle.app/embedded.mobileprovision'),(BUNDLE,'../escape')]:
        make(b,extra)
        try: inspect_zip(p)
        except ValueError: pass
        else: raise AssertionError('Unexpected package accepted')
print('AltStore package checks passed: own group, extra group rejection, preserved existing entitlement, bundle and profile checks')
