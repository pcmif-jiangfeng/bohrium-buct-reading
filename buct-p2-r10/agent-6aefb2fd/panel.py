"""Usage: python panel.py input.csv|input.sqlite plan.json NEW_DIR"""
import re
import csv, hashlib, json, math, platform, statistics as st, subprocess, sys
from collections import defaultdict, Counter
from pathlib import Path
from decimal import Decimal, localcontext
from fractions import Fraction

source, plan, out = map(Path, sys.argv[1:])
here = Path(__file__).resolve().parent
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf8')

def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError('duplicate JSON option')
    return dict(pairs)

def shown(x):
    with localcontext() as context:
        context.prec=max(34,len(str(abs(x.numerator)))+15)
        return str(Decimal(x.numerator)/Decimal(x.denominator))

def wire(x):
    # Serialize decimal tokens as JSON numbers without binary round-trip.
    if isinstance(x,Decimal):
        if not x.is_finite():raise ValueError('nonfinite plan number')
        return str(x)
    if isinstance(x,dict):return '{'+','.join(wire(k)+':'+wire(v) for k,v in x.items())+'}'
    if isinstance(x,list):return '['+','.join(map(wire,x))+']'
    return json.dumps(x,ensure_ascii=False,allow_nan=False)

def reject(x):
    raise ValueError('invalid JSON constant '+x)

cfg = json.loads(plan.read_text(encoding='utf-8-sig'), object_pairs_hook=unique,parse_float=Decimal,parse_constant=reject)
levels, metrics = cfg['levels'], cfg['metrics']
if set(cfg)-set('levels metrics key group table independent font delimiter excluded_levels row_basis plot'.split()):
    raise ValueError('unknown option')
if not isinstance(levels,list) or not all(isinstance(x,str) and x.strip() for x in levels) or len(set(levels))!=len(levels) or len(levels)<2:
    raise ValueError('specify unique ordered group names as strings')
if not isinstance(metrics,list) or not metrics or len({m['value'] for m in metrics})!=len(metrics):
    raise ValueError('provide distinct numeric endpoints')
# A record locator is not evidence of independence or a subject identifier.
by_record = 'row_basis' in cfg
if by_record:
    if 'key' in cfg or not isinstance(cfg['row_basis'],str) or not cfg['row_basis'].strip():
        raise ValueError('row_basis requires documented evidence and no key')
elif not isinstance(cfg.get('key'),str) or not cfg['key'].strip():
    raise ValueError('provide an actual key, or row_basis citing why each record should be retained')
if len({cfg.get('key'),cfg['group'],*[m['value'] for m in metrics]})!=2+len(metrics):
    raise ValueError('key, group and endpoints must differ')
excluded=cfg.get('excluded_levels',[])
if (not isinstance(excluded,list) or any(not isinstance(g,str) or not g.strip() for g in excluded)
    or set(excluded)&set(levels) or len(set(excluded))!=len(excluded)):
    raise ValueError('excluded_levels must name unique groups outside requested levels')
if cfg.get('delimiter',',') not in (',','\t',';') or ('delimiter' in cfg and 'table' in cfg):
    raise ValueError('delimiter must be comma, TSV tab or semicolon and apply only to text')
out.mkdir(parents=True,exist_ok=False)
manifest = dict(source=digest(source),plan=digest(plan),python=platform.python_version(),
                code={f.name:digest(f) for f in here.glob('*.py')},branches=[],status='running')
manifest['identity'] = (dict(mode='record',basis=cfg['row_basis'],dedup=False,
    locator='ordered query ordinal' if 'table' in cfg else 'data record ordinal') if by_record
    else dict(mode='key',field=cfg['key'],dedup='exact matching key and row only'))
save(out/'manifest.json',manifest)
results=[]
evidence=[]
for i,m in enumerate(metrics,1):
    dest=out/f'metric-{i:02}'
    rules=dest.with_suffix('.json')
    branch=dict(metric=m['value'],directory=dest.name)
    manifest['branches'].append(branch)
    try:
        if set(m)-set('value unit missing min max scale output_value'.split()) or not isinstance(m.get('unit'),str) or not m['unit'].strip():
            raise ValueError('provide unit and supported metric fields only')
        m = dict(m)
        for fld in ('min','max','scale'):
            if fld not in m:continue
            v=m[fld]
            if isinstance(v,str) and re.fullmatch(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?',v):
                m[fld]=Decimal(v)
            if type(m[fld]) not in (int,Decimal):
                raise ValueError(f'{fld} requires an exact JSON number or a quoted decimal')
        if 'min' in m and 'max' in m and m['min']>m['max']:
            raise ValueError('reversed physical bounds')
        rules.write_text(wire({k:cfg[k] for k in ('key','group','table','delimiter','excluded_levels') if k in cfg}|m|{'dedup':not by_record}),encoding='utf8')
        job=subprocess.run([sys.executable,'-B','-X','utf8',str(here/'analyze.py'),str(source),str(rules),str(dest)],
                           capture_output=True,encoding='utf8',errors='replace',timeout=90)
        if job.returncode:
            raise ValueError(job.stderr[-650:] or 'analysis failed')
        groups={g:[] for g in levels}
        with (dest/'ledger.csv').open(encoding='utf-8-sig',newline='') as stream:
            rows=list(csv.DictReader(stream))
        if by_record:
            branch['duplicate_profile']=json.loads((dest/'record_profile.json').read_text('utf8'))
        branch['counts']=dict(Counter(row['status'] for row in rows))
        keys=set()
        evidence_rows=[]
        for row in rows:
            if row['status']=='outside declared scope':continue
            if row['group'] and row['group'] not in groups:
                raise ValueError('unplanned group: '+row['group'])
            if row['status']=='keep':
                x=Fraction(row['converted'])
                if row['key'] in keys:
                    raise ValueError('non-unique key or nonfinite number')
                keys.add(row['key'])
                groups[row['group']].append(x)
                evidence_rows.append([m['value'],m['unit'],row['group'],len(groups[row['group']]),row['record'],row['key'],row['raw'],row['converted'],dest.name+'/ledger.csv'])
            elif row['status'] not in ('SQL NULL','blank','sentinel','outside hard bounds') and not row['status'].startswith('merged into '):
                raise ValueError('inspect ledger: '+row['status'])
        if any(not v for v in groups.values()):
            raise ValueError('planned group empty')
        branch['groups']={g:dict(n=len(xs),mean=shown(st.mean(xs)),median=shown(st.median(xs)),sd=st.stdev(xs) if len(xs)>1 else None) for g,xs in groups.items()}
        branch['status']='checked'
        results.append((m,groups))
        evidence.extend(evidence_rows)
    except Exception as e:
        branch.update(status='failed',error=str(e))
    branch['files']={p.name:digest(p) for p in dest.glob('*') if p.is_file()}
    save(out/'manifest.json',manifest)

with (out/'endpoint_evidence.csv').open('w',encoding='utf8',newline='') as f:
    w=csv.writer(f);w.writerow(['metric','unit','group','within_group_retained_order','source_record','key','raw','converted','ledger']);w.writerows(evidence)
complete=len(results)==len(metrics)
if digest(source)!=manifest['source'] or digest(plan)!=manifest['plan']:
    raise ValueError('input changed; discard run')
if 'plot' in cfg and type(cfg['plot']) is not bool:
    raise ValueError('plot must be boolean')
lines=['# Endpoint audit' ,'Descriptive only. Each metric uses its own retained records. No imputation.']
for branch,m in zip(manifest['branches'],metrics):
    lines.append(f"## {m['value']} ({m['unit']}) / {branch['directory']}")
    if branch['status']=='failed':
        lines.append('BLOCKED: '+branch['error'])
        continue
    lines.append('Disposition: '+json.dumps(branch['counts'],ensure_ascii=False))
    for g,r in branch['groups'].items():
        lines.append(f"- {g}: n={r['n']}; mean={r['mean']}; median={r['median']}")
lines.append('Trace each valid unit through endpoint_evidence.csv and its source ledger.')
(out/'overview.md').write_text('\n\n'.join(lines),encoding='utf8')
if cfg.get('plot') and results:
    try:
        from draw_panel import render
        render(results,evidence,cfg,out,manifest,complete,shown)
        lines.append((out/'caption.md').read_text('utf8'))
    except Exception as error:
        manifest['plot']=dict(status='failed',error=str(error))
        lines.append('PLOT BLOCKED. Ignore any partial image files: '+str(error))
        complete=False
    (out/'overview.md').write_text('\n\n'.join(lines),encoding='utf8')
manifest['status']='checked' if complete else 'partial'
manifest['outputs']={p.name:digest(p) for p in out.iterdir() if p.is_file() and p.name!='manifest.json'}
save(out/'manifest.json',manifest)
if not complete:
    sys.exit('Partial only; resolve failed branches in manifest.json and rerun in a new directory.')
