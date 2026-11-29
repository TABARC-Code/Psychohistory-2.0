# Cross-domain release evidence

All 16 newly collected rows are manually transcribed from dated publisher releases, not from a modern revised series. `cross_domain_releases.csv` records the original URL, release date, ancestry label, unit and measurement regime. The source files are not bundled or cryptographically authenticated; the CSV hash verifies only the local transcription. Source dates denote reported publication dates, not independently verified web posting times. The evaluator adds two calendar days for conservative availability of date-only records.

## Retail

US Census Bureau Quarterly Retail E-Commerce Sales, Q4 reports for 2018–2025: use the full-calendar-year totals and percentages in the front-page annual summary, not the Q4 values. Sales are nominal USD billions, not inflation-adjusted physical volumes. Values are from each report's contemporary annual estimate (different vintage from the preceding year's estimate printed in the same document). Historical archive: https://www.census.gov/retail/ecommerce/historic_releases.html. The 2024 report is now annotated with a revision notice: on 25 April 2025 estimates were restated to 2017 NAICS and employer-only coverage. The old 2024 estimate is preserved in the body; 2025 uses the new basis. No triple spanning this break is scored. The 2020 PDF direct retrieval timed out and screenshot was unavailable; its indexed full front-page text was used instead. All other seven report front pages were checked visually. No same-vintage comparable backseries was collected, so vintage revisions within the earlier regime can still confound structural comparisons.

## Innovation

WIPO annual press releases reporting PCT international applications by applicant origin. The numerator is applications from China, the denominator is all PCT applications, and the share is calculated without intermediate rounding. Reported totals are preliminary and may be rounded. PCT counts are not grants, patent quality, total domestic patent filings, technological leadership or direct innovation output. They can reflect filing incentives, strategy and policy. No inference about causal drivers or welfare is made. WIPO reports and figures are linked row-by-row. https://www.wipo.int/en/web/pct-system/highlights

## Energy

Five inherited IRENA records, reproduced unchanged from `renewable_releases.csv`. This is the earlier development case, not new evidence. See `renewable_release_notes.md` for source ancestry, including syndicated copies. Share is the reported share of net power capacity additions, volume is reported renewable capacity additions in GW, not actual electricity generation. Definitions and revisions still require independent source auditing.

## Evaluation scope

Three convenience-selected domains, all retrospectively examined. Overlapping forecast origins and shared macro shocks prevent treating the 14 matched forecasts as independent experiments. No new threshold fitting or model selection on these results. The inherited two thresholds were used with a 1e-12 numerical tolerance only. The joint gate is compared with share-only, volume-only (direction-coherent), persistence, last-step drift and expanding within-regime drift. No p-values, probability calibration, causal claims, or admission decision are inferred. The original threshold mechanism was developed using the energy case. The new two domains are transfer checks, not independently preregistered held-out experiments.
