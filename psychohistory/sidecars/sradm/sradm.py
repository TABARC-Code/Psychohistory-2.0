# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
"""SRADM research prototype. No crisis probabilities are inferred from exposure."""
from dataclasses import dataclass
from datetime import date
from math import isfinite, sqrt
from statistics import median
import csv, json, argparse
from pathlib import Path


def nonnegative(x):
    if not isfinite(x) or x < 0:
        raise ValueError('Expected finite non-negative value')
    return x


def fraction(x):
    if not 0 <= x <= 1:
        raise ValueError('Expected fraction in [0,1]')
    return x


@dataclass(frozen=True)
class Exposure:
    id: str
    amount: float
    reset_month: date | None
    document_date: date
    available_from: date | None
    source: str
    def __post_init__(self):
        nonnegative(self.amount)
        if self.available_from and self.available_from < self.document_date:
            raise ValueError('Availability predates document')
        if self.reset_month and self.reset_month.day != 1:
            raise ValueError('Month buckets must start on day 1')


def eligible(rows, as_of, exploratory=False):
    """Unknown release dates are excluded unless explicitly using document-date mode."""
    out = []
    for row in rows:
        if row.document_date > as_of: continue
        if row.available_from is not None:
            if row.available_from <= as_of: out.append(row)
        elif exploratory:
            out.append(row)
    if len({r.id for r in out}) != len(out):
        raise ValueError('Duplicate exposure IDs')
    return out


def shift_month(d, n):
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return date(y, m + 1, 1)


def trigger_window(rows, start, months):
    if start.day != 1 or not isinstance(months, int) or months < 1:
        raise ValueError('Use a first-of-month date and positive integer months')
    total = sum(r.amount for r in rows)
    if total <= 0: return None
    end = shift_month(start, months)
    amount = sum(r.amount for r in rows if r.reset_month and start <= r.reset_month < end)
    return {'start': str(start), 'end_exclusive': str(end), 'exposure': amount,
            'denominator': total, 'share': amount / total}


def peak_window(rows, earliest, months):
    if earliest.day != 1 or not isinstance(months, int) or months < 1:
        raise ValueError('Use a first-of-month date and positive integer months')
    dates = [r.reset_month for r in rows if r.reset_month and r.reset_month >= earliest]
    if not dates: return None
    starts = {earliest} | {max(earliest, shift_month(d, 1-months)) for d in dates}
    results = [trigger_window(rows, d, months) for d in sorted(starts)]
    return max((r for r in results if r is not None), key=lambda r:r['share'], default=None)


def robust_z(x, history):
    if not isfinite(x) or not history or any(not isfinite(v) for v in history):
        raise ValueError('Finite observation and non-empty finite history required')
    centre = median(history)
    mad = median([abs(v-centre) for v in history])
    return None if mad == 0 else .67449 * (x-centre)/mad


def evidence_bounds(groups):
    """Groups: (weight, score or None). Missing risk stays unknown; no renormalisation."""
    groups = list(groups)
    for w,s in groups:
        fraction(w)
        if s is not None: fraction(s)
    if abs(sum(w for w,s in groups)-1) > 1e-9:
        raise ValueError('Weights must sum to one')
    low = sum(w*s for w,s in groups if s is not None)
    missing = sum(w for w,s in groups if s is None)
    return {'lower': low, 'upper': min(1, low+missing), 'coverage': 1-missing}


def forecast_metrics(pairs, threshold, false_negative_cost=1, false_positive_cost=1):
    fraction(threshold); nonnegative(false_negative_cost); nonnegative(false_positive_cost)
    pairs = list(pairs)
    if not pairs: raise ValueError('No matured forecasts')
    tp=fp=tn=fn=0; brier=0
    for p,y in pairs:
        fraction(p)
        if y not in (0,1): raise ValueError('Binary outcome required')
        brier+=(p-y)**2
        if p>=threshold:
            if y: tp+=1
            else: fp+=1
        elif y: fn+=1
        else: tn+=1
    return dict(tp=tp,fp=fp,tn=tn,fn=fn,brier=brier/len(pairs),
        loss=(false_negative_cost*fn+false_positive_cost*fp)/len(pairs),
        precision=tp/(tp+fp) if tp+fp else None,
        recall=tp/(tp+fn) if tp+fn else None)


def load(path):
    with open(path, newline='', encoding='utf-8') as f:
        return [Exposure(r['id'],float(r['amount']),date.fromisoformat(r['reset_month']) if r['reset_month'] else None,
            date.fromisoformat(r['document_date']),date.fromisoformat(r['available_from']) if r['available_from'] else None,r['source']) for r in csv.DictReader(f)]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--as-of',required=True,type=date.fromisoformat)
    p.add_argument('--months',type=int,default=4)
    p.add_argument('--data',type=Path,default=Path(__file__).parent/'data'/'ks6.csv')
    p.add_argument('--exploratory',action='store_true',help='Allow document date as proxy for unverified release date')
    a=p.parse_args(); rows=eligible(load(a.data),a.as_of,a.exploratory)
    # Start on the next full month to avoid claiming exact intra-month timing.
    earliest=shift_month(a.as_of.replace(day=1),1)
    result={'mode':'exploratory_document_date' if a.exploratory else 'strict_point_in_time','as_of':str(a.as_of),
            'eligible_records':len(rows),'peak':peak_window(rows,earliest,a.months),
            'warning':'Scheduled cut-off-date principal only; not future outstanding balance, losses or crisis probability.'}
    print(json.dumps(result,indent=2))

if __name__=='__main__': main()
