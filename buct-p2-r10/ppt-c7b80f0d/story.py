"""Optional pacing and hierarchy for a light, editable template."""
from pptx.util import Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN,MSO_ANCHOR,MSO_AUTO_SIZE
from pptx.oxml.xmlchemy import OxmlElement
import re

def pacing(pages,total):
    sections=[p['section'].strip() for p in pages]
    if not all(sections) or type(total)!=int or total<len(pages)*10:
        raise ValueError('check section or time budget')
    weights=[p.get('weight',2 if 'figure' in p else 1) for p in pages]
    if any(type(x)!=int or x<=0 for x in weights):raise ValueError('positive integer weights')
    available=total-10*len(pages)
    prev=0
    for i,p in enumerate(pages):
        end=round(available*sum(weights[:i+1])/sum(weights))
        p['seconds']=10+end-prev
        prev=end

def style(pages,s,p,i):
    title=s.shapes.title
    if title is None or title.text!=p['claim'] or title.top<Pt(12):
        raise ValueError('need title with headroom')
    if not p['section'].strip() or len(p['section'])>18:raise ValueError('short section required')
    def tune(para,size,color,bold=False):
        pp=para._p.get_or_add_pPr()
        pp.set('marL','0')
        pp.set('indent','0')
        pp.append(OxmlElement('a:buNone'))
        para.alignment=PP_ALIGN.LEFT
        para.font.name='Microsoft YaHei'
        para.font.size=Pt(size)
        para.font.bold=bold
        para.font.color.rgb=RGBColor.from_string(color)
        para.space_before=Pt(0)
        para.space_after=Pt(0)
    tag=s.shapes.add_textbox(title.left,0,title.width,Pt(21))
    tag.text=f"{i:02d}   /   {p['section']}"
    tune(tag.text_frame.paragraphs[0],13,'00746D',True)
    title.text_frame.vertical_anchor=MSO_ANCHOR.MIDDLE
    tune(title.text_frame.paragraphs[0],30,'112F46',True)
    for obj in s.shapes:
        if obj==title or obj==tag or not obj.has_text_frame or not obj.text:continue
        frame=obj.text_frame
        if obj.is_placeholder:
            frame.vertical_anchor=MSO_ANCHOR.MIDDLE
            frame.auto_size=MSO_AUTO_SIZE.NONE
            frame.word_wrap=True
        for j,para in enumerate(frame.paragraphs):
            cite=not obj.is_placeholder and ' · p. ' in para.text or bool(re.search(r'· p\. \d+$',para.text))
            if cite:tune(para,14,'485D6E')
            elif obj.is_placeholder:
                tune(para,25 if not j else 21,'00746D' if not j else '223F54',not j)
                para.space_after=Pt(22)
    return dict(section=p['section'],end_seconds=sum(x['seconds'] for x in pages[:i]))
