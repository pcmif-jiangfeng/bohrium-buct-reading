"""Apply an evidence-backed plan to a PPTX, then verify the saved file."""
import hashlib,json,sys
from pathlib import Path
from pptx import Presentation
from pptx.enum.shapes import PP_PLACEHOLDER
from pptx.opc.constants import RELATIONSHIP_TYPE as RT

def replace_segments(slide, edit):
    """Replace a complete paragraph split over explicitly approved runs."""
    group = slide
    for shape_id in [*edit.get('parents', []), edit['id']]:
        shape, = [s for s in group.shapes if s.shape_id == shape_id]
        group = shape
    before, after = edit['before'], edit['after']
    if not (isinstance(before, list) and before and isinstance(after, list)
            and len(before) == len(after) and all(isinstance(s, str) for s in before+after)):
        raise ValueError('provide both complete run lists of equal length')
    if any(c in s for s in after for c in '\r\n\v'):
        raise ValueError('no new paragraph or line breaks')
    matches = [p for p in shape.text_frame.paragraphs
               if [r.text for r in p.runs] == before and p.text == ''.join(before)]
    if len(matches) != 1:
        raise ValueError('ambiguous or stale paragraph')
    for run, old, new in zip(matches[0].runs, before, after):
        if old != new:
            run.text = new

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
    for p in pages:
        if min(p.get('master',0),p['layout'])<0:
            raise ValueError('negative template index')
        layout=deck.slide_masters[p.get('master',0)].slide_layouts[p['layout']]
        s=deck.slides.add_slide(layout)
        for idx,text in p['slots'].items():
            slot=s.placeholders[int(idx)]
            if not slot.has_text_frame or slot.placeholder_format.type==PP_PLACEHOLDER.PICTURE:
                raise ValueError('need a text slot')
            slot.text=text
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
        if isinstance(edit['before'],list):
            replace_segments(slide,edit)
            log.append(edit)
            continue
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
proof=[]
for i,(s,p) in enumerate(zip(actual.slides,pages),1):
    layout=s.slide_layout
    master=layout.slide_master
    theme=master.part.part_related_by(RT.THEME)
    body={line.strip() for shape in s.shapes if shape.has_text_frame for line in shape.text.splitlines()}
    notes=s.notes_slide.notes_text_frame.text if s.has_notes_slide else ''
    missing=[t for t in [p['claim'],*p.get('check',[])] if not t.strip() or t.strip() not in body]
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

