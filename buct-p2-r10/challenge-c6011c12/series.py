"""Expand a role map into SVG patches and verify unapproved content stays intact."""
import sys,json,subprocess,re,hashlib
from pathlib import Path
import xml.etree.ElementTree as ET
plan,out=map(Path,sys.argv[1:])
def unique(pairs):
    obj={}
    for k,v in pairs:
        if k in obj: raise ValueError('duplicate JSON key: '+k)
        obj[k]=v
    return obj

data=json.loads(plan.read_text(encoding='utf-8-sig'),object_pairs_hook=unique)
# Compare two independently transcribed inventories, not the output assembled from the patch.
if not data['panels'] or not data['roles']: raise ValueError('empty plan')
names=set()
for panel in data['panels']:
    name=Path(panel['file']).name.casefold()
    if name in names: raise ValueError('each panel needs a unique basename')
    names.add(name)
    if 'expected_roles' in panel and panel['roles']!=panel['expected_roles']:
        raise ValueError('approved object inventory mismatch: '+name)
    if not panel['roles']: raise ValueError('no objects: '+name)
    if not name.endswith('.svg'): raise ValueError('editable SVG input required')
out.mkdir(parents=True,exist_ok=False)
records=[]
for panel in data['panels']:
    src=plan.parent/panel['file']
    target=out/src.name
    base=ET.parse(src)
    sheets=[e.text or '' for e in base.iter() if e.tag.split('}')[-1]=='style']
    if any(re.search(r'!\s*important\b|@import\b',css,re.I) for css in sheets):
        raise ValueError('locked or external stylesheet; resolve explicitly before patching')
    patch={}
    for key,role in panel['roles'].items():
        rule=data['roles'][role]
        if not rule or not set(rule)<=set('fill stroke stroke-width font-family font-size font-weight'.split()):
            raise ValueError('only presentation attributes allowed')
        if any(isinstance(v,bool) or not isinstance(v,(str,int,float))
               or not str(v).strip() or re.search(r'[;{}!\\]|/\*|url\s*\(|[\r\n]',str(v),re.I)
               for v in rule.values()):
            raise ValueError('only literal presentation values are allowed')
        patch[key]={'attrs':rule,'inline_priority':bool(sheets)}
        if key in panel.get('confirmed_uses',{}):
            patch[key]['confirmed_uses']=panel['confirmed_uses'][key]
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
    records.append(dict(file=src.name,roles=panel['roles'],nodes=len(list(result.iter())),
        source_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),
        svg_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
        inventory_checked='expected_roles' in panel,stylesheet_present=bool(sheets),
        render_review_required=True))
(out/'mapping.json').write_text(json.dumps({'roles':data['roles'],'panels':records},ensure_ascii=False,indent=2),encoding='utf8')
