"""Profile CSV without inferring semantic missing values."""
import csv, hashlib, json, sys
from pathlib import Path
from collections import Counter

def profile(p):
    with p.open(encoding='utf-8-sig', newline='') as f:
        reader=csv.reader(f, strict=True)
        header=next(reader)
        if not header or len(set(header))!=len(header):
            raise ValueError('missing or duplicate headers')
        rows=Counter()
        empty=Counter()
        for row in reader:
            if len(row)!=len(header):
                raise ValueError(f'ragged record ending at line {reader.line_num}')
            rows[tuple(row)]+=1
            empty.update(k for k,v in zip(header,row) if not v.strip())
    return dict(file=p.name,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
                columns=header,records=sum(rows.values()),blank=empty,
                identical_excess=sum(rows.values())-len(rows))
print(json.dumps([profile(Path(x)) for x in sys.argv[1:]],ensure_ascii=False,indent=2))

