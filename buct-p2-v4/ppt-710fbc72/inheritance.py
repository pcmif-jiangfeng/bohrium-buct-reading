"""Compare a saved presentation with its required template and layout plan."""
from pathlib import Path
from pptx import Presentation
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from lxml import etree
import sys,json,hashlib
src,dst,plan,out=map(Path,sys.argv[1:])
template,actual=Presentation(src),Presentation(dst)
pages=json.loads(plan.read_text(encoding='utf8'))['pages']
def digest(part):
    xml=etree.fromstring(part.blob)
    return hashlib.sha256(etree.tostring(xml,method='c14n')).hexdigest()
def chain(layout):
    master=layout.slide_master
    return dict(layout=digest(layout.part),master=digest(master.part),
                theme=digest(master.part.part_related_by(RT.THEME)))
def dims(p): return p.slide_width,p.slide_height
issues=[]
if dims(template)!=dims(actual): issues.append('canvas size')
if len(pages)!=len(actual.slides): issues.append('count')
log=[]
for n,(s,p) in enumerate(zip(actual.slides,pages),1):
    if min(p.get('master',0),p['layout'])<0: raise ValueError('negative index')
    target=template.slide_masters[p.get('master',0)].slide_layouts[p['layout']]
    ref,got=chain(target),chain(s.slide_layout)
    for key in ref:
        if ref[key]!=got[key]: issues.append([n,key])
    for idx in p['slots']:
        idx=int(idx)
        candidates=[x for x in target.placeholders if x.placeholder_format.idx==idx]
        try: slot=s.placeholders[idx]
        except KeyError:
            issues.append([n,idx,'missing']); continue
        if len(candidates)!=1 or slot.placeholder_format.type!=candidates[0].placeholder_format.type:
            issues.append([n,idx,'type']); continue
        for key in ['left','top','width','height']:
            a,b=getattr(candidates[0],key),getattr(slot,key)
            if a is None or b is None or abs(a-b)>12700:
                issues.append([n,idx,key,a,b])
    log.append(dict(page=n,expected=ref,actual=got))
out.write_text(json.dumps(dict(pages=log,issues=issues),indent=2),encoding='utf8')
if issues: sys.exit('template differences require review')
