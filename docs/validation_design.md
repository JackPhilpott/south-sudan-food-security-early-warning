# Validation design

**Status: decided on 18 December 2026.** The decisions and their reasons are in
[decisions.md](decisions.md) (D1-D18 for scope, B1-B16 for the build). The development results
are in [development_results.md](development_results.md). The test rounds are scored once, by
`scripts/run_test.py`, after this file and decisions.md are frozen (B16); the results are in
[test_results.md](test_results.md).

Target `entered_p4`: a county in phase 1-3 at FEWS NET round *t* is in phase 4+ at round *t+1*.
Secondary target `p4plus`: phase 4+ at *t+1*, for every county. The unit is county x round, with
label rounds from February 2016 (D1-D4).

## Rows and labels

- One row per county and forecast round *t*: features up to the end of the month before round
  *t* ([features_and_leakage.md](features_and_leakage.md)), plus the phase at *t*. The forecast
  counts as issued at the end of the month after round *t* (B1).
- Label: the county's phase at round *t+1*, from FEWS NET's current situation (D2). For
  `entered_p4`, only counties in phase 1-3 at *t* are rows.
- A row's label becomes known at round *t+1*. A model used at round *t* is trained only on rows
  whose label round is *t* or earlier.

## Time-based split

| Part | Label rounds | Rounds | At-risk rows | Entries into 4+ | Use |
| :- | :- | -: | -: | -: | :- |
| Development | Feb 2016 to Oct 2022 | 21 | 1,298 | 183 | fitting and every model choice, by expanding window |
| Test | Feb 2023 to Oct 2024 | 6 | 303 | 62 | scored once, at the end, with bootstrap intervals |
| Reported apart | Oct 2025 | 1 | 67 | 4 | follows a 12-month gap, so a different horizon |
| Left out | Feb and Jun 2026 | 2 | 124 | 26 | backtests only (D5) |

**Expanding window by round (D8).** Each development label round from February 2019 to October
2022 is scored by a model trained on every label round from February 2016 up to its forecast
round, so the first window has 9 rounds (February 2016 to October 2018). The rule "train on label
rounds up to the forecast round" is the embargo: no training label postdates the forecast. It
replaces the four yearly folds of the first draft.

Scored development rows by year of the label round:

| Year | At-risk rows | Entries |
| :- | -: | -: |
| 2019 | 188 | 27 |
| 2020 | 185 | 47 |
| 2021 | 161 | 17 |
| 2022 | 151 | 39 |

Model choice, feature choice and calibration are settled on these rounds. The test rounds are
scored once with the chosen model; that score is the headline.

## Leave-one-state-out check

Spatial transfer is tested separately so it doesn't blur the time test (D8):

- **Groups:** the 10 states, with Abyei (one county) grouped with Warrap, its neighbour.
- **Design:** the same expanding windows, but each model is trained without one state's rows and
  scores only that state's rows of the round. Time order is kept, so the check measures how well
  the model carries to an area it hasn't seen, not how well it remembers the past.
- **Report:** PR-AUC and recall next to the time-split result, and recall per state. A big drop
  would say the model leans on where a county is rather than on what is happening there.
- Features about neighbouring counties at round *t* stay allowed, even across a held-out state's
  border: they are observed at *t*, not labels.

## Metrics

All on the at-risk rows of the part being scored. Entries cluster in time (0 to 22 in one round),
so uncertainty comes from resampling **rounds**, not rows: a percentile bootstrap over rounds
(2,000 resamples, fixed seed) gives 90% intervals.

| Metric | What it answers | Note |
| :- | :- | :- |
| PR-AUC (average precision) | ranking quality when events are uncommon | shown against the no-skill line, the event rate in that part |
| Recall at the 19.4% alert rate | of the counties that entered phase 4+, how many were flagged | 19.4% is the share FEWS NET's projection flagged since 2016 (D9). One ranking over all scored rows; ties at the cut split pro rata |
| Precision at the same rate | how many alerts were right | |
| Recall against FEWS NET | on the rows with FEWS NET's projection, each model flags as many rows as FEWS NET did | the difference in recall, with its interval (D9) |
| PR-AUC against FEWS NET | the same rows, with FEWS NET's projected phase as its score | the difference in PR-AUC, with its interval (D9, B11) |
| Brier score and Brier skill score | accuracy of the probabilities | skill against the training base rate by label month |
| Reliability | do predicted probabilities match observed frequencies | 5 bins of equal size, with calibration intercept and slope |
| Recall with the same budget in every round (secondary) | each forecast, FEWS NET's included, flags the top 19.4% of every round's counties | added after the gradient-boosting results, so secondary; the pooled comparison stays primary (B14) |

Results are also broken down by label month (February, June, October), because entries are
seasonal, and by round.

## Baselines and models

| Model | What it is | Why |
| :- | :- | :- |
| Base rate by label month | the training share of entries in that month | the reference for the Brier skill score |
| Persistence | next phase = current phase | the natural baseline for `p4plus`; for `entered_p4` it never fires, which is the point of choosing that target |
| Seasonal transition rate | the training share of entries by current phase and label month | the honest naive baseline for `entered_p4`: no data beyond the classification and the calendar |
| Logistic regression, core | L2-regularised, six inputs: current phase, label month, the latest main-season rainfall, the 3-month NDVI anomaly, conflict deaths over 6 months, the 3-month sorghum price change | the simple statistical model any more complex model must beat (B5) |
| Logistic regression, core + FEWS NET history | the core plus the "!" assistance mark, rounds in phase 4+ among the last six, and the share of neighbouring counties in phase 4+ | what FEWS NET's own classification at round *t* adds |
| Gradient boosting, core and core + FEWS NET history | scikit-learn's HistGradientBoostingClassifier on the same two input sets: trees of depth 2, 100 trees at learning rate 0.05, at least 40 rows in every leaf, L2 penalty 5; fixed before its first run, not tuned | whether the model form, rather than the information, limits the logistic regression (D14, B13) |
| Logistic regression, core + FEWS NET history + seasonal forecast | the history model plus one input: NOAA NMME's May forecast of June-September rainfall (multi-model mean anomaly), averaged over each county, used at the June round only | whether a seasonal forecast closes the October gap; fixed before its first run with a rule for keeping it (D16, B15) |
| FEWS NET's own projection (ML2) | the phase FEWS NET projected at round *t* for round *t+1* | the expert benchmark, never an input to the main model (D10). Since February 2016: alert rate 19.4%, recall 46.9%, precision 39.6% |

**Final model (D17):** logistic regression, core + FEWS NET history. **Second test line (D18):**
logistic regression, core. Both are scored on the test rounds, as B16 sets out.

A hybrid model that uses FEWS NET's projection (D10) and explanations of individual forecasts
come later.

## Rules fixed before the first test score

1. Target, horizon, window, split, metrics and the alert rate as written here and in
   [decisions.md](decisions.md).
2. All preprocessing (scaling, imputation, normals) is fitted on training rows only, inside each
   window.
3. The comparison with FEWS NET uses its alert rate (D9); there is no separate threshold from a
   cost ratio (D12).
4. The final model is chosen on the development rounds. Then this file and
   [decisions.md](decisions.md) are hashed, and the hashes recorded, before the test rounds are
   scored once (D13).
5. The IPC check is run after the test score: the model's forecasts against IPC's classification
   where an IPC analysis falls within two months of the FEWS NET round (September 2023 and
   September 2024 for the test rounds; September 2025 for the round reported apart), with phases
   derived by the 20% rule marked as such.
6. How the test is scored, which forecasts are scored, and which files are frozen before it, are
   fixed in B16. After the test is scored, this file and decisions.md are not changed in the same
   session.

## Known weak points

- **Small number of independent events.** 183 entries in development, but they come in waves
  (2020 alone has 47), so the effective sample is closer to the 21 rounds than to the 1,298 rows.
  Models stay small and every result carries an interval.
- **The labels are analysts' judgements,** FEWS NET's in particular, not measurements. The model
  learns to anticipate FEWS NET's classification, which is what an early-warning user acts on, but
  it should be described that way.
- **Publication timing is only partly known.** Of the 12 scored development forecast rounds, 4
  have no publication date; the timing checks are in [development_results.md](development_results.md).
- **Different horizon after the 2025 gap,** hence the separate line for October 2025.
