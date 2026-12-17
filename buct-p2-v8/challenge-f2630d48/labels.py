"""Place exact approved text, resolving conflicts across only explicitly allowed boxes."""
import json, sys, math
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFont
from fontTools.ttLib import TTFont

LINEAR=tuple((v/255)/12.92 if v/255<=.04045 else ((v/255+.055)/1.055)**2.4 for v in range(256))

def overlap(a, b):
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]

def unique_json(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError("duplicate JSON key: " + k)
        obj[k] = v
    return obj

def paint(before, origin, text, style, ink, turn):
    # Typeset the complete block BEFORE rotating. Preserve line order and anti-aliasing.
    coverage=Image.new("L", before.size[::-1] if turn else before.size)
    ImageDraw.Draw(coverage).multiline_text(origin,text,fill=255,**style)
    if turn:
        coverage=coverage.transpose(Image.Transpose.ROTATE_270 if turn==90 else Image.Transpose.ROTATE_90)
    glyph=Image.new("RGBA",before.size,(*ink[:3],255))
    alpha=coverage.point(lambda a: (a*ink[3]+127)//255) if ink[3]!=255 else coverage
    glyph.putalpha(alpha)
    return Image.alpha_composite(before,glyph),coverage,alpha

def place(base, plan, target):
    spec = json.loads(plan.read_text(encoding="utf-8-sig"),object_pairs_hook=unique_json)
    with Image.open(base) as img:
        original = img.convert("RGBA")
    allowed = None
    if "allowed_mask" in spec:
        name = spec["allowed_mask"]
        if not isinstance(name,str) or not name.strip():
            raise ValueError("allowed_mask must name a binary editable-region image")
        with Image.open(plan.parent / name) as m:
            if m.mode not in {"1","L"} or m.size != original.size:
                raise ValueError("allowed_mask must be same-size binary mode 1/L")
            allowed = m.convert("L")
            if any(allowed.histogram()[1:255]):
                raise ValueError("allowed_mask must contain only 0 or 255")
    image = original.copy()
    draw = ImageDraw.Draw(image)
    fontpath = spec["font"]
    with TTFont(fontpath, fontNumber=0) as tt:
        cmap = tt.getBestCmap()
    font = lru_cache(maxsize=96)(lambda size: ImageFont.truetype(fontpath, size))

    def rect(box):
        if (len(box) != 4 or any(type(x) is not int for x in box)
                or not 0 <= box[0] < box[2] <= image.width
                or not 0 <= box[1] < box[3] <= image.height):
            raise ValueError("invalid pixel rect")
        return tuple(box)

    protected = list(map(rect, spec.get("protected", [])))
    labels = spec["labels"]
    ids = [x["id"] for x in labels]
    if not ids or len(ids) != len(set(ids)) or len(ids) > 60:
        raise ValueError("need 1–60 unique label IDs")
    if "approved" in spec:
        approved = spec["approved"][spec["language"]]
        if set(approved) != set(ids) or any(approved[x["id"]] != x["exact"] for x in labels):
            raise ValueError("language or approved inventory mismatch")
    choices = {}
    colors = {}
    turns, groups = {}, {}
    for item in labels:
        key=item["id"]
        turn=item.get("turn_cw",0)
        if type(turn) is not int or turn not in (0,90,270):
            raise ValueError("turn_cw must be 0, 90 or 270: "+key)
        turns[key]=turn
        if "size_group" in item:
            g=item["size_group"]
            if not isinstance(g,str) or not g.strip():
                raise ValueError("invalid size_group")
            groups[key]=g
    for item in labels:
        key = item["id"]
        exact = item["exact"]
        ink = ImageColor.getcolor(item.get("color", "#142635"), "RGBA")
        if not ink[3] or any(ord(c) not in cmap for c in exact):
            raise ValueError("transparent ink or missing glyph: "+key)
        colors[key] = ink
        loc = [rect(item["box"]), *map(rect, item.get("candidate_boxes", []))]
        wraps = [item["lines"], *item.get("alternatives", [])]
        if (len(loc) > 8 or len(wraps) > 8
                or any(not rr or any(not r.strip() or "\n" in r or "\r" in r for r in rr)
                       or "".join(rr) != exact for rr in wraps)):
            raise ValueError("too many alternatives or unapproved wrap: "+key)
        lo, hi = item["min_px"], item["max_px"]
        if not (type(lo) is type(hi) is int and 1 <= lo <= hi <= 512 and hi-lo <= 160):
            raise ValueError("invalid font size bounds: "+key)
        options = {}
        for loc_rank, (x,y,r,b) in enumerate(loc):
            for size in range(hi,lo-1,-1):
                style = dict(font=font(size), spacing=max(2,size//5), align="center")
                for rr in wraps:
                    text = "\n".join(rr)
                    l,t,u,v = draw.multiline_textbbox((0,0), text, **style)
                    if turns[key]:
                        w,h=math.ceil(v)-math.floor(t), math.ceil(u)-math.floor(l)
                        if w+4>r-x or h+4>b-y:
                            continue
                        left,top=(x+r-w)//2,(y+b-h)//2
                        bounds=(left,top,left+w,top+h)
                        pos=(left-math.floor(l),top-math.floor(t))
                    else:
                        if u-l+4>r-x or v-t+4>b-y:
                            continue
                        pos = (round((x+r-u-l)/2),round((y+b-v-t)/2))
                        a,b0,c,d=draw.multiline_textbbox(pos, text, **style)
                        bounds=(math.floor(a),math.floor(b0),math.ceil(c),math.ceil(d))
                    # Two wraps with identical bounds need not paint the same mask.
                    token=(bounds,size,text)
                    if token in options or any(overlap(bounds,z) for z in protected):
                        continue
                    options[token] = (loc_rank, size, pos, bounds, text, style)
        if not options:
            raise ValueError("no fit outside protected areas "+key)
        choices[key] = list(options.values())
    for group in set(groups.values()):
        members=[k for k,g in groups.items() if g==group]
        common=set.intersection(*[{o[1] for o in choices[k]} for k in members])
        if not common:
            raise ValueError("no shared approved size for group "+group)
        for k in members:
            choices[k]=[o for o in choices[k] if o[1] in common]
    contrast_min = spec.get("min_contrast", 4.5)
    if type(contrast_min) not in (int, float) or not 3 <= contrast_min <= 21:
        raise ValueError("min_contrast must be between 3 and 21")
    raw_surfaces = spec.get("backgrounds", ["white", "black"])
    if (not isinstance(raw_surfaces, list) or not raw_surfaces or len(raw_surfaces)>4
            or any(not isinstance(c, str) for c in raw_surfaces)):
        raise ValueError("backgrounds must list 1-4 opaque viewer backdrop colors")
    surfaces = [ImageColor.getcolor(c, "RGBA") for c in raw_surfaces]
    if any(c[3] != 255 for c in surfaces):
        raise ValueError("viewer backgrounds cannot be transparent")

    @lru_cache(maxsize=16000)
    def measured_contrast(key, index):
        _,_,(x,y),(l,t,r,b),text,style=choices[key][index]
        before=original.crop((l,t,r,b))
        after,coverage,alpha=paint(before,(x-l,y-t),text,style,colors[key],turns[key])
        if allowed is not None and ImageChops.subtract(alpha,allowed.crop((l,t,r,b))).getbbox():
            return 1.,0
        core=[i for i,k in enumerate(coverage.tobytes()) if k>=224]
        if not core:
            return 1.,0
        levels=[]
        for bg in surfaces if before.getchannel("A").getextrema()[0]<255 else [(255,255,255,255)]:
            page=Image.new("RGBA",before.size,bg)
            a,z=[Image.alpha_composite(page,im).convert("RGB").tobytes() for im in (before,after)]
            low=21.
            for i in core:
                i*=3
                first=sum(w*LINEAR[a[i+k]] for k,w in enumerate((.2126,.7152,.0722)))
                final=sum(w*LINEAR[z[i+k]] for k,w in enumerate((.2126,.7152,.0722)))
                low=min(low,(max(first,final)+.05)/(min(first,final)+.05))
            levels.append(low)
        return min(levels),len(core)

    lookup={k:{o[:5]:i for i,o in enumerate(opts)} for k,opts in choices.items()}
    steps = 0
    layout = {}
    def search(remaining):
        nonlocal steps
        if not remaining:
            return True
        assigned={groups[k]:v[1] for k,v in layout.items() if k in groups}
        feasible = {k:[opt for opt in opts
                       if assigned.get(groups.get(k),opt[1])==opt[1]
                       and not any(overlap(opt[3],p[3]) for p in layout.values())]
                    for k,opts in remaining.items()}
        key = min(feasible, key=lambda k:(len(feasible[k]), k))
        for opt in feasible.pop(key):
            steps += 1
            if steps > 40000:
                raise ValueError("layout search limit: restrict approved boxes and size range")
            if measured_contrast(key, lookup[key][opt[:5]])[0] < contrast_min:
                continue
            layout[key]=opt
            if search(feasible):
                return True
            del layout[key]
        return False

    # Preserve prior primary-box preference when the whole primary layout can fit.
    primary={k:[opt for opt in opts if not opt[0]] for k,opts in choices.items()}
    if not search(primary) and not search(choices):
        raise ValueError("no readable non-overlapping arrangement within approved boxes, edit mask and contrast")
    report={}
    for item in labels:
        key=item["id"]
        loc_rank,size,pos,bounds,text,style=layout[key]
        before=image.crop(bounds)
        l,t,_,_=bounds
        after,_,_=paint(before,(pos[0]-l,pos[1]-t),text,style,colors[key],turns[key])
        image.paste(after,(l,t))
        for bg in ("white","black"):
            page=Image.new("RGBA",before.size,bg)
            a,b=[Image.alpha_composite(page,im).convert("RGB") for im in (before,after)]
            if ImageChops.difference(a,b).getbbox():
                break
        else:
            raise ValueError("no visible ink "+key)
        report[key]=dict(text=text,px=size,box=bounds,exact=item["exact"],language=spec.get("language"),
                         turn_cw=turns[key],size_group=groups.get(key),
                         candidate_index=loc_rank, measured_core_min_contrast=round(measured_contrast(key,lookup[key][layout[key][:5]])[0],5),
                         contrast_threshold=contrast_min, permission_mask_checked=allowed is not None, core_pixels=measured_contrast(key,lookup[key][layout[key][:5]])[1])
    mask=Image.new("L",image.size)
    md=ImageDraw.Draw(mask)
    for _,_,_,(l,t,r,b),_,_ in layout.values():
        md.rectangle((l,t,r-1,b-1),fill=255)
    if Image.composite(original,image,mask).tobytes() != original.tobytes():
        raise ValueError("unexpected change outside final label bounds")
    if any(original.crop(b).tobytes()!=image.crop(b).tobytes() for b in protected):
        raise ValueError("protected region changed")
    if allowed is not None and Image.composite(original,image,allowed).tobytes()!=original.tobytes():
        raise ValueError("output changed forbidden pixel(s)")
    with target.open("xb") as f:
        image.save(f,format="PNG")
    with Image.open(target) as saved:
        if saved.convert("RGBA").tobytes()!=image.tobytes():
            raise ValueError("saved image differs")
    if hasattr(sys.stdout,"reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False))

if __name__ == "__main__":
    place(*map(Path,sys.argv[1:]))

