# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
from .cross_domain import *
from pathlib import Path
BASE=Path(__file__).resolve().parent
if __name__=='__main__':
    path=BASE/'data/cross_domain_releases.csv';rows=load(path);cutoff=date(2026,11,26)
    result=report(rows,cutoff);result['dataset_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
    (BASE/'data/cross_domain_report.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    frozen=BASE/'data/frozen_2026_patents.json'
    payload=json.dumps(commitment(rows,'patents',cutoff),indent=2,allow_nan=False)+'\n'
    if frozen.exists():
        if frozen.read_text()!=payload:raise ValueError('Frozen forecast differs; original retained')
    else:
        with frozen.open('x') as f:f.write(payload)
    for r in result['domains']:print(r['domain'],r['n'],r['joint_signals'],r['mae_pp'],r['excluded'])
    print(result['equal_domain_mae_pp'])
