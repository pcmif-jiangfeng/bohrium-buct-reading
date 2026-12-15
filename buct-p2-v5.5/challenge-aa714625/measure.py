"""Measure the stored page, independently of plotting parameters."""
import json,math,hashlib,re
from pathlib import Path
from PIL import Image,ImageChops

def settings(config):
    raw=json.loads(config.read_text(encoding='utf-8-sig'))
    aliases={'resolution_dpi':'dpi','min_line_width_pt':'min_linewidth_pt',
             'min_font_size_pt':'min_font_pt','embed_fonts':'fonts_embedded',
             'require_vector':'has_vector','max_file_size_bytes':'max_bytes',
             'color_space':'color_mode','compression_method':'compression'}
    flat={}
    def visit(obj,prefix=''):
        for k,v in obj.items():
            path=prefix+k
            if isinstance(v,dict) and v and k not in ('case_id','metadata'):
                visit(v,path+'.')
            elif k not in ('case_id','metadata'):
                key=aliases.get(k,k)
                if key in flat:raise ValueError('ambiguous requirement '+path)
                flat[key]=(path,v)
    visit(raw)
    c={k:v for k,(path,v) in flat.items()}
    for name in ('width_mm','height_mm','dpi'):
        if name in c and (not isinstance(c[name],(int,float)) or not math.isfinite(c[name]) or c[name]<=0):
            raise ValueError(name)
    return c,flat,raw.get('case_id')

def inspect_pixels(im,obs):
    im.load()
    rgba=im.convert('RGBA')
    rgb=Image.alpha_composite(Image.new('RGBA',im.size,'white'),rgba).convert('RGB')
    diff=ImageChops.difference(rgb,Image.new('RGB',im.size,rgb.getpixel((0,0))))
    box=diff.getbbox()
    obs.update(rendered=True,nonblank=bool(box),ink_bbox_px=box,preview_pixels=im.size,
               edge_contact=bool(box and (min(box[:2])==0 or box[2]==im.width or box[3]==im.height)))

def pdf_extra(doc,page,obs):
    info=page.get_image_info()
    dpis=[min(72*r['width']/abs(r['bbox'][2]-r['bbox'][0]),72*r['height']/abs(r['bbox'][3]-r['bbox'][1])) for r in info
          if r['bbox'][2]>r['bbox'][0] and r['bbox'][3]>r['bbox'][1]]
    fonts=page.get_fonts()
    obs.update(pages=len(doc),type3_fonts=[f[3] for f in fonts if f[2]=='Type3'],
               min_image_dpi=min(dpis,default=None),image_dpi=dpis)
    spans=[s for b in page.get_text('dict')['blocks'] for line in b.get('lines',[]) for s in line['spans'] if s['text'].strip()]
    obs['replacement_glyphs']=sum(s['text'].count('\ufffd') for s in spans)
    obs['outside_page']=[s['text'] for s in spans if not (page.rect+(-1,-1,1,1)).contains(s['bbox'])]
    if any(0<x.get(k,1)<1 for x in page.get_drawings() for k in ('fill_opacity','stroke_opacity') if x.get(k) is not None):
        obs['transparent']=True
    if any(obj[1] for obj in page.get_images()):obs['transparent']=True

def eps_extra(raw,obs):
    text=raw.decode('latin1')
    text=text.replace('\r\n','\n')
    embedded=re.findall(r'%%BeginResource:\s*font\s+(\S+)',text)
    if '/sfnts' in text and 'definefont' in text:
        embedded.extend(re.findall(r'/FontName\s+/(\S+)\s+def',text))
    names=set(re.findall(r'/([^\s/]+)\s+[\d.]+\s+selectfont',text))
    widths=[float(v) for v in re.findall(r'^([\d.]+) setlinewidth',text,re.M) if float(v)>0]
    sizes=[float(v) for v in re.findall(r'/[^\s/]+\s+([\d.]+)\s+selectfont',text)]
    obs.update(fonts=sorted(names),font_family=sorted(names),fonts_embedded=bool(names) and names<=set(embedded),
               transparent=False,min_font_pt=min(sizes,default=None),min_linewidth_pt=min(widths,default=None),
               has_vector=bool(re.search(r'^[\d. -]+ (?:m|moveto)\s*$',text,re.M) and re.search(r'^stroke$',text,re.M)),
               bounding_box=re.search(r'^%%BoundingBox: (.*)$',text,re.M)[1].split())

def finish(out,dst,flat,obs,check,overflow,problems,case_id,config,script):
    obs.update(max_bytes=dst.stat().st_size,sha256=hashlib.sha256(dst.read_bytes()).hexdigest())
    if dst.suffix.lower() in ('.tiff','.tif'):
        with Image.open(dst) as im:inspect_pixels(im,obs)
    elif obs.get('rendered'):
        with Image.open(out/'preview.png') as im:inspect_pixels(im,obs)
    for key in ('rendered','nonblank'):
        if not obs.get(key):problems.append(key+' not verified')
    if obs.get('edge_contact'):problems.append('inspect page edge and verify full-bleed content')
    if overflow or obs.get('outside_page'):problems.append('text outside canvas')
    if obs.get('replacement_glyphs'):problems.append('replacement glyph')
    checks={}
    for k,(path,v) in flat.items():
        measured=obs.get(k)
        if k in ('max_size_mb','max_file_size_mb'):measured=obs['max_bytes']/1_000_000
        if k=='max_size_kb':measured=obs['max_bytes']/1000
        if k=='no_type3' and 'type3_fonts' in obs:measured=not obs['type3_fonts']
        try:ok=bool(check(k,v,measured))
        except (TypeError,ValueError):ok=False
        checks[path]=dict(required=v,measured=measured,**{'pass':ok})
    passed=not problems and all(x['pass'] for x in checks.values())
    report=dict(checks=checks,observations=obs,source_text_outside_canvas=overflow,issues=problems,all_pass=passed,
                inputs={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [config,script]})
    def save(name,data):
        (out/name).write_text(json.dumps(data,ensure_ascii=False,allow_nan=False,indent=2),encoding='utf8')
    save('preflight.json',report)
    case=Path('/input/case.json')
    if case_id is None and case.exists():case_id=json.loads(case.read_text(encoding='utf-8-sig')).get('case_id')
    save('result.json',dict(case_id=case_id,file_name=dst.name,preflight='preflight.json',all_pass=passed))
    print(json.dumps({'file':dst.name,'all_pass':passed,'issues':problems,'review':[k for k,x in checks.items() if not x['pass']]}))
