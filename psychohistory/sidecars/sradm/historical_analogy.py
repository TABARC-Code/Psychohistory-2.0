"""Compare reconstructed historical episodes, not forecasts made in the past."""
from dataclasses import asdict, dataclass
from datetime import datetime
from hashlib import sha256
import json
from math import isfinite, sqrt
from statistics import mean


def _number(x):
    return type(x) in (int, float) and isfinite(x)


def _text(x):
    return isinstance(x, str) and bool(x.strip())


def _instant(x):
    t = datetime.fromisoformat(x)
    if t.utcoffset() is None:
        raise ValueError('Explicit timestamp offset required')
    return t


def _digest(value):
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False,
                     separators=(',', ':'), allow_nan=False)
    return sha256(raw.encode('utf-8')).hexdigest()


@dataclass(frozen=True)
class Field:
    observable: str
    unit: str
    process: str
    vintage: str
    scale: float

    def __post_init__(self):
        if not all(_text(s) and s != 'unknown' for s in
                   (self.observable, self.unit, self.process, self.vintage)):
            raise ValueError('Explicit comparable measurement contract required')
        if not _number(self.scale) or self.scale <= 0:
            raise ValueError('Positive predeclared scale required')


@dataclass(frozen=True)
class Episode:
    id: str
    region: str
    feature_start: float
    feature_end: float
    outcome_start: float
    outcome_end: float

    def __post_init__(self):
        times = (self.feature_start, self.feature_end, self.outcome_start, self.outcome_end)
        if not _text(self.id) or not _text(self.region) or not all(map(_number, times)):
            raise ValueError('Invalid episode')
        if not self.feature_start <= self.feature_end < self.outcome_start <= self.outcome_end:
            raise ValueError('Feature and outcome intervals must be strictly separated')

    @property
    def geometry(self):
        return (self.feature_end-self.feature_start, self.outcome_start-self.feature_end,
                self.outcome_end-self.outcome_start)


@dataclass(frozen=True)
class Contract:
    fields: tuple[Field, ...]
    target: str
    direction: str
    change: float
    max_distance: float = 0.5
    min_history: int = 4
    min_neighbours: int = 2
    max_neighbours: int = 5

    def __post_init__(self):
        if not isinstance(self.fields, tuple) or not self.fields or not all(isinstance(f, Field) for f in self.fields):
            raise ValueError('Explicit feature fields required')
        names = [f.observable for f in self.fields]
        if len(names) != len(set(names)) or self.target not in names or self.direction not in ('increase', 'decrease'):
            raise ValueError('Invalid target contract')
        if not _number(self.change) or self.change <= 0 or not _number(self.max_distance) or self.max_distance < 0:
            raise ValueError('Positive change and non-negative distance required')
        if not all(type(n) is int and n >= 2 for n in (self.min_history, self.min_neighbours, self.max_neighbours)) or self.min_neighbours > self.max_neighbours:
            raise ValueError('Invalid sample requirements')


def records_from_snapshot(snapshot):
    """Consume the HER research export, refusing audit/future data and tampering."""
    if not isinstance(snapshot, dict) or snapshot.get('schema') != 'HER-research-v1' or 'audit' in snapshot:
        raise ValueError('Expected point-in-time HER research export without audit')
    content = {k: v for k, v in snapshot.items() if k != 'snapshot_sha256'}
    if _digest(content) != snapshot.get('snapshot_sha256'):
        raise ValueError('Snapshot integrity mismatch')
    if snapshot.get('admission') != 'NOT_ADMITTED' or snapshot.get('validation') != 'UNMEASURED':
        raise ValueError('Unexpected evidence status')
    cutoff = _instant(snapshot['as_of'])
    records = snapshot['records']
    if not isinstance(records, list):
        raise ValueError('Invalid records')
    seen = set()
    for row in records:
        if not all(_text(row.get(k)) for k in ('datum_id', 'source', 'locator', 'region', 'observable', 'observation_process', 'dating_method', 'vintage')):
            raise ValueError('Invalid evidence metadata')
        if row['datum_id'] in seen or _instant(row['available_at']) > cutoff:
            raise ValueError('Duplicate or future evidence')
        seen.add(row['datum_id'])
        if not all(_number(row.get(k)) for k in ('year_min', 'year_max')) or row['year_min'] > row['year_max']:
            raise ValueError('Invalid evidence chronology')
        if row['status'] not in ('observed', 'surveyed_absence', 'missing', 'disputed'):
            raise ValueError('Unknown observation status')
        if not isinstance(row['ancestry'], list) or not all(map(_text, row['ancestry'])):
            raise ValueError('Invalid ancestry')
    return records


def _select(records, episode, field, start, end):
    rows = [r for r in records if r['region'] == episode.region and r['observable'] == field.observable
            and r.get('unit') == field.unit and r['observation_process'] == field.process
            and r['vintage'] == field.vintage and r['year_min'] <= end and r['year_max'] >= start]
    if len(rows) != 1:
        return None, 'missing' if not rows else 'ambiguous records'
    r = rows[0]
    if r['year_min'] < start or r['year_max'] > end:
        return None, 'uncertain date crosses window'
    if r['status'] != 'observed' or not _number(r.get('value')) or not r['ancestry']:
        return None, 'unresolved measurement or ancestry'
    return r, None


def _roots(rows):
    return {('id', r['datum_id']) for r in rows} | {('root', a) for r in rows for a in r['ancestry']}


def _state(records, e, c):
    features, errors = [], {}
    for f in c.fields:
        row, reason = _select(records, e, f, e.feature_start, e.feature_end)
        if reason:
            errors[f.observable] = reason
        else:
            features.append(row)
    if errors:
        return {'episode': e, 'errors': errors, 'features': (), 'outcome': None, 'label': None}
    target = next(f for f in c.fields if f.observable == c.target)
    label, reason = _select(records, e, target, e.outcome_start, e.outcome_end)
    outcome = None
    if label is not None:
        earlier = next(r['value'] for r in features if r['observable'] == c.target)
        delta = label['value'] - earlier
        if not isfinite(delta):
            raise ValueError('Non-finite outcome difference')
        outcome = int((delta if c.direction == 'increase' else -delta) >= c.change)
    return {'episode': e, 'errors': {}, 'features': tuple(features), 'outcome': outcome,
            'label': label, 'label_reason': reason}


def compare(snapshot, episodes, contract):
    """Leave-region-out, past-episode-only analogue replay; conditional research.

    Scales, windows, threshold and search radius must be chosen before evaluation.
    Publication cutoffs refer to modern access to reconstructed evidence, not
    to information actually available to people in the historical episode.
    """
    if not isinstance(contract, Contract):
        raise TypeError('Explicit comparison contract required')
    records = records_from_snapshot(snapshot)
    episodes = tuple(episodes)
    if not all(isinstance(e, Episode) for e in episodes) or len({e.id for e in episodes}) != len(episodes):
        raise ValueError('Unique episode contracts required')
    states = [_state(records, e, contract) for e in episodes]
    states.sort(key=lambda s: (s['episode'].outcome_end, s['episode'].id))
    results = []
    for query in states:
        q = query['episode']
        report = {'episode': q.id, 'region': q.region, 'status': 'UNRESOLVED',
                  'errors': query['errors'], 'feature_ids': [r['datum_id'] for r in query['features']],
                  'history': [], 'history_evidence_ids': [], 'neighbours': [],
                  'comparisons': [], 'predictive_input_allowed': False}
        results.append(report)
        if query['errors']:
            continue
        roots = _roots(query['features'])
        regions = {q.region}
        history = []
        # Most recent completed independent episode per region, selected without
        # inspecting the query outcome or sorting by similarity or outcome.
        for old in reversed(states):
            e = old['episode']
            if e.region in regions or e.geometry != q.geometry or e.outcome_end >= q.feature_start or old['outcome'] is None:
                continue
            old_roots = _roots((*old['features'], old['label']))
            if old_roots & roots:
                continue
            history.append(old)
            roots |= old_roots
            regions.add(e.region)
        report['history'] = [s['episode'].id for s in history]
        report['history_evidence_ids'] = sorted({r['datum_id'] for s in history
                                                  for r in (*s['features'], s['label'])})
        if len(history) < contract.min_history:
            report['reason'] = 'insufficient independent prior episodes'
            continue
        distances = []
        for old in history:
            d = sqrt(mean(((a['value']-b['value'])/f.scale)**2
                          for a, b, f in zip(query['features'], old['features'], contract.fields)))
            if not isfinite(d):
                raise ValueError('Non-finite historical distance')
            distances.append((d, old['episode'].id, old['outcome']))
        distances.sort()
        report['comparisons'] = [{'distance': d, 'episode': i, 'outcome': y,
                                  'within_radius': d <= contract.max_distance} for d, i, y in distances]
        neighbours = [(d, i, y) for d, i, y in distances if d <= contract.max_distance][:contract.max_neighbours]
        report['neighbours'] = [{'distance': d, 'episode': i, 'outcome': y} for d, i, y in neighbours]
        if len(neighbours) < contract.min_neighbours:
            report['reason'] = 'insufficient close analogues'
            continue
        baseline = (1+sum(s['outcome'] for s in history))/(2+len(history))
        analogue = (1+sum(y for _, _, y in neighbours))/(2+len(neighbours))
        report.update(status='DIAGNOSTIC_ONLY', baseline=baseline, analogue=analogue)
        if query['label'] is None:
            report['evaluation'] = 'UNRESOLVED_OUTCOME'
        elif _roots((query['label'],)) & (roots - _roots(query['features'])):
            report['evaluation'] = 'DEPENDENT_OUTCOME'
        else:
            report.update(evaluation='SCORED_RETROSPECTIVELY', outcome=query['outcome'],
                          outcome_id=query['label']['datum_id'],
                          baseline_loss=(baseline-query['outcome'])**2,
                          analogue_loss=(analogue-query['outcome'])**2)
    scored = [r for r in results if r.get('evaluation') == 'SCORED_RETROSPECTIVELY']
    count = sum(r['status'] == 'DIAGNOSTIC_ONLY' for r in results)
    return {'sidecar': 'SRADM_HISTORICAL_ANALOGY', 'status': 'DIAGNOSTIC_ONLY' if count else 'UNRESOLVED',
            'mode': 'RECONSTRUCTED_HISTORICAL_REPLAY', 'snapshot_sha256': snapshot['snapshot_sha256'],
            'contract_sha256': _digest(asdict(contract)),
            'episode_manifest_sha256': _digest([asdict(e) for e in sorted(episodes, key=lambda e: e.id)]),
            'predictive_input_allowed': False, 'contrarian_review': 'REQUIRED',
            'results': results, 'metrics': {'scored': len(scored), 'episodes': len(results), 'diagnostics': count,
            'baseline_brier': mean(r['baseline_loss'] for r in scored) if scored else None,
            'analogue_brier': mean(r['analogue_loss'] for r in scored) if scored else None},
            'validation': 'UNMEASURED'}


def unified_report(report):
    """Adapt this diagnostic to the existing unified manifest, never admission."""
    from psychohistory.core.unified import ModuleReport, ModuleStatus

    if report.get('sidecar') != 'SRADM_HISTORICAL_ANALOGY' or report.get('predictive_input_allowed') is not False:
        raise ValueError('Expected non-predictive historical analogue report')
    status = ModuleStatus.DIAGNOSTIC_ONLY if report['status'] == 'DIAGNOSTIC_ONLY' else ModuleStatus.UNRESOLVED
    evidence = {i for r in report['results'] for i in (*r['feature_ids'], *r['history_evidence_ids'])}
    evidence.update(r['outcome_id'] for r in report['results'] if 'outcome_id' in r)
    return ModuleReport('SRADM_HISTORICAL_ANALOGY', status, evidence_ids=tuple(sorted(evidence)),
                        note='Reconstructed historical replay; independent predictive validation unmeasured')
