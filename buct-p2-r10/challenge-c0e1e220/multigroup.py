"""Prespecified independent groups. All endpoints share a single contrast family."""
from itertools import combinations
import math, statistics as st
import scipy
from scipy import stats


def holm(rows):
    previous = 0.
    for i, row in enumerate(sorted(rows, key=lambda r:r['p'])):
        previous = max(previous, min(1., row['p']*(len(rows)-i)))
        row['holm_p'] = previous


def probability(p):
    if not 0 < p <= 1:
        raise ValueError('p unavailable or below numerical precision; report bound separately')
    return float(p)


def compare(results, levels, out, manifest, save):
    manifest['scipy'] = scipy.__version__
    k = len(levels)
    count = len(results)*math.comb(k,2)
    pairs, omnibus = [], []
    for m, groups in results:
        origin = min(map(min,groups.values()))
        samples = [[float(v-origin) for v in groups[g]] for g in levels]
        if len(set().union(*samples)) != len(set().union(*groups.values())):
            raise ValueError('precision loss after centering')
        if any(len(x)<3 or st.variance(x)<=0 for x in samples):
            raise ValueError('multi-group Welch needs n>=3 with variation in every group: '+m['value'])
        weights = [len(x)/st.variance(x) for x in samples]
        total = sum(weights)
        mean = sum(w*st.mean(x) for w,x in zip(weights,samples))/total
        c = sum((1-w/total)**2/(len(x)-1) for w,x in zip(weights,samples))/(k*k-1)
        f = sum(w*(st.mean(x)-mean)**2 for w,x in zip(weights,samples))/((k-1)*(1+2*(k-2)*c))
        df2 = 1/(3*c)
        lev = float(stats.levene(*samples,center='median').pvalue)
        omnibus.append(dict(metric=m['value'],unit=m['unit'],F=f,df1=k-1,df2=df2,
            p=probability(stats.f.sf(f,k-1,df2)),n=[len(x) for x in samples],
            shapiro_p=[float(stats.shapiro(x).pvalue) if len(x)<=5000 else None for x in samples],
            brown_forsythe_p=lev if math.isfinite(lev) else None))
        for i,j in combinations(range(k),2):
            a,b = samples[i],samples[j]
            u,v = st.variance(a)/len(a),st.variance(b)/len(b)
            se = math.sqrt(u+v)
            df = (u+v)**2/(u*u/(len(a)-1)+v*v/(len(b)-1))
            delta = float(st.mean(groups[levels[i]])-st.mean(groups[levels[j]]))
            half = float(stats.t.isf(.025/count,df))*se
            pairs.append(dict(metric=m['value'],unit=m['unit'],contrast=[levels[i],levels[j]],
                n=[len(a),len(b)],first_minus_second=delta,se=se,t=delta/se,df=df,
                simultaneous95=[delta-half,delta+half],p=probability(2*stats.t.sf(abs(delta/se),df))))
    holm(pairs)
    holm(omnibus)
    save(out/'family.json',dict(order=levels,method='Welch ANOVA; Welch two-sided all pairs. Separate Holm families: endpoints (omnibus), all endpoint x pairs (contrasts). Bonferroni simultaneous 95% intervals across contrasts only.',omnibus=omnibus,contrasts=pairs))
    lines=['# Group comparisons','Independent units as declared; check design, distributions, variance and missingness before interpreting.',
           'Omnibus and pairwise tests are separate prespecified Holm families, not a joint 5% guarantee. Pair intervals use Bonferroni, not the inverse of Holm.']
    for r in omnibus:
        lines.append(f"{r['metric']}: Welch F({k-1}, {r['df2']:.5g}) = {r['F']:.5g}; Holm p={r['holm_p']:.5g}.")
    for r in pairs:
        a,b=r['contrast']
        lo,hi=r['simultaneous95']
        lines.append(f"{r['metric']}: {a} minus {b}, n={r['n']}: {r['first_minus_second']:.6g} {r['unit']}; simultaneous 95% CI [{lo:.6g}, {hi:.6g}]; Holm p={r['holm_p']:.5g}.")
    lines.append('Differences are estimates, not causal effects. Non-rejection is not equivalence. Assess practical relevance against an external threshold; inspect diagnostics and exclusions in family.json and the ledgers.')
    (out/'interpretation.md').write_text('\n\n'.join(lines),'utf8')
