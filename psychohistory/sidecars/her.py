"""Historical evidence intake. No forecast weights or causal admission."""
from dataclasses import dataclass
from datetime import datetime
from math import isfinite


@dataclass(frozen=True)
class HistoricalDatum:
    datum_id: str
    source: str
    locator: str
    region: str
    observable: str
    year_min: float
    year_max: float
    available_at: datetime | None
    status: str
    value: float | str | None = None
    unit: str | None = None
    ancestry: tuple[str, ...] = ()
    observation_process: str = 'unknown'
    dating_method: str = 'unknown'
    vintage: str = 'unknown'

    def __post_init__(self):
        if not all(isinstance(s, str) and s.strip() for s in (self.datum_id, self.source, self.locator, self.region, self.observable, self.observation_process, self.dating_method, self.vintage)):
            raise ValueError('identifiers, provenance and observation metadata required')
        if not all(isinstance(y, (int, float)) and not isinstance(y, bool) and isfinite(y) for y in (self.year_min, self.year_max)) or self.year_min > self.year_max:
            raise ValueError('invalid chronology interval')
        if self.status not in ('observed', 'surveyed_absence', 'missing', 'disputed'):
            raise ValueError('unknown evidence status')
        if self.status in ('missing', 'surveyed_absence') and self.value is not None:
            raise ValueError('missingness and surveyed absence are not numerical measurements')
        if self.status == 'observed' and self.value is None:
            raise ValueError('observed datum requires value')
        if self.status == 'surveyed_absence' and self.observation_process == 'unknown':
            raise ValueError('surveyed absence requires documented observation process')
        if self.value is not None and not isinstance(self.value, (str, int, float)):
            raise ValueError('value must be scalar or text')
        if isinstance(self.value, (float, int)) and (isinstance(self.value, bool) or not isfinite(self.value) or not isinstance(self.unit, str) or not self.unit.strip()):
            raise ValueError('numeric observations require finite value and unit')
        if self.available_at is not None and (not isinstance(self.available_at, datetime) or self.available_at.utcoffset() is None):
            raise ValueError('availability must be timezone-aware')
        if not isinstance(self.ancestry, tuple) or not all(isinstance(a, str) and a.strip() for a in self.ancestry):
            raise ValueError('ancestry must be an immutable tuple of identifiers')


def evidence_packet(records, as_of):
    """Retain every eligible record, including disagreement and documented absence."""
    if not isinstance(as_of, datetime) or as_of.utcoffset() is None:
        raise ValueError('as_of must be timezone-aware')
    visible, unknown, future, seen = [], [], [], set()
    for record in records:
        if not isinstance(record, HistoricalDatum):
            raise TypeError('HistoricalDatum required')
        if record.datum_id in seen:
            raise ValueError('duplicate datum ID; give revisions distinct IDs')
        seen.add(record.datum_id)
        if record.available_at is None:
            unknown.append(record.datum_id)
        elif record.available_at > as_of:
            future.append(record.datum_id)
        else:
            visible.append(record)
    visible.sort(key=lambda r: r.datum_id)
    ancestry = {}
    for r in visible:
        for parent in set(r.ancestry):
            ancestry.setdefault(parent, []).append(r.datum_id)
    return {'as_of': as_of.isoformat(), 'records': tuple(visible),
            'unknown_availability_ids': tuple(sorted(unknown)),
            'future_excluded_ids': tuple(sorted(future)),
            'shared_ancestry': {k: tuple(v) for k, v in sorted(ancestry.items()) if len(v) > 1},
            'admission': 'NOT_ADMITTED', 'validation': 'UNMEASURED'}
