"""Verify registered before/after PNGs against an approved binary mask and exact opaque swatches."""
from pathlib import Path
import sys,json,hashlib,re
from PIL import Image,ImageChops
def unique(pairs):
    obj={}
    for k,v in pairs:
        if k in obj: raise ValueError("duplicate key: "+k)
        obj[k]=v
    return obj

def check(plan):
    data=json.loads(plan.read_text("utf-8-sig"),object_pairs_hook=unique)
    rows=[]
    for panel in data["panels"]:
        paths=[plan.parent/panel[k] for k in ("before","after","allowed_mask")]
        before,after=[Image.open(p).convert("RGBA") for p in paths[:2]]
        mask=Image.open(paths[2])
        if before.size!=after.size or mask.size!=before.size or mask.mode not in ("1","L"):
            raise ValueError("need registered PNGs and matching binary image")
        mask=mask.convert("L")
        if any(mask.histogram()[1:255]): raise ValueError("non-binary mask")
        if Image.composite(before,after,mask).tobytes()!=before.tobytes():
            raise ValueError("changed protected pixel(s) in "+panel["after"])
        seen=set()
        for q in panel["swatches"]:
            key=q["id"]
            if not key or key in seen or not re.fullmatch("#[A-Fa-f0-9]{6}",q["rgb"]):
                raise ValueError("need unique probe id and opaque #RRGGBB")
            seen.add(key)
            x,y=q["xy"]
            if not (type(x) is type(y) is int and 0<=x<after.width and 0<=y<after.height
                    and mask.getpixel((x,y))==255):
                raise ValueError("probe outside edit mask: "+key)
            if after.getpixel((x,y))!=tuple(bytes.fromhex(q["rgb"][1:]))+(255,):
                raise ValueError("final pixel does not match approved color: "+key)
        if not seen: raise ValueError("missing swatches")
        delta=ImageChops.difference(before,after)
        a,b,c,d=delta.split()
        changed=sum(v>0 for v in ImageChops.lighter(ImageChops.lighter(a,b),ImageChops.lighter(c,d)).tobytes())
        rows.append(dict(after=panel["after"],after_sha256=hashlib.sha256(paths[1].read_bytes()).hexdigest(),
                         swatches=panel["swatches"],outside=0,changed=changed))
    if not rows: raise ValueError("empty proof")
    return rows
if __name__=="__main__":
    print(json.dumps(check(Path(sys.argv[1])),indent=2))
