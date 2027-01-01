#!/usr/bin/env python3
"""No-network synthetic tests of release source overlay and log filtering."""
import argparse, io, json, os, tempfile, contextlib, stat, unittest
from pathlib import Path
from prepare_release import HASHES, CONFIG, MAIN, BUILD, ICON, APP, LOG, checked_pair, configure, transform
from build_redacted import progress_bucket, note_failure

P, H = '2147483647', '1234567890abcdef1234567890abcdef'
ap=argparse.ArgumentParser();ap.add_argument('source',type=Path);args=ap.parse_args()
class TestRelease(unittest.TestCase):
    def test_pair(self):
        self.assertTrue(checked_pair(P,H));self.assertTrue(checked_pair('123456',H.upper()))
        for i,h in [(None,H),('',H),('8',H),('0',H),('01',H),('2147483648',H),('1x',H),('1','0'*32),('1','xyz'),('1',None),('1',H+'a'),('1',' '+H),('1','f'*31)]:
            self.assertFalse(checked_pair(i,h))
    def test_progress(self):
        self.assertEqual(progress_bucket(b'[5,391 / 14,692] '+H.encode()),35)
        self.assertEqual(progress_bucket(b'\x1b[0m[14,692 / 14,692] done'),100)
        for line in [b'--api_hash='+H.encode(),b'// Build failed '+H.encode(),b'[0 / 0]',b'[10 / 9]',b'[a / b]']:
            self.assertIsNone(progress_bucket(line))
    def test_only_fixed_categories_leave_configured_build(self):
        hits = set()
        for item in ['--api_hash='+H, 'error downloading https://example.invalid/'+H, P+'.swift:15:8: error: '+H,
                     'No space left on device: '+P, 'item '+P+' connection reset by peer']:
            note_failure(item.encode(), hits)
        self.assertEqual(hits, {'download', 'compiler', 'disk'})
    def test_strict_overlay_and_configuration(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            for path in list(HASHES)+[CONFIG,'.bazelrc']:
                f=root/path;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes((args.source/path).read_bytes())
            plan=transform(root)
            self.assertIn('@"Application", @"AppDelegate"',plan[MAIN])
            self.assertIn('<string>SceneDelegate</string>',plan[BUILD])
            self.assertIn('UnauthorizedApplicationContext(apiId: buildConfig.apiId, apiHash: buildConfig.apiHash',plan[APP])
            self.assertIn('LunelleUnusedOfflineSceneDelegate',plan[ICON])
            self.assertIn('NetworkSetLoggingEnabled(false)',plan[LOG])
            self.assertRaises(ValueError,configure,root,P,H)
            for path,value in plan.items(): (root/path).write_bytes(value.encode())
            before=(root/CONFIG).read_bytes()
            self.assertRaises(ValueError,configure,root,'0',H)
            self.assertEqual((root/CONFIG).read_bytes(),before)
            self.assertTrue(configure(root,P,H))
            cfg=json.loads((root/CONFIG).read_text())
            self.assertEqual((cfg['api_id'],cfg['api_hash']),(P,H))
            self.assertEqual(stat.S_IMODE((root/CONFIG).stat().st_mode),0o600)
            self.assertRaises(ValueError,configure,root,P,H)
            self.assertRaises(ValueError,transform,root)
if __name__=='__main__': unittest.main(argv=['test_release'])
