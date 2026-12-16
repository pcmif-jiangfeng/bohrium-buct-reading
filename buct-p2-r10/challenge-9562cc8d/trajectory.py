"""One line per subject. Only connect consecutive scheduled visits."""
import csv,math,warnings
from decimal import Decimal
from collections import defaultdict
import matplotlib as mpl
import matplotlib.pyplot as plt
from PIL import Image

from decimal import Decimal, InvalidOperation

def missing_code(raw,codes):
    if any(raw.strip()==x.strip() for x in codes if isinstance(x,str)):return True
    if '_' in raw:return False
    try:v=Decimal(raw)
    except InvalidOperation:return False
    return v.is_finite() and any(v==Decimal(str(x)) for x in codes if type(x) in (int,float,Decimal))

def num(v):
    if '_' in str(v):raise ValueError('invalid measurement')
    x=float(v)
    if not math.isfinite(x) or (x==0 and Decimal(str(v))!=0):raise ValueError('numeric range')
    return x

def draw(src,c,out):
    if set(c)-set('kind x y subject group schedule order font dpi x_unit y_unit missing'.split()):
        raise ValueError('unsupported trajectory setting')
    times=[num(v) for v in c['schedule']]
    if len(times)<2 or times!=sorted(set(times)):raise ValueError('increasing schedule required')
    if not isinstance(c.get('missing',[]),list):raise ValueError('missing codes must be a list')
    subjects={}
    data=defaultdict(dict)
    with src.open(encoding='utf-8-sig',newline='') as f:
        records=csv.DictReader(f,strict=True)
        fields=[c[k] for k in ('x','y','subject','group') if k in c]
        if len(set(fields))!=len(fields) or len(set(records.fieldnames))!=len(records.fieldnames) or set(fields)-set(records.fieldnames):
            raise ValueError('check field mapping')
        for i,r in enumerate(records,1):
            who=r[c['subject']]
            g=r[c['group']] if 'group' in c else 'all'
            if None in r or None in r.values() or not all(v and v.strip()==v for v in [who,g]):raise ValueError(f'invalid row {i}')
            if subjects.setdefault(who,g)!=g:raise ValueError('subject changes group')
            time=num(r[c['x']])
            if time not in times or time in data[who]:raise ValueError(f'duplicate or unscheduled visit {i}')
            y=r[c['y']]
            data[who][time]=(i,None if not y.strip() or missing_code(y,c.get('missing',[])) else num(y))
    groups=list(dict.fromkeys(subjects.values()))
    order=c.get('order',groups)
    if not 1<=len(groups)<=9 or sorted(order)!=sorted(groups):raise ValueError('check panels')
    mpl.rcParams['pdf.fonttype']=42
    if 'font' in c:mpl.rcParams['font.family']=c['font']
    cols=1 if len(groups)==1 else 2 if len(groups)<=4 else 3
    rows=math.ceil(len(groups)/cols)
    fig,axes=plt.subplots(rows,cols,figsize=(4.4*cols,3.3*rows),sharex=True,sharey=True,layout='constrained',squeeze=False)
    marks=[]
    for j,g in enumerate(order):
        ax=axes.flat[j]
        ids=[k for k in data if subjects[k]==g]
        count=0
        for who in ids:
            values=[data[who].get(x,('',None)) for x in times]
            y=[v if v is not None else math.nan for i,v in values]
            line,=ax.plot(times,y,'o-',ms=3,lw=1.1,color='#00628A',alpha=.65)
            for (i,v),(x,b) in zip(values,line.get_xydata(),strict=True):
                if v is None and not math.isnan(b) or v is not None and v!=b:raise ValueError('mark mismatch')
                count+=int(v is not None)
                marks.append([j+1,g,who,x,i,v,'absent' if not i else 'missing' if v is None else 'observed'])
        if not count:raise ValueError('panel without observations')
        label=(c.get('group','Group')+' '+g) if 'group' in c else g
        ax.set_title(f"{chr(65+j)}   {label}    ·    n = {len(ids)}",loc='left',weight='bold',color='#183446')
        ax.grid(axis='y',color='#DFE7EA')
        ax.spines[['top','right']].set_visible(False)
        ax.tick_params(labelbottom=True,labelleft=True)
    for ax in list(axes.flat)[len(order):]:ax.remove()
    for k in 'xy':
        unit=c.get(k+'_unit')
        getattr(fig,'sup'+k+'label')(c[k]+(' ('+unit+')' if unit else ''))
    with warnings.catch_warnings():
        warnings.filterwarnings('error',message='Glyph .*missing.*|constrained_layout not applied.*')
        fig.canvas.draw()
        for ax in fig.axes:
            if ax.title.get_window_extent().width>ax.bbox.width or ax._left_title.get_window_extent().width>ax.bbox.width:
                raise ValueError('shorten panel labels')
        for ext in ['pdf','svg','png']:fig.savefig(out/('trajectory.'+ext),dpi=c.get('dpi',300))
    with Image.open(out/'trajectory.png') as im:im.convert('L').save(out/'gray.png')
    with (out/'marks.csv').open('w',newline='',encoding='utf8') as f:
        w=csv.writer(f)
        w.writerow(['panel','group','subject','time','record','value','status'])
        w.writerows(marks)
    (out/'caption.txt').write_text(f'{len(data)} enrolled subjects. Each trace follows one subject. Shared axes. Missing and absent visits break lines. No imputation. n counts subjects in source.',encoding='utf8')
