#!/usr/bin/env python3
"""Source invariants; optional Apple SDK type-check of the complete diagnostic UI component."""
import argparse
import subprocess
from pathlib import Path
from apply import APP, SCENE, DIR, NEW, ASSETS, FLAG, GUARD, OWNER, SCENE_ACTIVE, SCENE_NOTICE, LEGACY, ORIGINAL, adapt


def check(root):
    app = (root / APP).read_text()
    scene = (root / SCENE).read_text()
    assert app.count(OWNER + FLAG) == app.count(GUARD) == scene.count(SCENE_NOTICE + SCENE_ACTIVE) == 1
    assert app.index(GUARD) < app.index("let networkArguments = NetworkInitializationArguments(") < app.index("rootPath = rootPathForBasePath(appGroupUrl.path)")
    # Normal primary route and all upstream scene guards are unchanged; blocked scene never sets primary.
    assert "self.isPrimaryScene = true" not in SCENE_NOTICE and scene.count("self.isPrimaryScene = true") == 1
    assert scene.count("guard self.isPrimaryScene else {") == 7
    assert SCENE_NOTICE.index("self.window = diagnosticWindow") < SCENE_NOTICE.index("diagnosticWindow.makeKeyAndVisible()") < SCENE_NOTICE.index("return")
    assert app.count("self.lunelleStreamer.attach(to: self.window)") == 1 and app.count("self.lunelleStreamer.setSceneActive(") == 3
    assert all((root / DIR / n).read_bytes() == (ASSETS / n).read_bytes() for n in NEW)
    helper = (root / DIR / NEW[0]).read_text()
    assert helper.index("try configureProtection()") < helper.index("let group = resolveGroup()")
    assert all(word not in helper for word in ("isReadableFile(", "isWritableFile(", "fileExists(", "createDirectory("))
    assert "case let .failure(failure):" in GUARD and "LunelleStorageNoticeController(failure: failure)" in SCENE_NOTICE
    # Only exact post-release & post-streamer startup anchors may be installed.
    pre = app.replace(OWNER + FLAG, OWNER).replace(GUARD, ORIGINAL)
    marker = '        var isDebugConfiguration = false\n'
    assert pre.count(marker) == 1
    pre = pre.replace(marker, LEGACY + marker)
    pre_scene = scene.replace(SCENE_NOTICE + SCENE_ACTIVE, SCENE_ACTIVE)
    assert adapt(pre, pre_scene) == (app, scene)
    for fixture in [(app, scene), (pre.replace('Lunelle — вход не запущен', 'Preview'), pre_scene),
                    (pre.replace(OWNER, ''), pre_scene), (pre.replace(ORIGINAL, ORIGINAL + ORIGINAL), pre_scene),
                    (pre, pre_scene.replace(SCENE_ACTIVE, ''))]:
        try:
            adapt(*fixture)
        except ValueError:
            continue
        raise AssertionError("Unreviewed or duplicate transformation accepted")
    print("Verified source wiring, native login and Streamer routes unchanged; invalid or duplicate anchors rejected.")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("--sdk", action="store_true")
    args = p.parse_args()
    check(args.source)
    if args.sdk:
        sdk = subprocess.check_output(["xcrun", "--sdk", "iphonesimulator", "--show-sdk-path"], text=True).strip()
        compiler = subprocess.check_output(["xcrun", "--sdk", "iphonesimulator", "--find", "swiftc"], text=True).strip()
        subprocess.run([compiler, "-sdk", sdk, "-target", "arm64-apple-ios16.0-simulator", "-warnings-as-errors", "-typecheck", *[str(args.source / DIR / n) for n in NEW]], check=True)
        print("Type-checked the complete notice and storage gate against the iOS simulator SDK.")
