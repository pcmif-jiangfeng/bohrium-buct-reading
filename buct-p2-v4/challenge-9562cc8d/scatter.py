"""Continuous x/y by class, retaining record identity and exact rendered offsets."""
import csv,json,math,sys
from pathlib import Path
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from PIL import Image
src,config,out=map(Path,sys.argv[1:])
c=json.loads(config.read_text(encoding='utf8'))
out.mkdir(exist_ok=False)
if c.get('font'): mpl.rcParams['font.family']=c['font']
mpl.rcParams['pdf.fonttype']=42
groups={}
with src.open(encoding='utf-8-sig',newline='') as f:
    reader=csv.DictReader(f)
    if len(set(reader.fieldnames))!=len(reader.fieldnames): raise ValueError('duplicate columns')
    for i,row in enumerate(reader,1):
        g=row[c['group']] if c.get('group') else 'all'
        x,y=float(row[c['x']]),float(row[c['y']])
        if None in row or not g or g!=g.strip() or not all(map(math.isfinite,(x,y))):
            raise ValueError(f'review record {i}')
        groups.setdefault(g,[]).append((i,x,y))
if not 1<=len(groups)<=6: raise ValueError('empty or facet into six or fewer classes')
fig,ax=plt.subplots(figsize=(7.2,4.4),layout='constrained')
palette=['#0072B2','#D55E00','#009E73','#8B477D','#5941A9','#343434']
marks=[]
for j,(g,items) in enumerate(groups.items()):
    shape='os^DXv'[j]
    artist=ax.scatter([a for _,a,b in items],[b for _,a,b in items],color=palette[j],marker=shape,
                      s=28,alpha=.78,label=f'{g} (n={len(items)})',edgecolors='white',linewidths=.35)
    for (n,x,y),(a,b) in zip(items,artist.get_offsets(),strict=True):
        if (x,y)!=(a,b): raise ValueError('coordinate mismatch')
        marks.append([n,g,a,b,palette[j],shape])
for k in ['x','y']:
    unit=c.get(k+'_unit')
    getattr(ax,'set_'+k+'label')(c[k]+(' ('+unit+')' if unit else ''))
ax.spines[['top','right']].set_visible(False)
if c.get('group'): ax.legend(loc='center left',bbox_to_anchor=(1,.5),frameon=False)
import warnings
with warnings.catch_warnings():
    warnings.filterwarnings('error',message='Glyph .*missing.*')
    warnings.filterwarnings('error',message='constrained_layout not applied.*')
    fig.savefig(out/'scatter.pdf')
    fig.savefig(out/'scatter.png',dpi=c.get('dpi',300))
with Image.open(out/'scatter.png') as im:
    im.convert('L').save(out/'gray.png')
with (out/'marks.csv').open('w',encoding='utf8',newline='') as f:
    w=csv.writer(f)
    w.writerow(['record','group','x','y','color','marker'])
    w.writerows(marks)
(out/'caption.txt').write_text(f"{ax.get_ylabel()} vs {ax.get_xlabel()}. n={len(marks)} records. "
    f"{len(set((r[2],r[3]) for r in marks))} distinct coordinate pairs. No jitter or imputation.",encoding='utf8')
