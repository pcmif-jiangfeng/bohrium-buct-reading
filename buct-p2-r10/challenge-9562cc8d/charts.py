"""Distribution and matrix plots for explicitly selected quantitative columns."""
import csv,math,warnings
from decimal import Decimal
import numpy as np
import matplotlib.pyplot as plt
from PIL import Image

from decimal import Decimal, InvalidOperation

def missing_code(raw,codes):
    if any(raw.strip()==x.strip() for x in codes if isinstance(x,str)):return True
    if '_' in raw:return False
    try:v=Decimal(raw)
    except InvalidOperation:return False
    return v.is_finite() and any(v==Decimal(str(x)) for x in codes if type(x) in (int,float,Decimal))

def number(text):
    if not text or '_' in text:raise ValueError('use a cleaned numeric field')
    v=float(text)
    if not math.isfinite(v) or (not v and Decimal(text)):raise ValueError('out of numeric range')
    return v

def table(path,header,rows):
    with path.open('w',encoding='utf8',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)

def draw(src,c,out,kind):
    options={'kind','dpi','font'}
    options.update({'variables','method','missing'} if kind=='correlation' else {'value','group','order','unit'})
    if set(c)-options:raise ValueError('ambiguous or unsupported chart options')
    with src.open(encoding='utf-8-sig',newline='') as f:
        it=csv.DictReader(f,strict=True)
        data=list(it)
        if not data or len(set(it.fieldnames))!=len(it.fieldnames) or any(None in r or None in r.values() for r in data):
            raise ValueError('check rows and header')
    if c.get('font'):plt.rcParams['font.family']=c['font']
    plt.rcParams.update({'pdf.fonttype':42,'text.parse_math':False})
    if kind=='correlation':
        fig,caption=matrix(data,c,out)
    else:
        fig,caption=boxes(data,c,out)
    with warnings.catch_warnings():
        warnings.filterwarnings('error',message='Glyph .*missing.*|constrained_layout not applied.*')
        fig.canvas.draw()
        for ax in fig.axes:
            for ticks in (ax.get_xticklabels(),ax.get_yticklabels()):
                bounds=[v.get_window_extent() for v in ticks]
                if any(a.overlaps(b) for a,b in zip(bounds,bounds[1:])):
                    raise ValueError('crowded labels: use shorter verified names')
        fig.savefig(out/(kind+'.pdf'))
        fig.savefig(out/(kind+'.png'),dpi=c.get('dpi',300))
    plt.close(fig)
    with Image.open(out/(kind+'.png')) as im: im.convert('L').save(out/'gray.png')
    (out/'caption.txt').write_text(caption,encoding='utf8')

def matrix(data,c,out):
    labels=c['variables']
    method=c.get('method','pearson')
    missing=c.get('missing',[])
    if not isinstance(labels,list) or not 2<=len(labels)<=12 or len(set(labels))!=len(labels):
        raise ValueError('select 2 to 12 distinct numeric columns')
    if method not in ('pearson','spearman') or not isinstance(missing,list):
        raise ValueError('unknown coefficient or missing codes')
    arrays=[[np.nan if missing_code(r[k],missing) else number(r[k]) for r in data] for k in labels]
    m=len(labels)
    z=np.full((m,m),np.nan)
    entries=[]
    size=max(6,m*.92)
    fig,ax=plt.subplots(figsize=(size+1,size),layout='constrained')
    for i,a in enumerate(arrays):
        for j,b in enumerate(arrays):
            keep=np.isfinite(a)&np.isfinite(b)
            x,y=np.array(a)[keep],np.array(b)[keep]
            n=len(x)
            status='n<3' if n<3 else 'constant' if np.ptp(x)==0 or np.ptp(y)==0 else 'ok'
            if status=='ok':
                if method=='spearman':
                    from scipy.stats import rankdata
                    x,y=rankdata(x),rankdata(y)
                z[i,j]=float(np.corrcoef(x,y)[0,1])
                if not np.isfinite(z[i,j]):raise ValueError('unstable covariance')
            v=z[i,j]
            entries.append([labels[i],labels[j],n,v if status=='ok' else '',status])
            txt=f'{v:.2f}' if status=='ok' else 'NA'
            ax.text(j,i,f'{txt}\nn={n}',ha='center',va='center',fontsize=9,
                    color='white' if abs(v)>.65 else '#172a38')
    image=ax.imshow(z,cmap=plt.get_cmap('RdBu_r').with_extremes(bad='#e3e8ed'),vmin=-1,vmax=1)
    ax.set_xticks(range(m),labels,rotation=35,ha='right')
    ax.set_yticks(range(m),labels)
    fig.colorbar(image,ax=ax,shrink=.8,label=method.title()+' correlation')
    table(out/'pairs.csv',['row','column','n','coefficient','status'],entries)
    return fig,f'{method.title()} correlation. Pairwise complete observations. NA: constant or fewer than three observations. No significance tests.'

def boxes(data,c,out):
    values={}
    if c['group']==c['value']:raise ValueError('distinct value and grouping fields required')
    for i,row in enumerate(data,1):
        g=row[c['group']]
        if not g or g.strip()!=g:raise ValueError('review group labels')
        values.setdefault(g,[]).append((i,number(row[c['value']])))
    names=c.get('order',list(values))
    if len(names)!=len(values) or set(names)!=set(values) or len(names)>18:
        raise ValueError('check order or split into at most 18 groups')
    fig,ax=plt.subplots(figsize=(max(6,len(names)*.94),4.6),layout='constrained')
    stats,marks=[],[]
    for j,g in enumerate(names,1):
        points=values[g]
        x=np.array([v for _,v in points])
        lo,mid,hi=np.percentile(x,[25,50,75])
        h=1.5*(hi-lo)
        lower,upper=x[x>=lo-h].min(),x[x<=hi+h].max()
        stats.append([g,len(x),lower,lo,mid,hi,upper])
        if len(x)>=2:
            ax.bxp([dict(med=mid,q1=lo,q3=hi,whislo=lower,whishi=upper)],positions=[j],
                   widths=.55,showfliers=False,manage_ticks=False,patch_artist=True,
                   boxprops=dict(facecolor='#d8ebed',edgecolor='#136074'),medianprops=dict(color='#b44920',linewidth=2))
        for k,(idx,v) in enumerate(points):
            marks.append([idx,g,j+(.38*((k*.618033989)%1-.5) if len(x)>1 else 0),v,int(v<lower or v>upper)])
    ax.scatter([v[2] for v in marks],[v[3] for v in marks],s=12,alpha=.55,color='#104866',zorder=2)
    ax.set_xticks(range(1,len(names)+1),[f'{g}\nn={len(values[g])}' for g in names])
    ax.set_xlabel(c['group'])
    ax.set_ylabel(c['value']+(' ('+c['unit']+')' if c.get('unit') else ''))
    ax.spines[['top','right']].set_visible(False)
    table(out/'boxes.csv',['group','n','lower','q1','median','q3','upper'],stats)
    table(out/'marks.csv',['record','group','x','value','outside_whisker'],marks)
    return fig,f"{len(data)} rows. Median and linear quartiles; whiskers reach observations within 1.5 IQR. Every row shown with horizontal jitter; singleton groups have a point only."
