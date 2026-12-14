"""One numeric endpoint. Usage: python analyze.py input rules.json fresh_dir"""
import csv, hashlib, json, math, platform, sqlite3, statistics, sys
from collections import Counter, defaultdict
from decimal import Decimal, DecimalException, InvalidOperation, localcontext
from pathlib import Path

source, rules, out = map(Path, sys.argv[1:])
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
def unique_rules(pairs):
    data={}
    for k,v in pairs:
        if k in data:
            raise ValueError('duplicate option: '+k)
        data[k]=v
    return data

cfg=json.loads(log['rules'],parse_float=Decimal,object_pairs_hook=unique_rules)
if not isinstance(cfg,dict):
    raise ValueError('expected a rules object')
allowed=set('value group key table output_value missing dedup scale min max unit stop independent welch plot font alternative confidence'.split())
if 'alternative' in cfg or 'confidence' in cfg:
    if 'welch' not in cfg:raise ValueError('alternative and confidence require Welch')
    from inference import options
    options(cfg)
allowed.update(('unit_field','unit_factors'))
unknown=sorted(set(cfg)-allowed)
if unknown:
    raise ValueError('unsupported options: '+', '.join(unknown)+'; implement separately before reporting')
for option in ('plot','dedup','independent'):
    if option in cfg and type(cfg[option]) is not bool:
        raise ValueError('boolean required: '+option)
if 'stop' in cfg and (cfg['stop']!='clean' or cfg.get('plot') or 'welch' in cfg):
    raise ValueError('invalid stop stage or requested steps after cleaning')
if 'font' in cfg and not cfg.get('plot'):
    raise ValueError('font requires plot')
if 'welch' in cfg:
    pair=cfg['welch']
    if not (cfg.get('group') and isinstance(pair,list) and len(pair)==2 and
            all(isinstance(x,str) and x.strip() for x in pair) and pair[0]!=pair[1]):
        raise ValueError('Welch requires two explicit distinct group names')
for k in ('min','max'):
    if k in cfg and (type(cfg[k]) not in (int,Decimal) or not Decimal(cfg[k]).is_finite()):
        raise ValueError('invalid bound: '+k)
if 'min' in cfg and 'max' in cfg and cfg['min']>cfg['max']:
    raise ValueError('reversed bounds')
log['requested_steps']=['read','clean']
if 'stop' not in cfg:
    log['requested_steps']+=['summarize']+(['plot'] if cfg.get('plot') else [])+['report']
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
    from inference import options,interval,describe
    alternative,level=options(cfg)
    test=stats.ttest_ind(x,y,equal_var=False,alternative=alternative)
    if not math.isclose(delta/se,float(test.statistic),abs_tol=1e-10,rel_tol=1e-8):
        raise ValueError('independent calculation mismatch')
    bounds=interval(cfg,delta,se,df)
    def finite(x):
        return float(x) if math.isfinite(x) else None
    res=dict(contrast=[a,b],difference=delta,se=se,df=df,t=delta/se,
             p=float(test.pvalue) or None,p_underflow=bool(test.pvalue==0),
             ci=bounds,alternative=alternative,confidence=level,
             shapiro_p=[finite(stats.shapiro(z).pvalue) if 3<=len(z)<=5000 else None for z in (x,y)],
             levene_median_p=finite(stats.levene(x,y,center='median').pvalue))
    if alternative=='two-sided':
        res['two_sided_p']=res['p']
        if level==.95: res['ci95']=bounds
    # Keep the established default schema and rounding for downstream reports.
    default_welch='alternative' not in cfg and 'confidence' not in cfg
    if default_welch:
        radius=float(stats.t.ppf(.975,df))*se
        res['ci95']=[delta-radius,delta+radius]
        for option in ('ci','confidence','alternative','p'):
            del res[option]
    save('welch.json',res)
    ptext=f'={test.pvalue:.6g}' if test.pvalue else ' below floating-point resolution'
    description=f"95% CI {res['ci95']}, two-sided" if default_welch else describe(cfg,bounds)
    report.append(f"{a} minus {b}: {delta:.8g}, {description} Welch p{ptext}")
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
if cfg.get('plot'):
    import html
    def load_json(name):
        return json.loads((out/name).read_text(encoding='utf8'))
    def cells(name):
        with (out/name).open(encoding='utf8',newline='') as file:
            return list(csv.DictReader(file))
    steps=cells('ledger.csv')
    clean=cells('cleaned.csv')
    labels=[s for s in steps if s['status']=='keep']
    marks=cells('marks.csv')
    q=load_json('quality.json')
    if len(clean)!=len(labels) or len(marks)!=len(clean) or len(clean)!=q['kept'] or len(steps)!=q['rows']:
        raise ValueError('source, ledger, table or plot count mismatch')
    expected={s['record']:(s['group'],float(s['converted'])) for s in labels}
    actual={m['record']:(m['group'],float(m['value'])) for m in marks}
    if expected!=actual:
        raise ValueError('point mismatch')
    by_group=defaultdict(list)
    for step,row in zip(labels,clean):
        g=row[group] if group else 'all'
        val=float(row[target])
        if (g,val)!=expected[step['record']]:
            raise ValueError('table mapping mismatch')
        by_group[g].append(val)
    verified=load_json('summary.json')
    if set(by_group)!=set(verified):
        raise ValueError('group mismatch')
    def esc(x):
        return html.escape(str(x))
    parts=['<!doctype html><meta charset="utf-8"><title>Analysis</title>',
           '<style>body{max-width:960px;margin:3em auto;font:16px/1.5 system-ui;color:#163040}td,th{padding:.35em 1em;text-align:right;border-bottom:1px solid #ddd}img{max-width:100%}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style>',
           '<h1>'+esc(target)+' · '+esc(q['unit'] or 'unit unspecified')+'</h1>',
           f"<p>Retained {len(clean)} of {len(steps)} records. Excluded {len(steps)-len(clean)}.</p>",
           '<p>'+esc(json.dumps(q['outcomes'],ensure_ascii=False))+'</p>',
           '<table><tr><th>Group</th><th>n</th><th>Mean</th><th>SD</th><th>Median</th><th>Min</th><th>Max</th></tr>']
    for g,vals in by_group.items():
        s=verified[g]
        if s['n']!=len(vals) or not math.isclose(s['mean'],math.fsum(vals)/len(vals),abs_tol=1e-12):
            raise ValueError('summary mismatch')
        row=[g,s['n']]+['—' if s[k] is None else format(s[k],'.7g') for k in ('mean','sd','median','min','max')]
        parts.append('<tr>'+''.join('<td>'+esc(v)+'</td>' for v in row)+'</tr>')
    parts.append('</table><p>Sample SD unavailable for n=1. Points are retained rows, not necessarily independent units.</p>')
    if 'welch' in cfg:
        test=load_json('welch.json')
        a,b=test['contrast']
        if not math.isclose(test['difference'],verified[a]['mean']-verified[b]['mean']):
            raise ValueError('contrast mismatch')
        pvalue=test.get('p',test.get('two_sided_p')) if not test['p_underflow'] else 'below floating-point resolution'
        label=f"95% CI {test['ci95']}, Welch two-sided" if default_welch else describe(cfg,test['ci'])+' Welch'
        parts.append('<p>'+esc(f"{a} minus {b}: {test['difference']:.7g}, {label} p={pvalue}")+'</p>')
    else:
        parts.append('<p>Descriptive only. No causal or population inference.</p>')
    parts.extend(['<img src="points.png" alt="Grouped observations"><p>Horizontal jitter only. Orange lines show group means.</p>',
                  '<a href="cleaned.csv">Clean data</a> · <a href="ledger.csv">Disposition</a> · <a href="marks.csv">Point map</a> · <a href="stages.json">Run log</a>',
                  '<h2>Source and rules</h2><pre>'+esc(log['input_sha256']+'\n'+log.get('sql','CSV')+'\n'+log['rules'])+'</pre>'])
    if unit_col:
        conversions=cells('units.csv')
        if len(conversions)!=len(steps) or any(row[unit_col]!=cfg['unit'] for row in clean):
            raise ValueError('converted unit mismatch')
        parts.append('<p><a href="units.csv">Source units and conversion factors</a></p>')
    (out/'report.html').write_text('\n'.join(parts),encoding='utf8')
if log['completed']+['report']!=log['requested_steps']:
    raise ValueError('requested steps not completed')
checkpoint('report')

