"""Inspect editable objects, including group children."""
from pptx import Presentation
import sys,json
from pathlib import Path
if hasattr(sys.stdout,"reconfigure"):sys.stdout.reconfigure(encoding="utf-8")
p=Presentation(sys.argv[1])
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
result=dict(size=[p.slide_width,p.slide_height],
    layouts=[[l.name,[s.placeholder_format.idx for s in l.placeholders]] for m in p.slide_masters for l in m.slide_layouts],
    slides=[dict(layout=s.slide_layout.name,objects=list(items(s.shapes))) for s in p.slides])


if len(sys.argv)==4 and sys.argv[2]=="--source":
    from preflight import run
    result["source_preflight"]=run(Path(sys.argv[1]),Path(sys.argv[3]))
print(json.dumps(result,ensure_ascii=False,indent=2))
