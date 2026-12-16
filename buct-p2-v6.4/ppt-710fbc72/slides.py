"""Apply an evidence-backed plan to a PPTX, then verify the saved file."""
import hashlib,json,sys
from pathlib import Path
from pptx import Presentation
from pptx.enum.shapes import PP_PLACEHOLDER
from pptx.opc.constants import RELATIONSHIP_TYPE as RT

src,plan_path,dst=map(Path,sys.argv[1:])
plan=json.loads(plan_path.read_text(encoding='utf-8-sig'))
deck=Presentation(src)
pages=plan['pages']
if not pages or len(pages)!=plan['count'] or sum(x['seconds'] for x in pages)!=plan['seconds']:
    raise ValueError('check slide count and time')
if any(x['seconds']<=0 or not x['source'].strip() or not x['claim'].strip() for x in pages):
    raise ValueError('missing time, claim or source')
log=[]
if plan['mode']=='create':
    examples=list(deck.slides._sldIdLst)
    if examples:
        expected=plan.get('replace_example_titles')
        titles=[s.shapes.title.text if s.shapes.title is not None else '' for s in deck.slides]
        if expected!=titles or not all(titles):
            raise ValueError('confirm all template example titles or supply a slide-free template')
        if deck._element.xpath('.//*[local-name()="custShowLst" or local-name()="sectionLst"]'):
            raise ValueError('preserve custom shows and sections separately')
    for page_index,p in enumerate(pages,1):
        if p.get('layout')=='auto' or p.get('reserved_pt'):
            from layout import choose
            p['layout'],rejected=choose(deck,p)
            log.append(dict(page=page_index,selected=p['layout'],excluded=rejected))
        if min(p.get('master',0),p['layout'])<0:
            raise ValueError('negative template index')
        layout=deck.slide_masters[p.get('master',0)].slide_layouts[p['layout']]
        s=deck.slides.add_slide(layout)
        if 'roles' in p:
            titles=[obj for obj in s.placeholders if obj.placeholder_format.type in (PP_PLACEHOLDER.TITLE,PP_PLACEHOLDER.CENTER_TITLE)]
            bodies=[obj for obj in s.placeholders if obj.placeholder_format.type in (PP_PLACEHOLDER.BODY,PP_PLACEHOLDER.OBJECT)]
            subs=[obj for obj in s.placeholders if obj.placeholder_format.type==PP_PLACEHOLDER.SUBTITLE]
            mapping={}
            if len(titles)==1: mapping['title']=titles[0]
            if len(subs)==1: mapping['subtitle']=subs[0]
            if len(bodies)==1: mapping['body']=bodies[0]
            if len(bodies)==2:
                left,right=sorted(bodies,key=lambda obj:obj.left)
                overlap=min(left.top+left.height,right.top+right.height)-max(left.top,right.top)
                if min(left.width,right.width,overlap)>0 and left.left+left.width<=right.left:
                    mapping.update(left=left,right=right)
            roles=p['roles']
            if roles.get(p['claim'])!='title':
                raise ValueError('role mode requires claim as the title')
            if not roles or set(roles)!=set(p['slots'].values()) or len(roles)!=len(p['slots']):
                raise ValueError('role mapping must cover each unique text once')
            if set(roles.values())-set(mapping) or len(set(roles.values()))!=len(roles):
                raise ValueError('ambiguous or incompatible template roles')
            p['slots']={str(mapping[role].placeholder_format.idx):text for text,role in roles.items()}
            log.append(dict(page=page_index,layout_name=layout.name,roles=roles,slots=p['slots']))
        for idx,text in p['slots'].items():
            slot=s.placeholders[int(idx)]
            if not slot.has_text_frame or slot.placeholder_format.type==PP_PLACEHOLDER.PICTURE:
                raise ValueError('need a text slot')
            slot.text=text
        if 'reflow' in p:
            from pptx.util import Pt
            from pptx.enum.text import MSO_AUTO_SIZE
            if 'roles' not in p or not p.get('reason','').strip():
                raise ValueError('need role mapping and reflow reason')
            floor=plan.get('min_pt')
            for role,size in p['reflow'].items():
                if (role not in p['roles'].values() or type(size) not in (int,float)
                        or type(floor) not in (int,float) or not 1<=floor<=size<=400):
                    raise ValueError('unknown role or min_pt violation')
                frame=mapping[role].text_frame
                frame.auto_size=MSO_AUTO_SIZE.NONE
                frame.word_wrap=True
                for paragraph in frame.paragraphs:
                    paragraph.font.size=Pt(size)
                    for run in paragraph.runs: run.font.size=Pt(size)
                if p.get('bind_units') is True:
                    import re
                    idx=str(mapping[role].placeholder_format.idx)
                    for paragraph in frame.paragraphs:
                        for run in paragraph.runs:
                            run.text=re.sub(r'(?<=\d) (?=(?:[kmunμ]?g|[kmunμ]?m|mL|L|MPa|°C|mAh)(?![a-zA-Z]))','\u00a0',run.text)
                    p['slots'][idx]=frame.text
            log[-1].update(reflow=p['reflow'],reason=p['reason'])
        s.notes_slide.notes_text_frame.text=p['notes']
    # Append before detaching examples so slide part names remain unique.
    for entry in examples:
        deck.part.drop_rel(entry.rId)
        deck.slides._sldIdLst.remove(entry)
    if examples:
        log.append({'removed_template_examples':titles})
elif plan['mode']=='edit':
    for edit in plan['edits']:
        page=edit['page']
        if not 1<=page<=len(deck.slides): raise ValueError('unknown page')
        slide=deck.slides[page-1]
        shape,=[s for s in slide.shapes if s.shape_id==edit['id']]
        runs=[r for p in shape.text_frame.paragraphs for r in p.runs if r.text==edit['before']]
        if len(runs)!=1 or not edit['before']: raise ValueError('ambiguous or stale run')
        runs[0].text=edit['after']
        log.append(edit)
else:
    raise ValueError('mode')
if len(deck.slides)!=len(pages): raise ValueError('page count')
if dst.exists() or dst.with_suffix('.proof.json').exists(): raise FileExistsError(dst)
with dst.open('xb') as f:
    deck.save(f)
actual=Presentation(dst)
def layout_issues(slide):
    boxes=[]
    issues=[]
    for obj in slide.shapes:
        if not obj.has_text_frame or not obj.text.strip():
            continue
        label=f'{obj.name} (id={obj.shape_id})'
        x,y,w,h=obj.left,obj.top,obj.width,obj.height
        if None in (x,y,w,h) or min(w,h)<=0 or obj.rotation:
            issues.append('review unresolved or rotated text frame '+label)
            continue
        if x<0 or y<0 or x+w>actual.slide_width or y+h>actual.slide_height:
            issues.append('outside slide: '+label)
        for other,left,top,right,bottom in boxes:
            dx=min(right,x+w)-max(x,left)
            dy=min(bottom,y+h)-max(y,top)
            if dx>0 and dy>0:
                issues.append(f'overlap: {other} / {label} ({dx/12700:.3f} x {dy/12700:.3f} pt)')
        boxes.append((label,x,y,x+w,y+h))
    return issues

proof=[]
for i,(s,p) in enumerate(zip(actual.slides,pages),1):
    layout=s.slide_layout
    master=layout.slide_master
    theme=master.part.part_related_by(RT.THEME)
    body={line.strip() for shape in s.shapes if shape.has_text_frame for line in shape.text.splitlines()}
    notes=s.notes_slide.notes_text_frame.text if s.has_notes_slide else ''
    missing=[t for t in [p['claim'],*p.get('check',[])] if not t.strip() or t.strip() not in body]
    missing.extend(layout_issues(s))
    if not notes.strip(): missing.append('speaker notes')
    if 'notes' in p and notes!=p['notes']: missing.append('notes mismatch')
    if plan['mode']=='create':
        for idx,text in p['slots'].items():
            if s.placeholders[int(idx)].text!=text: missing.append('slot '+idx)
    proof.append(dict(page=i,source=p['source'],claim=p['claim'],seconds=p['seconds'],
                      layout=str(layout.part.partname),master=str(master.part.partname),
                      theme_sha256=hashlib.sha256(theme.blob).hexdigest(),missing=missing))
record=dict(pages=proof,edits=log,source_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),
            output_sha256=hashlib.sha256(dst.read_bytes()).hexdigest())
dst.with_suffix('.proof.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf8')
if any(x['missing'] for x in proof):
    sys.exit('incomplete; inspect proof.json before delivery')

