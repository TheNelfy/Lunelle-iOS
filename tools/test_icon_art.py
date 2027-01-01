"""Verify prepared artwork and its actual primary/alternate target integration."""
import argparse
from pathlib import Path
import json
from PIL import Image
from appearance.icon_art import DESIGNS, master
from verify_appearance import SIZES

def check_png(p, expected):
    with Image.open(p) as im:
        assert im.mode=="RGB" and im.info.get("srgb")==0 and "transparency" not in im.info, p
        assert im.size==expected.size and im.tobytes()==expected.tobytes(), p
        # All four corners are background, never an opaque frame or black mask.
        assert len(set(im.getpixel(q) for q in ((0,0),(im.width-1,0),(0,im.height-1),(im.width-1,im.height-1))))>1, p

def verify(root):
    app=root/"Telegram/Telegram-iOS"
    spec=json.loads((app/"Telegram.icon/icon.json").read_text())
    g,=spec["groups"]
    assert g["layers"]==[{"image-name":"LunelleRoast.png","name":"Original","glass":False}]
    assert g["shadow"]["opacity"]==0 and not g["specular"]
    check_png(app/"Telegram.icon/Assets/LunelleRoast.png", master("Roast"))
    for style in DESIGNS:
        source=master(style)
        for scale in (2,3):
            side=60*scale
            check_png(app/"LunelleIconPreviews"/f"Lunelle{style}Preview@{scale}x.png",source.resize((side,side),Image.Resampling.LANCZOS))
            if style=="Roast":
                side=144*scale
                check_png(app/"LunelleIconPreviews"/f"LunelleWelcome@{scale}x.png",source.resize((side,side),Image.Resampling.LANCZOS))
        if style!="Roast":
            name="Lunelle"+style
            for suffix,side in SIZES.items():
                check_png(app/(name+".alticon")/(name+suffix+".png"),source.resize((side,side),Image.Resampling.LANCZOS))
    # The fallback asset catalog is not the Composer target itself, but it too
    # must show the new logo even when a legacy resource is used.
    for directory in (app/"AppIcons.xcassets", app/"DefaultAppIcon.xcassets"):
        for path in directory.rglob("*.png"):
            with Image.open(path) as im:
                size=im.size
            design="Ink" if "Black" in str(path) else "Roast"
            check_png(path,master(design).resize(size,Image.Resampling.LANCZOS))
    assert 'alternate_icon_folders = ["LunelleTerra", "LunelleInk", "LunelleJade"]' in (root/"Telegram/BUILD").read_text()
    print("Reference icon QA: shared primary, all actual resource slots (including 20px), RGB/sRGB opaque, no pre-mask, exact matching previews and legacy fallbacks.")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("source",type=Path)
    verify(p.parse_args().source)
