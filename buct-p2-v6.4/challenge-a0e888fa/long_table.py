"""Dictionary-driven long-form measurements. Copy as run.py only for matching work orders."""
import csv
import json
import re
import sys
from collections import Counter
from decimal import Decimal, localcontext, Inexact, Subnormal
from pathlib import Path

# Align these names and codes with the work order in a working copy.
DATA, DICT = 'records.csv', 'dictionary.csv'
METRIC, VALUE, UNIT = 'metric', 'value', 'unit'
MISSING = {'', 'NA', 'ND'}
NUMBER = re.compile(r'[+-]?[0-9]+(?:[.,][0-9]+)?')

def load(path, required):
    with path.open(encoding='utf-8-sig', newline='') as f:
        header,*body = csv.reader(f,strict=True)
    if not required.issubset(header) or len(header)!=len(set(header)) or not all(header):
        raise ValueError(f'check fields in {path.name}')
    if not body or any(len(r)!=len(header) for r in body):
        raise ValueError(f'empty or ragged {path.name}')
    return header,[dict(zip(header,r)) for r in body]

def dictionary(path):
    _,spec = load(path,{METRIC,'target','other','factor','ceiling'})
    rules={}
    for row in spec:
        key,target,other = row[METRIC],row['target'],row['other']
        scale,hi = Decimal(row['factor']),Decimal(row['ceiling'])
        lo=Decimal(row.get('floor','0'))
        if not all(v.is_finite() for v in (scale,lo,hi)) or scale<=0 or lo>hi:
            raise ValueError(f'invalid range or factor for {key}')
        if not all(s.strip() for s in (key,target,other)) or other==target:
            raise ValueError(f'check unit labels for {key}')
        base,lower,upper,rates=rules.setdefault(key,(target,lo,hi,{target:Decimal(1)}))
        if (base,lower,upper)!=(target,lo,hi) or other in rates:
            raise ValueError(f'ambiguous rule for {key} / {other}')
        rates[other]=scale
    return rules

def decide(row,rules):
    raw,unit=row[VALUE],row[UNIT]
    rule=rules.get(row[METRIC])
    if rule is None:return METRIC,'unknown_metric'
    if raw in MISSING:return VALUE,'missing'
    if not NUMBER.fullmatch(raw):return VALUE,'invalid'
    target,lo,hi,rates=rule
    if unit not in rates:return UNIT,'unknown_unit'
    x=Decimal(raw.replace(',','.'))
    factor=rates[unit]
    with localcontext() as ctx:
        ctx.prec=len(x.as_tuple().digits)+len(factor.as_tuple().digits)
        ctx.traps[Inexact]=ctx.traps[Subnormal]=True
        y=x*factor
    if not lo<=y<=hi:return VALUE,'bounds'
    # Update the value and its unit together only after all checks have passed.
    if unit!=target or ',' in raw:
        text=format(y,'f') if y else '0'
        row[VALUE]=text.rstrip('0').rstrip('.') if '.' in text else text
        row[UNIT]=target
    return None

def main(src,out):
    rules=dictionary(src/DICT)
    fields,rows=load(src/DATA,{METRIC,VALUE,UNIT})
    duplicates=len(rows)-len({tuple(r.values()) for r in rows})
    audit=[]
    metrics={}
    for n,row in enumerate(rows,1):
        stats=metrics.setdefault(row[METRIC],dict(rows=0,changed_cells=0,issues=0))
        stats['rows']+=1
        original=row.copy()
        issue=decide(row,rules)
        if issue:
            field,reason=issue
            audit.append([n,field,row[field],row[field],reason])
            stats['issues']+=1
        else:
            for field in (VALUE,UNIT):
                if row[field]!=original[field]:
                    audit.append([n,field,original[field],row[field],'change'])
                    stats['changed_cells']+=1
    out.mkdir(parents=True,exist_ok=False)
    with (out/'cleaned.csv').open('w',encoding='utf8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    with (out/'audit.csv').open('w',encoding='utf8',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['record','field','old','new','reason'])
        writer.writerows(audit)
    report=dict(rows=len(rows),exact_duplicate_rows=duplicates,metrics=metrics,
                reasons=Counter(r[-1] for r in audit),record_origin='1-based data record, excluding header')
    (out/'quality.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')

if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
