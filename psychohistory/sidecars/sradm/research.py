"""Evidence-bound theory learning and nine-part review. Research only."""
from dataclasses import asdict
from datetime import date, datetime, timezone
from hashlib import sha256
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from .theory_learning import learn, Theory
from .contrarian import attach_review, digest, _aware
from .recurrence import attach_recurrence_review


def stable_hash(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                            allow_nan=False, default=lambda x: x.isoformat() if isinstance(x, date) else asdict(x)).encode()).hexdigest()


# These are competing candidate features, not established causal laws.
THEORY_LIBRARY = {
    'civilisation': (
        ('complexity_burden', 'Maintenance demands may outgrow institutional capacity.', 'Matched episodes with high complexity but sustained capacity outperform this explanation.'),
        ('adaptive_capacity', 'Experience and redundancy may improve recovery.', 'Resilience indicators do not improve held-out transition forecasts.'),
        ('knowledge_access', 'Accessible knowledge may enable recovery or acceleration.', 'Knowledge access adds no independent predictive value.'),
        ('innovation_convergence', 'Complementary innovations may precede acceleration.', 'Individual inputs or a conventional trend explain outcomes equally well.'),
        ('resource_pressure', 'Resource constraints may precede structural change.', 'Substitution or adaptation explains the observed outcomes better.'),
    ),
    'narrative': (
        ('negative_coverage', 'Negative coverage may precede shifts in collective behaviour.', 'Measured underlying conditions and severity explain the same outcomes.'),
        ('perception_gap', 'Perceived and measured conditions may diverge before behavioural change.', 'Comparable independent surveys show no meaningful divergence.'),
        ('attention_conversion', 'Narrative attention may convert into observable behaviour.', 'Attention increases without sustained behaviour change.'),
        ('news_fatigue', 'Repeated coverage may precede disengagement.', 'Changes in distribution or sampling explain apparent disengagement.'),
        ('historical_recurrence', 'Comparable historical conditions may recur with variable duration.', 'Matched non-recurrence cases or a simpler model outperform the theory.'),
    ),
    'market': (
        ('short_exposure', 'Crowded short positions may precede structural market transitions.', 'Hedging, liquidity and fundamentals explain outcomes without this feature.'),
        ('habit_retention', 'Repeat participation may precede lasting adoption.', 'Seasonality or temporary promotion explains the change.'),
        ('franchise_margin', 'Outlet expansion with declining margins may signal fragility.', 'Cohort age and unit economics explain expansion without increased fragility.'),
        ('meme_conversion', 'Memetic attention may precede behavioural conversion.', 'Attention does not predict behaviour beyond independent baselines.'),
    ),
}


def registered_theories(family, columns):
    """Only construct theories for supplied named, unique feature columns."""
    if family not in THEORY_LIBRARY or len(set(columns)) != len(columns):
        raise ValueError('Unknown family or ambiguous feature schema')
    return tuple(Theory(name, (columns.index(name),), explanation, falsifier)
                 for name, explanation, falsifier in THEORY_LIBRARY[family] if name in columns)


def candidate(cases, theories, protocol, *, domain, outcome_contract, author, as_of,
              evidence_mode, case_evidence):
    """Bind the result to matured cases and their asserted provenance; no future labels."""
    _aware(as_of)
    as_of = as_of.astimezone(timezone.utc)
    if as_of.date() != protocol.evaluation_as_of or not all(isinstance(s, str) and s.strip() for s in (domain, outcome_contract, author)):
        raise ValueError('Candidate requires UTC evaluation date, author and outcome contract')
    if evidence_mode not in ('synthetic', 'retrospective', 'prospective'):
        raise ValueError('Explicit evidence mode required')
    eligible = sorted((r for r in cases if r.label_available <= as_of.date()), key=lambda r: (r.origin, r.entity))
    if not eligible:
        raise ValueError('No matured cases')
    records = []
    for row in eligible:
        key = (row.entity, row.origin)
        if key not in case_evidence:
            raise ValueError('Missing case evidence')
        ev = case_evidence[key]
        if ev.available_at > as_of or ev.available_at.astimezone(timezone.utc).date() != row.label_available:
            raise ValueError('Case evidence not available on stated label date')
        if ev.source.strip().casefold() != row.source.strip().casefold():
            raise ValueError('Case evidence source mismatch')
        records.append({'case': stable_hash(row), 'evidence': ev.id, 'source': ev.source,
                        'available_at': ev.available_at.isoformat(), 'roots': list(ev.ancestry)})
    if len({r['evidence'] for r in records}) != len(records):
        raise ValueError('Duplicate case evidence identifier')
    result = learn(eligible, theories, protocol)
    roots = sorted({x for r in records for x in (r['evidence'], *r['roots'])})
    return {'sidecar_id': 'SRADM', 'version': '0.17', 'domain': domain,
            'as_of': as_of.isoformat(), 'outcome_contract': outcome_contract, 'author': author,
            'evidence_mode': evidence_mode, 'admission': 'CANDIDATE',
            'predictive_input_allowed': False, 'case_evidence': records,
            'data_digest': stable_hash(records), 'theory_evaluation': result,
            'ancestry_edges': [{'feature_id': 'theory_evaluation', 'parent': root} for root in roots],
            'combined_review_status': 'UNRESOLVED',
            'limitations': 'Supplied evidence ancestry and case release dates are not authenticated; day resolution; no causal identification or predictive admission.'}


def review_candidate(artifact, claim, challenges, findings, recurrence_challenge,
                     recurrence_finding, evidence, as_of):
    """Recompute both review stages, never trust caller-supplied approval flags."""
    if claim.author != artifact.get('author'):
        raise ValueError('Claim author does not match candidate')
    evidence = list(evidence)
    by_id = {e.id: e for e in evidence}
    for row in artifact['case_evidence']:
        e = by_id.get(row['evidence'])
        if e is None or e.id not in claim.evidence or e.source != row['source'] or e.available_at.isoformat() != row['available_at'] or list(e.ancestry) != row['roots']:
            raise ValueError('Claim does not bind exact case evidence')
    reviewed = attach_review(artifact, claim, challenges, findings, evidence, as_of)
    reviewed = attach_recurrence_review(reviewed, claim, recurrence_challenge,
                                        recurrence_finding, evidence, as_of)
    verdict = reviewed['combined_review_status']
    status = artifact['theory_evaluation']['status']
    reviewed['research_disposition'] = ('REVISION_REQUIRED' if verdict == 'REVISION_REQUIRED' else
        'RESEARCH_REVIEW_COMPLETE' if verdict == 'REVIEW_COMPLETE' and status == 'RESEARCH_CANDIDATE' else
        status if status != 'RESEARCH_CANDIDATE' else 'AWAITING_REVIEW')
    reviewed['predictive_input_allowed'] = False
    return reviewed


class ResearchRegistry:
    """Separate SQLite research register. API is append-only, not tamper-proof.

    Reserve a confirmation/monitoring window before running a candidate. Overlap
    is refused for the same outcome contract, including retrospective runs. A
    research contract must be chosen independently and kept stable across trials.
    """
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executescript('''CREATE TABLE IF NOT EXISTS reservations(
                experiment_id TEXT PRIMARY KEY, contract TEXT NOT NULL,
                start TEXT NOT NULL, end TEXT NOT NULL, protocol_hash TEXT NOT NULL,
                mode TEXT NOT NULL, registered_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS evaluations(experiment_id TEXT PRIMARY KEY,
                artifact_hash TEXT NOT NULL, artifact TEXT NOT NULL,
                recorded_at TEXT NOT NULL, FOREIGN KEY(experiment_id) REFERENCES reservations(experiment_id));''')

    def reserve(self, experiment_id, contract, protocol, theories, *, mode, registered_at):
        _aware(registered_at)
        if not experiment_id or not contract or mode not in ('synthetic', 'retrospective', 'prospective'):
            raise ValueError('Invalid experiment reservation')
        now = registered_at.astimezone(timezone.utc)
        start, end = protocol.confirmation_start.isoformat(), protocol.evaluation_as_of.isoformat()
        if mode == 'prospective' and now.date() >= protocol.confirmation_start:
            raise ValueError('Prospective reservation must precede confirmation')
        # Same canonical format as theory_learning.learn.
        configuration = json.dumps({'protocol': asdict(protocol), 'theories': [asdict(t) for t in theories]}, sort_keys=True, default=str)
        fingerprint = sha256(configuration.encode()).hexdigest()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT 1 FROM reservations WHERE contract=? AND start<=? AND end>=?', (contract, end, start)).fetchone():
                raise ValueError('Confirmation/monitoring window already reserved for this outcome contract')
            db.execute('INSERT INTO reservations VALUES(?,?,?,?,?,?,?)', (experiment_id, contract, start, end, fingerprint, mode, now.isoformat()))
        return fingerprint

    def record(self, experiment_id, artifact, *, recorded_at):
        _aware(recorded_at)
        if artifact.get('predictive_input_allowed') is not False or artifact.get('admission') != 'CANDIDATE':
            raise ValueError('Only non-predictive candidate artifacts accepted')
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT contract, end, protocol_hash, mode, registered_at FROM reservations WHERE experiment_id=?', (experiment_id,)).fetchone()
            if row is None or row[:4] != (artifact['outcome_contract'], datetime.fromisoformat(artifact['as_of']).date().isoformat(), artifact['theory_evaluation']['protocol_sha256'], artifact['evidence_mode']):
                raise ValueError('Artifact does not match reserved experiment')
            if recorded_at < max(datetime.fromisoformat(row[4]), datetime.fromisoformat(artifact['as_of'])):
                raise ValueError('Record predates registration or evidence cutoff')
            if db.execute('SELECT 1 FROM evaluations WHERE experiment_id=?', (experiment_id,)).fetchone():
                raise ValueError('Evaluation already recorded; cannot overwrite')
            db.execute('INSERT INTO evaluations VALUES(?,?,?,?)', (experiment_id, digest(artifact), json.dumps(artifact, sort_keys=True, allow_nan=False), recorded_at.isoformat()))
        return digest(artifact)
