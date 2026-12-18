# Features and leakage

**Status: decided on 18 December 2026** ([decisions.md](decisions.md): D3, D10 and B1-B4). The
features built so far are listed under [Features built](#features-built). The other candidates
below are not used yet. The leakage rules apply to all of them.

## The forecast timeline

FEWS NET rounds come in February, June and October. A forecast made at round *t* (month *m*) is
for round *t+1*, four months later.

```
 month m-1              month m (round t)    month m+1                month m+4 (round t+1)
 ... data up to here  |                    | forecast issued by the | phase to predict
   (feature cut-off)  |                    | end of this month      |
```

- **Feature cut-off:** every monthly series is used up to the end of month *m-1*, the month
  before round *t*'s month (D3). One function in `src/ssd_ews/timeline.py` sets every window,
  and a unit test checks that a feature does not change when data after the cut-off change.
- **Known at issue:** round *t*'s own classification, from FEWS NET's Outlook for that round. The
  API has no publication dates, so they were checked against ReliefWeb and the FEWS NET Data
  Warehouse (`scripts/check_publication_dates.py`). Of the 25 Outlooks since 2016 with a known
  date, 20 were out by the end of month *m+1*, so the forecast counts as issued then (B1). Five
  came out later; the development results are also shown without them and with only the rounds
  known to be on time (B9).
- **Never used as features:** anything dated after the cut-off, and anything that is itself a
  forecast of round *t+1*.

## Features built

`scripts/build_features.py` writes one row per county and forecast round, October 2015 to
October 2024 (28 rounds x 79 counties). Coverage by year is in
[`outputs/feature_coverage.csv`](../outputs/feature_coverage.csv).

| Source | Feature | Definition |
| :- | :- | :- |
| FEWS NET (round *t*) | `phase_t`, `assistance_t` | the county's phase and "!" assistance mark at the forecast round |
| | `phase_tm1` | its phase at the round before |
| | `p4_rounds_last6` | rounds in phase 4+ among the last six up to the forecast round |
| | `neigh_p4_share_t` | share of classified neighbouring counties in phase 4+ at the round |
| | `state_p4_share_t` | the same for the other counties of its state (Abyei with Warrap) |
| Rainfall (CHIRPS) | `rain_season_pct` | the latest main season as % of the 1991-2014 normal: May-October of the previous year at the February and June rounds, May-September at the October round |
| | `rain_3m_pct` | the last 3 months as % of normal; missing in the dry season (normal under 30 mm) |
| NDVI (MODIS) | `ndvi_anom_1m`, `ndvi_anom_3m` | mean standardised anomaly over the last 1 and 3 months, against the same calendar month in the previous ten years (at least eight) |
| Open water (Sentinel-1/2) | `flood_new_pct_6m_max` | the largest monthly new-water area over 6 months, % of the county; from cut-offs in June 2019 |
| Conflict (UCDP GED) | `deaths_6m`, `events_6m`, `deaths_12m` | deaths and events in the county, events placed at county level or better (B3) |
| | `neigh_deaths_6m`, `state_deaths_6m` | deaths in the neighbouring counties; in the state, including events placed only to a state |
| Prices (WFP) | `sorghum_logchg_3m`, `sorghum_logchg_12m` | log change of the retail sorghum price, median over the markets of the county's state that report both months, else over all markets (B4) |
| | `sorghum_level`, `fx_logchg_3m` | which of the two medians was used; the national median change in the unofficial exchange rate (from October 2016) |
| Population (COD-PS) | `log_pop`, `log_density` | 2025 estimate |
| Seasonal forecast (NOAA NMME) | `nmme_rain_anom_jun_sep` | the May forecast's mean rainfall anomaly for June to September (multi-model mean, mm a day, months weighted by days), averaged over the county's 1° cells by overlap area; at the June round only, 0 at the others. The forecast is out by 9 May, so it counts as May data, inside the June round's cut-off (B15) |

The models add the label month (two dummies) and log(1 + `deaths_6m`). Which features each model
uses is in [validation_design.md](validation_design.md).

## Candidates considered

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
| IOM DTM (not used: licence, D6) | IDPs and returnees as a share of population; change since the previous DTM round | months | 2018 at location level |

Not used as features: the county identity (it would memorise counties and break the
leave-one-state-out check), the calendar year (a time trend can't be extrapolated to the test
years), and FEWS NET's or IPC's projections (the benchmark instead, D10).

## Leakage risks

| # | Risk | Where | Why it leaks | Handling |
| -: | :- | :- | :- | :- |
| 1 | **Projections of the target period** | FEWS NET ML1/ML2; IPC first and second projections | They are analysts' forecasts of round *t+1*. Those made at round *t* are available in time, but using them turns the model into a correction of FEWS NET, and its skill could no longer be compared with FEWS NET's | Benchmark only, never a feature of the main model (D10) |
| 2 | **Updates published between rounds** | FEWS NET Key Message Updates, Outlook Updates and Alerts; IPC projection updates | Published after round *t* with newer information about the period being forecast | Excluded entirely |
| 3 | **Data from inside the forecast window** | every monthly series | Rain, prices or conflict in months *m* to *m+4* are not known at issue | Hard cut-off at the end of month *m-1*, enforced by one function and unit-tested |
| 4 | **Publication dates not recorded** | IPC analyses, FEWS NET Outlooks | A classification dated "September" may have come out in October or November | IPC: only as a check, never as a feature. FEWS NET: dates checked; issue date moved to the end of month *m+1* (B1); results also shown without late rounds and with only rounds known to be on time (B9) |
| 5 | **Baselines that include future years** | flood monitor: rainfall normal 1991-2020, NDVI trend 2001-2020 | A 2017 anomaly computed against a 1991-2020 normal uses 2018-2020 rainfall | Rainfall: fixed 1991-2014 normal. NDVI: the previous ten years of the same calendar month (B2) |
| 6 | **Flags defined on the whole period** | flood monitor's `flag_flood` | It compares each month with the county's own 80th percentile over 2019-2025, so it uses later years by design; and this rule was adopted over an alternative after both were compared with OCHA's flood lists for 2019-2025 | Not used: only the continuous indicators are features |
| 7 | **Revised data** | UCDP GED final; WFP prices; CHIRPS final | The backtest sees cleaned, revised data that a forecaster in real time did not have | Accepted for the backtest and stated in the results. Optionally test with a one-month extra lag |
| 8 | **Outputs of the same analysis** | IPC acute malnutrition; OCHA people in need | Built from, or released with, the classifications being predicted | Excluded |
| 9 | **Static covariates estimated later** | COD-PS 2025, WorldPop R2025A | Population figures made with later information | Small; accepted and noted |
| 10 | **Coverage that changes with time** | WFP markets (8 counties in 2011-2014, 27 in 2025) | Whether a price exists encodes the year | State or national medians of log changes, with a fixed definition (B4); no "price from own county" flag |
| 11 | **Validation leakage** | model fitting | Random K-fold mixes past and future rounds and neighbouring counties; scaling, imputation or encoding fitted on all rows | Expanding window by round; imputation and scaling inside a scikit-learn pipeline fitted on each training window (D8, B5) |
| 12 | **Choices made after seeing the test** | everything | Tuning features, thresholds or the test window after looking at test results | Every decision logged with its date in [decisions.md](decisions.md); that file and [validation_design.md](validation_design.md) hashed before the first model is scored on the test rounds |

Not leakage, but label noise to state in the limitations: FEWS NET's unit changes (2014-2017), the
Baliet and Akoka split in IPC, the change of IPC scale versions (2.0 to 3.1), and the 2024-2025
12-month gap between FEWS NET rounds.
