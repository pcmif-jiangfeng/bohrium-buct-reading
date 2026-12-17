"""Inspect editable objects, including group children."""
from pptx import Presentation
from pptx.oxml.ns import qn
import sys,json
p=Presentation(sys.argv[1])
page={s.part:i for i,s in enumerate(p.slides,1)}
def links(s):
    for node in s._element.iter(qn('a:hlinkClick')):
        rid=node.get(qn('r:id'))
        rel=s.part.rels.get(rid) if rid else None
        if rel is None:
            target=None
        elif rel.is_external:
            target=rel.target_ref
        else:
            target=page.get(rel.target_part)
        yield dict(action=node.get('action'),rid=rid,target=target)

def items(shapes,root=True):
    for s in shapes:
        d=dict(id=s.shape_id,name=s.name,type=str(s.shape_type))
        if s.is_placeholder:
            d['idx']=s.placeholder_format.idx
        if s.has_text_frame:
            d['text']=s.text
        if s.has_table:
            d['cells']=[[c.text for c in r.cells] for r in s.table.rows]
        if s.has_chart:
            d['series']=len(s.chart.series)
        if hasattr(s,'shapes'):
            d['children']=list(items(s.shapes,False))
        box=s.left,s.top,s.width,s.height
        if root and None not in box:
            x,y,w,h=box
            d['box_emu']=box
            d['check_edges']=min(x,y)<0 or x+w>p.slide_width or y+h>p.slide_height
        yield d
print(json.dumps(dict(size=[p.slide_width,p.slide_height],
    layout_boxes=[dict(master=i,master_name=m.name,layout=j,name=l.name,slots=[
        dict(idx=o.placeholder_format.idx,kind=str(o.placeholder_format.type),
             xywh_pt=[round(v/12700,2) if v is not None else None for v in (o.left,o.top,o.width,o.height)])
        for o in l.placeholders if o.placeholder_format.type.name not in ('DATE','FOOTER','SLIDE_NUMBER')])
        for i,m in enumerate(p.slide_masters) for j,l in enumerate(m.slide_layouts)],
    layouts=[[l.name,[s.placeholder_format.idx for s in l.placeholders]] for m in p.slide_masters for l in m.slide_layouts],
    slides=[dict(layout=s.slide_layout.name,master_name=s.slide_layout.slide_master.name,
                 layout_part=str(s.slide_layout.part.partname),clicks=list(links(s)),
                 objects=list(items(s.shapes))) for s in p.slides]),ensure_ascii=False,indent=2))

