# Feature candidates and leakage risks

**Status: proposal.** No features are built yet. This lists what each source could contribute,
when each piece of information becomes available, and what would leak information from the future.

## The forecast timeline

Take the recommended setup ([targets.md](targets.md)): FEWS NET rounds in February, June and
October, a forecast made at round *t* for round *t+1*, four months later.

```
 month m-1            month m (round t)                 month m+4 (round t+1)
 ... data up to here | round t phase published;        | phase to predict
                     | forecast issued                  |
```

- **Feature cut-off:** every monthly series is used up to the end of month *m-1*, the month
  before round *t*'s month. That leaves a month for publication lags (below).
- **Known at issue:** round *t*'s own classification, which is what FEWS NET publishes at that
  round. The API has no publication dates, so "issued at the end of month *m*" is an assumption to
  check against a sample of FEWS NET report dates before modelling.
- **Never used as features:** anything dated after the cut-off, and anything that is itself a
  forecast of round *t+1*.

## Candidate features by source

Lag = how long after the end of a month its data are normally available.

| Source | Candidate features (county level unless stated) | Lag | Available from |
| :- | :- | :- | :- |
| FEWS NET (round *t*) | current phase; humanitarian-assistance mark ("!"); phase at *t-1* and *t-2*; rounds in phase 4+ in the last two years; share of neighbouring counties in phase 4+; share of the state in phase 4+ | at issue | 2011 |
| Calendar | round month (February, June or October) | none | always |
| Flood monitor: rainfall (CHIRPS) | total and % of normal over the last 1, 3 and 6 months; last rainy season's total as % of normal | final data about three weeks; preliminary within days | 1991 |
| Flood monitor: NDVI (MODIS) | anomaly over the last 1 and 3 months; peak of the last growing season against the county's trend | 16-day composites, within weeks | 2001 |
| Flood monitor: open water (Sentinel-1/2) | new water (km² and % of county) over the last 1 and 3 months; largest new-water extent in the last flood season (July-December) | days to weeks | 2019 |
| WFP prices | log change of sorghum and maize prices over 1, 3 and 12 months (nearest market or state median); goat-to-sorghum and wage-to-sorghum terms of trade (from 2018); change in the unofficial exchange rate (from October 2016); fuel price change | weeks; HDX updates about monthly | 2006 (sorghum), 2018 (terms of trade) |
| UCDP | lethal events and deaths in the county, its neighbours and its state over the last 3, 6 and 12 months; by type of violence | Candidate: up to a month. GED final: once a year | 2011 |
| Population (COD-PS) | log population; density | static | 2025 estimate |
| IOM DTM (if allowed) | IDPs and returnees as a share of population; change since the previous DTM round | months | 2018 at location level |

Not proposed as features: the county identity (it would memorise counties and break the
leave-area-out test), the calendar year (a time trend can't be extrapolated to the test years),
and FEWS NET's or IPC's projections (used as a benchmark instead, see below).

## Leakage risks

| # | Risk | Where | Why it leaks | Proposed handling |
| -: | :- | :- | :- | :- |
| 1 | **Projections of the target period** | FEWS NET ML1/ML2; IPC first and second projections | They are analysts' forecasts of round *t+1*. Those made at round *t* are available in time, but using them turns the model into a correction of FEWS NET, and its skill could no longer be compared with FEWS NET's | Benchmark only, never a feature |
| 2 | **Updates published between rounds** | FEWS NET Key Message Updates, Outlook Updates and Alerts; IPC projection updates | Published after round *t* with newer information about the period being forecast | Excluded entirely |
| 3 | **Data from inside the forecast window** | every monthly series | Rain, prices or conflict in months *m* to *m+4* are not known at issue | Hard cut-off at the end of month *m-1*, enforced by one function and unit-tested |
| 4 | **Publication dates not recorded** | IPC analyses, FEWS NET Outlooks | A classification dated "September" may have come out in October or November | IPC: only as a check, never as a feature. FEWS NET: check a sample of report dates; if any came out more than a month into their period, move the issue date |
| 5 | **Baselines that include future years** | flood monitor: rainfall normal 1991-2020, NDVI trend 2001-2020 | A 2017 anomaly computed against a 1991-2020 normal uses 2018-2020 rainfall | Recompute normals and trends from the raw monthly tables using only years before each training cut-off |
| 6 | **Flags defined on the whole period** | flood monitor's `flag_flood` | It compares each month with the county's own 80th percentile over 2019-2025, so it uses later years by design; and this rule was adopted over an alternative after both were compared with OCHA's flood lists for 2019-2025 | Use the continuous indicators, not the flags; any percentile is computed from training years only |
| 7 | **Revised data** | UCDP GED final; WFP prices; CHIRPS final | The backtest sees cleaned, revised data that a forecaster in real time did not have | Accept for the backtest, say so in the results; for 2026 use UCDP Candidate. Optionally test with a one-month extra lag |
| 8 | **Outputs of the same analysis** | IPC acute malnutrition; OCHA people in need | Built from, or released with, the classifications being predicted | Excluded |
| 9 | **Static covariates estimated later** | COD-PS 2025, WorldPop R2025A | Population figures made with later information | Small; accept and note |
| 10 | **Coverage that changes with time** | WFP markets (8 counties in 2011-2014, 27 in 2025) | Whether a price exists encodes the year | Use state-level or nearest-market series with a fixed definition; add a "price from own county" flag only if it holds up in the time split |
| 11 | **Validation leakage** | model fitting | Random K-fold mixes past and future rounds and neighbouring counties; scaling, imputation or encoding fitted on all rows | Time-based splits with a gap; all preprocessing fitted inside each training fold (see [validation_design.md](validation_design.md)) |
| 12 | **Choices made after seeing the test** | everything | Tuning features, thresholds or the test window after looking at test results | Fix target, split, metrics and the test window in writing, with a hash, before the first model is scored on the test rounds (as in the Valencia project) |

Not leakage, but label noise to state in the limitations: FEWS NET's unit changes (2014-2017), the
Baliet and Akoka split in IPC, the change of IPC scale versions (2.0 to 3.1), and the 2024-2025
12-month gap between FEWS NET rounds.
