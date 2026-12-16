"""The sign is always first minus second; choose the direction before inspecting data."""
from decimal import Decimal
import math

def options(cfg):
    alt=cfg.get('alternative','two-sided')
    level=cfg.get('confidence',Decimal('.95'))
    if alt not in ('two-sided','less','greater'):
        raise ValueError('invalid alternative')
    if type(level) not in (int,Decimal,float) or not 0<float(level)<1:
        raise ValueError('confidence must be a number strictly between 0 and 1')
    return alt,float(level)

def interval(cfg,delta,se,df):
    from scipy import stats
    alt,level=options(cfg)
    h=float(stats.t.isf((1-level)/(2 if alt=='two-sided' else 1),df))*se
    if not math.isfinite(h):raise ValueError('unrepresentable confidence limit')
    return [None if alt=='less' else delta-h,None if alt=='greater' else delta+h]

def describe(cfg,bounds):
    alt,level=options(cfg)
    low,high=bounds
    return f"{level*100:.8g}% CI [{low if low is not None else '-inf'}, {high if high is not None else '+inf'}], {alt}"
