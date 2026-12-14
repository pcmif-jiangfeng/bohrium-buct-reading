"""Choose a compatible native layout without moving template objects."""
from pptx.enum.shapes import PP_PLACEHOLDER as PH
from collections import Counter
from pptx.util import Pt
import math

def choose(deck,page):
    roles=set(page['roles'].values())
    if 'title' not in roles:raise ValueError('need title')
    zones=[]
    for box in page.get('reserved_pt',[]):
        if len(box)!=4 or not all(type(x) in (int,float) and math.isfinite(x) and x>=0 for x in box) or min(box[2:])<=0:
            raise ValueError('invalid reserved rectangle')
        zones.append(tuple(map(Pt,box)))
    def conflict(a,b):
        x,y,w,h=a
        u,v,r,s=b
        return x<u+r and u<x+w and y<v+s and v<y+h
    rejected={}
    options=[]
    master=deck.slide_masters[page.get('master',0)]
    if page.get('master',0)<0:raise ValueError('negative master index')
    for idx,layout in enumerate(master.slide_layouts):
        if page['layout'] not in ('auto',idx):continue
        protected=list(zones)
        for owner in (master,layout):
            for o in owner.shapes:
                if o.is_placeholder:continue
                if o.shape_type==13 and o.width*o.height<deck.slide_width*deck.slide_height*.12:
                    protected.append((o.left,o.top,o.width,o.height))
        slots=[]
        for o in layout.placeholders:
            kind=o.placeholder_format.type
            role={PH.TITLE:'title',PH.CENTER_TITLE:'title',PH.SUBTITLE:'subtitle',PH.BODY:'body',PH.OBJECT:'body'}.get(kind)
            if role:slots.append((role,(o.left,o.top,o.width,o.height)))
        required=Counter(roles)
        if {'left','right'}<=roles:
            del required['left'],required['right']
            required['body']=2
        if Counter(k for k,b in slots)!=required:
            rejected[idx]='roles'
            continue
        boxes=[b for k,b in slots]
        if any(None in b or min(b)<0 or min(b[2:])<=0 or b[0]+b[2]>deck.slide_width or b[1]+b[3]>deck.slide_height for b in boxes):
            rejected[idx]='geometry'
            continue
        if any(conflict(b,r) for j,b in enumerate(boxes) for r in protected+boxes[:j]):
            rejected[idx]='overlap'
            continue
        if 'left' in roles:
            l,r=sorted(b for k,b in slots if k=='body')
            if l[0]+l[2]>r[0] or max(l[1],r[1])>=min(l[1]+l[3],r[1]+r[3]):
                rejected[idx]='columns'
                continue
        options.append((min(b[2]*b[3] for k,b in slots if k!='title') if len(slots)>1 else 0,-idx))
    if not options:raise ValueError('no safe layout '+str(rejected))
    return -max(options)[1],rejected
