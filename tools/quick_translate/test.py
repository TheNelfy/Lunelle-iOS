#!/usr/bin/env python3
"""Check an actual, already overlaid pinned upstream tree (without sessions, messages or network)."""
import argparse
import importlib.util
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("quick_translation_install", HERE/"apply.py")
A=importlib.util.module_from_spec(spec); spec.loader.exec_module(A)
ROOT=None
SWIFTC=None

class InstalledTranslation(unittest.TestCase):
    def source(self, path): return (ROOT/path).read_text()
    def test_native_menu_and_installed_hashes(self):
        self.assertEqual(subprocess.check_output(["git","-C",str(ROOT),"rev-parse","HEAD"],text=True).strip(), A.PIN)
        self.assertEqual(self.source(A.PREF), (HERE/A.PREF.name).read_text())
        self.assertEqual(self.source(A.VIEW), (HERE/A.VIEW.name).read_text())
        installed=self.source(A.MENU)
        for f in ["menu-rows.inc", "menu-cases.inc"]: self.assertEqual(installed.count((HERE/f).read_text()),1)
        self.assertEqual(self.source(A.CONTEXT).count((HERE/"context-action.inc").read_text()),1)
        ids=[int(x) for x in re.findall(r"stableId: (\d+), section:",installed)]
        self.assertEqual(ids,sorted(set(ids)))
        self.assertIn("model.push?(translationSettingsController(context: model.context))",installed)
        native=(ROOT/"submodules/SettingsUI/Sources/Language Selection/TranslatonSettingsController.swift").read_text()
        self.assertIn("func translationSettingsController(context: AccountContext)",native)
    def test_no_leak_or_disallowed_surface(self):
        legacy=self.source(A.LEGACY)
        self.assertNotIn("URLSession.shared.dataTask",legacy)
        self.assertNotIn("translate.goo",legacy)
        self.assertIn("return .fail(.generic)",legacy[legacy.index("func alternativeTranslateText("):legacy.index("func getRandomUserAgent()")])
        view=self.source(A.VIEW); action=(HERE/"context-action.inc").read_text()
        for token in ["URLSession", "URLRequest", "UIPasteboard", "print(", "tryAlternative", "sendMessage(", "enqueueMessages("]:
            self.assertNotIn(token,view+action)
        self.assertIn('engine.messages.translate(text: "", toLang: target.rawValue, messageId: id)',view)
        self.assertEqual(view.count("engine.messages."),1)
        for token in ["Names" + "paces.Message.Cloud","Namespaces.Peer.SecretChat","data.messageActions.isCopyProtected","isCopyProtected","isExpired","containsSecretMedia","AutoclearTimeoutMessageAttribute","AutoremoveTimeoutMessageAttribute","EphemeralMessageAttribute","message.media.isEmpty","messages.count == 1","ignoredLanguages: translationSettings.ignoredLanguages","case .enabled"]:
            self.assertIn(token,action)
        self.assertIn("task.dispose()",view); self.assertIn("timeout(",view)
        self.assertIn("isSelectable = false",view)
        self.assertIn("Google", (HERE/"menu-rows.inc").read_text())
        self.assertIn("Microsoft", (HERE/"menu-rows.inc").read_text())
        upstream=self.source("submodules/TelegramCore/Sources/TelegramEngine/Messages/Translate.swift")
        self.assertIn("network.request(Api.functions.messages.translateText(",upstream)
        self.assertIn("apiText = nil",upstream)
    def test_repeat_rejected_before_modification(self):
        old={p:self.source(p) for p in [A.PREF,A.VIEW,A.MENU,A.LEGACY,A.CONTEXT]}
        with self.assertRaisesRegex(ValueError,"already installed|target exists"): A.install(ROOT)
        self.assertEqual(old,{p:self.source(p) for p in old})
    def test_swift_policy_and_parse(self):
        if not SWIFTC: self.skipTest("No Swift toolchain on this host")
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)/"checks"
            host_sdk = ['-sdk', subprocess.check_output(['xcrun','--sdk','macosx','--show-sdk-path'],text=True).strip()] if sys.platform == 'darwin' else []
            subprocess.run([SWIFTC,*host_sdk,str(ROOT/A.PREF),str(HERE/"tests/main.swift"),"-o",str(out)],check=True)
            subprocess.run([str(out)],check=True)
            for p in [A.PREF,A.VIEW,A.MENU,A.LEGACY,A.CONTEXT]:
                subprocess.run([SWIFTC,"-frontend","-parse",str(ROOT/p)],check=True)

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("root",type=Path)
    ap.add_argument("--swiftc",default=shutil.which("swiftc"))
    ap.add_argument("--require-swift",action="store_true")
    args=ap.parse_args(); ROOT=args.root.resolve(); SWIFTC=args.swiftc
    if args.require_swift and not SWIFTC: ap.error("swiftc required but not available")
    unittest.main(argv=["test.py","-v"])
