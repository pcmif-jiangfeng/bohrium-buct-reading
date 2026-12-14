"""Check page-specific evidence against PDF blocks and a saved slide deck."""
from pathlib import Path
import sys,json,hashlib,re
from pptx import Presentation
try:
    import pymupdf as pdf
except ImportError:
    import fitz as pdf
paper,deck,plan,out=map(Path,sys.argv[1:])
slides=Presentation(deck).slides
pages=json.loads(plan.read_text(encoding='utf8'))['pages']
if len(pages)!=len(slides): raise ValueError('page count')
def clean(text): return ' '.join(text.split())
def has(text,fragment):
    term=clean(fragment)
    if not term: return False
    start=r'(?<![0-9.,+−-])' if term[0].isdigit() else ''
    end=r'(?![0-9]|[.,][0-9])' if term[-1].isdigit() else (r'(?![a-zA-Z0-9/⁻²³])' if term[-1].isascii() and term[-1].isalpha() else '')
    return bool(re.search(start+re.escape(term)+end,clean(text)))
records=[]
with pdf.open(paper) as document:
    for n,(p,s) in enumerate(zip(pages,slides),1):
        visible=[clean(line) for sh in s.shapes if sh.has_text_frame for line in sh.text.splitlines()]
        if not p.get('evidence'): raise ValueError(f'no evidence on slide {n}')
        for evidence in p['evidence']:
            page=evidence['page']
            if not 1<=page<=len(document): raise ValueError('invalid physical page')
            blocks=[b for b in document[page-1].get_text('blocks') if b[6]==0]
            matches=[b for b in blocks if has(b[4],evidence['quote'])]
            unique=len(matches)==1 and clean(matches[0][4]).count(clean(evidence['quote']))==1
            tokens=evidence.get('locked',[])
            mismatch=[v for v in tokens if not has(evidence['quote'],v) or not any(has(t,v) for t in visible)]
            records.append(dict(slide=n,claim=p['claim'],source=evidence,matched_boxes=[b[:4] for b in matches],
                discrepancies=mismatch,verified_text=unique and not mismatch and clean(p['claim']) in visible))
out.write_text(json.dumps(dict(paper_sha256=hashlib.sha256(paper.read_bytes()).hexdigest(),checks=records),
                          ensure_ascii=False,indent=2),encoding='utf8')
if not records or not all(r['verified_text'] for r in records):
    sys.exit('review page, wording, numbers or ambiguous source blocks')
