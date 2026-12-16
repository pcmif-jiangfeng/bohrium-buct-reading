"""Conservative wide-table QC. Only explicitly authorized formats and unit factors."""
import csv
import hashlib
import json
import re
import sys
from collections import Counter
from decimal import Decimal, DecimalException, Inexact, Subnormal, localcontext
from pathlib import Path

number = re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?')
groups = re.compile(r'[+-]?[0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]+)?')
comma = re.compile(r'[+-]?[0-9]+,[0-9]+')

def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError('duplicate JSON key')
    return dict(pairs)

def decimal(value):
    if not number.fullmatch(str(value)):
        raise ValueError('invalid decimal rule')
    return Decimal(value)

def validate(metrics, fields):
    units = set()
    for field, rule in metrics.items():
        if field not in fields or not isinstance(rule, dict) or set(rule)-{
            'min','max','missing','format','unit_field','unit','factors','rule_id'}:
            raise ValueError('unknown field or option: '+field)
        if rule.get('format','plain') not in ('plain','comma_decimal','comma_groups'):
            raise ValueError('unknown numeric format')
        missing = rule.get('missing',[])
        if not isinstance(missing,list) or not all(isinstance(v,str) for v in missing):
            raise ValueError('use exact string missing codes')
        for key in ('min','max'):
            if key in rule:
                rule[key] = decimal(rule[key])
        if 'min' in rule and 'max' in rule and rule['min'] > rule['max']:
            raise ValueError('reversed bounds')
        if {'unit_field','unit','factors'} & rule.keys():
            u, target, rates = rule['unit_field'], rule['unit'], rule['factors']
            if u not in fields or u in metrics or u in units or not isinstance(rates,dict):
                raise ValueError('need dedicated source unit column for '+field)
            units.add(u)
            if not isinstance(target,str) or not target.strip() or target not in rates:
                raise ValueError('need target unit identity')
            for label, factor in rates.items():
                rates[label] = decimal(factor)
                if not label.strip() or rates[label] <= 0:
                    raise ValueError('invalid unit mapping')
            if rates[target] != 1:
                raise ValueError('target factor must equal 1')

def decide(raw, unit, rule):
    if not raw.strip() or raw in rule.get('missing',[]):
        return raw, unit, 'missing'
    value = raw
    fmt = rule.get('format')
    if fmt=='comma_decimal' and comma.fullmatch(raw):
        value = raw.replace(',','.')
    elif fmt=='comma_groups' and groups.fullmatch(raw):
        value = raw.replace(',','')
    if not number.fullmatch(value):
        return raw, unit, 'invalid'
    try:
        x = Decimal(value)
    except DecimalException:
        return raw, unit, 'numeric range'
    target = rule.get('unit',unit)
    if 'factors' in rule:
        if unit not in rule['factors']:
            return raw, unit, 'unknown unit'
        rate = rule['factors'][unit]
        if unit != target:
            try:
                with localcontext() as ctx:
                    ctx.prec = len(x.as_tuple().digits)+len(rate.as_tuple().digits)
                    ctx.traps[Inexact] = ctx.traps[Subnormal] = True
                    x *= rate
            except DecimalException:
                return raw, unit, 'numeric range'
            value = str(x)
            if '.' in value and 'E' not in value:
                value = value.rstrip('0').rstrip('.')
    if ('min' in rule and x < rule['min']) or ('max' in rule and x > rule['max']):
        return raw, unit, 'bounds'
    if value in rule.get('missing',[]):
        return raw, unit, 'ambiguous missing code'
    status = 'normalized' if raw!=value else 'keep'
    return value, target, 'converted' if target!=unit else status

def main(src, rules, out):
    cfg = json.loads(rules, parse_float=Decimal, object_pairs_hook=unique)
    if set(cfg)!={'metrics'} or not isinstance(cfg['metrics'],dict) or not cfg['metrics']:
        raise ValueError('expected non-empty metrics')
    metrics = cfg['metrics']
    with src.open(encoding='utf-8-sig',newline='') as f:
        fields,*rows = csv.reader(f, strict=True)
    if not rows or not all(c.strip() for c in fields) or len(set(fields))!=len(fields) or any(len(r)!=len(fields) for r in rows):
        raise ValueError('empty or malformed table')
    validate(metrics, fields)
    ledger = [['record','metric','raw','raw_unit','output','output_unit','status']]
    counts = {field: Counter() for field in metrics}
    audit = [['record','field','old','new','action','reason','rule_id']]
    changed = Counter()
    index = {field:i for i,field in enumerate(fields)}
    def missing_counts():
        totals={}
        for field,j in index.items():
            codes=set(metrics.get(field,{}).get('missing',[]))
            totals[field]=sum(not r[j].strip() or r[j] in codes for r in rows)
        return totals
    before=missing_counts()
    exact_duplicates=len(rows)-len({tuple(row) for row in rows})
    for i,row in enumerate(rows,1):
        for field,rule in metrics.items():
            j = index[field]
            u = index.get(rule.get('unit_field'))
            raw,unit = row[j], row[u] if u is not None else ''
            value,target,status = decide(raw,unit,rule)
            row[j] = value
            if u is not None:
                row[u] = target
            counts[field][status] += 1
            ledger.append([str(i),field,raw,unit,value,target,status])
            rule_id=str(rule.get('rule_id',field))
            if raw!=value:
                audit.append([str(i),field,raw,value,'change',status,rule_id])
                changed[field]+=1
            if unit!=target:
                audit.append([str(i),fields[u],unit,target,'change','unit',rule_id])
                changed[fields[u]]+=1
            if status not in ('keep','normalized','converted'):
                col=fields[u] if status=='unknown unit' else field
                old=row[index[col]]
                audit.append([str(i),col,old,old,'review',status,rule_id])
    out.mkdir(parents=True,exist_ok=False)
    review = [r for r in ledger[1:] if r[-1] not in ('keep','converted','normalized')]
    if len(audit)-1 != sum(changed.values())+len(review):
        raise ValueError('inconsistent change counts')
    for name,content in [('cleaned',[fields,*rows]),('ledger',ledger),('review',[ledger[0],*review]),('audit',audit)]:
        with (out/(name+'.csv')).open('w',encoding='utf8',newline='') as f:
            csv.writer(f).writerows(content)
        with (out/(name+'.csv')).open(encoding='utf8',newline='') as f:
            if list(csv.reader(f)) != content:
                raise ValueError('round trip mismatch: '+name)
    after=missing_counts()
    flagged=Counter(row[1] for row in audit[1:] if row[4]=='review')
    by_field={f:dict(changed=changed[f],review=flagged[f],
                     missing_before=before[f],missing_after=after[f],
                     missing_rate_before=before[f]/len(rows),missing_rate_after=after[f]/len(rows))
              for f in fields}
    report = dict(rows=len(rows),metrics=counts,review_cells=len(review),fields=by_field,
                  exact_duplicate_rows=exact_duplicates,
                  scope='Missing = blank or exact declared code. Review counts refer to audit cells. Unknown units also invalidate the linked measure. Duplicate rows counted after first occurrence, not removed.',
                  input_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),
                  changes_by_field={f:changed[f] for f in fields},
                  changed_cells=sum(changed.values()),
                  rerun='python run.py raw.csv fresh_directory',
                  rules_sha256=hashlib.sha256(rules.encode('utf8')).hexdigest())
    (out/'quality.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print('Unresolved cells retained verbatim:',len(review))

if __name__=='__main__':
    src,spec,out=map(Path,sys.argv[1:])
    rules=spec.read_text(encoding='utf-8-sig')
    main(src,rules,out)
    # Embed only the rule text as a quoted string, never the case data or results.
    body=Path(__file__).read_text(encoding='utf8').split("\nif __name__==",1)[0]
    entry="\nif __name__=='__main__':\n    src,out=map(Path,sys.argv[1:])\n    main(src,"+repr(rules)+",out)\n"
    (out/'run.py').write_text(body+entry,encoding='utf8')
