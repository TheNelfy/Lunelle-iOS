#!/usr/bin/env python3
"""Prepare the pinned official Telegram-iOS checkout for a Lunelle build."""
import argparse
import json
import os
import re
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw

UPSTREAM = "4334a025cfdfcbf10ed5d98d5f07914797e7c19f"
BUNDLE = "app.lunelle.messenger"
MARK = '<path fill="#F6EDE2" d="M256 486c0-132 107-239 239-239h34c132 0 239 107 239 239S661 725 529 725h-77l-126 74 25-119c-57-44-95-115-95-194zm186-68a34 34 0 1 0 0 68 34 34 0 0 0 0-68zm141 0a34 34 0 1 0 0 68 34 34 0 0 0 0-68z" fill-rule="evenodd"/>'

def replace_exact(path, old, new, count=1):
    with path.open(encoding="utf-8", newline="") as f:
        s = f.read()
    n = s.count(old)
    if n != count:
        raise RuntimeError(f"{path}: expected {count} matches; found {n}")
    with path.open("w", encoding="utf-8", newline="") as f:
        f.write(s.replace(old,new))

def checked_out(root):
    return subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()

def icon_image(bg, fg, sz):
    # Original two-dot speech symbol. 4x supersampling keeps small icons sharp.
    base = Image.new("RGB", (1024,1024), bg)
    d = ImageDraw.Draw(base)
    d.rounded_rectangle((256,247,768,725), radius=237, fill=fg)
    d.polygon(((350,650),(326,799),(488,703)), fill=fg)
    d.ellipse((408,418,476,486), fill=bg)
    d.ellipse((549,418,617,486), fill=bg)
    return base.resize(sz, Image.Resampling.LANCZOS)

def prepare(root, public):
    if checked_out(root) != UPSTREAM:
        raise RuntimeError("Unexpected source revision")
    app = root/"Telegram"/"Telegram-iOS"
    build = root/"Telegram"/"BUILD"
    replace_exact(build, "<key>CFBundleDisplayName</key>\n    <string>Telegram</string>", "<key>CFBundleDisplayName</key>\n    <string>Lunelle</string>", 2)
    replace_exact(build, "<key>CFBundleName</key>\n    <string>Telegram</string>", "<key>CFBundleName</key>\n    <string>Lunelle</string>", 7)
    theme = root/"submodules/TelegramPresentationData/Sources"
    replace_exact(theme/"DefaultDayPresentationTheme.swift", "public let defaultDayAccentColor = UIColor(rgb: 0x0088ff)", "public let defaultDayAccentColor = UIColor(rgb: 0x956047)")
    replace_exact(theme/"DefaultDarkTintedPresentationTheme.swift", "private let defaultDarkTintedAccentColor = UIColor(rgb: 0x2ea6ff)", "private let defaultDarkTintedAccentColor = UIColor(rgb: 0xe69a73)")
    # The icon composer schema comes from upstream; update only existing layers.
    composer = app/"Telegram.icon"
    doc = json.loads((composer/"icon.json").read_text())
    for group in doc["groups"]:
        for layer in group["layers"]:
            if layer["image-name"] == "Oval.svg":
                layer["fill-specializations"] = [
                    {"value":{"linear-gradient":["srgb:0.25,0.16,0.13,1.0","srgb:0.12,0.075,0.065,1.0"]}},
                    {"appearance":"dark","value":{"automatic-gradient":"srgb:0.16,0.10,0.08,1.0"}}]
            elif layer["image-name"] == "Plane.svg":
                layer["name"] = "Conversation"
    (composer/"icon.json").write_text(json.dumps(doc,indent=2)+"\n")
    (composer/"Assets/Plane.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024">'+MARK+'</svg>\n')
    for directory in [app/"AppIcons.xcassets",app/"DefaultAppIcon.xcassets",*app.glob("*.alticon")]:
        for path in directory.rglob("*.png"):
            with Image.open(path) as im:
                size=im.size
            if size[0] != size[1]:
                raise RuntimeError(f"Non-square icon: {path}")
            # Preserve each asset's exact dimensions and filename, including alternates.
            color = "#2B211D" if "Black" in str(path) else "#684636"
            icon_image(color,"#F6EDE2",size).save(path)
    # Public CI is intentionally offline-credential-only. A real client must
    # use independently obtained Telegram API credentials, never an upstream ID.
    api_id = os.environ.get("LUNELLE_API_ID","")
    api_hash = os.environ.get("LUNELLE_API_HASH","")
    if public:
        if api_id or api_hash:
            raise RuntimeError("Real credentials must NEVER be used in public CI")
        api_id,api_hash="0","0"*32
    elif not (api_id.isdigit() and 0<int(api_id)<2**31 and re.fullmatch(r"[0-9a-fA-F]{32}", api_hash)):
        raise RuntimeError("Set your own LUNELLE_API_ID and LUNELLE_API_HASH locally")
    config = json.loads((root/"build-system/template_minimal_development_configuration.json").read_text())
    config.update(bundle_id=BUNDLE, api_id=api_id, api_hash=api_hash,
                  team_id="0000000000", is_internal_build="false",
                  is_appstore_build="false", app_specific_url_scheme="lunelle")
    out = root/"build-input"
    out.mkdir(exist_ok=True)
    (out/"lunelle-configuration.json").write_text(json.dumps(config,indent=2)+"\n")
    # Explicitly stop public builds before creation of the application network
    # context. No Telegram production requests with dummy credentials.
    if public:
        delegate=root/"submodules/TelegramUI/Sources/AppDelegate.swift"
        replace_exact(delegate, "        let apiHash: String = buildConfig.apiHash\n", """        let apiHash: String = buildConfig.apiHash
        if apiId == 0 {
            let notice = UIAlertController(title: "Lunelle — сборочная проверка", message: "Вход отключён. Для личной сборки требуется собственный Telegram API ID.", preferredStyle: .alert)
            notice.addAction(UIAlertAction(title: "OK", style: .default))
            self.mainWindow?.presentNative(notice)
            return true
        }
""")
    print("Branding and configuration prepared", flush=True)

def unsigned_rules(root):
    rules=root/"build-system/bazel-rules/rules_apple"
    if checked_out(rules)!="485016eb5b0948cc17307064e7977a6d68e94046":
        raise RuntimeError("Unexpected rules_apple revision")
    p=rules/"apple/internal/ios_rules.bzl"
    # Only omit the profile embedding partial during an explicitly unsigned build.
    # The platform's own signature verification is not changed; the result must
    # subsequently be signed with a legitimate developer profile.
    old="if platform_prerequisites.platform.is_device:\n        processor_partials.append(\n            partials.provisioning_profile_partial("
    new='if platform_prerequisites.platform.is_device and "lunelle_unsigned_compilation" not in features:\n        processor_partials.append(\n            partials.provisioning_profile_partial('
    replace_exact(p,old,new,6)
    with (root/".bazelrc").open("a") as f:
        f.write("\n# Lunelle unsigned packaging; signing happens separately.\n"
                "build --//Telegram:disableProvisioningProfiles\n"
                "build --//Telegram:disableExtensions\n"
                "build --features=lunelle_unsigned_compilation --features=disable_legacy_signing\n")
    # No debug symbols for the initial binary-size/toolchain verification.
    replace_exact(root/"build-system/Make/Make.py", "                '--apple_generate_dsym',\n\n                # Require DSYM files as build output.\n                '--output_groups=+dsyms',\n", "",1)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("source",type=Path)
    parser.add_argument("--public-preview",action="store_true")
    args=parser.parse_args()
    prepare(args.source.resolve(),args.public_preview)
    unsigned_rules(args.source.resolve())
