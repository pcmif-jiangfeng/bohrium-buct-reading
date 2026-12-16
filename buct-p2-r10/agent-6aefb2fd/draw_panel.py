import csv,statistics as st
from collections import Counter
from textwrap import wrap
from fractions import Fraction

def render(results,evidence,cfg,out,manifest,complete,shown):
    import matplotlib as mpl
    mpl.use('Agg')
    import matplotlib.pyplot as plt
    import warnings
    warnings.filterwarnings('error',message='Glyph .* missing.*')
    mpl.rcParams.update({'pdf.fonttype':42,'font.size':9,'text.parse_math':False})
    if cfg.get('font'):
        mpl.rcParams['font.family']=cfg['font']
    manifest['matplotlib']=mpl.__version__
    marks=[]
    captions=['# Verified endpoints' if complete else '# PARTIAL: valid endpoints only. Check manifest for omitted endpoints.',
        'One point per retained record. Horizontal jitter only; exact ties evenly spaced. Dense points may still overlap. Tick to the right = group median, not uncertainty. No imputation, no significance marks. Each y scale is independent. Counts are endpoint-specific.']
    compact=False
    medians=[]
    by_mark={(r[0],r[2],r[3]):r[4:6] for r in evidence}
    for page in range(0,len(results),4):
        subset=results[page:page+4]
        fig,axes=plt.subplots(len(subset),1,squeeze=False,figsize=(7.1,2.55*len(subset)+.42),layout='constrained')
        fig.suptitle(('Partial • verified endpoints only\n' if not complete else '')+'Individual observations   |   right tick: median   |   independent y scales',fontsize=10)
        for j,(m,groups) in enumerate(subset):
            ax=axes[j,0]
            ax.set_title(f"{page+j+1}. {m['value']} ({m['unit']})",loc='left',fontsize=10)
            ax.spines[['top','right']].set_visible(False)
            captions.append(f"Panel {page+j+1}: {m['value']} ({m['unit']}); "+'; '.join(f'{g}: n={len(v)}' for g,v in groups.items()))
            exact={x for xs in groups.values() for x in xs}
            origin=min(exact) if len(exact)!=len({float(x) for x in exact}) else Fraction(0)
            if len(exact)!=len({float(x-origin) for x in exact}):
                raise ValueError('display precision insufficient, split the range')
            if origin:
                ax.set_ylabel(f"Offset ({m['unit']})")
                captions.append(f"Axis shows observed value minus ({shown(origin)}) {m['unit']}.")
                ax.set_title(ax.get_title(loc='left')+' | offset from '+shown(origin),loc='left',fontsize=9)
            for k,(g,xs) in enumerate(groups.items()):
                exact_xs=xs
                xs=[float(v-origin) for v in xs]
                # Exact ties are spread evenly, never jittered along the data axis.
                freq,seen=Counter(xs),Counter()
                xx=[]
                for t,v in enumerate(xs):
                    frac=seen[v]/(freq[v]-1) if freq[v]>1 else ((t+1)*.61803398875)%1
                    xx.append(k-.36+.54*frac)
                    seen[v]+=1
                dots=ax.scatter(xx,xs,color='#136284',alpha=.88,s=14,
                                linewidths=.35,edgecolors='white',zorder=3)
                for t,(xp,yp) in enumerate(dots.get_offsets()):
                    if yp!=xs[t]: raise ValueError('mark mismatch')
                    marks.append([m['value'],g,t+1,xp,yp,shown(exact_xs[t]),shown(origin),*by_mark[m['value'],g,t+1]])
                mid=st.median(exact_xs)
                pos=float(mid-origin)
                ax.plot([k+.26,k+.42],[pos]*2,color='#973700',lw=2,zorder=2,solid_capstyle='butt')
                medians.append([page+j+1,m['value'],m['unit'],g,len(xs),shown(mid),shown(origin),pos])
            ax.set_xticks(range(len(groups)),[f'{g} (n={len(xs)})' for g,xs in groups.items()])
            ax.set_xlim(-.5,len(groups)-.5)
        fig.canvas.draw()
        def crowded(ax):
            boxes=[t.get_window_extent() for t in ax.get_xticklabels()]
            return any(a.overlaps(b) or a.x1+4>b.x0 for a,b in zip(boxes,boxes[1:])) or any(b.x0<0 or b.x1>fig.bbox.width for b in boxes)
        if any(crowded(ax) for ax in axes[:,0]):
            compact=True
            for ax,(_,groups) in zip(axes[:,0],subset):
                ax.set_xticks(range(len(groups)),[f'G{i+1} (n={len(values)})' for i,values in enumerate(groups.values())])
            legend=[]
            for i,g in enumerate(cfg['levels']):
                legend.extend(wrap(f'G{i+1}: {g}',width=80,subsequent_indent='     '))
            fig.set_figheight(fig.get_figheight()+.18*len(legend)+.12)
            key=fig.supxlabel(chr(10).join(legend),fontsize=8,ha='center',multialignment='left')
            fig.canvas.draw()
            bounds=key.get_window_extent()
            if bounds.x0<0 or bounds.x1>fig.bbox.width or bounds.y0<0:
                raise ValueError('group names exceed page width; provide documented short names')
        for ax in axes[:,0]:
            box=ax._left_title.get_window_extent()
            if crowded(ax) or box.x0<0 or box.x1>fig.bbox.width or ax.get_window_extent().width<200:
                raise ValueError('crowded labels or title; split categories or define documented short names')
        name=f'{"panel" if complete else "partial-panel"}-{page//4+1}'
        captions.append(f"![{name}]({name}.png) | [vector PDF]({name}.pdf)")
        for ext in ['pdf','png']:
            fig.savefig(out/f'{"panel" if complete else "partial-panel"}-{page//4+1}.{ext}',dpi=320)
        plt.close(fig)
    with (out/'marks.csv').open('w',encoding='utf8',newline='') as f:
        w=csv.writer(f)
        w.writerow(['value','group','within_group_retained_order','x','y','exact_y','y_origin','source_record','key'])
        w.writerows(marks)
    if compact:
        captions.append('Compact label key (only where codes are shown):')
        captions.extend(f'G{i+1}: {g}' for i,g in enumerate(cfg['levels']))
    with (out/'medians.csv').open('w',encoding='utf8',newline='') as f:
        w=csv.writer(f)
        w.writerow(['panel','metric','unit','group','n','median','y_origin','display_y'])
        w.writerows(medians)
    (out/'caption.md').write_text('\n\n'.join(captions),'utf8')
    manifest['plot']=dict(status='rendered',points=len(marks),medians=len(medians),compact_legend=compact,dpi=320,legend='caption.md')
