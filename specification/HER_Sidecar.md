# Historical Echo Reconstruction (HER)

HER is a separate evidence supplier, not a historical narrative or production predictor. It preserves all eligible records irrespective of their support for competing hypotheses. Chronology is expressed in astronomical years (0 = 1 BCE); intervals are not assumed to be probability distributions. Publication availability is separate from event time; unknown availability is quarantined. Numeric observations require units. Missingness, surveyed absence, observed zero and disagreement are distinct. Shared source ancestry is claim-relative, not automatic deduplication.

For datum d with declared availability a, the research snapshot at T contains d only if a is known and a <= T. Records are sorted by ID. Revisions have distinct IDs; contradictory values remain visible. Dataset manifests specify source, version, declared licence, coverage and selection rule. Import retains exact normalised JSONL bytes, not necessarily the original upstream dataset. The SHA-256 integrity check compares batch hashes, reconstructed payloads and membership. It detects corruption but is not an external signature or proof of authenticity. Audit metadata may reveal future information and must not be passed to point-in-time models. Availability and provenance declarations require independent verification.

No HER record is automatically converted into a core Observation or changes a forecast. Validation remains UNMEASURED; admission remains NOT_ADMITTED. Independent local development, coincidence, common external forcing, known network transmission and unidentified sources must remain competing explanations.

Candidate datasets: [PEOPLE 3000](https://www.p3k14c.org/), [Seshat](https://zenodo.org/records/8120128), [NOAA paleoclimate](https://www.ncei.noaa.gov/access/paleo-search/), [Allen Ancient DNA](https://doi.org/10.7910/DVN/FFIDCW), [RADON](https://radonb.ufg.uni-kiel.de/). These are candidates, not ingested or validated feeds.

See [integrated discovery](Integrated_Discovery_Addendum.md).

Research export verifies archived bytes, reconstructed records and batch membership in the same database read transaction before returning a packet. This is a corruption check, not proof of authentic publication dates, complete collection or external tamper resistance.
