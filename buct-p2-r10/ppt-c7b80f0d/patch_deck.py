"""Edit only reviewed slides in a new copy. Embed only explicitly reviewed PDF crops."""
import argparse, hashlib, io, json, re, sys
from pathlib import Path
from zipfile import ZipFile
from pptx import Presentation
from pptx.util import Inches
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import PP_PLACEHOLDER as PH

def need(ok,msg):
    if not ok:raise ValueError(msg)
def norm(s):return re.sub(r'\s+',' ',s.strip())
def sha(b):return hashlib.sha256(b).hexdigest()
def byid(slide,key):
    items=[s for s in slide.shapes if s.shape_id==key]
    need(len(items)==1,'shape ID missing or ambiguous: '+str(key))
    return items[0]
def inspect(p):
    result=[]
    for i,slide in enumerate(p.slides,1):
        notes=slide.notes_slide.notes_text_frame.text if slide.has_notes_slide else ''
        result.append(dict(page=i,notes=notes,shapes=[dict(id=s.shape_id,name=s.name,
          text=s.text if s.has_text_frame else None,rect=[round(v/914400,3) for v in (s.left,s.top,s.width,s.height)]) for s in slide.shapes]))
    return result
def replace(shape,item):
    need(shape.has_text_frame,'not editable text')
    need(shape.text==item['before'],f'stale text for shape {shape.shape_id}; inspect again')
    tf=shape.text_frame
    old=[p for p in tf.paragraphs]
    sample=old[0].runs[0] if old[0].runs else None
    props=sample._r.find('{*}rPr') if sample else None
    tf.clear()
    from copy import deepcopy
    for i,line in enumerate(item['after'].split('\n')):
        p=tf.paragraphs[0] if i==0 else tf.add_paragraph()
        r=p.add_run()
        if props is not None:r._r.append(deepcopy(props))
        r.text=line
def physical(doc,number):
    need(type(number) is int and 1<=number<=len(doc),'source physical page out of range')
    return doc[number-1]
def figure(slide,spec,doc,ppt):
    import pymupdf as f
    from PIL import Image
    s=byid(slide,spec['id'])
    need(s.is_placeholder and s.placeholder_format.type in (PH.BODY,PH.OBJECT) and s.has_text_frame,
         'figure must replace an existing body/content placeholder, not cover arbitrary objects')
    need(s.text==spec['before'],'stale figure slot text')
    l,t,w,h=[int(v) for v in (s.left,s.top,s.width,s.height)]
    need(l>=0 and t>=0 and w>Inches(1) and h>Inches(1) and l+w<=ppt.slide_width and t+h<=ppt.slide_height,'no safe figure slot')
    for obj in slide.shapes:
        if obj.shape_id==s.shape_id:continue
        if l<obj.left+obj.width and l+w>obj.left and t<obj.top+obj.height and t+h>obj.top:
            raise ValueError('figure slot overlaps '+obj.name)
    p=physical(doc,spec['page'])
    rect=f.Rect(spec['rect'])
    need(not rect.is_empty and p.rect.contains(rect),'figure crop beyond page')
    anchor=spec['anchor']
    need(bool(re.search(r'(?:fig(?:ure)?\.?|table|[图表])\s*[A-Z]?\d',anchor,re.I)), 'explicit figure/table anchor required')
    need(norm(anchor).casefold() in norm(p.get_text()).casefold(),'figure/table anchor not found on cited physical page')
    need(spec.get('approved') is True,'confirm axes, legend, scope and crop before embedding')
    png=p.get_pixmap(matrix=f.Matrix(2,2),clip=rect,alpha=False).tobytes('png')
    with Image.open(io.BytesIO(png)) as check:
        x,y=check.size
        need(min(x,y)>=40 and check.convert('L').getextrema()[1]-check.convert('L').getextrema()[0]>=25,'empty or tiny crop')
    pad=int(Inches(.08)); cap=int(Inches(.48))
    gain=min((w-2*pad)/x,(h-cap-pad)/y)
    pw,ph=int(x*gain),int(y*gain)
    s._element.getparent().remove(s._element)
    cb=slide.shapes.add_picture(io.BytesIO(png),l+(w-pw)//2,t+(h-cap-ph)//2,width=pw,height=ph)
    caption=f"{anchor} · PDF p.{spec['page']}" + (' · '+spec['caption'] if spec.get('caption') else '')
    need(len(caption)<=125,'caption too long; put qualifiers in notes')
    tb=slide.shapes.add_textbox(l,t+h-cap,w,cap)
    tb.text_frame.word_wrap=True
    q=tb.text_frame.paragraphs[0]
    q.alignment=PP_ALIGN.CENTER
    q.text=caption
    q.font.size=Inches(.18)
    return dict(photo_id=cb.shape_id,caption_id=tb.shape_id,page=spec['page'],anchor=anchor,rect=spec['rect'],crop_sha256=sha(png))
def parts(raw):
    with ZipFile(io.BytesIO(raw)) as z:return {n:z.read(n) for n in z.namelist()}
def expand_cards(p,draft,spec):
    proof=draft.with_suffix('.proof.json')
    need(proof.exists(),'cards need the paired proof produced by paper_deck.py; use strict edits for custom drafts')
    record=json.loads(proof.read_text('utf8'))
    need(record['output_sha256']==sha(draft.read_bytes()),'draft does not match companion proof')
    edits=[]
    used=set()
    for card in spec['cards']:
        no=card['page']
        need(type(no) is int and 1<=no<=len(p.slides) and no not in used,'duplicate or out-of-range slide')
        used.add(no)
        slide=p.slides[no-1]
        title=slide.shapes.title
        bodies=[s for s in slide.placeholders if s.placeholder_format.type in (PH.BODY,PH.OBJECT)]
        need(title is not None and len(bodies)==1,'cards need one title and one body slot per target')
        body=bodies[0]
        edit=dict(page=no,reason=card.get('reason','reviewed page evidence'),evidence=card['evidence'],text=[])
        for s,k in ((title,'title'),(body,'body')):
            if k in card:edit['text'].append(dict(id=s.shape_id,before=s.text,after=card[k]))
        if 'notes' in card:
            seconds=record['pages'][no-1]['seconds']
            edit['notes']=dict(before=slide.notes_slide.notes_text_frame.text,after=f'{seconds} seconds\n\n'+card['notes'])
        if 'figure' in card:
            need('body' not in card,'a figure and replacement text cannot both occupy the body slot')
            edit['figure']=dict(card['figure'],id=body.shape_id,before=body.text)
        edits.append(edit)
    return edits

def change(input,paper,plan,output):
    import pymupdf
    need(not output.exists() and not output.with_suffix('.patch.json').exists(),'choose fresh output name')
    raw=input.read_bytes();source=paper.read_bytes()
    p=Presentation(io.BytesIO(raw))
    spec=json.loads(plan.read_text('utf-8-sig'))
    need(spec['input_sha256']==sha(raw) and spec['source_sha256']==sha(source),'source or draft bytes changed')
    if 'cards' in spec:spec['slides']=expand_cards(p,input,spec)
    touched=set();audit=[]
    with pymupdf.open(stream=source,filetype='pdf') as doc:
        for e in spec['slides']:
            i=e['page']
            need(type(i) is int and 1<=i<=len(p.slides) and i not in touched,'duplicate/out-of-range slide')
            slide=p.slides[i-1];touched.add(i)
            need(e['reason'].strip() and isinstance(e['evidence'],list) and e['evidence'],'record reason and exact supporting quote/page')
            for ref in e['evidence']:
                v=norm(ref['quote'])
                need(len(v)>=8 and v in norm(physical(doc,ref['page']).get_text()),'exact supporting quote missing from cited page')
            ids=set()
            for op in e.get('text',[]):
                need(op['id'] not in ids,'repeated shape')
                ids.add(op['id'])
                replace(byid(slide,op['id']),op)
            report=dict(page=i,reason=e['reason'],evidence=e['evidence'],text=e.get('text',[]),
                        part=str(slide.part.partname).lstrip('/'))
            if 'figure' in e:
                need(e['figure']['id'] not in ids,'edit body or replace with crop, not both')
                report['figure']=figure(slide,e['figure'],doc,p)
            if 'notes' in e:
                notes=e['notes']
                nf=slide.notes_slide.notes_text_frame
                need(nf.text==notes['before'],'stale speaker notes')
                need(notes['after'].strip(),'empty speaker notes')
                nf.text=notes['after']
                report['notes_part']=str(slide.notes_slide.part.partname).lstrip('/')
            audit.append(report)
    need(touched,'empty patch')
    buf=io.BytesIO();p.save(buf);new=buf.getvalue()
    reopened=Presentation(io.BytesIO(new))
    need(len(reopened.slides)==len(p.slides),'page count changed')
    for i,(a,b) in enumerate(zip(inspect(Presentation(io.BytesIO(raw))),inspect(reopened)),1):
        if i not in touched:need(a==b,'an unrelated slide changed')
    before,after=parts(raw),parts(new)
    edits=[n for n in before if before[n]!=after.get(n)]
    permitted={r['part'] for r in audit}|{r['notes_part'] for r in audit if 'notes_part' in r}
    for n in edits:
        if re.fullmatch(r'ppt/(slides/slide|notesSlides/notesSlide)\d+.xml',n):
            need(n in permitted,'untargeted slide or notes part altered: '+n)
    with output.open('xb') as f:f.write(new)
    report=dict(input_sha256=sha(raw),source_sha256=sha(source),output_sha256=sha(new),
        changed_parts=edits,slides=audit,status='patched_requires_visual_and_semantic_review')
    with output.with_suffix('.patch.json').open('x',encoding='utf8') as f:json.dump(report,f,ensure_ascii=False,indent=2)
def run():
    p=argparse.ArgumentParser()
    p.add_argument('draft',type=Path);p.add_argument('paper',type=Path,nargs='?')
    p.add_argument('plan',type=Path,nargs='?');p.add_argument('output',type=Path,nargs='?')
    p.add_argument('--inspect',action='store_true')
    a=p.parse_args()
    if a.inspect:
        print(json.dumps(dict(input_sha256=sha(a.draft.read_bytes()),source_sha256=sha(a.paper.read_bytes()) if a.paper else None,
                              slides=inspect(Presentation(a.draft))),ensure_ascii=True,indent=2))
    elif not all([a.paper,a.plan,a.output]):p.error('need draft, source PDF, plan JSON, fresh PPTX')
    else:change(a.draft,a.paper,a.plan,a.output)
if __name__=='__main__':run()

