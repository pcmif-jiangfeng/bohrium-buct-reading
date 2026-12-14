"""Audit a complete analyze.py run independently of its in-memory objects."""
import csv,hashlib,json,math,statistics,sys
from collections import Counter,defaultdict
from pathlib import Path
source,folder=map(Path,sys.argv[1:])
def load(name): return json.loads((folder/name).read_text(encoding='utf8'))
def read(name):
    with (folder/name).open(encoding='utf8',newline='') as f: return list(csv.DictReader(f))
def require(ok,msg):
    if not ok: raise ValueError(msg)
def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
log=load('stages.json')
cfg=json.loads(log['rules'])
require('error' not in log and log['completed']==['read','clean','summarize','plot','report'],'incomplete')
require(log['input_sha256']==digest(source),'source changed')
q=load('quality.json')
ledger=read('ledger.csv')
require(len(ledger)==q['rows'] and Counter(r['status'] for r in ledger)==q['outcomes'],'ledger counts')
kept=[r for r in ledger if r['status']=='keep']
clean=read('cleaned.csv')
require(len(kept)==len(clean)==q['kept'],'cleaned count')
values={}
groups=defaultdict(list)
for r,c in zip(kept,clean):
    g=c[cfg['group']] if cfg.get('group') else 'all'
    v=float(c[q['output_value']])
    require(v==float(r['converted']) and g==r['group'],'cleaned mismatch')
    values[r['record']]=(g,v)
    groups[g].append(v)
points=read('marks.csv')
require(len(points)==len(values)==len(clean) and {p['record']:(p['group'],float(p['value'])) for p in points}==values,'marks mismatch')
summary=load('summary.json')
lines=(folder/'report.txt').read_text(encoding='utf8').splitlines()
require(len(lines)==len(groups)+3+int(bool(cfg.get('welch'))),'unexpected report lines')
require(set(summary)==set(groups) and f"Kept {len(kept)}/{len(ledger)}" in lines,'group or report counts')
for g,x in groups.items():
    mean=math.fsum(x)/len(x)
    sd=statistics.stdev(x) if len(x)>1 else None
    s=summary[g]
    require(s['n']==len(x) and math.isclose(mean,s['mean'],abs_tol=1e-12) and sd==s['sd'],'summary '+g)
    require(f"{g}: n={len(x)}, mean={s['mean']:.8g}, sample SD={sd}" in lines,'report '+g)
if cfg.get('welch'):
    a,b=cfg['welch']
    diff=statistics.mean(groups[a])-statistics.mean(groups[b])
    test=load('welch.json')
    ptext=' below floating-point resolution' if test['p_underflow'] else f"={test['two_sided_p']:.6g}"
    expected=f"{a} minus {b}: {diff:.8g}, 95% CI {test['ci95']}, two-sided Welch p{ptext}"
    require(test['difference']==diff and expected in lines,'contrast')
for name,header in [('points.pdf',b'%PDF'),('points.png',b'\x89PNG')]:
    require((folder/name).read_bytes().startswith(header),'missing plot')
print(json.dumps({'records':len(kept),'groups':len(groups),'sha256':{p.name:digest(p) for p in sorted(folder.iterdir()) if p.is_file()}},indent=2))
