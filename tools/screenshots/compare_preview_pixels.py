#!/usr/bin/env python3
"""Compare *real simulator-rendered* thumbnail pixels with the shipped icon art.
Depends only on Pillow. Searches the leftmost third of each screenshot using
the known native 42pt icon size (@2x and @3x); no fixed row coordinates.
"""
import argparse
import hashlib
import itertools
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageStat

NAMES = ("Roast", "Terra", "Ink", "Jade")
BRIGHT = lambda r, g, b: r > 200 and g > 180 and b > 150

def nbright(image):
    data = image.convert("RGB").tobytes()
    return sum(BRIGHT(*pixel) for pixel in zip(data[::3],data[1::3],data[2::3]))

def core(im):
    x, y = im.size
    return im.crop((x//4, y//4, x-x//4, y-y//4))

def ref_icon(root, name, side):
    scale = side // 42
    path = root / f"Lunelle{name}Preview@{scale}x.png"
    assert path.is_file(), path
    return Image.open(path).convert("RGB").resize((side, side), Image.Resampling.LANCZOS)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def err(a, b):
    return sum(ImageStat.Stat(ImageChops.difference(a,b)).mean) / 3

def find(image, resource, name):
    """Match the original art inside a rendered icon; ignore rounded corners."""
    width, height = image.size
    pix = image.load()
    best = None
    for side in (84, 126):
        reference = ref_icon(resource,name,side)
        # Sample only representative bright and dark colors sufficiently far from
        # antialiased edges. Build a deterministic mix in library icon coordinates.
        lower, upper = side//4+2, side-side//4-2
        step = max(3, side//15)
        samples = []
        bright = []
        for x,y in itertools.product(range(lower,upper,step),repeat=2):
            c = reference.getpixel((x,y))
            if BRIGHT(*c) and all(BRIGHT(*reference.getpixel((x+dx,y+dy))) for dx,dy in [(2,0),(-2,0),(0,2),(0,-2)]):
                bright.append((x,y,c))
            elif not BRIGHT(*c) and all(not BRIGHT(*reference.getpixel((x+dx,y+dy))) for dx,dy in [(2,0),(-2,0),(0,2),(0,-2)]):
                samples.append((x,y,c))
        if not bright: # outlined glyph, narrower than our stability filter
            bright = [(x,y,reference.getpixel((x,y))) for x,y in itertools.product(range(lower,upper),repeat=2) if BRIGHT(*reference.getpixel((x,y)))]
        assert bright and samples
        # Include multiple distinct glyph and background points for each score.
        def take(seq,n):
            return seq if len(seq)<=n else [seq[i * len(seq)//n] for i in range(n)]
        signature = take(bright,6)+take(samples,8)
        def score(x,y):
            total = 0
            for dx,dy,(r,g,b) in signature:
                a,c,d = pix[x+dx,y+dy]
                total += abs(a-r)+abs(c-g)+abs(d-b)
            return total / (len(signature)*3)
        limit_x = min(width//3,width-side)
        limit_y = min(height*9//10,height-side)
        # A low score can only occur when both the colored art and its
        # bright emblem are visible. Fine search removes the stride error.
        rough = []
        for y in range(height//12,limit_y,4):
            for x in range(0,limit_x,4):
                first = signature[0]
                dx,dy,(r,g,b) = first
                a,c,d = pix[x+dx,y+dy]
                if not BRIGHT(a,c,d): continue
                z=score(x,y)
                if z<34: rough.append((z,x,y))
        rough.sort()
        visited=set()
        for _,x,y in rough[:32]:
            for dx,dy in itertools.product(range(-3,4),repeat=2):
                xx,yy=x+dx,y+dy
                if xx<0 or yy<0 or xx+side>width or yy+side>height: continue
                if (xx,yy) in visited: continue
                visited.add((xx,yy))
                if score(xx,yy)>24: continue
                crop=image.crop((xx,yy,xx+side,yy+side))
                quality=err(core(crop),core(reference))
                result=(quality,xx,yy,side,crop,reference)
                if best is None or quality<best[0]: best=result
    if best is None:
        raise AssertionError(f"{name}: no real glyph+background match")
    quality,x,y,side,crop,ref = best
    assert quality < 12, f"{name}: reference interior MAE {quality:.3f} > 12"
    assert abs(nbright(core(crop))/nbright(core(ref))-1)<0.20, f"{name}: expected glyph coverage lost"
    return best

def main(light,dark,res,out=None):
    a=Image.open(light).convert("RGB"); b=Image.open(dark).convert("RGB")
    assert a.size==b.size, "Use both states from the same simulator device"
    report=[f"light {a.size} SHA256={sha(light)}",f"dark {b.size} SHA256={sha(dark)}"]
    if out: out.mkdir(parents=True,exist_ok=True)
    sheet = Image.new("RGB",(570, 620),(238,235,229))
    draw = ImageDraw.Draw(sheet)
    draw.text((10,12),"Actual iOS Simulator crops · shipped source art",fill=(20,20,20))
    for title,x in zip(("Light screenshot","Dark screenshot","Source @3x/@2x"),(96,248,400)):
        draw.text((x,33),title,fill=(20,20,20))
    for i,name in enumerate(NAMES):
        r=find(a,res,name); s=find(b,res,name)
        e,x,y,side,crop,ref=r; de,dx,dy,dside,dcrop,_=s
        assert dside==side
        inner=err(core(crop),core(dcrop))
        assert inner<5, f"{name}: light/dark interior MAE {inner:.3f} > 5"
        l_n,d_n,ref_n=map(lambda im:nbright(core(im)),[crop,dcrop,ref])
        identical=ImageChops.difference(core(crop),core(dcrop)).getbbox() is None
        report.append(f"{name}: light ({x},{y},{side}) dark ({dx},{dy},{side}); reference MAE {e:.3f}/{de:.3f}; light↔dark MAE {inner:.3f}; exact same central pixels: {identical}; bright coverage {l_n}/{d_n} vs resource {ref_n}")
        yy=62+i*138
        draw.text((8,yy+50),name,fill=(20,20,20))
        for xx,img in zip((96,248,400),(crop,dcrop,ref)):
            sheet.paste(img.resize((126,126),Image.Resampling.NEAREST),(xx,yy))
    sheet = sheet.crop((0,0,570,620))
    report.append("PASS: all four icons' visible original art preserved in both real screenshot states.")
    text="\n".join(report)+"\n"
    print(text,end="")
    if out:
        sheet.save(out/"preview-comparison.png")
        (out/"pixel-report.txt").write_text(text)

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--light",type=Path,required=True)
    p.add_argument("--dark",type=Path,required=True)
    p.add_argument("--resources",type=Path,required=True)
    p.add_argument("--out",type=Path)
    a=p.parse_args()
    main(a.light,a.dark,a.resources,a.out)
