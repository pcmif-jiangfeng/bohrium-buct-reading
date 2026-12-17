"""Expand a role map into SVG patches and verify unapproved content stays intact."""
import sys,json,subprocess
from pathlib import Path
import xml.etree.ElementTree as ET
plan,out=map(Path,sys.argv[1:])
data=json.loads(plan.read_text(encoding='utf8'))
out.mkdir(parents=True,exist_ok=False)
records=[]
for panel in data['panels']:
    src=plan.parent/panel['file']
    target=out/src.name
    base=ET.parse(src)
    patch={}
    for key,role in panel['roles'].items():
        rule=data['roles'][role]
        if not rule or not set(rule)<=set('fill stroke stroke-width font-family font-size font-weight'.split()):
            raise ValueError('only presentation attributes allowed')
        patch[key]={'attrs':rule}
    config=out/(src.name+'.patch.json')
    config.write_text(json.dumps(patch),encoding='utf8')
    subprocess.run([sys.executable,'-X','utf8',str(Path(__file__).with_name('audit.py')),src,config,target],
                   stdout=subprocess.DEVNULL,check=True)
    result=ET.parse(target)
    for a,b in zip(base.iter(),result.iter(),strict=True):
        key=a.get('id')
        attrs=patch.get(key,{}).get('attrs',{})
        if (a.tag,a.text,a.tail)!=(b.tag,b.text,b.tail): raise ValueError('node changed')
        def protected(node):
            return [s for s in node.get('style','').split(';') if s.strip() and s.partition(':')[0].strip().lower() not in attrs]
        if protected(a)!=protected(b): raise ValueError('unapproved style change')
        for name in set(a.attrib)|set(b.attrib):
            if name not in attrs and name!='style' and a.get(name)!=b.get(name):
                raise ValueError('structure or asset changed')
        if any(b.get(k)!=str(v) for k,v in attrs.items()): raise ValueError('style mismatch')
    records.append(dict(file=src.name,roles=panel['roles'],nodes=len(list(result.iter()))))
(out/'mapping.json').write_text(json.dumps({'roles':data['roles'],'panels':records},ensure_ascii=False,indent=2),encoding='utf8')
