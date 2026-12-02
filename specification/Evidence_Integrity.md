# Evidence and numerical integrity

Ancestry overlap must not be subtracted repeatedly. For each observation group, form disjoint subsets whose members share an ancestor, leaving singletons for ungrouped records. Their count is an upper bound on the size of a pairwise ancestry-disjoint subset; it is not effective sample size or a proof of independence. The greedy cover is deterministic but not necessarily minimal. Connected ancestry clusters are preserved as separate grouping diagnostics. The legacy endogenous-reproduction field measures ancestry-linked excess events (record count minus cluster count), not proof of endogenous origin.

The coupling gate requires finite positive held-out gain and explicit boolean confirmations; it is still an interface for declared validation, not independent verification of the declarations. Brier scoring rejects non-finite probabilities, non-binary labels and repeated forecast IDs; baseline skill requires the same full set of forecast rows.

HER is a registered evidence-only research module. A unified manifest must explicitly report its availability, zero evidence or diagnostic status; HER itself cannot be marked ADMITTED. Its research export checks archive integrity in the same read transaction as snapshot construction. It remains separate from the production forecast pipeline.

OU and Hawkes estimators reject malformed observations and unstable/degenerate fits. They optimise in scaled units, transform fitted rates back into original time units, and mark boundary solutions unresolved. The OU transition variance uses expm1 for short intervals; Hawkes uses a constrained branching ratio and recursive exponential history. These are conditional likelihoods, not validated transition hazards. A finite fit is not proof of model adequacy; null, residual, identifiability and prospective validation remain necessary.

Vintage selection selects the first or latest eligible release by timestamp before checking for conflicts at the selected release. Ambiguous selected vintages are rejected independent of input order. Vintage selection is source-specific; heterogeneous sources must not be silently pooled.
