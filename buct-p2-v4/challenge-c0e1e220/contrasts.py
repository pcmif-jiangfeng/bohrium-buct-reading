"""Prespecified independent pairwise mean comparisons from a cleaned run."""
import sys,json,csv,math,statistics
from pathlib import Path
from scipy import stats
folder,plan,dst=map(Path,sys.argv[1:])
cfg=json.loads(plan.read_text(encoding='utf8'))
pairs=cfg['pairs']
if cfg.get('independent') is not True or not pairs or not cfg['unit'].strip():
    raise ValueError('confirm experimental units and outcome units')
if any(len(p)!=2 or p[0]==p[1] for p in pairs) or len({frozenset(p) for p in pairs})!=len(pairs):
    raise ValueError('duplicate or degenerate contrast')
q=json.loads((folder/'quality.json').read_text(encoding='utf8'))
log=json.loads((folder/'stages.json').read_text(encoding='utf8'))
rules=json.loads(log['rules'])
if 'error' in log or 'summarize' not in log['completed'] or any(cfg[k]!=rules.get(k) for k in ('key','group')):
    raise ValueError('do not change the analysis units or groups after cleaning')
if q['unit']!=cfg['unit']: raise ValueError('unit mismatch')
groups={}
seen=set()
with (folder/'cleaned.csv').open(encoding='utf8',newline='') as f:
    for r in csv.DictReader(f):
        key=r[cfg['key']].strip()
        g=r[cfg['group']]
        if not key or key in seen or not g.strip() or g!=g.strip(): raise ValueError('unit key or group')
        seen.add(key)
        v=float(r[q['output_value']])
        if not math.isfinite(v): raise ValueError('non-finite')
        groups.setdefault(g,[]).append(v)
if len(seen)!=q['kept']: raise ValueError('sample count')
alpha=cfg.get('alpha',.05)
if not 0<alpha<1: raise ValueError('alpha')
results=[]
for a,b in pairs:
    x,y=groups[a],groups[b]
    n,m=len(x),len(y)
    if min(n,m)<2: raise ValueError('need two or more per group')
    u,v=statistics.variance(x)/n,statistics.variance(y)/m
    if min(u,v)<=0: raise ValueError('degenerate variance')
    df=(u+v)**2/(u*u/(n-1)+v*v/(m-1))
    se=math.sqrt(u+v)
    delta=statistics.mean(x)-statistics.mean(y)
    t=delta/se
    p=float(2*stats.t.sf(abs(t),df))
    check=stats.ttest_ind(x,y,equal_var=False)
    if not math.isclose(float(check.statistic),t,abs_tol=1e-10,rel_tol=1e-8) or not math.isclose(float(check.pvalue),p,abs_tol=1e-12):
        raise ValueError('recomputation mismatch')
    half=float(stats.t.isf(alpha/(2*len(pairs)),df))*se
    adj=min(1,p*len(pairs))
    results.append(dict(contrast=[a,b],n=[n,m],difference=delta,df=df,t=t,raw_p=p or None,
        adjusted_p=adj or None,underflow=p==0,simultaneous_ci=[delta-half,delta+half],reject=adj<alpha))
report=dict(unit=cfg['unit'],family_alpha=alpha,method='two-sided Welch, Bonferroni',results=results)
with dst.open('x',encoding='utf8') as f: json.dump(report,f,ensure_ascii=False,allow_nan=False,indent=2)
