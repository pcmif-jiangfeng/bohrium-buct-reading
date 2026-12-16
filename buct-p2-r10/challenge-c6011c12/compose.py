"""Place approved raster roles at explicit scientific attachment points; no translation or inference."""
import json, sys, hashlib, math
from pathlib import Path
from PIL import Image, ImageChops

def unique_json(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError("duplicate JSON key: " + k)
        obj[k] = v
    return obj

def binary(im):
    return im.point(lambda v: 255 if v else 0)

def read(root, name, mode="RGBA"):
    rel = Path(name)
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError("use a relative approved input path")
    p = (root / rel).resolve(strict=True)
    if not p.is_relative_to(root):
        raise ValueError("input outside plan")
    with Image.open(p) as im:
        if mode == "L" and (im.mode not in {"1", "L"} or any(im.convert("L").histogram()[1:255])):
            raise ValueError("mask must be binary: white permits edits")
        return im.convert(mode), hashlib.sha256(p.read_bytes()).hexdigest()

def xy(value):
    if len(value) != 2 or any(type(a) is not int for a in value):
        raise ValueError("expected integer pixel pair")
    return value

def rotate_about_port(cut, x, y, turn):
    """Clockwise positive in image coordinates, retaining the port pixel center."""
    theta = math.radians(turn)
    c, s = math.cos(theta), math.sin(theta)
    px, py = x+.5, y+.5
    corners = [(u-px,v-py) for u in (0,cut.width) for v in (0,cut.height)]
    X = [c*u-s*v for u,v in corners]
    Y = [s*u+c*v for u,v in corners]
    l,t,r,b = math.floor(min(X))-2, math.floor(min(Y))-2, math.ceil(max(X))+2, math.ceil(max(Y))+2
    width,height = r-l,b-t
    if max(width,height)>8192 or width*height>32_000_000:
        raise ValueError("arbitrarily rotated asset exceeds transform budget")
    qx,qy = .5-l,.5-t
    inv = (c,s,px-c*qx-s*qy,-s,c,py+s*qx-c*qy)
    res = cut.transform((width,height),Image.Transform.AFFINE,inv,
                        resample=Image.Resampling.BICUBIC,fillcolor=(0,0,0,0))
    return res,(-l,-t)

def placement(art, port, scale, turn):
    if not (type(scale) in (int, float) and math.isfinite(scale) and 0 < scale <= 10):
        raise ValueError("invalid scale")
    if type(turn) not in (int, float) or not math.isfinite(turn) or not 0 <= turn < 360:
        raise ValueError("turn_cw must be a finite clockwise angle in [0,360)")
    w, h = art.size
    x, y = xy(port)
    if not (0 <= x < w and 0 <= y < h and art.getpixel((x, y))[3]):
        raise ValueError("asset port is outside visible material")
    W, H = max(1, round(w * scale)), max(1, round(h * scale))
    if max(W, H) > 8192:
        raise ValueError("asset is too large")
    x, y = int((x + .5) * W / w), int((y + .5) * H / h)
    cut = art.resize((W, H), Image.Resampling.LANCZOS)
    if turn == 90:
        cut, (x, y) = cut.transpose(Image.Transpose.ROTATE_270), (H - 1 - y, x)
    elif turn == 180:
        cut, (x, y) = cut.transpose(Image.Transpose.ROTATE_180), (W - 1 - x, H - 1 - y)
    elif turn == 270:
        cut, (x, y) = cut.transpose(Image.Transpose.ROTATE_90), (y, W - 1 - x)
    elif turn != 0:
        cut,(x,y)=rotate_about_port(cut,x,y,turn)
    if not cut.getpixel((x, y))[3]:
        raise ValueError("port was lost during scale/rotation")
    # Crop only zero-alpha exterior *after* scaling and rotation.
    l, t, r, b = cut.getchannel("A").getbbox()
    return cut.crop((l,t,r,b)), (x-l,y-t)

def compose(config, out):
    root = config.resolve().parent
    spec = json.loads(config.read_text(encoding="utf-8-sig"),object_pairs_hook=unique_json)
    if not spec["panels"] or not spec["roles"]:
        raise ValueError("need panels and approved roles")
    assets = {}
    for role, rule in spec["roles"].items():
        im, digest = read(root, rule["asset"])
        if im.getchannel("A").getextrema()[0] or not im.getchannel("A").getbbox():
            raise ValueError("role needs transparent cutout with visible pixels")
        if "sha256" in rule and rule["sha256"] != digest:
            raise ValueError("source asset changed")
        assets[role] = (im, rule["asset_port"], digest)
    products = {}
    report = []
    for panel in spec["panels"]:
        source, src_sha = read(root, panel["plate"])
        allow, mask_sha = read(root, panel["allowed_mask"], "L")
        name = panel["output"]
        if (Path(name).name != name or not name.lower().endswith(".png")
                or name.casefold() in products or allow.size != source.size or not panel["placements"]):
            raise ValueError("check panel output, mask size and placements")
        # Use the literal order inventory, not a count inferred from the proposed output.
        if "expected_roles" in panel:
            actual={obj["id"]:obj["role"] for obj in panel["placements"]}
            if actual!=panel["expected_roles"]:
                raise ValueError("approved object inventory mismatch: "+name)
        canvas = source.copy()
        used = Image.new("L", source.size)
        evidence = []
        seen = set()
        for item in panel["placements"]:
            oid, role = item["id"], item["role"]
            if not oid or oid in seen:
                raise ValueError("duplicate/missing object ID")
            seen.add(oid)
            base, port, digest = assets[role]
            turn = item["turn_cw"]
            cut, (px, py) = placement(base, port, item.get("scale", 1), turn)
            tx, ty = xy(item["anchor"])
            x, y = tx - px, ty - py
            if not (0 <= x <= source.width - cut.width and 0 <= y <= source.height - cut.height):
                raise ValueError("role image exceeds full canvas: " + oid)
            ink = Image.new("L", source.size)
            ink.paste(binary(cut.getchannel("A")), (x, y))
            if ImageChops.subtract(ink, allow).getbbox() or ImageChops.multiply(ink, used).getbbox():
                raise ValueError("role crosses protection or overlaps: " + oid)
            used = ImageChops.lighter(used, ink)
            box=(x,y,x+cut.width,y+cut.height)
            prior=canvas.crop(box)
            canvas.alpha_composite(cut, (x, y))
            delta=ImageChops.difference(prior,canvas.crop(box))
            r,g,b,a=delta.split()
            changed=binary(ImageChops.lighter(ImageChops.lighter(r,g),ImageChops.lighter(b,a))).histogram()[255]
            evidence.append(dict(id=oid, role=role, asset_sha256=digest, anchor=[tx, ty],
                                 turn_cw=turn, scale=item.get("scale", 1),
                                 ink_bbox=ink.getbbox(), changed_rgba_pixels=changed,
                                 appearance_review_required=(changed==0)))
        if Image.composite(source, canvas, used).tobytes() != source.tobytes():
            raise ValueError("changed pixels outside role ink")
        products[name.casefold()] = (name, canvas)
        report.append(dict(output=name, plate_sha256=src_sha, allowed_mask_sha256=mask_sha,
                           inventory_checked="expected_roles" in panel, protected_pixels_unchanged=True, placements=evidence))
    out.mkdir(parents=True, exist_ok=False)
    for name, im in products.values():
        dest = out / name
        im.save(dest, "PNG")
        with Image.open(dest) as back:
            if back.convert("RGBA").tobytes() != im.tobytes():
                raise ValueError("encoded output changed pixels")
    (out / "placements.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), "utf-8")

if __name__ == "__main__":
    compose(*map(Path, sys.argv[1:]))

