"""Typeset exact approved strings on an already cleared raster, in pixel coordinates."""
import sys,json
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageChops,ImageColor
from fontTools.ttLib import TTFont
base,plan,target=map(Path,sys.argv[1:])
spec=json.loads(plan.read_text(encoding='utf8'))
image=Image.open(base).convert('RGBA')
fontpath=spec['font']
chars=TTFont(fontpath,fontNumber=0).getBestCmap()
draw=ImageDraw.Draw(image)
occupied=list(spec.get('protected',[]))
report={}
if not spec['labels']:raise ValueError('empty labels')
if 'approved' in spec:
    approved=spec['approved'][spec['language']]
    if set(approved)!={x['id'] for x in spec['labels']} or any(approved[x['id']]!=x['exact'] for x in spec['labels']):
        raise ValueError('language or approved inventory mismatch')
for item in spec['labels']:
    key=item['id']
    lines=item['lines']
    if key in report or not lines or any(not x.strip() or '\n' in x for x in lines):
        raise ValueError('invalid label '+key)
    if ''.join(lines)!=item['exact']:
        raise ValueError('approved text mismatch '+key)
    if any(ord(c) not in chars for c in item['exact']):
        raise ValueError('missing glyph '+key)
    x,y,r,b=item['box']
    if not 0<=x<r<=image.width or not 0<=y<b<=image.height:
        raise ValueError('outside '+key)
    text='\n'.join(lines)
    alternatives=item.get('alternatives',[])
    for alt in alternatives:
        if not alt or any(not s.strip() or '\n' in s for s in alt) or ''.join(alt)!=item['exact']:
            raise ValueError('unapproved wrap '+key)
    for size,rows in ((n,v) for n in range(item['max_px'],max(1,item['min_px'])-1,-1) for v in [lines,*alternatives]):
        text='\n'.join(rows)
        style=dict(font=ImageFont.truetype(fontpath,size),spacing=max(2,size//5),align='center')
        l,t,u,v=draw.multiline_textbbox((0,0),text,**style)
        if u-l+4>r-x or v-t+4>b-y: continue
        pos=(round((x+r-u-l)/2),round((y+b-v-t)/2))
        bounds=draw.multiline_textbbox(pos,text,**style)
        l,t,u,v=bounds
        if not any(l<c and u>a and t<e and v>h for a,h,c,e in occupied): break
    else: raise ValueError('no fit outside protected areas '+key)
    ink=ImageColor.getcolor(item.get('color','#142635'),'RGBA')
    if ink[3]==0: raise ValueError('transparent ink '+key)
    before=image.crop(bounds)
    draw.multiline_text(pos,text,fill=ink,**style)
    after=image.crop(bounds)
    for color in ['white','black']:
        bg=Image.new('RGBA',before.size,color)
        a,b=[Image.alpha_composite(bg,im).convert('RGB') for im in (before,after)]
        if ImageChops.difference(a,b).getbbox(): break
    else: raise ValueError('no visible ink '+key)
    occupied.append(bounds)
    report[key]=dict(text=text,px=size,box=bounds,exact=item['exact'],language=spec.get('language'))
with target.open('xb') as f: image.save(f,format='PNG')
with Image.open(target) as actual:
    if actual.convert('RGBA').tobytes()!=image.tobytes():raise ValueError('saved image differs')
    with Image.open(base) as original:
        for rect in spec.get('protected',[]):
            if original.convert('RGBA').crop(rect).tobytes()!=actual.crop(rect).tobytes():
                raise ValueError('protected region changed')
print(json.dumps(report,ensure_ascii=False))
