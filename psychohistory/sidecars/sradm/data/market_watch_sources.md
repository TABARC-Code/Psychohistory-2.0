# Candidate sources and measurement contracts

Sources identified for acquisition; no live series ingested in v0.15. Record actual release time, observation period, geography, cohort, unit, currency base year, source ancestry and a measurement regime before screening. Do not backfill unavailable observations from revised data. Dates and period slots are caller supplied; the current prototype does not authenticate them.

| Domain | Source | Caveat |
|---|---|---|
| Short selling | [FINRA developer documentation](https://developer.finra.org/docs) | Short interest is a stock; short sale volume a flow. Do not substitute. Record dissemination date and scope. |
| Short selling | [FCA net short disclosure](https://www.fca.org.uk/markets/short-selling/notification-disclosure-net-short-positions) | UK disclosure is thresholded; missing is not zero. |
| Short selling | [FCA PS26/5](https://www.fca.org.uk/publications/policy-statements/ps26-5-changes-uk-short-selling-regime) | 13 July 2026 aggregate disclosure change; distinct measurement regimes. |
| Short selling | [SEC 2021 market structure report](https://www.sec.gov/about/reports-publications/staff-report-equity-options-market-structure-conditions-early-2021) | Historical case study, not evidence available before event. |
| Habits | [BLS ATUS](https://www.bls.gov/tus/data.htm), [consumer expenditure microdata](https://www.bls.gov/cex/pumd.htm) | Survey weights and cohort definitions; cross-sectional repeated surveys are not individual longitudinal histories. |
| Habits | [ONS family spending](https://www.ons.gov.uk/peoplepopulationandcommunity/personalandhouseholdfinances/expenditure/bulletins/familyspendingintheuk/latest) | Inflation-adjusted measures; check vintage and sampling. |
| Commercial franchise | [FTC franchise rule](https://www.ftc.gov/legal-library/browse/rules/franchise-rule), [FDD guide](https://www.ftc.gov/business-guidance/resources/consumers-guide-buying-franchise) | Item 19 financial performance may be absent; item 20 outlets, closures, transfers. Obtain original dated disclosure from lawful source. |
| Commercial franchise | [SEC EDGAR](https://www.sec.gov/edgar/search/) | Public company filings; same-store metrics may differ across companies. |
| Entertainment franchise | [Ofcom Media Nations](https://www.ofcom.org.uk/media-use-and-attitudes/media-habits-adults/media-nations-2026) | Aggregate media behaviour, not title-level returning audience or profitability. Rights-holder data may be required. |
| Memes | [Wikimedia Analytics API](https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/) | Page views are attention, not adoption or unique creators. |
| Memes | [Google Trends data FAQ](https://support.google.com/trends/answer/4365533) | Normalised sampled query interest; do not join independently scaled windows without validation. |

Platform APIs and rights-holder or panel data needed for actual retention, creator breadth and conversion. Use aggregate lawful data; no personal profiling. Stock data for free float, historical volume, borrow fees and fundamental stress requires matched source contracts. No automated acquisition jobs configured.
