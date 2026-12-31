"""Lunelle icon family: clean Bézier redrawing of the owner's requested crescent/chat motif.

All masters are full-bleed 1024x1024 RGB/sRGB. The system, not the source artwork,
applies the app icon mask. No bitmap from the reference is included in outputs.
"""
from functools import lru_cache
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, PngImagePlugin

DESIGNS = ("Roast", "Terra", "Ink", "Jade")  # Stable filenames/API IDs.
SIZE = 1024
GRID = 104.0

# One continuous crescent silhouette with its integrated lower-left chat tail.
# Coordinates are in the same 104-square grid as the other vector marks.
CRESCENT = (
    ("M", 46.6, 16.8),
    ("C", 48.8, 16.5, 50.1, 17.4, 48.6, 19.8),
    ("C", 44.4, 26.4, 42.9, 32.3, 43.4, 39.2),
    ("C", 44.0, 53.1, 55.7, 64.0, 70.0, 64.0),
    ("C", 76.3, 64.5, 82.2, 62.5, 86.4, 59.8),
    ("C", 88.3, 58.6, 89.0, 59.7, 88.0, 62.0),
    ("C", 84.0, 77.9, 70.2, 88.0, 54.2, 87.5),
    ("C", 48.0, 87.4, 42.8, 86.6, 38.5, 84.8),
    ("C", 36.3, 83.9, 35.2, 84.2, 33.6, 84.7),
    ("L", 19.2, 89.1),
    ("C", 17.5, 89.8, 16.5, 88.5, 17.1, 87.0),
    ("L", 22.5, 73.0),
    ("C", 23.6, 70.1, 23.4, 69.9, 21.9, 67.5),
    ("C", 17.1, 60.4, 15.4, 51.1, 17.7, 41.8),
    ("C", 20.8, 28.4, 32.3, 19.0, 46.6, 16.8),
)
# Four sculpted concave sides; pointed but lightly rounded end caps.
SPARKLE = (
    ("M", 71.1, 16.2),
    ("C", 71.7, 16.2, 71.8, 18.1, 72.4, 20.5),
    ("C", 74.7, 29.1, 77.0, 31.3, 87.9, 33.5),
    ("C", 88.9, 33.8, 88.9, 34.4, 87.9, 34.7),
    ("C", 77.2, 37.0, 74.7, 39.5, 72.4, 47.8),
    ("C", 71.8, 50.2, 71.7, 51.7, 71.1, 51.7),
    ("C", 70.5, 51.7, 70.4, 50.2, 69.8, 47.8),
    ("C", 67.5, 39.5, 65.0, 37.0, 54.3, 34.7),
    ("C", 53.3, 34.4, 53.3, 33.8, 54.3, 33.5),
    ("C", 65.2, 31.3, 67.5, 29.1, 69.8, 20.5),
    ("C", 70.4, 18.1, 70.5, 16.2, 71.1, 16.2),
)
DOT = (87.1, 19.0, 2.45)
GOLD = "#FFE7C0"

# Color surface reconstructed as smooth gradient coefficients, fitted to the
# reference background only. These reference-derived values are not a bitmap.
VIOLET = (
    (0,0,(152.98641,157.21758,256.96957)), (0,1,(-42.43149,-64.11368,-38.47190)),
    (0,2,(-20.27795,-87.82703,81.01669)), (0,3,(64.01645,116.74469,-84.07474)),
    (0,4,(-51.69360,-39.26338,20.77492)), (1,0,(-70.46441,-96.63622,-25.82858)),
    (1,1,(171.00988,115.86006,104.26739)), (1,2,(-254.78693,-19.95861,-214.91951)),
    (1,3,(186.21245,42.63577,114.96830)), (2,0,(173.45353,95.40195,31.22064)),
    (2,1,(-491.80843,-351.68177,-97.67033)), (2,2,(78.65941,13.93901,46.37200)),
    (3,0,(88.56370,176.41212,-0.36360)), (3,1,(237.51215,166.82004,30.04139)),
    (4,0,(-147.50921,-167.07644,-12.16335)),
)

# Three deliberate, more subdued alternatives, with consistent motif geometry.
# Top-left/top-right/bottom-left/bottom-right, all maintain light mark contrast.
ALT = {
    "Terra": ("#BC7056", "#D6926B", "#8B473C", "#632C38"),
    "Ink": ("#323C53", "#49516A", "#252A3B", "#141827"),
    "Jade": ("#367967", "#62A68B", "#275E57", "#19413F"),
}
SHADOW = {"Roast":"#332A95", "Terra":"#55252E", "Ink":"#0E121E", "Jade":"#0F3934"}

def rgb(color):
    return tuple(bytes.fromhex(color.lstrip("#")))

def blend(a, b, t):
    return tuple(x+(y-x)*t for x,y in zip(a,b))

def channel(v):
    return max(0,min(255,round(v)))

def points(path):
    """Evaluate Bézier geometry at subpixel precision independent of render size."""
    result=[]
    for row in path:
        tag = row[0]
        if tag in ("M","L"):
            result.append(tuple(row[1:]))
        else:
            a=result[-1]
            b,c,d=tuple(row[1:3]),tuple(row[3:5]),tuple(row[5:7])
            for i in range(1,65):
                t=i/64; q=1-t
                result.append(tuple(q*q*q*a[k]+3*q*q*t*b[k]+3*q*t*t*c[k]+t*t*t*d[k] for k in range(2)))
    return result

def background(style):
    # Compute in a fine 256px mesh; bicubic interpolation is imperceptibly smooth.
    mesh=256
    im=Image.new("RGB",(mesh,mesh))
    out=[]
    corners=tuple(map(rgb, ALT[style])) if style!="Roast" else None
    for y in range(mesh):
        v=(y+.5)/mesh
        for x in range(mesh):
            u=(x+.5)/mesh
            if style=="Roast":
                terms=[(u**a*v**b,c) for a,b,c in VIOLET]
                col=tuple(sum(k*c[j] for k,c in terms) for j in range(3))
            else:
                t=v*v*(3-2*v)
                col=blend(blend(corners[0],corners[1],u),blend(corners[2],corners[3],u),t)
            out.append(tuple(map(channel,col)))
    im.putdata(out)
    return im.resize((SIZE,SIZE),Image.Resampling.BICUBIC)

def shape_mask(path, scale=3):
    n=SIZE*scale
    im=Image.new("L",(n,n))
    ImageDraw.Draw(im).polygon([(x*n/GRID,y*n/GRID) for x,y in points(path)],fill=255)
    return im.resize((SIZE,SIZE),Image.Resampling.LANCZOS)

def dot_mask(scale=3):
    n=SIZE*scale
    px,py,r=DOT
    im=Image.new("L",(n,n))
    ImageDraw.Draw(im).ellipse(tuple(q*n/GRID for q in (px-r,py-r,px+r,py+r)),fill=255)
    return im.resize((SIZE,SIZE),Image.Resampling.LANCZOS)

def crescent_fill(style):
    # Same white-first gentle shade as the requested image; never opaque gray.
    tint={"Roast":(225,225,255),"Terra":(255,232,219),"Ink":(223,233,248),"Jade":(223,243,234)}[style]
    im=Image.new("RGB",(1,SIZE))
    im.putdata([tuple(map(channel,blend((255,255,255),tint,max(0,min(1,(y*GRID/SIZE-39)/49))))) for y in range(SIZE)])
    return im.resize((SIZE,SIZE))

@lru_cache(maxsize=4)
def master(style):
    if style not in DESIGNS:
        raise ValueError("Unknown Lunelle icon design")
    im=background(style)
    moon=shape_mask(CRESCENT)
    shadow=Image.new("L", im.size)
    shadow.paste(moon,(0,round(SIZE*1.15/GRID)))
    shadow=shadow.filter(ImageFilter.GaussianBlur(SIZE*0.5/GRID)).point(lambda p: round(p*.38))
    im.paste(rgb(SHADOW[style]),(0,0,SIZE,SIZE),shadow)
    im.paste(crescent_fill(style), (0,0), moon)
    im.paste("#FFFFFF",(0,0,SIZE,SIZE),shape_mask(SPARKLE))
    im.paste(GOLD,(0,0,SIZE,SIZE),dot_mask())
    return im

def save_icon(im, path):
    if im.mode != "RGB":
        raise ValueError("Icon masters and renders must be opaque RGB")
    # Explicit PNG sRGB perceptual intent; no alpha or pre-rounded clipping.
    meta=PngImagePlugin.PngInfo()
    meta.add(b"sRGB", b"\0")
    im.save(path,pnginfo=meta,optimize=True)

def svg_fragment():
    def d(path):
        return " ".join(row[0]+" "+" ".join(str(q) for q in row[1:]) for row in path)+" Z"
    x,y,r=DOT
    return (f'<g transform="scale({SIZE/GRID:.10f})"><path fill="#ffffff" d="{d(CRESCENT)}"/>'
            f'<path fill="#ffffff" d="{d(SPARKLE)}"/><circle fill="{GOLD}" cx="{x}" cy="{y}" r="{r}"/></g>')

def write_primary_composer(composer):
    # Preserve upstream Icon Composer metadata and all actual bundle/file IDs.
    save_icon(master("Roast"), composer/"Assets/LunelleRoast.png")
    p=composer/"icon.json"
    spec=json.loads(p.read_text())
    group,=spec["groups"]
    group["layers"]=[{"image-name":"LunelleRoast.png","name":"Original","glass":False}]
    group["shadow"]["opacity"]=0
    group["specular"]=False
    p.write_text(json.dumps(spec,indent=2)+"\n")
    # The now-unused upstream plane art is still replaced to avoid stray branding.
    (composer/"Assets/Plane.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024">'+svg_fragment()+'</svg>\n')
