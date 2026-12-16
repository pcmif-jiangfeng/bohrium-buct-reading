"""One entrypoint for text-layer academic PDFs. First draft, not automatic peer review."""
import argparse, hashlib, json, re, shutil, subprocess, sys, tempfile
from pathlib import Path
from collections import Counter
import outline

SECTION=(
 ('intro',r'introduction|background|objectives?|研究背景|引言|研究目的'),
 ('methods',r'method(?:s|ology)?|experimental (?:test |set[- ]?up|procedure|design|apparatus)|fabrication|numerical (?:methods?|model)|材料与方法|研究方法|实验方法'),
 ('result',r'results?(?: and discussion)?|findings|experimental data|实验结果|结果'),
 ('discussion',r'discussion|讨论'),
 ('limit',r'limitations?|uncertainty analysis|uncertainties|局限|不确定性'),
 ('close',r'conclusions?|总结|结论'),
 ('skip',r'references|nomenclature|author contributions|funding|acknowledg|data availability|conflicts|参考文献'))
LABELS=dict(intro='Introduction',methods='Methods',result='Results',discussion='Discussion',limit='Limitations',close='Conclusions',skip='References')
CAP=re.compile(r'^(?:fig(?:ure)?\.?|table|图|表)\s*[A-Z]?\d+',re.I)

def engine(src):
    try:
        import pymupdf
    except ImportError:
        if not shutil.which('pdftotext'):
            raise ValueError('Need local PyMuPDF or pdftotext. OCR with configured MinerU when available; verify headings and page mapping.')
        raw=subprocess.run(['pdftotext','-enc','UTF-8',str(src),'-'],check=True,capture_output=True).stdout.decode('utf8')
        return 'pdftotext',[[v for v in re.split(r'\n\s*\n',p) if v.strip()] for p in raw.rstrip('\f').split('\f')]
    with pymupdf.open(src) as d:
        if d.needs_pass:raise ValueError('encrypted PDF requires approved readable source')
        pages=[]
        for p in d:
            blocks=[]
            for x0,y0,x1,y1,t,_,kind in p.get_text('blocks',sort=True):
                if kind or y1<=40 or y0>=p.rect.height-32:continue
                blocks.append(t)
            pages.append(blocks)
        return 'PyMuPDF',pages

def normalized(pages):
    """Preserve a physical-page marker and the whole source sentence; no paraphrase."""
    freqs=Counter(t.strip() for page in pages for t in page if len(t.strip())<130)
    role='skip'
    sections=[]
    marks=[]
    for pn,blocks in enumerate(pages,1):
        lines=[]
        for block in blocks:
            if freqs[block.strip()]>max(2,len(pages)//2):continue
            raw=[re.sub(r'\s+',' ',v).strip() for v in block.splitlines() if v.strip()]
            if not raw:continue
            walk=raw[0]
            if re.match(r'^(?:author contributions|funding|acknowledg(?:e)?ments|data availability|conflicts of interest|institutional review board|informed consent|nomenclature|references)\s*[:.]?',walk,re.I):
                role='skip'
                lines.extend(('', 'References', ''))
                continue
            numbered=re.match(r'^(\d+(?:\.\d+)*\.?)\s+([^\d]+.*)$',walk)
            h=numbered.group(2) if numbered else walk
            match=(next((k for k,pat in SECTION if (re.search if numbered else re.fullmatch)(pat,h,re.I)),None)
                   if len(h)<100 and (numbered or (len(raw)==1 and not h.endswith('.'))) else None)
            # Subsection headings cannot silently change a true result section.
            if numbered and numbered.group(1).rstrip('.').count('.') and role in ('result','discussion','close'):
                match='limit' if match=='limit' else None
                if not match:continue
            if match:
                role=match
                lines.extend(('',LABELS[match],''))
                marks.append(dict(page=pn,heading=h,role=match))
                raw=raw[1:]
            if not raw:continue
            if re.fullmatch(r'\d+\s+(?:of|/)\s+\d+',raw[0]):continue
            para=' '.join(raw).replace('\u00ad','')
            para=re.sub(r'(?<=[A-Za-z])- (?=[a-z])','',para)
            para=re.sub(r'[\u2022\uf0b7]', '\n\n', para)
            # Avoid table-like text fragments, equation panels and figure legend blocks.
            if not CAP.match(para) and len(raw)>3 and sum(len(x)<20 for x in raw)/len(raw)>.7:continue
            if para.strip():lines.extend([para,''])
        sections.append(('\n'.join(lines),pn))
    return sections,marks

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('paper',type=Path)
    ap.add_argument('output',type=Path,help='fresh editable .pptx')
    ap.add_argument('--template',type=Path,help='approved slide-free PPTX, otherwise editable standard layout')
    ap.add_argument('--slides',type=int,default=7)
    ap.add_argument('--seconds',type=int,default=240)
    ap.add_argument('--preview',action='store_true',help='export with local LibreOffice or native PowerPoint; no network')
    args=ap.parse_args()
    source=args.paper.resolve()
    output=args.output.resolve()
    if output.suffix.lower()!='.pptx' or not output.parent.is_dir() or output.exists():ap.error('need fresh .pptx in existing output folder')
    mode,raw=engine(source)
    pages,marks=normalized(raw)
    # First-page author summary is allowed for objective, but never used as a substitute result.
    merged=' '.join(' '.join(block.split()) for block in raw[0]) if raw else ''
    abstract=re.search(r'\bAbstract\s*:?\s+(.*?)(?=\bKeywords\s*:|\b1\.\s*Introduction)',merged,re.I)
    if abstract and pages:
        first=re.sub(r'(?<=[A-Za-z])- (?=[a-z])','',abstract.group(1))
        candidates=re.split(r'(?<=[.!?])\s+(?=[A-Z])',first)
        objectives=[q for q in candidates if re.search(
            r'\b(?:this (?:study|work|article|paper|research)|authors of this study|we (?:report|present|investigated|tested|examined))\b',q,re.I)
            and len(q)<200]
        if objectives:
            text,num=pages[0]
            pages[0]=('Introduction\n\n'+'\n\n'.join(objectives)+'\n\nReferences\n\n'+text,num)
    # Let the existing builder see physical page labels; no intermediate manuscript for user to prepare.
    orig=outline.read
    outline.read=lambda p:((f'p.{n}',content) for content,n in pages) if p==source else orig(p)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        if args.template is None:
            from pptx import Presentation
            from pptx.util import Inches
            tpl=Path(tmp)/'editable.pptx'
            blank=Presentation()
            blank.save(tpl)
        else:tpl=args.template.resolve()
        try:
            outline.build(source,tpl,output,args.slides,args.seconds)
        except ValueError as exc:
            partial=output.with_suffix('.partial.json')
            with partial.open('x',encoding='utf8') as f:
                json.dump(dict(status='partial',reason=str(exc),section_map=marks,
                               evidence=outline.extract(source),adapter=mode),f,ensure_ascii=False,indent=2)
            raise
    preview='not_requested'
    if args.preview:
        pdf=output.with_suffix('.pdf')
        try:
            if pdf.exists():raise FileExistsError(pdf)
            lo=shutil.which('soffice') or shutil.which('libreoffice')
            if lo:
                with tempfile.TemporaryDirectory() as cfg:
                    subprocess.run([lo,'-env:UserInstallation='+Path(cfg).as_uri(),'--headless','--convert-to','pdf','--outdir',str(output.parent),str(output)],check=True,timeout=120,capture_output=True)
            else:
                from win32com.client import Dispatch
                app=Dispatch('PowerPoint.Application')
                doc=app.Presentations.Open(str(output),True,False,False)
                try:doc.SaveAs(str(pdf),32)
                finally:doc.Close()
            if not pdf.exists() or not pdf.stat().st_size:raise ValueError('PDF missing')
            preview='rendered_unreviewed'
        except Exception as exc:preview='unavailable: '+str(exc)
    proof=output.with_suffix('.source.json')
    report=dict(status='draft_requires_source_and_render_review',source=source.name,sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                adapter=mode,preview=preview,physical_pages=len(raw),blank_pages=[i+1 for i,b in enumerate(raw) if not b],
                section_map=marks,review=['Verify every quoted sentence against the PDF, including both neighboring claims and abstract vs results.',
                'Figure/table crops are not automatically attached. Add approved figure, check units, axes and attribution.',
                'Render natively, check notes, narrative and claims before exposing result.'])
    with proof.open('x',encoding='utf8') as f:json.dump(report,f,ensure_ascii=False,indent=2)
if __name__=='__main__':main()

