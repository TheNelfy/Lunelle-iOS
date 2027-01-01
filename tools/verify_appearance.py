#!/usr/bin/env python3
"""Validate finalized app icon metadata and PNGs; no simulator/credentials required."""
import argparse, pathlib, plistlib, struct, zipfile

IDS = ("LunelleTerra", "LunelleInk", "LunelleJade")
DESIGNS = ("LunelleRoast", *IDS)
SIZES = {"@2x":120, "@3x":180, "Pad":76, "Pad@2x":152, "PadPro@2x":167,
         "Spotlight":40,"Spotlight@2x":80,"Spotlight@3x":120,
         "Settings":29,"Settings@2x":58,"Settings@3x":87,
         "Notification":20,"Notification@2x":40,"Notification@3x":60}

def require(condition, detail):
    if not condition: raise ValueError(detail)

def png_dimensions(data):
    require(data[:8] == b"\x89PNG\r\n\x1a\n","not a PNG")
    pos=8
    while pos+12<=len(data):
        length,kind=struct.unpack_from(">I4s",data,pos)
        if kind==b'IHDR':
            require(length==13,"invalid IHDR")
            return struct.unpack_from(">II",data,pos+8)
        pos+=length+12
    raise ValueError("PNG missing IHDR")

def check(metadata, appread, preview=True):
    require(metadata["CFBundleIdentifier"]=="app.lunelle.codex","Wrong bundle")
    for device in ("CFBundleIcons","CFBundleIcons~ipad"):
        d=metadata[device]
        require(bool(d.get("CFBundlePrimaryIcon")), f"Missing primary: {device}")
        alternates=d["CFBundleAlternateIcons"]
        require(set(alternates)==set(IDS),f"{device}: missing/unexpected alternative: {list(alternates)}")
        for name in IDS:
            basenames={name+suffix.split("@")[0] for suffix in SIZES}
            require(set(alternates[name]["CFBundleIconFiles"])==basenames,f"{device}/{name}: icon files differ")
    for name in IDS:
        for suffix,size in SIZES.items():
            file=name+suffix+".png"
            require(png_dimensions(appread(file))==(size,size),file)
    for name in DESIGNS:
        for scale in [2,3]:
            file=f"{name}Preview@{scale}x.png"
            require(png_dimensions(appread(file))==(scale*60,scale*60),file)
    for scale in (2, 3):
        name=f"LunelleWelcome@{scale}x.png"
        require(png_dimensions(appread(name))==(scale*144,scale*144),name)
    if preview:
        scenes=metadata["UIApplicationSceneManifest"]["UISceneConfigurations"]["UIWindowSceneSessionRoleApplication"]
        require(any(s.get("UISceneDelegateClassName")=="LunelleOfflineSceneDelegate" for s in scenes),"Public package has wrong scene")

def verify(ipa, preview):
    with zipfile.ZipFile(ipa) as z:
        roots=[n.rsplit("/",1)[0]+"/" for n in z.namelist() if n.startswith("Payload/") and n.endswith(".app/Info.plist") and n.count("/")==2]
        require(len(roots)==1,"Expected one main .app")
        prefix=roots[0]
        check(plistlib.loads(z.read(prefix+"Info.plist")),lambda n:z.read(prefix+n), preview)
    print("Verified both device icon dictionaries, 42 alternate, 8 preview and 2 welcome PNGs, and scene mode:", "offline" if preview else "non-preview")

if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("ipa",type=pathlib.Path); p.add_argument("--non-preview",action="store_true")
    a=p.parse_args(); verify(a.ipa,not a.non_preview)
