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
if plan.get('auto_time'):
    if plan.get('mode')!='create' or any('seconds' in p for p in pages):
        raise ValueError('auto_time needs create mode without explicit page durations')
    from story import pacing
    pacing(pages,plan['seconds'])
if not pages or len(pages)!=plan['count'] or sum(x['seconds'] for x in pages)!=plan['seconds']:
    raise ValueError('check slide count and time')
if any(x['seconds']<=0 or not x['source'].strip() or not x['claim'].strip() for x in pages):
    raise ValueError('missing time, claim or source')
log=[]
references={}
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
        if min(p.get('master',0),p['layout'])<0:
            raise ValueError('negative template index')
        layout=deck.slide_masters[p.get('master',0)].slide_layouts[p['layout']]
        s=deck.slides.add_slide(layout)
        if 'reference' in p:
            import pymupdf
            from evidence import check_support
            ref=p['reference']
            pdf_path=plan_path.parent/ref['pdf']
            with pymupdf.open(pdf_path) as doc:
                references[page_index]=check_support(doc,ref,' '.join(p['slots'].values()))
                references[page_index]['pdf_sha256']=hashlib.sha256(pdf_path.read_bytes()).hexdigest()
        for idx,text in p['slots'].items():
            slot=s.placeholders[int(idx)]
            if not slot.has_text_frame or slot.placeholder_format.type==PP_PLACEHOLDER.PICTURE:
                raise ValueError('need a text slot')
            slot.text=text
        if 'figure' in p:
            import io,pymupdf
            from pptx.util import Pt
            item=p['figure']
            idx=int(item['slot'])
            slot=s.placeholders[idx]
            if str(idx) in p['slots'] or slot.placeholder_format.type not in (PP_PLACEHOLDER.OBJECT,PP_PLACEHOLDER.BODY):
                raise ValueError('reserve a separate content placeholder')
            path=plan_path.parent/item['pdf']
            with pymupdf.open(path) as doc:
                page=item['page']
                if type(page)!=int or not 1<=page<=len(doc):
                    raise ValueError('physical page outside document')
                sheet=doc[page-1]
                rect=pymupdf.Rect(item['rect'])
                if rect.is_empty or not sheet.rect.contains(rect) or sheet.rotation:
                    raise ValueError('verify unrotated PDF coordinates')
                from evidence import check_crop
                import os
                lang_dir=None
                if item.get('tessdata'):
                    lang_dir=str(plan_path.parent/item['tessdata'])
                    if os.name=='nt' and not lang_dir.isascii() and Path(lang_dir).drive==Path.cwd().drive:
                        lang_dir=os.path.relpath(lang_dir)
                verification=check_crop(sheet,rect,item,p['claim'],p['source'],lang_dir)
                if 'support' in item:
                    from evidence import check_support
                    visible=' '.join([*p['slots'].values(),item.get('reading','')])
                    check_support(doc,item['support'],visible)
                pix=sheet.get_pixmap(clip=rect,dpi=200,alpha=False)
                data=pix.tobytes('png')
                if 'detail' in item:
                    zoom=pymupdf.Rect(item['detail'])
                    if zoom.is_empty or not rect.contains(zoom) or item.get('reading'):
                        raise ValueError('detail must stay inside crop and use a free side column')
                    detail=sheet.get_pixmap(clip=zoom,dpi=300,alpha=False)
            h=slot.height-Pt(36)
            if h<Pt(80): raise ValueError('slot too short')
            overview=int(slot.width*.46) if 'detail' in item else slot.width
            scale=min(overview/pix.width,h/pix.height)
            w,ph=int(pix.width*scale),int(pix.height*scale)
            left=slot.left+(overview-w)//2
            if 'detail' in item:
                da=int(slot.width*.52)
                factor=min(da/detail.width,h/detail.height)
                dw,dh=int(detail.width*factor),int(detail.height*factor)
                if dw/zoom.width<=w/rect.width: raise ValueError('detail is not enlarged')
                blob=detail.tobytes('png')
                focus=s.shapes.add_picture(io.BytesIO(blob),slot.left+slot.width-(da+dw)//2,slot.top+(h-dh)//2,dw,dh)
                verification['detail']=dict(shape=focus.shape_id,rect=item['detail'],sha256=hashlib.sha256(blob).hexdigest(),magnification=dw*rect.width/(w*zoom.width))
            if item.get('reading'):
                if w>slot.width*.56 or not item['reading'].strip():
                    raise ValueError('use a wider slot or move interpretation to notes')
                left=slot.left+int((slot.width*.56-w)/2)
                note=s.shapes.add_textbox(slot.left+int(slot.width*.6),slot.top+int(h*.15),int(slot.width*.4),int(h*.8))
                note.text_frame.word_wrap=True
                note.text=item['reading']
                for para in note.text_frame.paragraphs:
                    para.font.size=Pt(21)
                    para.space_after=Pt(14)
            pic=s.shapes.add_picture(io.BytesIO(data),left,slot.top+(h-ph)//2,w,ph)
            box=s.shapes.add_textbox(slot.left,slot.top+h,slot.width,Pt(36))
            box.text=f"{p['source']} · p. {page}"
            if 'support' in verification:
                box.text+=f" · evidence p. {verification['support']['page']}"
            box.text_frame.paragraphs[0].font.size=Pt(14)
            log.append(dict(page=page_index,figure=pic.shape_id,pdf_page=page,rect=item['rect'],verification=verification,
                            sha256=hashlib.sha256(data).hexdigest(),source_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
        s.notes_slide.notes_text_frame.text=p['notes']
        if plan.get('light_story'):
            from story import style
            log.append(dict(style(pages,s,p,page_index),slide=page_index))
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
proof=[]
for i,(s,p) in enumerate(zip(actual.slides,pages),1):
    layout=s.slide_layout
    master=layout.slide_master
    theme=master.part.part_related_by(RT.THEME)
    body={line.strip() for shape in s.shapes if shape.has_text_frame for line in shape.text.splitlines()}
    notes=s.notes_slide.notes_text_frame.text if s.has_notes_slide else ''
    missing=[t for t in [p['claim'],*p.get('check',[])] if not t.strip() or t.strip() not in body]
    if plan['mode']=='create' and 'figure' in p:
        item=p['figure']
        ref=next(r for r in log if r.get('page')==i)
        if 'detail' in item:
            detail=ref['verification']['detail']
            if not any(obj.shape_id==detail['shape'] and obj.shape_type==13 and hashlib.sha256(obj.image.blob).hexdigest()==detail['sha256'] for obj in s.shapes):
                missing.append('detail')
        images=[obj for obj in s.shapes if obj.shape_id==ref['figure'] and obj.shape_type==13]
        if len(images)!=1 or hashlib.sha256(images[0].image.blob).hexdigest()!=ref['sha256']:
            missing.append('figure')
        citation=f"{p['source']} · p. {item['page']}"
        if 'support' in item: citation+=f" · evidence p. {item['support']['page']}"
        if citation not in body: missing.append('citation')
        if any(line.strip() not in body for line in item.get('reading','').splitlines() if line.strip()):
            missing.append('interpretation')
    if not notes.strip(): missing.append('speaker notes')
    if 'notes' in p and notes!=p['notes']: missing.append('notes mismatch')
    if plan['mode']=='create':
        for idx,text in p['slots'].items():
            if s.placeholders[int(idx)].text!=text: missing.append('slot '+idx)
    proof.append(dict(page=i,source=p['source'],claim=p['claim'],seconds=p['seconds'],
                      layout=str(layout.part.partname),master=str(master.part.partname),
                      theme_sha256=hashlib.sha256(theme.blob).hexdigest(),missing=missing))
record=dict(pages=proof,edits=log,references=references,source_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),
            output_sha256=hashlib.sha256(dst.read_bytes()).hexdigest())
dst.with_suffix('.proof.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf8')
if any(x['missing'] for x in proof):
    sys.exit('incomplete; inspect proof.json before delivery')

