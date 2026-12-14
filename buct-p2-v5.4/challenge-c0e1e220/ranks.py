"""Prespecified independent groups, two-sided pairwise rank tests."""
from itertools import combinations
import numpy as np
from scipy import stats

def compare(cfg,labels,ledger,table):
    if set(cfg['design'])!={'method','levels'} or not cfg.get('key') or len({cfg['key'],cfg.get('group'),cfg['value']})!=3 or not cfg.get('group'):
        raise ValueError('need distinct unit key, group and endpoint')
    groups={g:[] for g in labels}
    seen=set()
    for i,key,g,raw,val,status in ledger:
        if key in seen or g not in groups or status!='keep':
            raise ValueError(f'review duplicate, excluded record or unknown level at {i}')
        seen.add(key)
        groups[g].append(float(val))
    if min(map(len,groups.values()))<5:raise ValueError('need at least five units per group for rank approximation')
    if len(set(v for vs in groups.values() for v in vs))<2:raise ValueError('no variation')
    test=stats.kruskal(*groups.values())
    diagnostics={}
    for g,vs in groups.items():
        q1,m,q3=np.percentile(vs,[25,50,75])
        diagnostics[g]=dict(n=len(vs),median=float(m),iqr=float(q3-q1),distinct=len(set(vs)))
    pairs=[]
    for a,b in combinations(labels,2):
        x,y=groups[a],groups[b]
        ties=len(set(x+y))<len(x+y)
        if ties and min(len(x),len(y))<10:raise ValueError('small tied groups require a permutation analysis')
        method='exact' if not ties and min(len(x),len(y))<=8 else 'asymptotic'
        u,p=stats.mannwhitneyu(x,y,alternative='two-sided',method=method)
        pairs.append(dict(first=a,second=b,method=method,ties=ties,U=float(u),delta=float(2*u/(len(x)*len(y))-1),p=float(p)))
    adj=0.
    for j,r in enumerate(sorted(pairs,key=lambda r:r['p'])):
        adj=max(adj,min(1.,r['p']*(len(pairs)-j)))
        r['holm']=adj
        r['underflow']=r['p']==0
    table('contrasts.csv',pairs[0].keys(),[p.values() for p in pairs])
    result=dict(method='Kruskal-Wallis',H=float(test.statistic),p=float(test.pvalue),underflow=bool(test.pvalue==0),
                groups=diagnostics,contrasts=pairs,unit=cfg.get('unit'))
    lines=['Independent observations. Compare distributions. A location interpretation requires similar shapes.',
           'Cliff delta = P(first > second) - P(first < second). Holm family includes every pair. Zero p denotes numerical underflow.',
           str(result)]
    return result,lines
