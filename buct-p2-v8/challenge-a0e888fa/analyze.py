"""One numeric endpoint. Usage: python analyze.py input rules.json fresh_dir"""
import csv, hashlib, json, math, platform, sqlite3, statistics, sys
from collections import Counter, defaultdict
from decimal import Decimal, DecimalException, InvalidOperation, localcontext
from pathlib import Path

source, rules, out = map(Path, sys.argv[1:])
cfg = json.loads(rules.read_text(encoding='utf-8-sig'), parse_float=Decimal)
out.mkdir(parents=True, exist_ok=False)

def save(name, document):
    (out/name).write_text(json.dumps(document, ensure_ascii=False, allow_nan=False, indent=2), encoding='utf8')

def table(name, fields, records):
    with (out/name).open('w', encoding='utf8', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(fields)
        writer.writerows(records)

log = {'input_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
       'python':platform.python_version(), 'rules':rules.read_text(encoding='utf-8-sig'), 'completed':[]}

def checkpoint(stage):
    log['completed'].append(stage)
    save('stages.json',log)

def record_failure(kind,error,tb):
    log['error']={'type':kind.__name__,'message':str(error)}
    save('stages.json',log)
    sys.__excepthook__(kind,error,tb)

sys.excepthook=record_failure
if {'alternative','confidence','design','omnibus'} & cfg.keys():
    raise ValueError('explicit inference settings require the statistical analysis tool')
if not isinstance(cfg.get('missing',[]),list):
    raise ValueError('missing must be a list of codes')
if cfg.get('dedup') and not cfg.get('key'):
    raise ValueError('dedup requires a key')
if 'table' in cfg:
    db = sqlite3.connect(source.resolve().as_uri()+'?mode=ro',uri=True)
    name = cfg['table']
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone():
        raise ValueError('unknown table')
    quoted = '"'+name.replace('"','""')+'"'
    log['schema'] = db.execute('PRAGMA table_info('+quoted+')').fetchall()
    primary=[c[1] for c in sorted(log['schema'],key=lambda c:c[5]) if c[5]]
    order=primary or [c[1] for c in log['schema']]
    log['sql'] = 'SELECT * FROM '+quoted+' ORDER BY '+','.join('"'+k.replace('"','""')+'"' for k in order)
    cur = db.execute(log['sql'])
    fields = [col[0] for col in cur.description]
    rows = [[None if v is None else str(v) for v in row] for row in cur]
    db.close()
else:
    with source.open(encoding='utf-8-sig',newline='') as f:
        reader = csv.reader(f,strict=True)
        fields = next(reader)
        rows = list(reader)
if not rows or not all(k.strip() for k in fields) or len(set(fields))!=len(fields) or any(len(r)!=len(fields) for r in rows):
    raise ValueError('empty or malformed table')
value, group, key = cfg['value'], cfg.get('group'), cfg.get('key')
keys=key if isinstance(key,list) else [key] if key else []
if isinstance(key,list) and (len(keys)<2 or len(set(keys))!=len(keys) or value in keys or not all(isinstance(k,str) and k for k in keys)):
    raise ValueError('need distinct composite key columns excluding outcome')
if isinstance(key,list) and 'welch' in cfg:
    raise ValueError('Welch needs an independent unit key, not a composite observation key')
unit_col=cfg.get('unit_field')
rates={}
if 'unit_field' in cfg or 'unit_factors' in cfg:
    if (not unit_col or unit_col in [value,group,*keys] or not isinstance(cfg.get('unit'),str)
            or not cfg['unit'].strip() or 'scale' in cfg or not isinstance(cfg.get('unit_factors'),dict)):
        raise ValueError('specify separate unit_field, target unit and unit_factors without scale')
    for label,rate in cfg['unit_factors'].items():
        if not label or label!=label.strip() or type(rate) not in (int,Decimal) or not Decimal(rate).is_finite() or rate<=0:
            raise ValueError('invalid unit factor')
        rates[label]=Decimal(rate)
    if not rates or rates.get(cfg['unit'],1)!=1:raise ValueError('invalid target unit factor')
for field in [value,group,*keys,unit_col]:
    if field is not None and field not in fields:
        raise ValueError('unknown field '+field)
checkpoint('read')
for field in (group,*keys):
    if not field: continue
    index=fields.index(field)
    labels=defaultdict(set)
    for row in rows:
        label=row[index]
        if label and label.strip():
            labels[label.strip()].add(label)
    ambiguous=[sorted(v) for v in labels.values() if len(v)>1]
    if ambiguous:
        save('ambiguous.json',dict(field=field,values=ambiguous))
        raise ValueError('ambiguous whitespace in '+field+'; confirm mapping before merging')
missing = {s.strip() for s in cfg.get('missing',[]) if isinstance(s,str)}
numeric_missing = {Decimal(s) for s in cfg.get('missing',[]) if type(s) in (int,Decimal)}
if type(cfg.get('scale',1)) not in (int,Decimal):
    raise ValueError('scale must be a JSON number')
factor = Decimal(str(cfg.get('scale',1)))
if not factor.is_finite() or not factor:
    raise ValueError('invalid scale')
def identity(row):
    parts=[row[fields.index(k)] for k in keys]
    if any(not v or not v.strip() for v in parts):return ''
    return parts[0] if len(parts)==1 else json.dumps(parts,ensure_ascii=False)
seen, conflicts = {}, set()
if key:
    for row in rows:
        ident = identity(row)
        if ident and seen.setdefault(ident,row)!=row:
            conflicts.add(ident)
groups = defaultdict(list)
kept, ledger, first, nulls = [], [], {}, []
for n,row in enumerate(rows,1):
    rec = dict(zip(fields,row))
    raw = rec[value]
    g = rec[group] if group else 'all'
    id_ = identity(row) if key else str(n)
    status = 'keep'
    number = None
    if not id_ or not id_.strip() or not g or not g.strip():
        status = 'missing key/group'
    elif id_ in conflicts:
        status = 'key conflict'
    elif unit_col and rec[unit_col] not in rates:
        status = 'unknown unit'
    elif raw is None or not raw.strip() or raw.strip() in missing:
        status = 'SQL NULL' if raw is None else 'blank' if not raw.strip() else 'sentinel'
    else:
        try:
            # Decimal tolerates arbitrary underscores, including consecutive separators.
            if '_' in raw:
                raise InvalidOperation
            original = Decimal(raw)
            multiplier=rates[rec[unit_col]] if unit_col else factor
            with localcontext() as ctx:
                ctx.prec=max(ctx.prec,len(original.as_tuple().digits)+len(multiplier.as_tuple().digits))
                number = original*multiplier
            if original in numeric_missing:
                number = None
                status = 'sentinel'
            elif not number.is_finite() or not math.isfinite(float(number)) or (original and float(number)==0):
                status = 'nonfinite'
                number = None
            elif ('min' in cfg and number<cfg['min']) or ('max' in cfg and number>cfg['max']):
                status = 'outside hard bounds'
            elif key and cfg.get('dedup') is True and id_ in first:
                status = 'merged into '+str(first[id_])
        except InvalidOperation:
            status = 'parse error'
        except (DecimalException,OverflowError):
            number=None
            status='sentinel' if original in numeric_missing else 'numeric overflow'
    if status=='keep':
        first[id_] = n
        converted=row.copy()
        if unit_col:converted[fields.index(unit_col)]=cfg['unit']
        converted[fields.index(value)]=str(number)
        for field,v in zip(fields,converted):
            if v is None:
                nulls.append([n,len(kept)+1,field])
        kept.append(['' if v is None else v for v in converted])
        groups[g].append((n,float(number)))
    ledger.append([n,id_,g,raw,str(number) if number is not None else '',status])
table('ledger.csv',['record','key','group','raw','converted','status'],ledger)
if unit_col:
    table('units.csv',['record','unit','factor','target','status'],
          [[entry[0],r[fields.index(unit_col)],rates.get(r[fields.index(unit_col)],''),cfg['unit'],entry[-1]] for r,entry in zip(rows,ledger)])
clean_fields=fields.copy()
target=cfg.get('output_value',value)
if not target.strip() or (target!=value and target in fields):
    raise ValueError('invalid output column')
clean_fields[fields.index(value)]=target
table('cleaned.csv',clean_fields,kept)
if 'table' in cfg:
    table('sql_nulls.csv',['source_record','cleaned_record','column'],nulls)
with (out/'cleaned.csv').open(encoding='utf8',newline='') as f:
    if list(csv.reader(f))!=[clean_fields]+kept:
        raise ValueError('round trip mismatch')
quality = dict(rows=len(rows), kept=len(kept), outcomes=Counter(x[-1] for x in ledger),
               unit=cfg.get('unit'), endpoint=value,output_value=target)
save('quality.json',quality)
# Keep every raw column, including rejected records. Never rewrite the source.
meta=['source_record','clean_record','status','converted_value']
while set(meta).intersection(fields):
    meta=['_'+h for h in meta]
trace=[]
destinations={}
rejected=[]
for row,entry in zip(rows,ledger):
    n,ident,g,raw,converted,status=entry
    if status=='keep':
        destinations[n]=len(destinations)+1
        dest=destinations[n]
    elif status.startswith('merged into '):
        dest=destinations[int(status.split()[-1])]
    else:
        dest=''
        rejected.append([n,dest,status,converted]+row)
    trace.append([n,dest,status,converted]+row)
if len(destinations)!=len(kept) or len(trace)!=len(rows):
    raise ValueError('disposition mismatch')
table('lineage.csv',meta+fields,trace)
table('quarantine.csv',meta+fields,rejected)
if 'table' in cfg:
    table('source_nulls.csv',['source_record','field'],
          ([n,col] for n,row in enumerate(rows,1) for col,x in zip(fields,row) if x is None))
profile=[]
for j,col in enumerate(fields):
    vals=[r[j] for r in rows]
    nonblank=[x for x in vals if x is not None and x.strip()]
    profile.append([col,clean_fields[j],len(vals),vals.count(None),len(vals)-len(nonblank)-vals.count(None),
                    len(set(nonblank)),sum(v!=v.strip() for v in nonblank),len(kept)])
table('fields.csv',['source','output','rows','sql_null','blank','distinct_nonblank_raw','outer_spaces','kept_rows'],profile)
save('decisions.json',dict(input_rows=len(rows),output_rows=len(kept),quarantined=len(rejected),
     merged=len(rows)-len(kept)-len(rejected),exact_duplicate_excess=len(rows)-len(set(map(tuple,rows))),
     key=key,conflict_keys=len(conflicts),unit=cfg.get('unit'),scale={k:str(v) for k,v in rates.items()} if unit_col else str(factor)))
if not kept:
    raise ValueError('no usable measurements; inspect ledger')
checkpoint('clean')
if cfg.get('stop')=='clean':
    sys.exit(0)
summary = {}
for g,points in groups.items():
    x = [v for _,v in points]
    summary[g] = dict(n=len(x),mean=statistics.mean(x),median=statistics.median(x),
                      sd=statistics.stdev(x) if len(x)>1 else None,
                      min=min(x),max=max(x),records=[n for n,_ in points])
    if len(x)>1:
        q1,_,q3=statistics.quantiles(x,method='inclusive')
        summary[g].update(q1=q1,q3=q3)
save('summary.json',summary)
report = [f"{target} ({cfg.get('unit','unit unspecified')})",f"Kept {len(kept)}/{len(rows)}"]
for g,s in summary.items():
    report.append(f"{g}: n={s['n']}, mean={s['mean']:.8g}, sample SD={s['sd']}")
if 'welch' in cfg:
    import scipy
    from scipy import stats
    log['scipy']=scipy.__version__
    a,b=cfg['welch']
    if a==b or not key or len(first)!=len(kept) or cfg.get('independent') is not True:
        raise ValueError('Welch requires distinct groups and confirmed independent unique units')
    if a not in groups or b not in groups:
        raise ValueError('unknown or empty contrast group')
    x,y=([v for _,v in groups[t]] for t in (a,b))
    if min(len(x),len(y))<2 or min(statistics.variance(x),statistics.variance(y))<=0:
        raise ValueError('insufficient variation or n')
    u,v=statistics.variance(x)/len(x),statistics.variance(y)/len(y)
    df=(u+v)**2/(u*u/(len(x)-1)+v*v/(len(y)-1))
    delta=statistics.mean(x)-statistics.mean(y)
    se=math.sqrt(u+v)
    test=stats.ttest_ind(x,y,equal_var=False)
    if not math.isclose(delta/se,float(test.statistic),abs_tol=1e-10,rel_tol=1e-8):
        raise ValueError('independent calculation mismatch')
    radius=float(stats.t.ppf(.975,df))*se
    def finite(x):
        return float(x) if math.isfinite(x) else None
    res=dict(contrast=[a,b],difference=delta,se=se,df=df,t=delta/se,
             two_sided_p=float(test.pvalue) or None,p_underflow=bool(test.pvalue==0),
             ci95=[delta-radius,delta+radius],
             shapiro_p=[finite(stats.shapiro(z).pvalue) if 3<=len(z)<=5000 else None for z in (x,y)],
             levene_median_p=finite(stats.levene(x,y,center='median').pvalue))
    save('welch.json',res)
    ptext=f'={test.pvalue:.6g}' if test.pvalue else ' below floating-point resolution'
    report.append(f"{a} minus {b}: {delta:.8g}, 95% CI {res['ci95']}, two-sided Welch p{ptext}")
checkpoint('summarize')
if cfg.get('plot'):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    log['matplotlib']=matplotlib.__version__
    from matplotlib import font_manager
    from matplotlib.ft2font import FT2Font
    label=target+' ('+cfg['unit']+')' if cfg.get('unit') else target
    text=label+''.join(groups)
    fonts=[cfg['font']] if cfg.get('font') else ['DejaVu Sans','Noto Sans CJK SC','Microsoft YaHei','SimHei','WenQuanYi Zen Hei']
    for family in fonts:
        try:
            path=font_manager.findfont(family,fallback_to_default=False)
        except ValueError:
            continue
        face=FT2Font(path)
        if all(c.isspace() or face.get_char_index(ord(c)) for c in text):
            log['font']=family
            matplotlib.rcParams['font.family']=[family,'DejaVu Sans']
            break
    else:
        raise ValueError('missing glyphs; choose an installed font with font in rules.json')
    fig,ax=plt.subplots(figsize=(min(16,max(7,len(groups)*.9)),4),layout='constrained')
    marks=[]
    for j,(g,points) in enumerate(groups.items()):
        values=sorted(points,key=lambda p:p[1])
        xs=[j+.26*((k*.61803398875)%1-.5) for k in range(len(values))]
        artist=ax.scatter(xs,[v for n,v in values],s=16,alpha=.65,color='#14617A')
        if len(artist.get_offsets())!=len(values):
            raise ValueError('mark count')
        for (n,v),(xp,yp) in zip(values,artist.get_offsets()):
            if v!=yp: raise ValueError('mark mismatch')
            marks.append([n,g,xp,yp])
        ax.plot([j-.23,j+.23],[summary[g]['mean']]*2,color='#A64017',lw=2.5)
    table('marks.csv',['record','group','display_x','value'],marks)
    ax.set_xticks(range(len(groups)),list(groups))
    ax.set_ylabel(label)
    for rotation in (0,45,90):
        ax.tick_params(axis='x',labelrotation=rotation)
        fig.canvas.draw()
        boxes=[t.get_window_extent(fig.canvas.get_renderer()) for t in ax.get_xticklabels()]
        if not any(a.overlaps(b) for a,b in zip(boxes,boxes[1:])):
            break
    else:
        raise ValueError('split crowded categories across panels')
    ax.spines[['right','top']].set_visible(False)
    fig.savefig(out/'points.pdf')
    fig.savefig(out/'points.png',dpi=300)
    report.append('One point per retained record. Horizontal jitter only. Bars denote arithmetic means.')
    checkpoint('plot')
(out/'report.txt').write_text('\n'.join(report)+'\n',encoding='utf8')
checkpoint('report')

