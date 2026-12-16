"""Retain slide parts and native objects. Rebind them to a compatible target master."""
import hashlib
import argparse
import json
from copy import deepcopy
from pathlib import Path
from pptx import Presentation
from pptx.enum.shapes import PP_PLACEHOLDER as PH
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.opc.packuri import PackURI
from pptx.oxml.ns import qn

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def bind(slide, layout, old_size, size):
    old = slide.slide_layout
    if slide._element.xpath('./p:cSld/p:bg|./p:clrMapOvr/a:overrideClrMapping') or slide._element.get('showMasterSp') in ('false','0'):
        raise ValueError('review explicit background, color map or hidden master')
    mapping = {}
    for shape in list(slide.placeholders):
        kind = shape.placeholder_format.type
        src = sorted((o for o in old.placeholders if o.placeholder_format.type==kind),key=lambda o:o.left)
        dst = sorted((o for o in layout.placeholders if o.placeholder_format.type==kind),key=lambda o:o.left)
        if len(src)!=len(dst) or len(src)>2 or (len(src)==2 and (src[0].left==src[1].left or dst[0].left==dst[1].left)):
            raise ValueError('ambiguous or incompatible slots: '+shape.name)
        idx = shape.placeholder_format.idx
        if idx in mapping:
            raise ValueError('duplicate source slot')
        pos = [o.placeholder_format.idx for o in src].index(idx)
        mapping[idx] = dst[pos].placeholder_format.idx
    if len(set(mapping.values()))!=len(mapping):
        raise ValueError('duplicate target slot')
    scale = min(a/b for a,b in zip(size,old_size))
    dx,dy = [(a-b*scale)/2 for a,b in zip(size,old_size)]
    records = []
    title = slide.shapes.title
    for o in slide.shapes:
        record = dict(id=o.shape_id,name=o.name)
        if o.has_chart and o.chart.has_legend:
            legend=o.chart._chartSpace.xpath('./c:chart/c:legend')[0]
            if not legend.xpath('./c:overlay') and not legend.xpath('./c:layout/c:manualLayout'):
                o.chart.legend.include_in_layout=False
                record['legend']='explicit non-overlay'
        if o.is_placeholder:
            idx=o.placeholder_format.idx
            record.update(old_idx=idx,new_idx=mapping[idx])
            o._element.xpath('./*/p:nvPr/p:ph')[0].set('idx',str(mapping[idx]))
            if o._element.xpath('./p:spPr/a:xfrm|./p:xfrm'):
                raise ValueError('review explicitly positioned placeholder '+o.name)
        elif old_size!=size:
            if o.rotation or None in (o.left,o.top,o.width,o.height):
                raise ValueError('review rotated or unresolved object '+o.name)
            record['before']=[o.left,o.top,o.width,o.height]
            # Letterboxing the whole page moves a running header into the title.
            if title is not None and o.has_text_frame and o.top+o.height<=title.top:
                header=layout.placeholders.get(mapping[title.placeholder_format.idx])
                if o.height>header.top:raise ValueError('no room above target title')
                o.left=round(o.left*size[0]/old_size[0])
                o.top=min(o.top,header.top-o.height)
                o.width=round(o.width*size[0]/old_size[0])
                record['after']=[o.left,o.top,o.width,o.height]
                records.append(record)
                continue
            o.left,o.top=round(dx+o.left*scale),round(dy+o.top*scale)
            o.width,o.height=round(o.width*scale),round(o.height*scale)
            if o.has_table:
                for cell in o.table.columns:cell.width=round(cell.width*scale)
                for row in o.table.rows:row.height=round(row.height*scale)
            record['after']=[o.left,o.top,o.width,o.height]
        records.append(record)
    for rel in list(slide.part.rels.values()):
        if rel.reltype==RT.SLIDE_LAYOUT:
            slide.part.rels.pop(rel.rId)
    slide.part.relate_to(layout.part,RT.SLIDE_LAYOUT)
    return dict(from_layout=old.name,layout=layout.name,objects=records)

def fit_native(slide,requested=None,fit_slot=True):
    """Permit captions and links outside the chart band; never move those objects."""
    free=[o for o in slide.shapes if not o.is_placeholder and (o.has_chart or o.has_table)]
    if len(free)!=1:
        return
    slots=[o for o in slide.placeholders if o.placeholder_format.type in (PH.OBJECT,PH.BODY)]
    obj=free[0]
    ignored={obj.shape_id}
    if requested and not slots:
        page_width,page_height,fraction=requested
        w=round(page_width*fraction)
        x,y,h=(page_width-w)//2,0,page_height
    elif fit_slot and len(slots)==1 and slots[0].has_text_frame and not slots[0].text.strip():
        slot=slots[0]
        ignored.add(slot.shape_id)
        x,y,w,h=slot.left,slot.top,slot.width,slot.height
    else:
        return
    if None in (x,y,w,h) or min(x,y)<0 or min(w,h)<=0 or obj.rotation:
        return
    if not (w>obj.width and y<=obj.top and obj.top+obj.height<=y+h):
        return
    for o in slide.shapes:
        if o.shape_id in ignored:
            continue
        if o.rotation or None in (o.top,o.height) or (o.top<obj.top+obj.height and o.top+o.height>obj.top):
            return
    before=[obj.left,obj.width]
    obj.left=x
    if obj.has_table:
        widths=[c.width for c in obj.table.columns]
        for col,width in zip(obj.table.columns,widths):
            col.width=round(width*w/sum(widths))
    else:
        obj.width=w
    return dict(id=obj.shape_id,before=before,after=[obj.left,obj.width])

def signature(layout):
    return sorted(ph.placeholder_format.type.name for ph in layout.placeholders)

def navigation(deck):
    # Resolve nested shape and text-run jumps against the current slide order.
    positions={s.part:i for i,s in enumerate(deck.slides,1)}
    def links(slide,shapes):
        for obj in shapes:
            for jump in obj._element.xpath('./*/p:cNvPr/a:hlinkClick|./p:txBody//a:hlinkClick|./a:graphic//a:hlinkClick'):
                if jump.get('action')=='ppaction://hlinksldjump':
                    target=slide.part.related_part(jump.get(qn('r:id')))
                    yield obj.shape_id,positions[target]
            if hasattr(obj,'shapes'):
                yield from links(slide,obj.shapes)
    return [list(links(s,s.shapes)) for s in deck.slides]

def adapt(src,template,out,choices,fit=False,match_slots=False,order=None,width=None):
    if out.exists() or out.with_suffix('.proof.json').exists():
        raise ValueError('use a new output path')
    deck,target=Presentation(src),Presentation(template)
    links=navigation(deck)
    if width is not None and not 0<width<=1:
        raise ValueError('expected width fraction in (0,1]')
    if order is not None and sorted(order)!=list(range(1,len(links)+1)):
        raise ValueError('order must be a permutation of one-based source pages')
    if not len(deck.slides) or (choices is not None and (not isinstance(choices,list) or len(choices)!=len(deck.slides))):
        raise ValueError('need one [master,layout] pair per source slide')
    # The original notes, media and embedded workbooks remain reachable. Keep template
    # dependencies distinct even when both packages contain e.g. image1.png.
    occupied={p.partname for p in deck.part.package.iter_parts()}
    for part in list(target.part.package.iter_parts()):
        if part.partname in occupied:
            path=part.partname
            while path in occupied:
                path=PackURI(path.baseURI+'/target_'+path.rsplit('/',1)[1])
            part.partname=path
        occupied.add(part.partname)
    size=target.slide_width,target.slide_height
    pages=[]
    for i,s in enumerate(deck.slides):
        if choices is None:
            matches=[l for m in target.slide_masters for l in m.slide_layouts if l.name==s.slide_layout.name]
            if not matches and match_slots:
                matches=[l for m in target.slide_masters for l in m.slide_layouts
                         if signature(l)==signature(s.slide_layout)]
            if len(matches)!=1:
                raise ValueError(f'page {i+1}: specify target master/layout pairs')
            layout=matches[0]
        else:
            m,l=choices[i]
            if any(type(x)!=int or x<0 for x in (m,l)):
                raise ValueError('expected zero-based master/layout')
            layout=target.slide_masters[m].slide_layouts[l]
        record=bind(s,layout,(deck.slide_width,deck.slide_height),size)
        record.update(page=i+1,part=str(layout.part.partname))
        pages.append(record)
    if order is not None:
        # Keep slide parts, IDs and relationships intact. Mapping is always in source order.
        ids=list(deck.slides._sldIdLst)
        for i in order:
            deck.slides._sldIdLst.append(ids[i-1])
        dest={old:new for new,old in enumerate(order,1)}
        links=[[(obj,dest[target]) for obj,target in links[i-1]] for i in order]
        pages=[dict(pages[i-1],source_page=i,page=n) for n,i in enumerate(order,1)]
    deck.slide_width,deck.slide_height=size
    for rel in list(deck.part.rels.values()):
        if rel.reltype in (RT.SLIDE_MASTER,RT.THEME):
            deck.part.rels.pop(rel.rId)
    ids=deepcopy(target._element.sldMasterIdLst)
    for entry in ids:
        part=target.part.related_part(entry.get(qn('r:id')))
        entry.set(qn('r:id'),deck.part.relate_to(part,RT.SLIDE_MASTER))
    deck._element.replace(deck._element.sldMasterIdLst,ids)
    for rel in target.part.rels.values():
        if rel.reltype==RT.THEME:deck.part.relate_to(rel.target_part,RT.THEME)
    deck.save(out)
    actual=Presentation(out)
    if fit or width is not None:
        for s,p in zip(actual.slides,pages,strict=True):
            p['native_fit']=fit_native(s,(*size,width) if width else None,fit)
        actual.save(out)
        actual=Presentation(out)
    if navigation(actual)!=links:
        raise ValueError('internal slide links changed')
    for s,p,targets in zip(actual.slides,pages,links,strict=True):
        p['slide_links']=targets
        p['chart_width_fraction']=[round(o.width/actual.slide_width,5) for o in s.shapes if o.has_chart]
        if str(s.slide_layout.part.partname)!=p['part'] or [o.shape_id for o in s.shapes]!=[x['id'] for x in p['objects']]:
            raise ValueError('reopened layout or object mismatch')
        p['theme_sha256']=hashlib.sha256(s.slide_layout.slide_master.part.part_related_by(RT.THEME).blob).hexdigest()
    proof=dict(source=digest(src),template=digest(template),output=digest(out),
               ignored_template_slides=len(target.slides),pages=pages)
    out.with_suffix('.proof.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf8')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ('src','template','out'):parser.add_argument(arg,type=Path)
    parser.add_argument('mapping',type=Path,nargs='?')
    parser.add_argument('--order',nargs='+',type=int,help='source pages in final order, one-based')
    parser.add_argument('--free-width',type=float,help='width fraction for one unobstructed native object without a content slot')
    parser.add_argument('--fit-native',action='store_true',help='widen a standalone chart or table to its empty content slot')
    parser.add_argument('--match-slots',action='store_true',help='when name is absent allow one exact layout signature')
    args=parser.parse_args()
    choices=json.loads(args.mapping.read_text(encoding='utf-8-sig')) if args.mapping else None
    adapt(args.src,args.template,args.out,choices,args.fit_native,args.match_slots,args.order,args.free_width)
