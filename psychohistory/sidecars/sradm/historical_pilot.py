"""Audit historical analogue coverage using the existing dated release corpus."""
from datetime import UTC, date, datetime, time
import json
from pathlib import Path

from .cross_domain import load, select
from .historical_analogy import Contract, Episode, Field, _digest, compare


SCOPES = {'retail': 'United States', 'energy': 'World', 'patents': 'China'}


def run(path, cutoff):
    rows = load(path)
    records, reports = [], {}
    for domain, region in SCOPES.items():
        for row in select(rows, domain, cutoff):
            records.append({'datum_id': f'{domain}:{row.period}', 'region': region,
                            'source': row.source, 'locator': f'annual release {row.period}',
                            'observable': f'{domain}_share', 'unit': 'percent',
                            'value': row.share, 'status': 'observed', 'year_min': row.period,
                            'year_max': row.period, 'observation_process': f'{row.unit}:{row.regime}',
                            'dating_method': 'annual_reference_period', 'vintage': 'as_reported',
                            'ancestry': [row.ancestry],
                            'available_at': datetime.combine(row.available, time.min, UTC).isoformat()})
    snapshot = {'schema': 'HER-research-v1', 'as_of': datetime.combine(cutoff, time.min, UTC).isoformat(),
                'records': records, 'shared_ancestry': {}, 'admission': 'NOT_ADMITTED', 'validation': 'UNMEASURED'}
    snapshot['snapshot_sha256'] = _digest(snapshot)
    for domain, region in SCOPES.items():
        relevant = sorted((r for r in records if r['observable'] == f'{domain}_share'), key=lambda r: r['year_min'])
        for process in sorted({r['observation_process'] for r in relevant}):
            group = [r for r in relevant if r['observation_process'] == process]
            years = {r['year_min'] for r in group}
            episodes = [Episode(f'{domain}:{year}', region, year, year, year+1, year+1)
                        for year in sorted(years) if year+1 in years]
            contract = Contract((Field(f'{domain}_share', 'percent', process, 'as_reported', 10),),
                                f'{domain}_share', 'increase', 1)
            reports[f'{domain}:{process}'] = compare(snapshot, episodes, contract)
    return {'status': 'COVERAGE_AUDIT', 'records': len(records),
            'comparable_annual_pairs': sum(r['metrics']['episodes'] for r in reports.values()),
            'diagnostics': sum(r['metrics']['diagnostics'] for r in reports.values()),
            'scored': sum(r['metrics']['scored'] for r in reports.values()), 'reports': reports,
            'predictive_input_allowed': False,
            'note': 'Existing release transcriptions; each measurement contract covers one geographical scope. Cross-domain share denominators are not interchangeable.'}


if __name__ == '__main__':
    path = Path(__file__).parent / 'data' / 'cross_domain_releases.csv'
    print(json.dumps(run(path, date(2026, 12, 1)), indent=2, allow_nan=False))
