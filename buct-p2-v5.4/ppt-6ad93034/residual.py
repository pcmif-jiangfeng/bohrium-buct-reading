"""Locate changed measurements left in the deck; never replace by value alone."""
import re,unicodedata
from collections import Counter
from decimal import Decimal
from pptx.enum.shapes import MSO_SHAPE_TYPE

quantity=re.compile(r'(?<![A-Za-z\d.])([+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?)[ \t]*([A-Za-zμ°%][A-Za-z0-9μ°%/^-]*|千克|毫克|微克|克|毫升|分钟|小时|天|次|例|人|组)?')
def measurements(s):
    text=unicodedata.normalize('NFKC',s).replace('−','-')
    return Counter((Decimal(n),u or '') for n,u in quantity.findall(text))

def texts(shapes,prefix):
    for obj in shapes:
        at=prefix+'/'+str(obj.shape_id)
        if obj.shape_type==MSO_SHAPE_TYPE.GROUP:
            yield from texts(obj.shapes,at)
        elif obj.has_table:
            for i,row in enumerate(obj.table.rows):
                for j,cell in enumerate(row.cells):
                    if not cell.is_spanned: yield f'{at}/cell/{i}/{j}',cell.text
        elif obj.has_text_frame:
            yield at,obj.text

def remaining(deck,changes,reviewed):
    removed=set()
    for change in changes:
        removed.update(measurements(change['original_text'])-measurements(change['verified_text']))
    alerts=[]
    for i,s in enumerate(deck.slides,1):
        items=list(texts(s.shapes,str(i)))
        if s.has_notes_slide: items.append((f'{i}/notes',s.notes_slide.notes_text_frame.text))
        for at,text in items:
            for value,unit in sorted(measurements(text)):
                if not any(value==old and (not unit or not u or unit==u) for old,u in removed):
                    continue
                key=f'{at}: {value} {unit}'.rstrip()
                reason=reviewed.get(key,'')
                if not isinstance(reason,str): raise ValueError('need a review reason')
                alerts.append(dict(key=key,text=text,reason=reason.strip()))
    return alerts
