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
    from lxml import etree
    changes={}
    def inventory(pres):
        result={}
        for i,slide in enumerate(pres.slides,1):
            for obj in slide.shapes:
                result[f'{i}/{obj.shape_id}']=obj.element
            if slide.has_notes_slide:
                result[f'{i}/notes']=slide.notes_slide._element
        return result
    baseline=inventory(Presentation(src))
    for edit in plan['edits']:
        page=edit['page']
        if not 1<=page<=len(deck.slides): raise ValueError('unknown page')
        slide=deck.slides[page-1]
        if edit.get('target','shape')=='notes':
            if not slide.has_notes_slide or 'id' in edit or 'cell' in edit: raise ValueError('need existing notes without shape id')
            frame=slide.notes_slide.notes_text_frame
        else:
            if edit.get('target','shape')!='shape': raise ValueError('unknown edit target')
            shape,=[s for s in slide.shapes if s.shape_id==edit['id']]
            if 'cell' in edit:
                row,col=edit['cell']
                if not shape.has_table or min(row,col)<0: raise ValueError('invalid cell')
                cell=shape.table.cell(row,col)
                if cell.is_spanned: raise ValueError('use merge origin')
                frame=cell.text_frame
            else:
                frame=shape.text_frame
        before,after=edit['before'],edit['after']
        if isinstance(before,str):
            before,after=[before],[after]
        if not isinstance(before,list) or not isinstance(after,list) or not before or len(before)!=len(after):
            raise ValueError('need aligned run lists')
        if not all(isinstance(t,str) and t and t.replace('\u00a0',' ').replace('\u202f',' ').isprintable() for t in before+after):
            raise ValueError('use non-empty printable runs')
        hits=[]
        for number,para in enumerate(frame.paragraphs,1):
            if 'paragraph' in edit and edit['paragraph']!=number:continue
            runs=list(para.runs)
            for j in range(len(runs)-len(before)+1):
                seq=runs[j:j+len(before)]
                if [r.text for r in seq]==before:
                    if any(a._r.getnext() is not b._r for a,b in zip(seq,seq[1:])):
                        raise ValueError('cannot edit across breaks or fields')
                    hits.append(seq)
        if len(hits)!=1: raise ValueError('ambiguous or stale run')
        original=frame.text
        field_key=f"{page}/{edit.get('id','notes')}"
        for run in hits[0]:
            changes.setdefault(field_key,{})[run._r]='size_pt' in edit or changes.get(field_key,{}).get(run._r,False)
        for r,t in zip(hits[0],after): r.text=t
        if 'size_pt' in edit:
            from pptx.util import Pt
            size=edit['size_pt']
            floor=plan.get('min_pt')
            if (edit.get('target')=='notes' or not edit.get('reason','').strip() or
                    type(size) not in (int,float) or type(floor) not in (int,float) or not 1<=floor<=size<=400):
                raise ValueError('size change needs a reason and compliant min_pt')
            for run in hits[0]: run.font.size=Pt(size)
        log.append(dict(edit,original_text=original,verified_text=frame.text))
else:
    raise ValueError('mode')
if len(deck.slides)!=len(pages): raise ValueError('page count')
if dst.exists() or dst.with_suffix('.proof.json').exists(): raise FileExistsError(dst)
with dst.open('xb') as f:
    deck.save(f)
actual=Presentation(dst)
delta=[]
if plan['mode']=='edit':
    from copy import deepcopy
    live,stored=inventory(deck),inventory(actual)
    if baseline.keys()!=stored.keys():raise ValueError('object inventory changed')
    def fingerprint(obj):
        return hashlib.sha256(etree.tostring(obj,method='c14n',exclusive=True)).hexdigest()
    for key,before in baseline.items():
        expected=deepcopy(before)
        if key in changes:
            targets=expected.xpath('.//a:r')
            for index,run in enumerate(live[key].xpath('.//a:r')):
                if run not in changes[key]:continue
                targets[index].find('{*}t').text=run.find('{*}t').text
                if changes[key][run]:
                    targets[index].get_or_add_rPr().set('sz',run.find('{*}rPr').get('sz'))
        if fingerprint(expected)!=fingerprint(stored[key]):
            raise ValueError('unexpected object change '+key)
        if key in changes:
            delta.append(dict(object=key,runs=len(changes[key]),before=fingerprint(before),after=fingerprint(stored[key])))
from residual import remaining
alerts=remaining(actual,log,plan.get('reviewed_values',{})) if plan['mode']=='edit' else []
proof=[]
for i,(s,p) in enumerate(zip(actual.slides,pages),1):
    layout=s.slide_layout
    master=layout.slide_master
    theme=master.part.part_related_by(RT.THEME)
    body={line.strip() for shape in s.shapes if shape.has_text_frame for line in shape.text.splitlines()}
    notes=s.notes_slide.notes_text_frame.text if s.has_notes_slide else ''
    missing=[t for t in [p['claim'],*p.get('check',[])] if not t.strip() or t.strip() not in body]
    if plan['mode']=='edit':
        for alert in alerts:
            if alert['key'].startswith(str(i)+'/') and not alert['reason']:
                missing.append('review old value '+alert['key'])
        seen=set()
        for entry in (v for v in reversed(log) if v['page']==i):
            field=(entry.get('id'),tuple(entry.get('cell',[])))
            if field in seen: continue
            seen.add(field)
            if entry.get('target')=='notes':
                current=notes
            else:
                obj,=[obj for obj in s.shapes if obj.shape_id==entry['id']]
                current=obj.table.cell(*entry['cell']).text if 'cell' in entry else obj.text
            if current!=entry['verified_text']: missing.append('edited text')
    if not notes.strip(): missing.append('speaker notes')
    if 'notes' in p and notes!=p['notes']: missing.append('notes mismatch')
    if plan['mode']=='create':
        for idx,text in p['slots'].items():
            if s.placeholders[int(idx)].text!=text: missing.append('slot '+idx)
    proof.append(dict(page=i,source=p['source'],claim=p['claim'],seconds=p['seconds'],
                      layout=str(layout.part.partname),master=str(master.part.partname),
                      theme_sha256=hashlib.sha256(theme.blob).hexdigest(),missing=missing))
record=dict(pages=proof,edits=log,review_values=alerts,source_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),
            output_sha256=hashlib.sha256(dst.read_bytes()).hexdigest())
if plan['mode']=='edit':record.update(diff=delta,objects_checked=len(baseline))
dst.with_suffix('.proof.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf8')
if any(x['missing'] for x in proof):
    sys.exit('incomplete; inspect proof.json before delivery')

