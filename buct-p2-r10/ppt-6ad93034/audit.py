"""Inspect editable objects, including group children."""
from pptx import Presentation
import sys,json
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
            try:
                d['series_names']=[x.name for x in s.chart.series]
                d['categories']=[[c.label for c in plot.categories] for plot in s.chart.plots if hasattr(plot,'categories')]
                d['value_sequences']=[list(x.values) for x in s.chart.series if hasattr(x,'values')]
            except (AttributeError,ValueError,TypeError,NotImplementedError,KeyError,IndexError) as exc:
                d['inspect_native']=str(exc)
        if hasattr(s,'shapes'):
            d['children']=list(items(s.shapes,False))
        box=s.left,s.top,s.width,s.height
        if root and None not in box:
            x,y,w,h=box
            d['box_emu']=box
            d['check_edges']=min(x,y)<0 or x+w>p.slide_width or y+h>p.slide_height
        yield d
print(json.dumps(dict(size=[p.slide_width,p.slide_height],
    layouts=[[l.name,[s.placeholder_format.idx for s in l.placeholders]] for m in p.slide_masters for l in m.slide_layouts],
    slides=[dict(page=n,layout=s.slide_layout.name,objects=list(items(s.shapes)),notes=list(items(s.notes_slide.shapes,False)) if s.has_notes_slide else []) for n,s in enumerate(p.slides,1)]),ensure_ascii=False,indent=2))

