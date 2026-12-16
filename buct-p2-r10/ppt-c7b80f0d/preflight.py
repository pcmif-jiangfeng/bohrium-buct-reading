"""Source-aware citation preflight. Finding != claim verification."""
from pathlib import Path
from collections import defaultdict
import argparse, hashlib, json, re, unicodedata, sys
from pptx import Presentation

def clean(s):return re.sub(r'\s+',' ',unicodedata.normalize('NFKC',s or '')).strip()
DOI=re.compile(r'\b10\.\d{4,9}/[-._;()/:A-Z0-9]+',re.I)
OBJ=r'(?:fig(?:ure)?s?\.?|tables?|\b图|\b表)'
CAP=re.compile(r'^\s*(Figure|Fig\.|Table|[图表])\s*([A-Z]?\d+)([a-z])?\s*[.:：]\s*\S',re.I)
PAGE=re.compile(r'\b(?:physical\s+)?PDF\s+(?:pp?\.?|pages?)\s*(\d+(?:\s*(?:[-–—&,]|and)\s*\d+)*)',re.I)
MORE_PAGE=re.compile(r'(?:^|[;|])\s*(?:PDF\s+)?(?:pp?\.?|pages?)\s*(\d+(?:\s*(?:[-–—&,]|and)\s*\d+)*)',re.I)
TOKEN=re.compile(r'('+OBJ+r')\s*([A-Z]?\d+)(?:\s*\(?[a-z]\)?)?\b',re.I)

def key(obj,n):return ('table' if obj.lower().startswith('tab') or obj=='表' else 'figure')+' '+n.upper()
def enumerate_pages(txt):
    found=set()
    for piece in re.split(r'&|,|\band\b',txt):
        bounds=re.split(r'[–—-]',piece)
        if len(bounds)==2:
            a,b=map(int,bounds)
            found.update(range(a,min(b,a+200)+1))
        elif re.fullmatch(r'\s*\d+\s*',piece):
            found.add(int(piece))
    return found
def document(src):
    import pymupdf
    catalog=defaultdict(dict)
    with pymupdf.open(src) as d:
        text=[clean(p.get_text()) for p in d]
        for n,p in enumerate(d,1):
            for b in p.get_text('blocks'):
                if b[-1]!=0:continue
                rows=[clean(s) for s in b[4].splitlines() if clean(s)]
                for j,line in enumerate(rows):
                    # Only label at start of block OR standalone prefix immediately followed by text.
                    m=CAP.match(line)
                    if m and (j==0 or len(rows)<=3):
                        catalog[key(m[1],m[2])][n]=line[:220]
        first=set(x.rstrip('.,;)').lower() for x in DOI.findall(text[0] if text else ''))
        doi=next(iter(first)) if len(first)==1 else None
    return text,dict(catalog),doi

def run(draft,src):
    text,catalog,doi=document(src)
    p=Presentation(draft)
    findings=[];slides=[]
    def issue(i,level,code,loc,why,expected=None):
        findings.append(dict(slide=i,level=level,code=code,locator=loc,review=why,source=expected))
    for i,s in enumerate(p.slides,1):
        lines=[]
        def walk(shapes):
            for x in shapes:
                if x.has_text_frame:
                    lines.extend(clean(r) for r in x.text.splitlines() if r.strip())
                if hasattr(x,'shapes'):walk(x.shapes)
        walk(s.shapes)
        citations=[]
        for line in lines:
            reported=set()
            for m in PAGE.finditer(line):
                reported |= enumerate_pages(m[1])
            if not reported:continue
            for m in MORE_PAGE.finditer(line):reported |= enumerate_pages(m[1])
            if any(k<1 or k>len(text) for k in reported):
                issue(i,'high','page-out-of-range',line,f'source contains {len(text)} physical pages; check locator')
            seen=set()
            for m in TOKEN.finditer(line):
                k=key(m[1],m[2])
                if k in seen:continue
                seen.add(k)
                available=catalog.get(k,{})
                overlap=sorted(set(available)&reported)
                if overlap:
                    status='caption-located'
                elif available:
                    status='review-caption-page'
                    # Page ranges and author typesetting occasionally pair adjoining pages.
                    nearest=min(abs(a-b) for a in reported for b in available)
                    cited_mentions=any(any(key(x[1],x[2])==k for x in TOKEN.finditer(text[n-1])) for n in reported if 1<=n<=len(text))
                    if cited_mentions:
                        status='prose-pointer-caption-elsewhere'
                    else:issue(i,'medium' if nearest==1 else 'high','caption-page-mismatch',line,
                          f'{k} caption indexed on physical PDF pp. {", ".join(map(str,sorted(available)))}; check the stated page and any continued figure.',
                          [dict(page=j,caption=v) for j,v in available.items()])
                else:
                    status='not-indexed'
                citations.append(dict(anchor=k,reported=sorted(reported),caption_location=overlap,status=status))
        if doi and i==1:
            shown=[x.rstrip('.,;)').lower() for line in lines for x in DOI.findall(line)]
            if shown and doi not in shown:
                issue(i,'high','cover-doi-mismatch','; '.join(shown),'cover DOI differs from unique publisher DOI on PDF first page',doi)
        notes=s.notes_slide.notes_text_frame.text if s.has_notes_slide else ''
        seconds=None
        m=re.match(r'\s*(\d+)\s*(?:seconds|s|秒)\b',notes)
        if m:seconds=int(m[1])
        slides.append(dict(page=i,citations=citations,notes_present=bool(notes.strip()),leading_note_seconds=seconds))
    return dict(report_type='citation-preflight-no-semantic-verification',source=src.name,source_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),
      deck_sha256=hashlib.sha256(draft.read_bytes()).hexdigest(),physical_pdf_pages=len(text),cover_doi=doi,
      caption_index=catalog,slides=slides,findings=findings,
      limits=['Native PDF geometry/legibility are separate checks.', 'No finding does not certify factual claims.',
        'Only explicit PDF p./pp. locators associated with same-line figure/table tokens are checked. Notes/cell contents are not checked as locators.',
        'An unindexed caption is not a failure; inspect raster or multi-column source manually.',
        'Wrong page may still be a valid prose pointer; citation and illustration must be checked as indicated.'])

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('pptx',type=Path);ap.add_argument('paper',type=Path);ap.add_argument('--out',type=Path)
    a=ap.parse_args()
    v=run(a.pptx,a.paper)
    if a.out:
        with a.out.open('x',encoding='utf8') as f:json.dump(v,f,ensure_ascii=False,indent=2)
    else:print(json.dumps(v,ensure_ascii=True,indent=2))
if __name__=='__main__':main()

