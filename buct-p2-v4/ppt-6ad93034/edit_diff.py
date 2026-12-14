"""Audit in-place run edits, including collateral mutations to notes and media."""
from pathlib import Path
from pptx import Presentation
from zipfile import ZipFile
from lxml import etree
import json,sys,hashlib
src,dst,plan,out=map(Path,sys.argv[1:])
a,b=Presentation(src),Presentation(dst)
changes=json.loads(plan.read_text(encoding='utf8'))['edits']
if len(a.slides)!=len(b.slides): raise ValueError('slide count')
for e in changes:
    if not 1<=e['page']<=len(a.slides): raise ValueError('page')
    shape,=[s for s in a.slides[e['page']-1].shapes if s.shape_id==e['id']]
    run,=[r for p in shape.text_frame.paragraphs for r in p.runs if r.text==e['before']]
    run.text=e['after']
def digest(x): return hashlib.sha256(etree.tostring(x,method='c14n')).hexdigest()
pages=[]
for i,(ref,got) in enumerate(zip(a.slides,b.slides),1):
    pages.append(dict(page=i,expected=digest(ref._element),actual=digest(got._element),
                      authorized=[e for e in changes if e['page']==i]))
def assets(p):
    with ZipFile(p) as z:
        return {n:hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist()
                if n.startswith(('ppt/media/','ppt/charts/','ppt/embeddings/','ppt/notesSlides/','ppt/slides/_rels/'))}
x,y=assets(src),assets(dst)
diff=sorted(k for k in x.keys()|y.keys() if x.get(k)!=y.get(k))
out.write_text(json.dumps(dict(pages=pages,changed_parts=diff),ensure_ascii=False,indent=2),encoding='utf8')
if diff or any(p['expected']!=p['actual'] for p in pages):
    sys.exit('review differences outside authorized runs')
