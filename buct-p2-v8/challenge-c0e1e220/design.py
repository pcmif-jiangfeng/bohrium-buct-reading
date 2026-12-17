"""Prespecified complete-block or balanced crossed designs."""
from collections import defaultdict
from itertools import product
import numpy as np
from scipy import stats

def levels(labels,n=2):
    if (not isinstance(labels,list) or len(labels)<n or
            any(not isinstance(x,str) or not x or x!=x.strip() for x in labels)
            or len(set(labels))!=len(labels)):
        raise ValueError('specify distinct ordered level names')
    return labels

def evaluate(cfg,fields,rows,ledger,save,table):
    design=cfg['design']
    allowed={'design','value','output_value','key','group','independent','table','unit','missing','scale','min','max'}
    allowed.update(('alternative','confidence'))
    if set(cfg)-allowed:
        raise ValueError('unsupported design options: '+str(sorted(set(cfg)-allowed)))
    if not isinstance(design,dict): raise ValueError('design must be an object')
    mode=design['method']
    if mode=='ranks':
        from ranks import compare
        return compare(cfg,levels(design['levels']),ledger,table)
    if mode=='factorial':
        return factorial(cfg,design,fields,rows,ledger,table)
    if mode not in ('paired','friedman') or set(design)-{'method','subject','levels','incomplete'}:
        raise ValueError('unsupported repeated design')
    subject=design['subject']
    group=cfg['group']
    if len({subject,group,cfg['value']})!=3 or cfg.get('key') in (subject,group):
        raise ValueError('separate subject, occasion and outcome; omit key for repeated subjects')
    order=levels(design['levels'],2 if mode=='paired' else 3)
    if mode=='paired' and len(order)!=2: raise ValueError('paired requires two occasions')
    idx=fields.index(subject)
    blocks=defaultdict(dict)
    for row,(n,_,g,_,value,status) in zip(rows,ledger):
        who=row[idx]
        if not who or who!=who.strip() or g not in order:
            raise ValueError(f'unknown occasion or invalid subject at record {n}')
        if g in blocks[who]: raise ValueError(f'duplicate subject and occasion at {n}')
        if status not in ('keep','SQL NULL','blank','sentinel'):
            raise ValueError(f'correct invalid measurement at {n}')
        blocks[who][g]=float(value) if status=='keep' else None
    missing={who:[g for g in order if r.get(g) is None] for who,r in blocks.items()}
    missing={who:gs for who,gs in missing.items() if gs}
    save('incomplete.json',missing)
    policy=design.get('incomplete','stop')
    if policy not in ('stop','complete') or (missing and policy!='complete'):
        raise ValueError('incomplete blocks; inspect incomplete.json')
    complete=[[who]+[r[g] for g in order] for who,r in sorted(blocks.items()) if who not in missing]
    table('blocks.csv',[subject]+order,complete)
    n=len(complete)
    if n<2: raise ValueError('insufficient complete subjects')
    x=np.array([r[1:] for r in complete])
    result=dict(method=mode,levels=order,subjects=len(blocks),complete=n,excluded=len(missing),
                unit=cfg.get('unit'),means=x.mean(axis=0).tolist())
    lines=[f"{mode}: {n}/{len(blocks)} complete subjects; unit={cfg.get('unit','unspecified')}",
           'Complete-case results may be sensitive to nonrandom missingness.']
    if mode=='paired':
        diff=x[:,0]-x[:,1]
        if np.allclose(diff,diff[0],rtol=1e-13,atol=0): raise ValueError('constant differences')
        from inference import options,interval,describe
        alt,level=options(cfg)
        test=stats.ttest_rel(x[:,0],x[:,1],alternative=alt)
        bounds=interval(cfg,float(diff.mean()),float(stats.sem(diff)),n-1)
        result.update(difference=float(diff.mean()),ci=bounds,alternative=alt,confidence=level,
                      t=float(test.statistic),df=n-1)
        if alt=='two-sided' and level==.95:result['ci95']=bounds
        lines.append(f"{order[0]} minus {order[1]}: {result['difference']:.7g}, {describe(cfg,bounds)}; t({n-1})={test.statistic:.7g}")
    else:
        if not np.any(np.ptp(x,axis=1)): raise ValueError('all blocks tied')
        test=stats.friedmanchisquare(*x.T)
        result.update(chi2=float(test.statistic),df=len(order)-1,
                      kendall_w=float(test.statistic/(n*(len(order)-1))))
        lines.append(f"Friedman chi-square({len(order)-1})={test.statistic:.7g}; Kendall W={result['kendall_w']:.6g}. Approximate p; no pairwise conclusion.")
        if n<=10 or len(order)<=6: lines.append('Small design: asymptotic p may be unreliable.')
    result['p']=float(test.pvalue) or None
    lines.append('p='+str(result['p'] or 'below floating-point resolution'))
    return result,lines

def factorial(cfg,d,fields,rows,ledger,table):
    if set(d)!={'method','factors'} or not isinstance(d['factors'],dict) or len(d['factors'])!=2:
        raise ValueError('two declared crossed factors required')
    a,b=d['factors']
    if cfg.get('group') or not cfg.get('key') or len({a,b,cfg['value'],cfg['key']})!=4:
        raise ValueError('need distinct experimental unit and factors')
    la,lb=map(levels,d['factors'].values())
    cells={k:[] for k in product(la,lb)}
    seen=set()
    for row,(n,key,_,_,v,status) in zip(rows,ledger):
        cell=row[fields.index(a)],row[fields.index(b)]
        if cell not in cells or key in seen or status!='keep':
            raise ValueError(f'unknown level, repeated unit or invalid value at {n}')
        seen.add(key)
        cells[cell].append(float(v))
    table('counts.csv',[a,b,'n'],[[*k,len(v)] for k,v in cells.items()])
    counts={len(x) for x in cells.values()}
    if len(counts)!=1 or min(counts)<2: raise ValueError('need balanced replicated cells; see counts.csv')
    x=np.array([[cells[i,j] for j in lb] for i in la])
    m,n,r=x.shape
    means=x.mean(axis=2)
    grand=x.mean()
    aa=means.mean(axis=1,keepdims=True)-grand
    bb=means.mean(axis=0,keepdims=True)-grand
    residual=float(((x-means[:,:,None])**2).sum())
    if residual<=0: raise ValueError('no residual variation')
    df=m*n*(r-1)
    table('cells.csv',[a,b,'n','mean','sd'],[[*k,r,float(np.mean(v)),float(np.std(v,ddof=1))] for k,v in cells.items()])
    fitted={key:float(np.mean(v)) for key,v in cells.items()}
    table('residuals.csv',['record','unit_id','observed','fitted','residual'],
          ([n,key,float(v),mu,float(v)-mu] for row,(n,key,_,_,v,_) in zip(rows,ledger)
           for mu in [fitted[row[fields.index(a)],row[fields.index(b)]]]))
    effects=[]
    lines=[f'Balanced two-way ANOVA; n={x.size}, {r} per cell. Check interaction before marginal effects.',
           'Assumes independent units and equal residual variances. Check residuals before interpreting.']
    for label,ss,k in [(a,n*r*(aa**2).sum(),m-1),(b,m*r*(bb**2).sum(),n-1),
                       (a+' × '+b,r*((means-grand-aa-bb)**2).sum(),(m-1)*(n-1))]:
        f=float(ss/k/(residual/df))
        p=float(stats.f.sf(f,k,df))
        effects.append(dict(term=label,df=k,ss=float(ss),F=f,p=p or None,partial_eta2=float(ss/(ss+residual))))
        lines.append(f"{label}: F({k},{df})={f:.7g}, p={p or 'below floating-point resolution'}, partial eta squared={effects[-1]['partial_eta2']:.6g}")
    return dict(method='factorial',residual_ss=residual,residual_df=df,effects=effects),lines
