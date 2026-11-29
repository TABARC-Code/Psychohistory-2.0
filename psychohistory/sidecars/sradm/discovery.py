# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
"""Point-in-time evidence acquisition and exploratory anomaly discovery."""
from dataclasses import dataclass, asdict
from datetime import date
from math import isfinite, log
from pathlib import Path
from collections import defaultdict
from urllib.parse import urlencode
from urllib.request import urlopen
import argparse, csv, hashlib, json, os, re
from .sradm import robust_z, shift_month

FRED_ENDPOINT = 'https://api.stlouisfed.org/fred/series/observations'

@dataclass(frozen=True)
class Observation:
    series: str
    period: date
    vintage: date
    value: float | None
    source: str
    digest: str
    def __post_init__(self):
        if not self.series or not self.source or not re.fullmatch('[0-9a-f]{64}', self.digest):
            raise ValueError('Incomplete provenance')
        if self.period > self.vintage:
            raise ValueError('Future observation is not realised evidence')
        if self.value is not None and not isfinite(self.value):
            raise ValueError('Non-finite observation')


def snapshot(rows, as_of):
    """Latest eligible version of each observation; reject contradictory same-vintage values."""
    versions = {}; out = {}
    for r in rows:
        if r.vintage > as_of: continue
        key = (r.series, r.period, r.vintage)
        if key in versions and versions[key].value != r.value:
            raise ValueError('Conflicting same-vintage observations')
        versions[key] = r
        pair = key[:2]
        if pair not in out or out[pair].vintage < r.vintage:
            out[pair] = r
    return sorted(out.values(), key=lambda r:(r.series,r.period))


def parse_fred(raw, series, as_of):
    """Require a complete single-date real-time response, not current revised values."""
    obj = json.loads(raw)
    if obj.get('realtime_start') != str(as_of) or obj.get('realtime_end') != str(as_of):
        raise ValueError('Response vintage does not match requested snapshot')
    obs = obj['observations']
    if obj.get('offset') != 0 or obj.get('count') != len(obs):
        raise ValueError('Incomplete or paginated response')
    digest = hashlib.sha256(raw).hexdigest()
    out = []
    for item in obs:
        if item['realtime_start'] != str(as_of) or item['realtime_end'] != str(as_of):
            raise ValueError('Row vintage mismatch')
        value = None if item['value'] == '.' else float(item['value'])
        out.append(Observation(series,date.fromisoformat(item['date']),as_of,value,
                               'https://fred.stlouisfed.org/series/'+series,digest))
    return out


def fetch_fred(series, as_of, start, directory):
    if not re.fullmatch(r'[A-Za-z0-9_]+',series) or start > as_of:
        raise ValueError('Invalid series or period')
    key = os.environ.get('FRED_API_KEY')
    if not key: raise ValueError('Set FRED_API_KEY in the environment')
    params = dict(series_id=series,api_key=key,file_type='json',realtime_start=str(as_of),
                  realtime_end=str(as_of),observation_start=str(start),observation_end=str(as_of),
                  output_type=1,limit=100000,sort_order='asc')
    try:
        with urlopen(FRED_ENDPOINT+'?'+urlencode(params), timeout=30) as response:
            raw = response.read(32*1024*1024+1)
    except OSError:
        raise RuntimeError('FRED request failed; check connectivity or API credentials') from None
    if len(raw)>32*1024*1024: raise ValueError('Response too large')
    rows = parse_fred(raw,series,as_of)
    directory.mkdir(parents=True,exist_ok=True)
    dest = directory/f'{series}_{as_of}_{hashlib.sha256(raw).hexdigest()}.json'
    dest.write_bytes(raw)
    return rows


def load_csv(path):
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    with path.open(encoding='utf-8',newline='') as f:
        return [Observation(r['series'],date.fromisoformat(r['period']),date.fromisoformat(r['vintage']),
            float(r['value']) if r['value'] else None,r['source'],digest) for r in csv.DictReader(f)]


def discover(rows, as_of, rules, window=12, minimum=8, threshold=3, scan_unregistered=False):
    """Scan registered monthly series/ratios; thresholds are screening rules, not probabilities."""
    if not 3 <= minimum <= window or not isfinite(threshold) or threshold <= 0:
        raise ValueError('Invalid screening settings')
    data = defaultdict(dict)
    for r in snapshot(rows,as_of):
        if r.period.day != 1: raise ValueError('Monthly first-of-month observations required')
        data[r.series][r.period] = r.value
    rules=list(rules)
    if scan_unregistered:
        registered={r["numerator"] for r in rules}
        for series in sorted(set(data)-registered):
            rules.append(dict(id="auto:"+series,numerator=series,direction=0,
                hypothesis="Unregistered series deviates from its recent baseline; investigate causes.",
                falsifier="Check measurement changes, seasonality, alternative sources and trend."))
    if len({r["id"] for r in rules}) != len(rules): raise ValueError("Duplicate rule IDs")
    findings=[]
    for rule in rules:
        numerator=rule['numerator']; denominator=rule.get('denominator'); direction=rule['direction']
        if direction not in (-1,0,1): raise ValueError('Direction must be -1, 0 or 1')
        values={}
        for period, x in data[numerator].items():
            if x is None: continue
            if denominator:
                y=data[denominator].get(period)
                if y is None or x<=0 or y<=0: continue
                x=log(x)-log(y)
            values[period]=x
        result={'id':rule['id'],'numerator':numerator,'denominator':denominator,
                'hypothesis':rule['hypothesis'],'falsifier':rule['falsifier'],'status':'insufficient_evidence'}
        if values:
            latest=max(values)
            history=[v for d,v in sorted(values.items()) if shift_month(latest,-window)<=d<latest]
            age=(as_of.year-latest.year)*12+as_of.month-latest.month
            result.update(period=str(latest),history_count=len(history),age_months=age)
            if age>rule.get('max_age_months',2): result['status']='stale'
            elif len(history)>=minimum:
                z=robust_z(values[latest],history)
                if z is None: result['status']='zero_mad'
                else:
                    result.update(z=z,status='investigate' if (direction*z if direction else abs(z))>=threshold else 'no_signal')
        findings.append(result)
    return sorted(findings,key=lambda f:(f['status']!='investigate',-abs(f.get('z',0)),f['id']))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--as-of',type=date.fromisoformat,required=True)
    parser.add_argument('--rules',type=Path,default=Path(__file__).parent/'data'/'rules.json')
    source=parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--csv',type=Path)
    source.add_argument('--fetch',nargs='+')
    source.add_argument('--fred-json',nargs='+',metavar='SERIES=PATH')
    parser.add_argument('--scan-unregistered',action='store_true')
    parser.add_argument('--start',type=date.fromisoformat,default=date(1990,1,1))
    parser.add_argument('--archive',type=Path,default=Path('archive'))
    a=parser.parse_args()
    if a.csv: rows=load_csv(a.csv)
    elif a.fetch: rows=[r for s in a.fetch for r in fetch_fred(s,a.as_of,a.start,a.archive)]
    else:
        rows=[]
        for item in a.fred_json:
            series,path=item.split('=',1)
            rows.extend(parse_fred(Path(path).read_bytes(),series,a.as_of))
    rules=json.loads(a.rules.read_text())
    print(json.dumps({'as_of':str(a.as_of),'input':'local_csv_unverified' if a.csv else ('fred_vintage_snapshot' if a.fetch else 'local_fred_json_unverified'),
        'evidence_hashes':sorted({r.digest for r in snapshot(rows,a.as_of)}),
        'findings':discover(rows,a.as_of,rules,scan_unregistered=a.scan_unregistered),'warning':'Exploratory screening, not causal proof or crisis probability.'},indent=2))

if __name__=='__main__': main()
