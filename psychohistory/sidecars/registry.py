"""Append-only HER intake and point-in-time research export, separate from forecasts."""
import hashlib
import json
import sqlite3
from dataclasses import asdict, fields
from datetime import UTC, datetime
from pathlib import Path

from .her import HistoricalDatum, evidence_packet


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def utc(value):
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError('timezone-aware timestamp required')
    return value.astimezone(UTC).isoformat()


def parse_time(value):
    if not isinstance(value, str):
        raise TypeError('timestamp must be an ISO 8601 string')
    result = datetime.fromisoformat(value)
    utc(result)
    return result


def no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'duplicate JSON key: {key}')
        result[key] = value
    return result


def load_json(value):
    return json.loads(value, object_pairs_hook=no_duplicates)


def datum_from_dict(raw):
    if not isinstance(raw, dict):
        raise TypeError('datum must be an object')
    data = dict(raw)
    if set(data) - {f.name for f in fields(HistoricalDatum)}:
        raise ValueError('unknown datum fields')
    if 'available_at' in data and data['available_at'] is not None:
        data['available_at'] = parse_time(data['available_at'])
    if 'ancestry' in data:
        if not isinstance(data['ancestry'], list):
            raise ValueError('ancestry must be a JSON array')
        data['ancestry'] = tuple(data['ancestry'])
    for key in ('year_min', 'year_max'):
        if isinstance(data.get(key), bool) or not isinstance(data.get(key), (int, float)):
            raise TypeError('chronology must be numeric astronomical years')
    return HistoricalDatum(**data)


def datum_dict(record):
    data = asdict(record)
    data['available_at'] = None if record.available_at is None else utc(record.available_at)
    data['ancestry'] = sorted(set(record.ancestry))
    return data


SCHEMA = '''
CREATE TABLE IF NOT EXISTS her_batches (
    batch_id TEXT PRIMARY KEY, manifest TEXT NOT NULL, raw_bytes BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS her_records (
    datum_id TEXT PRIMARY KEY, payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS her_batch_records (
    batch_id TEXT NOT NULL REFERENCES her_batches(batch_id),
    datum_id TEXT NOT NULL REFERENCES her_records(datum_id),
    PRIMARY KEY(batch_id,datum_id)
);
'''


class HistoricalRegistry:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path)
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.executescript(SCHEMA)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.db.close()

    def import_jsonl(self, path, manifest):
        """Register a declared source vintage and its exact input bytes atomically."""
        required = {'dataset', 'version', 'source_url', 'licence', 'coverage', 'selection_rule'}
        if not isinstance(manifest, dict) or set(manifest) != required or not all(
            isinstance(v, str) and v.strip() for v in manifest.values()
        ):
            raise ValueError('manifest requires dataset, version, source_url, licence, coverage, selection_rule')
        raw = Path(path).read_bytes()
        records = [datum_from_dict(load_json(line)) for line in raw.decode('utf-8').splitlines() if line.strip()]
        if not records:
            raise ValueError('empty import')
        if len({r.datum_id for r in records}) != len(records):
            raise ValueError('duplicate datum ID within import')
        manifest = dict(manifest, sha256=digest(raw))
        batch_id = digest(canonical(manifest).encode('utf-8'))
        with self.db:
            self.db.execute('INSERT OR IGNORE INTO her_batches VALUES(?,?,?)', (batch_id, canonical(manifest), raw))
            for record in records:
                payload = canonical(datum_dict(record))
                old = self.db.execute('SELECT payload FROM her_records WHERE datum_id=?', (record.datum_id,)).fetchone()
                if old is not None and old[0] != payload:
                    raise ValueError(f'immutable datum ID: {record.datum_id}; use a distinct revision ID')
                self.db.execute('INSERT OR IGNORE INTO her_records VALUES(?,?)', (record.datum_id, payload))
                self.db.execute('INSERT OR IGNORE INTO her_batch_records VALUES(?,?)', (batch_id, record.datum_id))
        return {'batch_id': batch_id, 'records': len(records), 'admission': 'NOT_ADMITTED'}

    def verify(self):
        """Reconstruct stored records from original bytes and check batch links."""
        expected = {}
        links = set()
        for batch_id, manifest_json, raw in self.db.execute('SELECT batch_id,manifest,raw_bytes FROM her_batches'):
            manifest = load_json(manifest_json)
            if manifest.get('sha256') != digest(raw) or batch_id != digest(canonical(manifest).encode('utf-8')):
                raise ValueError(f'batch integrity mismatch: {batch_id}')
            for line in raw.decode('utf-8').splitlines():
                if not line.strip():
                    continue
                record = datum_from_dict(load_json(line))
                payload = canonical(datum_dict(record))
                if record.datum_id in expected and expected[record.datum_id] != payload:
                    raise ValueError('conflicting archived datum')
                expected[record.datum_id] = payload
                links.add((batch_id, record.datum_id))
        if expected != dict(self.db.execute('SELECT datum_id,payload FROM her_records')):
            raise ValueError('record integrity mismatch')
        if links != set(self.db.execute('SELECT batch_id,datum_id FROM her_batch_records')):
            raise ValueError('batch membership integrity mismatch')
        return {'integrity': 'VERIFIED', 'records': len(expected), 'admission': 'NOT_ADMITTED'}

    def export(self, as_of, *, audit=False):
        """Verify and read one consistent snapshot; audit metadata is opt-in."""
        cutoff = utc(as_of)
        # A read transaction makes verification and export use the same SQLite snapshot.
        self.db.execute('BEGIN')
        try:
            self.verify()
            return self._export(as_of, cutoff, audit)
        finally:
            self.db.rollback()

    def _export(self, as_of, cutoff, audit):
        records = [datum_from_dict(load_json(row[0])) for row in self.db.execute('SELECT payload FROM her_records')]
        packet = evidence_packet(records, as_of)
        visible = [datum_dict(r) for r in packet['records']]
        result = {'schema': 'HER-research-v1', 'as_of': cutoff, 'records': visible,
                  'shared_ancestry': packet['shared_ancestry'], 'admission': 'NOT_ADMITTED',
                  'validation': 'UNMEASURED'}
        result['snapshot_sha256'] = digest(canonical(result).encode('utf-8'))
        if audit:
            result['audit'] = {k: packet[k] for k in ('unknown_availability_ids', 'future_excluded_ids')}
            result['audit']['batches'] = [{'batch_id': row[0], **load_json(row[1])}
                                          for row in self.db.execute('SELECT batch_id,manifest FROM her_batches ORDER BY batch_id')]
            result['audit']['batch_membership'] = [list(row) for row in self.db.execute(
                'SELECT batch_id,datum_id FROM her_batch_records ORDER BY batch_id,datum_id')]
            result['audit']['point_in_time_safe'] = False
        return result
