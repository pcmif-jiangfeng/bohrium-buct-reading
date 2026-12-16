"""Reversible changes to a draft: optional chart corrections plus scoped text and notes."""
import os,io,sys,json,copy,hashlib,posixpath,re
from pathlib import Path
from decimal import Decimal
from zipfile import ZipFile
from lxml import etree as X
from pptx import Presentation

def require(ok,reason):
    if not ok: raise ValueError(reason)
def unpack(blob):
    with ZipFile(io.BytesIO(blob)) as z:
        require(len(set(z.namelist()))==len(z.namelist()),'duplicate package part')
        return {n:z.read(n) for n in z.namelist()}
def pack(blob,data):
    buf=io.BytesIO()
    with ZipFile(io.BytesIO(blob)) as src,ZipFile(buf,'w') as z:
        for item in src.infolist():z.writestr(copy.copy(item),data[item.filename])
    return buf.getvalue()
def load(b):
    return X.fromstring(b,X.XMLParser(resolve_entities=False,no_network=True))
def dump(root):
    return X.tostring(root,encoding='UTF-8',xml_declaration=True,standalone=True)
def one(items, target='binding'):
    items=list(items)
    require(len(items)==1,f'{target}: expected exactly one match, got {len(items)}; inspect and narrow the target')
    return items[0]
def rel(data,part,rid):
    folder,name=posixpath.split(part)
    root=load(data[posixpath.join(folder,'_rels',name+'.rels')])
    edge=one(x for x in root if x.get('Id')==rid)
    require(edge.get('TargetMode')!='External','linked object')
    return posixpath.normpath(posixpath.join(folder,edge.get('Target'))).lstrip('/')
def number(x):
    x=Decimal(str(x))
    require(x.is_finite(),'invalid numeric value')
    return x
def rid(node):
    return node.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')
def named_key(edit,chart,wb,wbroot):
    # Bind by label, not by list order. Cache points may be sparse or reordered.
    if not ({'series','category'} & edit.keys()):
        return (edit['sheet'],edit['cell'])
    def address(ref,idx):
        formula=ref.findtext('{*}f') or ''
        m=re.fullmatch(r"(.+)!\$?([A-Z]+)\$?(\d+)(?::\$?\2\$?(\d+))?",formula)
        require(m,'named selection needs a direct vertical reference: '+formula)
        name,col,start,end=m.groups()
        require(0<=idx<=int(end or start)-int(start),'label index outside reference')
        if name.startswith("'") and name.endswith("'"):name=name[1:-1].replace("''","'")
        return name,col+str(int(start)+idx)
    sheets={}
    strings=None
    def label(ref,idx):
        nonlocal strings
        sheet,addr=address(ref,idx)
        entry=one(x for x in wbroot.findall('.//{*}sheet') if x.get('name')==sheet)
        if sheet not in sheets:
            xml=load(wb[rel(wb,'xl/workbook.xml',rid(entry))])
            cells=xml.findall('.//{*}c')
            sheets[sheet]={x.get('r'):x for x in cells}
            require(len(sheets[sheet])==len(cells),'duplicate source cell')
        cell=sheets[sheet][addr]
        kind=cell.get('t')
        require(kind in ('s','inlineStr','str'),'need literal text labels')
        if kind=='s':
            if strings is None:strings=load(wb['xl/sharedStrings.xml']).findall('{*}si')
            i=int(cell.findtext('{*}v'))
            require(0<=i<len(strings),'invalid shared string')
            cell=strings[i]
        if kind=='str':return cell.findtext('{*}v')
        return ''.join(x.text or '' for x in cell.findall('.//{*}t'))
    def points(ser,tag):
        ref=one(ser.findall('{*}'+tag+'/{*}strRef'),tag+' string reference')
        by_index={}
        for pt in ref.findall('{*}strCache/{*}pt'):
            idx=int(pt.get('idx'))
            require(idx not in by_index,'duplicate label index')
            by_index[idx]=pt.findtext('{*}v')
        cells=ref.findtext('{*}f').rsplit('!',1)[-1].split(':')
        lo,hi=cells[0],cells[-1]
        span=int(re.search(r'\d+$',hi).group())-int(re.search(r'\d+$',lo).group())+1
        require(len(by_index)==span and all(0<=i<span for i in by_index),'incomplete label cache')
        return ref,by_index
    series,category=edit['series'],edit['category']
    require(isinstance(series,str) and series.strip() and isinstance(category,str) and category.strip(),'need both series and category labels')
    candidates=[]
    for ser in chart.findall('.//{*}ser'):
        ref,names=points(ser,'tx')
        require(len(names)==1 and label(ref,0)==names[0],'stale series label')
        if names[0]==series:candidates.append(ser)
    selected=one(candidates,'series '+series)
    ref,cats=points(selected,'cat')
    idx=one((i for i,v in cats.items() if v==category),'category '+category)
    require(all(label(ref,i)==value for i,value in cats.items()),'stale category label')
    vals=one(selected.findall('{*}val/{*}numRef'),'categorical data')
    one((pt for pt in vals.findall('{*}numCache/{*}pt') if int(pt.get('idx'))==idx),'selected value')
    key=address(vals,idx)
    if 'sheet' in edit or 'cell' in edit:
        require(key==(edit.get('sheet'),edit.get('cell')),'labels and address disagree')
    return key

def patch(root,site,old,new):
    sid=site['id']
    require(isinstance(old,str) and isinstance(new,str) and old.strip() and old!=new,'need a nonempty old string and a different replacement')
    require(not any(c in old+new for c in '\r\n\t\v'),'one line per edit')
    node=one(s for s in root.iter() if X.QName(s).localname in ('sp','graphicFrame','cxnSp') and
             any(n.get('id')==str(sid) for n in s.findall('./*/{*}cNvPr')))
    if 'row_key' in site or 'column_key' in site:
        rows=one(node.findall('.//{*}tbl'),'table').findall('{*}tr')
        cells=[r.findall('{*}tc') for r in rows]
        require(cells and cells[0] and all(len(row)==len(cells[0]) for row in cells),'irregular table')
        require(not any({'hMerge','vMerge','rowSpan','gridSpan'} & set(tc.attrib) for row in cells for tc in row),'merged table needs review')
        def label(tc):return '\n'.join(''.join(t.text or '' for t in p.findall('{*}r/{*}t')) for p in tc.findall('.//{*}p'))
        ri=one((i for i,row in enumerate(cells) if i and label(row[0])==site['row_key']),'row key')
        ci=one((i for i,tc in enumerate(cells[0]) if i and label(tc)==site['column_key']),'column key')
        node=cells[ri][ci]
    groups=list(node.findall('.//{*}p'))
    found=[]
    for group in groups:
        if group.find('{*}br') is not None or group.find('{*}fld') is not None:continue
        runs=group.findall('{*}r/{*}t')
        text=''.join(x.text or '' for x in runs)
        for m in re.finditer('(?='+re.escape(old)+')',text):
            i=m.start()
            # A correction of 48 must not touch 148, 0.48, 48.6, or -48.
            if old[0].isdigit() and i and text[i-1] in '0123456789.+-−':continue
            if old[0].isdigit() and re.search(r'\d,$',text[:i]):continue
            if old[-1].isdigit() and re.match(r'\d|[.,]\d|[eE][+-]?\d',text[i+len(old):]):continue
            found.append((runs,i))
    runs,i=one(found,f'shape {sid}, old text {old!r}')
    # Keep unchanged labels, units, superscripts and hyperlinks in their original runs.
    common=os.path.commonprefix([old,new])
    i+=len(common)
    old,new=old[len(common):],new[len(common):]
    tail=len(os.path.commonprefix([old[::-1],new[::-1]]))
    if tail:old,new=old[:-tail],new[:-tail]
    if not old:
        pos=0
        for t in runs:
            v=t.text or ''
            if pos<=i<=pos+len(v):
                t.text=v[:i-pos]+new+v[i-pos:]
                return
            pos+=len(v)
        raise ValueError('insertion boundary')
    end=i+len(old)
    pos=0
    for t in runs:
        v=t.text or ''
        if pos<end and pos+len(v)>i:
            t.text=v[:max(0,i-pos)]+(new if pos<=i else '')+v[max(0,end-pos):]
        pos+=len(v)
def main(src,plan,dst):
    raw=src.read_bytes()
    data=unpack(raw)
    cfg=json.loads(plan.read_text('utf-8-sig'))
    require(cfg['reason'].strip() and cfg['source'].strip() and (cfg.get('changes') or cfg.get('edits')),'need rationale, evidence and edits')
    require(not (set(cfg)-{'reason','source','page','id','changes','edits'}),'unknown plan field')
    require(dst.suffix.lower()=='.pptx','use a fresh pptx output')
    prs=Presentation(io.BytesIO(raw))
    slides=[str(s.part.partname).lstrip('/') for s in prs.slides]
    def at(page):
        require(1<=page<=len(slides),'slide index')
        return slides[page-1]
    seen=set()
    sites=[]
    def apply(site,old,new):
        require(not (set(site)-{'page','id','notes','row_key','column_key','format','before','after'}),'unknown text site field')
        require(type(site.get('notes',False))==bool,'notes must be true or false')
        part=at(site['page'])
        if site.get('notes'):
            notes=prs.slides[site['page']-1]
            require(notes.has_notes_slide,'no notes')
            part=str(notes.notes_slide.part.partname).lstrip('/')
        root=load(data[part])
        patch(root,site,old,new)
        data[part]=dump(root)
        sites.append(dict(page=site['page'],part=part,id=site['id'],before=old,after=new))
    if cfg.get('changes'):
        page=at(cfg['page'])
        frame=one(f for f in load(data[page]).findall('.//{*}graphicFrame')
                  if f.find('./*/{*}cNvPr').get('id')==str(cfg['id']))
        chart=rel(data,page,rid(one(frame.findall('.//{*}chart'))))
        c=load(data[chart])
        book=rel(data,chart,rid(one(c.findall('{*}externalData'))))
        require(book.endswith('.xlsx'),'embedded xlsx required')
        require(sum(rid(n)==rid(one(frame.findall('.//{*}chart'))) for n in load(data[page]).findall('.//{*}chart'))==1,'shared chart shape')
        for k,blob in data.items():
            if not k.endswith('.rels') or '/_rels/' not in k:continue
            part=k.replace('/_rels/','/')[:-5]
            for edge in load(blob):
                if edge.get('TargetMode')=='External':continue
                target=rel(data,part,edge.get('Id'))
                if target in (book,chart):require((target,part) in [(book,chart),(chart,page)],'shared object')
        wb=unpack(data[book])
        wbroot=load(wb['xl/workbook.xml'])
        sheets={}
        refs={}
        for s in c.findall('.//{*}ser'):
            for tag in ('val','yVal','xVal'):
                ref=s.find('{*}'+tag+'/{*}numRef')
                if ref is None:continue
                formula=ref.findtext('{*}f')
                m=re.fullmatch(r"(.+)!\$?([A-Z]+)\$?(\d+)(?::\$?\2\$?(\d+))?",formula)
                require(m,'need vertical direct reference: '+formula)
                sheet,col,start,last=m.groups()
                sheet=sheet.strip("'").replace("''","'")
                target=one(x for x in wbroot.findall('.//{*}sheet') if x.get('name')==sheet)
                path=rel(wb,'xl/workbook.xml',rid(target))
                if path not in sheets:sheets[path]=load(wb[path])
                for point in ref.findall('{*}numCache/{*}pt'):
                    row=int(start)+int(point.get('idx'))
                    require(row<=int(last or start),'point outside reference')
                    cell=col+str(row)
                    refs.setdefault((sheet,cell),[]).append((path,point.find('{*}v')))
        require(not c.findall('.//{*}dLbl'),'custom point labels require native editing and label audit')
        require(not wbroot.findall('.//{*}definedName'),'named dependencies require native recalculation and review')
        for edit in cfg['changes']:
            require(not (set(edit)-{'sheet','cell','series','category','before','after','sites'}),'unknown chart change field')
            key=named_key(edit,c,wb,wbroot)
            if 'category' in edit:require(len(refs.get(key,[]))==1,'shared numeric binding')
            require(key not in seen and key in refs,'duplicate or unbound cell')
            seen.add(key)
            path=refs[key][0][0]
            cell=one(x for x in sheets[path].findall('.//{*}c') if x.get('r')==key[1])
            require(cell.get('t','n')=='n' and cell.find('{*}f') is None,'not literal numeric')
            before,after=number(edit['before']),number(edit['after'])
            require(Decimal(str(float(after)))==after and len(after.normalize().as_tuple().digits)<=15,'not an Excel-safe value')
            require(before!=after,'no change')
            for v in [cell.find('{*}v')]+[v for _,v in refs[key]]:
                require(number(v.text)==before,'stale cell or cache')
                v.text=str(after)
            for site in edit.get('sites',[]):
                template=site.get('format','{}')
                require(template.count('{}')==1,'need one {}')
                old,new=[template.replace('{}',str(edit[k])) for k in ('before','after')]
                apply(site,old,new)
        require(not any(load(content).find('.//{*}f') is not None
                        for path,content in wb.items() if re.fullmatch(r'xl/worksheets/[^/]+\.xml',path)),
                'formula dependencies require native recalculation and review')
        for path,root in sheets.items():
            if any(path==refs[k][0][0] for k in seen):wb[path]=dump(root)
        data[book]=pack(data[book],wb)
        data[chart]=dump(c)
    for site in cfg.get('edits',[]):
        apply(site,site['before'],site['after'])
    out=pack(raw,data)
    require(unpack(out)==data and (not cfg.get('changes') or unpack(unpack(out)[book])==wb),'roundtrip')
    require(len(Presentation(io.BytesIO(out)).slides)==len(slides),'open failure')
    original=unpack(raw)
    changed=[k for k,v in original.items() if v!=data[k]]
    pages=[]
    for i,p in enumerate(slides,1):
        parts={p}|{t['part'] for t in sites if t['page']==i}
        if cfg.get('changes') and i==cfg['page']:parts.update([book,chart])
        pages.append(dict(page=i,slide=p,changed=sorted(parts.intersection(changed)),slide_sha256=hashlib.sha256(data[p]).hexdigest()))
    require(set(changed)=={k for p in pages for k in p['changed']},'unexpected package change')
    audit=dst.with_suffix('.diff.json')
    require(not audit.exists() and not dst.exists(),'use fresh paths')
    log=dict(plan=cfg,changed=changed,pages=pages,sites=sites,source_sha256=hashlib.sha256(raw).hexdigest(),
             sha256=hashlib.sha256(out).hexdigest(),bindings=[list(k) for k in sorted(seen)])
    with dst.open('xb') as f:f.write(out)
    audit.write_text(json.dumps(log,indent=2,ensure_ascii=False),'utf8')
if __name__=='__main__':main(*map(Path,sys.argv[1:]))

