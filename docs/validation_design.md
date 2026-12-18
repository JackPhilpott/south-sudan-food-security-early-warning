# Validation design (proposal)

**Status: proposal, no modelling yet.** Written for the recommended setup in
[targets.md](targets.md): target `entered_p4` (a county in phase 1-3 at FEWS NET round *t* is in
phase 4+ at round *t+1*), secondary target `p4plus` at *t+1*, county x round from February 2016.
If Jack picks another target or window, the structure stays and the counts change.

## Rows and labels

- One row per county and forecast round *t*: features up to the end of the month before round
  *t* ([features_and_leakage.md](features_and_leakage.md)), plus the phase at *t*.
- Label: the county's phase at round *t+1*. For `entered_p4`, only counties in phase 1-3 at *t*
  are rows.
- A row's label becomes known at round *t+1*. A model used at round *t* may only be trained on rows
  whose label round is *t* or earlier.

## Time-based split

| Part | Label rounds | Rounds | At-risk rows | Entries into 4+ | Use |
| :- | :- | -: | -: | -: | :- |
| Development | Feb 2016 to Oct 2022 | 21 | 1,298 | 183 | fitting and model choice, by rolling origin |
| Test | Feb 2023 to Oct 2024 | 6 | 303 | 62 | scored once, at the end |
| Reported apart | Oct 2025 | 1 | 67 | 4 | a 12-month gap after October 2024, so a different horizon |
| Optional extension | Feb and Jun 2026 | 2 | 124 | 26 | needs rainfall and NDVI for 2026 (not in the flood monitor's tables) |

**Rolling origin inside development.** Four folds, each validating one year and training on every
earlier label round, with a one-round embargo so that no training label postdates the first
validation forecast:

| Fold | Validate on label rounds in | At-risk rows | Entries |
| :- | :- | -: | -: |
| 1 | 2019 | 188 | 27 |
| 2 | 2020 | 185 | 47 |
| 3 | 2021 | 161 | 17 |
| 4 | 2022 | 151 | 39 |

Model choice, feature choice, calibration and the alert threshold are all settled on these folds.
The test rounds are scored once with the chosen model; that score is the headline.

## Leave-area-out check

Spatial transfer is tested separately so it doesn't blur the time test:

- **Groups:** the 10 states, with Abyei (one county) grouped with Warrap, its neighbour.
- **Design:** within the same time split, train on the earlier rounds of all other states and
  score the later rounds of the held-out state. Time order is kept, so the check measures how well
  the model carries to an area it hasn't seen, not how well it remembers the past.
- **Report:** recall and PR-AUC per held-out state, next to the time-split result. A big drop for a
  state (Upper Nile, with 12 counties, or Jonglei, with 11) would say the model leans on where a
  county is rather than on what is happening there.
- Features about neighbouring counties at round *t* stay allowed: they are observed at *t*, not
  labels.

## Metrics

All on the at-risk rows of the part being scored. Entries cluster in time (0 to 22 in one round),
so uncertainty comes from resampling **rounds**, not rows: a bootstrap over rounds gives 90%
intervals for every metric.

| Metric | What it answers | Note |
| :- | :- | :- |
| PR-AUC (average precision) | ranking quality when events are uncommon | shown against the no-skill line, the event rate in that part |
| Recall at a fixed alert rate | of the counties that entered phase 4+, how many were flagged when flagging a fixed share of at-risk counties | main alert rate 20%, close to FEWS NET ML2's 19.4% since 2016; also "top 10 counties per round" |
| Precision at the same alert rate | how many alerts were right | |
| Brier score and Brier skill score | accuracy of the probabilities | skill against the training base rate by round month |
| Reliability plot | do predicted probabilities match observed frequencies | 5 bins of equal size; with calibration intercept and slope |

Results are also broken down by round month (February, June, October), because entries are
seasonal.

## Baselines

| Baseline | What it is | Why |
| :- | :- | :- |
| Persistence | next phase = current phase | the natural baseline for `p4plus`; for `entered_p4` it never fires (recall 0), which is the point of choosing that target |
| Seasonal transition rate | the training share of entries by current phase and round month | the honest naive baseline for `entered_p4`: no data beyond the classification and the calendar |
| Logistic regression | L2-regularised, a handful of features (current phase, round month, last season's rainfall, NDVI anomaly, conflict deaths over 6 months, 3-month price change), standardised inside each fold | the simple statistical model any more complex model must beat |
| FEWS NET's own projection (ML2) | the phase FEWS NET projected at round *t* for round *t+1* | the expert benchmark: one point on the precision-recall plane (since Feb 2016: alert rate 19.4%, recall 46.9%, precision 39.6%) |

Gradient boosting, calibration and SHAP come after these, as in the plan; they are not part of
this proposal.

## Rules fixed before the first test score

1. Target, horizon, window, split, metrics and the main alert rate as written here, once Jack has
   decided them.
2. All preprocessing (scaling, imputation, any percentiles or normals) is fitted on training rows
   only, inside each fold.
3. The alert threshold comes from the development folds, from a stated cost ratio of a missed
   emergency to a false alarm.
4. This file is hashed and the hash recorded before the test rounds are scored.
5. The IPC check is run after the test score: the model's test-round forecasts against the
   official IPC classification where an IPC analysis falls within two months of the FEWS NET
   round (September 2023 and September 2024).

## Known weak points

- **Small number of independent events.** 183 entries in development, but they come in waves
  (2020 alone has 47), so the effective sample is closer to the 21 rounds than to the 1,298 rows.
  Models stay small and every result carries an interval.
- **The labels are analysts' judgements,** FEWS NET's in particular, not measurements. The model
  learns to anticipate FEWS NET's classification, which is what an early-warning user acts on, but
  it should be described that way.
- **Different horizon after the 2025 gap,** hence the separate line for October 2025.
