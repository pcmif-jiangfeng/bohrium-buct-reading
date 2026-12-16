"""Place one reviewed data subset as a native editable PowerPoint table."""
import argparse, hashlib, io, json, re
from pathlib import Path
from zipfile import ZipFile
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

def need(ok,msg):
    if not ok:raise ValueError(msg)
def norm(s):return re.sub(r'\s+',' ',s.strip())
def digest(x):return hashlib.sha256(x).hexdigest()
def apply(draft,paper,config,out):
    import pymupdf
    from preflight import document
    from assemble import add
    s=json.loads(config.read_text('utf-8-sig'))
    audit=out.with_suffix('.table.json')
    need(out.suffix.lower()=='.pptx' and not out.exists() and not audit.exists(),'choose a fresh PPTX')
    p=Presentation(draft)
    ix=s['slide']
    need(type(ix) is int and 1<=ix<=len(p.slides),'slide out of range')
    x,y,w,h=s['box']
    need(min(x,y)>=0 and w>=3 and h>=1.45 and Inches(x+w)<=p.slide_width and Inches(y+h)<=p.slide_height,
         'editable table box outside slide or too small')
    target=p.slides[ix-1]
    old=None
    if 'replace' in s:
        selector=s['replace']
        selected=[obj for obj in target.shapes if obj.shape_id==selector['id'] and obj.has_text_frame]
        need(len(selected)==1 and selected[0].text==selector['before'],'stale replace target')
        old=selected[0]
    for obj in target.shapes:
        if old is not None and old.shape_id==obj.shape_id:continue
        if Inches(x)<obj.left+obj.width and Inches(x+w)>obj.left and Inches(y)<obj.top+obj.height and Inches(y+h)>obj.top:
            raise ValueError(f'box overlaps shape {obj.shape_id} ({obj.name})')
    source_p=s['source_page']
    label=s['label']
    need(bool(re.fullmatch(r'Table\s+[A-Z]?\d+',label,re.I)),'source label must be exact Table number')
    _,catalog,_=document(paper)
    need(source_p in catalog.get(label.lower(),{}) or source_p in catalog.get('table '+label.split()[-1].upper(),{}),
         'could not confirm source table caption on stated physical page')
    rows=s['rows']
    need(isinstance(rows,list) and 2<=len(rows)<=10,'use 1 header and 1–9 data rows')
    n=len(rows[0])
    need(2<=n<=6 and all(len(r)==n and all(isinstance(v,str) and v.strip() and '\n' not in v and len(v)<=56 for v in r) for r in rows),
         'require 2–6 columns of compact verified text; no blanks or merged cells')
    quotes=s['evidence']
    need(quotes and all(isinstance(q,str) and len(norm(q))>=4 for q in quotes),'include copied table-source snippets')
    with pymupdf.open(paper) as doc:
        text=norm(doc[source_p-1].get_text())
        need(all(norm(q) in text for q in quotes),'a copied snippet is missing from source')
    ratios=s.get('widths',[1]*n)
    need(len(ratios)==n and all(isinstance(v,(int,float)) and v>0 for v in ratios),'columns must have positive weights')
    widths=[w*v/sum(ratios) for v in ratios]
    need(min(widths)>=.55,'column too narrow')
    need(bool(s.get('approved')),'confirm cell values, headers, signs and units before placing')
    size=15 if h>=3 else 12
    cap=.32
    need((h-cap)/len(rows)>=.26,'too many rows for legibility')
    for r in rows:
        need(all(len(c)<=max(8,int(width*72/(.42*size))) for c,width in zip(r,widths)),'value too long for one line; widen a column or shorten an approved heading')
    if old is not None:old._element.getparent().remove(old._element)
    table=target.shapes.add_table(len(rows),n,Inches(x),Inches(y),Inches(w),Inches(h-cap))
    t=table.table
    for j,width in enumerate(widths):t.columns[j].width=Inches(width)
    for i,r in enumerate(rows):
        for j,v in enumerate(r):
            c=t.cell(i,j)
            c.fill.solid();c.fill.fore_color.rgb=RGBColor.from_string('123441' if i==0 else ('E8F3F4' if i%2 else 'F6FBFC'))
            c.margin_left=c.margin_right=Inches(.05)
            c.margin_top=c.margin_bottom=Inches(.02)
            c.vertical_anchor=MSO_ANCHOR.MIDDLE
            c.text=v
            q=c.text_frame.paragraphs[0]
            q.font.name='Arial';q.font.size=Pt(size);q.font.bold=(i==0)
            q.font.color.rgb=RGBColor.from_string('FFFFFF' if i==0 else '172F40')
            if i and j and re.match(r'^[+−-]?(?:\d|[≈~]\d)',v):q.alignment=PP_ALIGN.RIGHT
    caption=f'{label} (selected rows/columns) · PDF p.{source_p}'
    if s.get('caption'):caption+=' · '+s['caption']
    need(len(caption)<=112,'source caption too long; put interpretation in notes')
    add(target,caption,x,y+h-cap,w,cap,11,'385264')
    buf=io.BytesIO();p.save(buf);data=buf.getvalue()
    opened=Presentation(io.BytesIO(data))
    actual=[q for q in opened.slides[ix-1].shapes if q.shape_id==table.shape_id and q.has_table]
    need(len(actual)==1 and [[q.text for q in r.cells] for r in actual[0].table.rows]==rows,'native table did not roundtrip')
    with ZipFile(draft) as before, ZipFile(io.BytesIO(data)) as after:
        part=str(target.part.partname).lstrip('/')
        need(all(n in after.namelist() and (n==part or before.read(n)==after.read(n))
                 for n in before.namelist() if re.fullmatch(r'ppt/(slides/slide|notesSlides/notesSlide)\d+\.xml',n)),
             'unrelated slide or note bytes changed')
    with out.open('xb') as f:f.write(data)
    with audit.open('x',encoding='utf8') as f:
        json.dump(dict(slide=ix,shape_id=table.shape_id,caption=caption,rows=rows,source_sha256=digest(paper.read_bytes()),
                       input_sha256=digest(draft.read_bytes()),output_sha256=digest(data),evidence=quotes,
                       status='editable_roundtrip_not_a_semantic_verification'),f,ensure_ascii=False,indent=2)
if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('draft',type=Path);a.add_argument('paper',type=Path)
    a.add_argument('config',type=Path);a.add_argument('output',type=Path)
    o=a.parse_args();apply(o.draft,o.paper,o.config,o.output)

