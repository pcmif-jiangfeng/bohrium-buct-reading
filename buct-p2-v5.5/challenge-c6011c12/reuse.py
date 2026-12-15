"""Place approved transparent assets on already cleared model outputs."""
from pathlib import Path
import hashlib,json,sys,shutil
from PIL import Image,ImageChops
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
config,out=map(Path,sys.argv[1:])
spec=json.loads(config.read_text(encoding='utf-8-sig'))
out.mkdir(parents=True,exist_ok=False)
assets={}
if not spec['panels'] or not spec['style']:raise ValueError('need panels and approved reference style')
def stage(entry):
    p=config.parent/entry['file']
    digest=sha(p)
    if entry.get('sha256',digest)!=digest:raise ValueError('source changed '+p.name)
    dest=out/'sources'/(digest+p.suffix.lower())
    dest.parent.mkdir(exist_ok=True)
    if not dest.exists():shutil.copyfile(p,dest)
    entry.update(file=dest.relative_to(out).as_posix(),sha256=digest)
    with Image.open(dest) as im:return im.convert('RGBA')
for role,entry in spec['assets'].items():
    art=stage(entry)
    if art.getchannel('A').getextrema()[0]!=0 or not art.getbbox():raise ValueError('need cutout '+role)
    assets[role]=art
records=[]
for panel in spec['panels']:
    im=stage(panel)
    base=im.copy()
    name=panel['output']
    if Path(name).name!=name or not name.lower().endswith('.png'):raise ValueError('local PNG required')
    mask=Image.new('L',im.size)
    if not panel['objects']:raise ValueError('empty panel')
    for obj in panel['objects']:
        art=assets[obj['role']]
        x,y,w,h=obj['xywh']
        if min(x,y)<0 or min(w,h)<=0 or x+w>im.width or y+h>im.height:raise ValueError('check object extent')
        scale=min(w/art.width,h/art.height)
        piece=art.resize((round(art.width*scale),round(art.height*scale)),Image.Resampling.LANCZOS)
        pos=(x+(w-piece.width)//2,y+(h-piece.height)//2)
        ink=Image.new('L',im.size)
        ink.paste(piece.getchannel('A').point(lambda a:255 if a else 0),pos)
        if not ink.getbbox() or ImageChops.multiply(ink,mask).getbbox():raise ValueError('empty or overlapping assets')
        for box in panel.get('protected',[]):
            if ink.crop(box).getbbox():raise ValueError('protected line or label')
        mask=ImageChops.lighter(mask,ink)
        im.alpha_composite(piece,pos)
        records.append(dict(panel=name,role=obj['role'],asset=spec['assets'][obj['role']]['sha256'],bounds=ink.getbbox()))
    with (out/name).open('xb') as f:im.save(f,'PNG')
    saved=Image.open(out/name).convert('RGBA')
    if saved.tobytes()!=im.tobytes() or Image.composite(base,saved,mask).tobytes()!=base.tobytes():
        raise ValueError('unexpected change outside approved shapes')
for f,content in [('mapping.json',spec),('placements.json',records)]:
    (out/f).write_text(json.dumps(content,ensure_ascii=False,indent=2),encoding='utf8')
