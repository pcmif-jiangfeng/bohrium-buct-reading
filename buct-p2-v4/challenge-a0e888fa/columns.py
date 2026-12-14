"""Apply declared column rules by physical record; never align by the value itself."""
from pathlib import Path
import csv,sys,json,subprocess,hashlib
from collections import Counter
src,spec,out=map(Path,sys.argv[1:])
config=json.loads(spec.read_text(encoding='utf8'))
out.mkdir(exist_ok=False)
def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.reader(f,strict=True))
def write(name,records):
    with (out/name).open('x',encoding='utf8',newline='') as f:csv.writer(f).writerows(records)
fields,*rows=read(src)
if not rows or len(set(fields))!=len(fields) or any(len(r)!=len(fields) for r in rows):raise ValueError('table')
rules=config['columns']
if not rules or not set(rules)<=set(fields): raise ValueError('unknown column')
names=[rules.get(k,{}).get('output_value',k) for k in fields]
if len(set(names))!=len(names):raise ValueError('output collision')
clean=[r[:] for r in rows]
reasons=[[] for _ in rows]
summary={}
for j,(k,cfg) in enumerate(rules.items()):
    if not set(cfg)<={'output_value','unit','scale','min','max','missing'}:raise ValueError(k)
    settings=out/f'rule{j}.json'
    settings.write_text(json.dumps(dict(cfg,value=k,stop='clean')),encoding='utf8')
    work=out/f'field{j}'
    proc=subprocess.run([sys.executable,'-X','utf8',str(Path(__file__).with_name('analyze.py')),src,settings,work])
    if proc.returncode:raise ValueError('inspect column '+k)
    ledger=read(work/'ledger.csv')[1:]
    idx=fields.index(k)
    for n,(row,entry) in enumerate(zip(rows,ledger,strict=True)):
        if int(entry[0])!=n+1 or entry[3]!=row[idx]:raise ValueError('source mismatch')
        if entry[-1]=='keep':clean[n][idx]=entry[4]
        else:reasons[n].append([k,entry[-1]])
    summary[k]=dict(unit=cfg.get('unit'),ledger=f'field{j}/ledger.csv',status=Counter(e[-1] for e in ledger))
kept=[r for i,r in enumerate(clean) if not reasons[i]]
write('clean.csv',[names,*kept])
write('quarantine.csv',[fields,*[r for i,r in enumerate(rows) if reasons[i]]])
disposition=[['source_record','clean_record','issues']]
number=0
for i,issues in enumerate(reasons,1):
    if not issues: number+=1
    disposition.append([i,'' if issues else number,json.dumps(issues,ensure_ascii=False)])
write('disposition.csv',disposition)
if read(out/'clean.csv')!=[names,*kept]: raise ValueError('roundtrip')
report=dict(source=hashlib.sha256(src.read_bytes()).hexdigest(),rows=len(rows),retained=len(kept),quarantined=len(rows)-len(kept),
            identical_excess=len(rows)-len(set(map(tuple,rows))),columns=summary)
(out/'quality.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
if not kept:sys.exit('no complete records')
