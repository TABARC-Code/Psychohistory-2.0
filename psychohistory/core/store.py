import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from .models import Forecast, Observation
from ..validation.scoring import valid_outcome, valid_probability

SCHEMA = """CREATE TABLE IF NOT EXISTS observations(
observation_id TEXT PRIMARY KEY, series TEXT, effective_at TEXT, available_at TEXT,
value REAL, source TEXT, vintage TEXT, revision_type TEXT, quality REAL,
pipeline_position TEXT, ancestry TEXT, evidence_role TEXT DEFAULT 'measurement',
content_ancestry TEXT DEFAULT '[]', carrier TEXT, actor_id TEXT, community_id TEXT,
semantic_variant TEXT);
CREATE TABLE IF NOT EXISTS forecasts(forecast_id TEXT PRIMARY KEY,event_id TEXT,origin TEXT,horizon_end TEXT,probability REAL,model TEXT,baseline_probability REAL,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS outcomes(event_id TEXT, resolved_at TEXT, outcome INTEGER CHECK(outcome IN(0,1)), vintage TEXT, PRIMARY KEY(event_id,vintage));
CREATE TABLE IF NOT EXISTS hypotheses(hypothesis_id TEXT PRIMARY KEY,family TEXT,status TEXT,predictive_input INTEGER DEFAULT 0,metadata TEXT);"""


def utc(value):
    # Legacy naive timestamps are interpreted as UTC; query cutoffs require offsets.
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path)
        self.db.executescript(SCHEMA)
        existing = {r[1] for r in self.db.execute("PRAGMA table_info(observations)")}
        migrations = {
            "evidence_role": "TEXT DEFAULT 'measurement'",
            "content_ancestry": "TEXT DEFAULT '[]'",
            "carrier": "TEXT",
            "actor_id": "TEXT",
            "community_id": "TEXT",
            "semantic_variant": "TEXT",
        }
        for name, definition in migrations.items():
            if name not in existing:
                self.db.execute(f"ALTER TABLE observations ADD COLUMN {name} {definition}")
        self.db.commit()

    def add_observation(self, o: Observation):
        self.db.execute(
            """INSERT INTO observations(
            observation_id,series,effective_at,available_at,value,source,vintage,
            revision_type,quality,pipeline_position,ancestry,evidence_role,
            content_ancestry,carrier,actor_id,community_id,semantic_variant)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                o.observation_id, o.series, utc(o.effective_at).isoformat(),
                utc(o.available_at).isoformat(), o.value, o.source, o.vintage,
                o.revision_type, o.quality, o.pipeline_position,
                json.dumps(o.ancestry), o.evidence_role,
                json.dumps(o.content_ancestry), o.carrier, o.actor_id,
                o.community_id, o.semantic_variant,
            ),
        )
        self.db.commit()

    def observations_as_of(self, as_of: datetime, series=None):
        q = """SELECT observation_id,series,effective_at,available_at,value,source,
        vintage,revision_type,quality,pipeline_position,ancestry,evidence_role,
        content_ancestry,carrier,actor_id,community_id,semantic_variant
        FROM observations WHERE 1=1"""
        if as_of.tzinfo is None or as_of.utcoffset() is None:
            raise ValueError('explicit timestamp offset required')
        args = []
        if series:
            q += " AND series=?"
            args.append(series)
        observations = [
            Observation(
                r[0], r[1], utc(datetime.fromisoformat(r[2])), utc(datetime.fromisoformat(r[3])),
                r[4], r[5], r[6], r[7], r[8], r[9], tuple(json.loads(r[10])),
                r[11] or "measurement", tuple(json.loads(r[12] or "[]")),
                r[13], r[14], r[15], r[16],
            )
            for r in self.db.execute(q, args)
            if utc(datetime.fromisoformat(r[3])) <= as_of
        ]
        return sorted(observations, key=lambda o: (o.effective_at, o.available_at, o.observation_id))

    def add_forecast(self, f: Forecast):
        if not valid_probability(f.probability) or (f.baseline_probability is not None and not valid_probability(f.baseline_probability)):
            raise ValueError("forecast and baseline probabilities must be finite and in [0,1]")
        if any(t.utcoffset() is None for t in (f.origin, f.horizon_end)) or f.origin >= f.horizon_end:
            raise ValueError("forecast requires explicit timestamps and positive horizon")
        self.db.execute(
            "INSERT INTO forecasts(forecast_id,event_id,origin,horizon_end,probability,model,baseline_probability) VALUES(?,?,?,?,?,?,?)",
            (f.forecast_id, f.event_id, utc(f.origin).isoformat(), utc(f.horizon_end).isoformat(),
             f.probability, f.model, f.baseline_probability),
        )
        self.db.commit()

    def resolve(self, event_id, outcome, resolved_at, vintage="first_release"):
        if not valid_outcome(outcome) or resolved_at.utcoffset() is None:
            raise ValueError("binary outcome and explicit resolution timestamp required")
        self.db.execute(
            "INSERT INTO outcomes VALUES(?,?,?,?)",
            (event_id, utc(resolved_at).isoformat(), int(outcome), vintage),
        )
        self.db.commit()

    def scored(self, as_of=None):
        if as_of is not None and (as_of.tzinfo is None or as_of.utcoffset() is None):
            raise ValueError("explicit timestamp offset required")
        cutoff = utc(as_of) if as_of is not None else None
        rows = self.db.execute(
            "SELECT f.forecast_id,f.probability,f.baseline_probability,o.outcome,"
            "f.origin,f.horizon_end,o.resolved_at FROM forecasts f JOIN outcomes o ON f.event_id=o.event_id"
        )
        selected = {}
        for fid, p, baseline, outcome, origin, horizon, resolved in rows:
            origin, horizon, resolved = (utc(datetime.fromisoformat(t)) for t in (origin, horizon, resolved))
            if resolved < horizon or (cutoff is not None and (origin > cutoff or resolved > cutoff)):
                continue
            old = selected.get(fid)
            if old is None or resolved < old[0]:
                selected[fid] = (resolved, (fid, p, baseline, outcome))
            elif resolved == old[0] and outcome != old[1][3]:
                raise ValueError(f"ambiguous matured outcome for {fid}")
        return [selected[fid][1] for fid in sorted(selected)]
