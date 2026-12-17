"""Inventory SVG text/style; apply exact ID-scoped edits to a new file."""
import xml.etree.ElementTree as ET
import sys,json
from pathlib import Path
ET.register_namespace('', 'http://www.w3.org/2000/svg')
ET.register_namespace('xlink','http://www.w3.org/1999/xlink')
tree=ET.parse(sys.argv[1])
byid={}
for e in tree.iter():
    key=e.get('id')
    if key:
        if key in byid:
            raise ValueError('duplicate id '+key)
        byid[key]=e
    if key or e.tag.split('}')[-1] in ('text','tspan','image','use'):
        print(json.dumps([e.tag,e.attrib,''.join(e.itertext())],ensure_ascii=False))
if len(sys.argv)==4:
    css=''.join((node.text or '') for node in tree.findall('.//{*}style'))
    locked='!important' in ''.join(css.lower().split())
    parents={child:parent for parent in tree.iter() for child in parent}
    references={}
    for node in tree.iter():
        if node.tag.split('}')[-1]=='use':
            target=node.get('href') or node.get('{http://www.w3.org/1999/xlink}href','')
            if target.startswith('#'):
                references.setdefault(target[1:],[]).append(node.get('id'))
    for key,patch in json.loads(Path(sys.argv[2]).read_text(encoding='utf8')).items():
        e=byid[key]
        ancestor=e
        while ancestor is not None:
            users=references.get(ancestor.get('id'),[])
            if users and (None in users or sorted(users)!=sorted(patch.get('confirmed_uses',[]))):
                raise ValueError('confirm every use id or clone the definition first: '+key)
            ancestor=parents.get(ancestor)
        if 'text' in patch:
            if len(e) or e.tag.split('}')[-1] not in ('text','tspan') or e.text!=patch['before']:
                raise ValueError('need exact leaf text '+key)
            e.text=patch['text']
        for k,v in patch.get('attrs',{}).items():
            if k not in ('fill','stroke','font-size','font-family','font-weight','stroke-width','x','y','text-anchor'):
                raise ValueError(k)
            inline=bool(css) and k not in ('x','y')
            if inline and locked:
                raise ValueError('review stylesheet priorities before editing '+key)
            if e.get('style') or inline:
                if any(c in str(v) for c in ';{}!') or '/*' in str(v):
                    raise ValueError('expected one CSS value for '+k)
                styles=e.get('style','').split(';') if e.get('style') else []
                found=False
                for i,item in enumerate(styles):
                    if item.partition(':')[0].strip().lower()==k:
                        found=True
                        if '!important' in ''.join(item.lower().split()):
                            raise ValueError('locked style '+k)
                        styles[i]=k+':'+str(v)
                if inline and not found:
                    styles.append(k+':'+str(v))
                e.set('style',';'.join(styles))
            e.set(k,str(v))
    with open(sys.argv[3],'xb') as out:
        tree.write(out,encoding='utf-8',xml_declaration=True)

