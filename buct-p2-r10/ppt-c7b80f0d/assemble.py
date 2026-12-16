"""One-pass editable academic deck from reviewed evidence cards. No inference."""
import argparse, hashlib, io, json, re, shutil, subprocess, tempfile
from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN

def need(ok,why):
    if not ok:raise ValueError(why)
def norm(s):return re.sub(r'\s+',' ',s.strip())
def color(s):return RGBColor.from_string(s)
def add(s,text,x,y,w,h,size,fill='182E3D',bold=False,align=None):
    f=s.shapes.add_textbox(*map(Inches,(x,y,w,h))).text_frame
    f.clear();f.word_wrap=True
    f.margin_left=f.margin_right=Inches(.02)
    f.margin_top=f.margin_bottom=Inches(.01)
    q=f.paragraphs[0]
    q.text=text
    q.font.size=Pt(size);q.font.name='Arial'
    q.font.color.rgb=color(fill);q.font.bold=bold
    if align:q.alignment=align
    return f
def page(doc,n):
    need(type(n) is int and 1<=n<=len(doc),f'invalid physical page: {n}')
    return doc[n-1]
def render(out):
    pdf=out.with_suffix('.pdf')
    if pdf.exists():return 'existing preview not overwritten'
    lo=shutil.which('soffice') or shutil.which('libreoffice')
    try:
        if lo:
            with tempfile.TemporaryDirectory() as cfg:
                subprocess.run([lo,'-env:UserInstallation='+Path(cfg).as_uri(),'--headless','--convert-to','pdf','--outdir',str(out.parent),str(out)],check=True,timeout=150,capture_output=True)
        else:
            from win32com.client import Dispatch
            app=Dispatch('PowerPoint.Application')
            d=app.Presentations.Open(str(out),True,False,False)
            try:d.SaveAs(str(pdf),32)
            finally:d.Close()
        return 'rendered_unreviewed' if pdf.exists() and pdf.stat().st_size>0 else 'missing PDF'
    except Exception as e:return f'unavailable: {e}'
def build(source,spec,out,want_pdf):
    import pymupdf as fitz
    from PIL import Image
    report=out.with_suffix('.evidence.json')
    need(out.suffix.lower()=='.pptx' and not out.exists() and not report.exists(),'use a fresh PPTX')
    spec_path=spec
    spec=json.loads(spec.read_text('utf-8-sig'))
    plans=spec['slides']
    need(type(spec['count']) is int and type(spec['seconds']) is int and len(plans)==spec['count'] and plans,'slide count mismatch')
    need(all(type(v['seconds']) is int and v['seconds']>0 for v in plans) and sum(v['seconds'] for v in plans)==spec['seconds'],'seconds mismatch')
    p=Presentation();p.slide_width=Inches(13.3333333);p.slide_height=Inches(7.5)
    audit=[]
    with fitz.open(source) as doc:
        for i,v in enumerate(plans,1):
            title=v['title'].strip(); role=v['role'].strip(); notes=v['notes'].strip(); points=v['points']
            need(1<=len(title)<=85 and 1<=len(role)<=34 and bool(notes) and isinstance(points,list) and 1<=len(points)<=4,'need short title, role, 1–4 points and notes')
            need(v['evidence'],'need source evidence per page')
            citations=[]
            for anchor in v['evidence']:
                quote=norm(anchor['quote'])
                origin=page(doc,anchor['page'])
                need(len(quote)>=8 and quote in norm(origin.get_text()),f'slide {i} exact quote not on page {anchor["page"]}')
                citations.append(f'{anchor["page"]}')
            figure=v.get('figure'); left=v.get('layout','figure-left')
            need(left in ('figure-left','figure-right','text'),'invalid layout name')
            if not figure:left='text'
            need(not figure or left!='text','a figure requires figure-left/right')
            textcap=118 if figure else 170
            need(all(isinstance(x,str) and 1<=len(x)<=textcap and '\n' not in x for x in points),f'slide {i} body too long for requested layout')
            s=p.slides.add_slide(p.slide_layouts[6]);s.background.fill.solid()
            s.background.fill.fore_color.rgb=color('F8FBFC')
            add(s,role.upper(),.62,.32,11.8,.35,13,'007C80',True)
            add(s,title,.60,.77,12.1,1.23,34,'102C3A',True)
            evidence={'page':i,'claim':title,'seconds':v['seconds'],'layout':left,'source':v['evidence']}
            if figure:
                origin=page(doc,figure['page'])
                box=fitz.Rect(figure['rect'])
                name=figure['anchor']
                need(figure.get('approved') is True and not box.is_empty and origin.rect.contains(box),'need reviewed in-page crop')
                need(bool(re.search(r'(?:fig(?:ure)?\.?|table|[图表])\s*[A-Z]?\d',name,re.I)) and norm(name).casefold() in norm(origin.get_text()).casefold(),'figure anchor not found')
                blob=origin.get_pixmap(matrix=fitz.Matrix(2,2),clip=box,alpha=False).tobytes('png')
                with Image.open(io.BytesIO(blob)) as im:
                    need(min(im.size)>=40 and im.convert('L').getextrema()[1]-im.convert('L').getextrema()[0]>=25,'blank or tiny crop')
                    ratio=min(7.0/im.width,4.05/im.height)
                    w,h=im.width*ratio,im.height*ratio
                x=.62 if left=='figure-left' else 5.70
                s.shapes.add_picture(io.BytesIO(blob),Inches(x+(7-w)/2),Inches(2.05+(4.05-h)/2),Inches(w),Inches(h))
                caption=f'{name} · PDF p.{figure["page"]}'
                if figure.get('caption'):caption+=' · '+figure['caption']
                need(len(caption)<=115,'move long caption explanation into notes')
                add(s,caption,x,6.17,7.0,.45,12,'385264',False,PP_ALIGN.CENTER)
                citations.append(str(figure['page']))
                bx,bw=(8.02,4.67) if left=='figure-left' else (.64,4.72)
                evidence['figure']=dict(figure,crop_sha256=hashlib.sha256(blob).hexdigest())
            else:bx,bw=.80,11.75
            for j,point in enumerate(points):
                add(s,point,bx,2.08+j*(4.40/len(points)),bw,4.25/len(points),21 if figure else 24,
                    '182E3D',False)
            add(s,'PDF pp. '+', '.join(dict.fromkeys(citations)),.64,6.93,11,.30,12,'385264')
            add(s,f'{i:02d} / {len(plans):02d}',11.30,6.93,1.39,.30,12,'007C80',True,PP_ALIGN.RIGHT)
            s.notes_slide.notes_text_frame.text=f'{v["seconds"]} seconds\n\n{notes}\n\nPDF pp. '+', '.join(dict.fromkeys(citations))
            audit.append(evidence)
    with out.open('xb') as f:p.save(f)
    actual=Presentation(out)
    need(len(actual.slides)==len(plans) and all(s.has_notes_slide for s in actual.slides),'cannot reopen deck/notes')
    preview=render(out) if want_pdf else 'not requested'
    with report.open('x',encoding='utf8') as f:
        json.dump(dict(status='requires_semantic_and_visual_review',preview=preview,source=source.name,
                       sha256=hashlib.sha256(source.read_bytes()).hexdigest(),deck_sha256=hashlib.sha256(out.read_bytes()).hexdigest(),
                       cards_sha256=hashlib.sha256(spec_path.read_bytes()).hexdigest(),slides=audit),f,ensure_ascii=False,indent=2)
    print(f'Created {len(plans)} editable slides; {preview}')
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('paper',type=Path);ap.add_argument('cards',type=Path);ap.add_argument('output',type=Path)
    ap.add_argument('--preview',action='store_true')
    a=ap.parse_args();build(a.paper.resolve(),a.cards.resolve(),a.output.resolve(),a.preview)

