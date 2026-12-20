# Decision log

Every decision that shapes the model or how it is judged, with its date and reason, oldest
first. There are two kinds:

- **Scope (D):** decided by the project's author after the data scoping in
  [targets.md](targets.md), [features_and_leakage.md](features_and_leakage.md) and
  [validation_design.md](validation_design.md).
- **Build (B):** choices made while implementing those decisions. They stay open to review. A
  change is logged as a new entry that names the one it replaces; old entries are not rewritten.

B1 to B8 were fixed before the first model was scored on any round. Later entries say what
they followed. The test rounds are scored once, after the freeze in B16; the results are in
[test_results.md](test_results.md).

## 18 December 2026: scope

**D1. Target.** Primary: `entered_p4`, meaning a county in phase 1-3 at a FEWS NET round is in
phase 4 or worse (Emergency) at the next round. Secondary: `p4plus`, phase 4+ at the next round,
for every county.
*Why:* since February 2016, phase 3+ covers 85% of county-rounds, so it is the normal state
rather than an event. Phase 4+ as a level is mostly persistence: 55.2% of counties in phase 4+ are
still there a round later. Entering phase 4+ happened in 275 of 1,792 at-risk county-rounds
(15.3%), in 75 of the 79 counties. Persistence can never predict it, so any skill shows.
*Not chosen:* phase 3+; deterioration by one phase or more, which mixes different moves and is
strongly seasonal.

**D2. Labels.** FEWS NET's current-situation classification for training and testing. Official
IPC is used only as an outside check, with phases derived by IPC's 20% rule marked as derived.
*Why:* the open IPC data have 13 county-level rounds, 4 to 26 months apart, and no official area
phase after October 2022. FEWS NET has a round every four months since 2016, through an open API.
The two agree on phase 4+ status in 81.9% of matched county-rounds.
*Consequence:* the model learns to anticipate an analyst's classification, and results are
described that way.

**D3. Horizon and data cut-off.** One round ahead, four months since 2016. Monthly data are used
up to the end of the month before the forecast round. FEWS NET's publication dates were checked
before modelling (B1).
*Why:* one round is the step of the label series and the horizon of FEWS NET's own medium-term
projection, the benchmark. Stopping a month before the round leaves room for publication lags.
*Later, perhaps:* two rounds ahead.

**D4. Unit and window.** County x FEWS NET round, label rounds from February 2016.
- Development: February 2016 to October 2022.
- Test: February 2023 to October 2024, scored once at the end, with bootstrap confidence
  intervals.
- October 2025: reported separately.
- Flood extent: used only in a sensitivity check on 2019 onwards.

*Why:* no county was in phase 4 in 2011-2013, so earlier rounds belong to a different regime.
Rounds come every four months from 2016, and the test is the latest stretch of regular rounds.
October 2025 follows a 12-month gap, so it is a different horizon. Open-water data start in 2019.

**D5. Historical backtests only.** The February and June 2026 rounds are left out. Publishing
rule: the project publishes historical backtests only, and never a live or current forecast that
names real counties.
*Why:* the 2026 rounds would need 2026 rainfall and NDVI, which the flood monitor's tables don't
have. A published forecast for named counties could be read as an early-warning product or a
rival to the official classification, which this case study is not.

**D6. No IOM DTM displacement data.**
*Why:* its terms on HDX forbid derivative works and redistribution.

**D7. No IPC API key for now.**
*Why:* official 2023-2025 phases would replace derived ones only in the outside check, not in
any training label.

**D8. Validation inside development:** expanding window by round, plus a leave-one-state-out check.
*Why:* each round is scored by a model trained only on labels that existed before it, as in real
use. Entries cluster by round, so the round is the natural unit. Leaving a state out asks whether
the model carries to an area it has not seen.
*Replaces* the four yearly folds in the first draft of validation_design.md.

**D9. Benchmark at the same alert rate, and on PR-AUC.** Every model is compared with FEWS NET's
own medium-term projection (ML2) at the same alert rate, 19.4% of at-risk counties (ML2's rate
since February 2016), as well as on PR-AUC.
*Why:* two warning systems can only be compared when they raise the same number of alerts. ML2 is
the expert forecast made at the same time for the same round.

**D10. FEWS NET's projection stays out of the main model.** A hybrid model that uses it is a
separate, later experiment.
*Why:* with ML2 as an input, the model becomes a correction of FEWS NET, and its skill can no
longer be compared with FEWS NET's.

**D11. This decision log.**

## 18 December 2026: build

**B1. The forecast is issued at the end of the month after the round.** This applies the rule
set in advance in [features_and_leakage.md](features_and_leakage.md) (risk 4) after checking D3.
- *Finding:* 25 FEWS NET Outlooks for 2016-2026 have a known publication date: 21 from
  ReliefWeb and 4 from the FEWS NET Data Warehouse. Where both sources exist, the warehouse date
  is within a day of ReliefWeb's in 7 of 8 rounds.
  - 22 of the 25 came out after their round's month had ended, a median of 14 days after.
  - 20 were out by the end of the following month.
  - 5 came out later still: June 2016, October 2020, February 2022, June 2022 and October 2022.
  - Data: `outputs/fewsnet_publication_lags.csv`, from `scripts/check_publication_dates.py`.
- *Decision:* the issue date moves from the end of the round's month to the end of the next
  month. The data cut-off stays at the end of the month before the round (D3).
- *Consequence:* a forecast is issued about three months before the month it forecasts, not four.
  Nothing leaks, since the cut-off falls two months before issue. A sensitivity check drops the
  development rounds whose Outlook came out after the issue date.
- *Considered, not changed:* a cut-off one month later, which the publication dates would allow.
  D3 fixed the cut-off.

**B2. Normals that never use a later year** (risk 5).
- **Rainfall:** a fixed normal for 1991-2014, ending before the first forecast round (October
  2015).
- **NDVI:** the same calendar month over the previous ten years.

*Why:* against a fixed 2001-2014 normal, the mean 3-month NDVI anomaly of the development forecast
rounds is +0.30 SD in 2015-2019 and +1.44 SD in 2020-2022. Against the previous ten years it is
+0.04 and +0.91 (`outputs/check_ndvi_drift.csv`). Part of the rise is the wet years, and part is a
slow trend that a fixed normal lets build up until every later round looks green.
*Disclosure:* the drift was first noticed in a feature table that also covered the test years
(features only, no labels). The decision rests on the development years shown here.
*Not chosen:* the flood monitor's own normals (1991-2020 rainfall, 2001-2020 NDVI trend), which
use later years.

**B3. Conflict events placed by location.**
- UCDP GED events go into counties by their coordinates. Events coded to South Sudan count in
  any county. Events coded to Sudan count only inside Abyei, which UCDP codes to either country;
  the other Sudan-coded points inside South Sudan are border geocoding.
- County totals use events located to county level or better (`where_prec` 1-3: 973 of the
  1,119 events since 2011). State totals also use events located only to a state (1,076).
- An event counts in the month it ended.

**B4. Prices.**
- *Definition:* the log change in the retail price of sorghum (white, imported, per 3.5 kg) over
  3 and 12 months to the cut-off month. Each county takes the median over the markets of its
  state, or the national median when its state has none.
- *Why:* this is the longest staple series. Changes and medians are not driven by how many markets
  report (risk 10).
- *Gap:* WFP has no prices at all for February, May and June 2019, and almost none for early 2019.
  The 3-month change is therefore missing for all three 2019 forecast rounds and for some of 2018.
  Models impute it inside each training window.

**B5. Logistic regression, fixed before the first run.**
- **Core:** the six inputs listed in validation_design.md: the current phase; the label month (two
  dummies); the latest main-season rainfall as % of normal; the NDVI anomaly over 3 months;
  log(1 + conflict deaths over 6 months); and the 3-month sorghum price change.
- **Core + FEWS NET history:** the core plus three facts FEWS NET's classification already gives
  at the forecast round: the "!" assistance mark, the number of the last six rounds in phase 4+,
  and the share of neighbouring counties in phase 4+.
- **Settings:** L2 penalty at scikit-learn's default strength (alpha = 1, the old C = 1), not
  tuned. Median imputation and standardisation are fitted inside each training window. No class
  weights, so the probabilities stay on the scale of the base rate.
- *Why:* development has few independent events (183 entries, arriving in waves), so the models
  stay small and untuned, keeping choices few before the test.

**B6. Baselines.**
- **Seasonal transition rate:** the training share of entries by current phase (3, or 1-2) and
  label month, shrunk towards the overall rate with the weight of one row.
- **Base rate by label month:** the reference for the Brier skill score.
- **Persistence:** used for the secondary target only, since for `entered_p4` it never flags
  anyone.

**B7. Scoring.**
- **Rounds scored:** the 12 development label rounds from February 2019 to October 2022. Each is
  scored by a model trained on the label rounds from February 2016 up to its forecast round, so
  the first window has 9 rounds.
- **Alert rate:** one ranking over all scored rows, flagging the top 19.4%. Ties at the cut are
  split pro rata, the expected result of breaking them at random.
- **Against FEWS NET:** on the rows where FEWS NET's projection for the next round exists, each
  model flags as many rows as FEWS NET did, and the recalls are compared. Recall at 19.4% is also
  given.
- **Intervals:** 90% percentile bootstrap over rounds, 2,000 resamples, fixed seed. Rounds are
  resampled because entries cluster in time (0 to 22 in a round).

**B8. Flood sensitivity check.** Two versions of logistic regression are compared: the core, and
the core plus the largest new flooding of the last six months (% of the county). Both are trained
only on label rounds from February 2020, the first whose forecast has six months of open-water
data, and scored on February 2021 to October 2022.

## 18 December 2026: after the first development run

These entries came after the development results in
[development_results.md](development_results.md) were first produced. None changes a model or a
feature.

**B9. A second timing check: only the Outlooks known to be on time.**
- *Finding:* of the 12 scored forecast rounds, 5 Outlooks are known to have been out by the issue
  date (B1), 3 were late (October 2020, February 2022 and June 2022) and 4 have no publication
  date (June 2019, February 2021, June 2021 and October 2021): no ReliefWeb copy was found, and
  the warehouse dates before 2022 are batch loads.
- *Decision:* besides dropping the 3 late rounds (B1), a second check scores only the 5 rounds
  known to be on time.
- *Why:* dropping the late rounds alone would leave 4 rounds whose timing is unknown, so it does
  not show that every forecast kept could have been issued on time.

**B10. Features stop at the October 2024 forecast round.** The feature table also covered the
forecast rounds of October 2025, February 2026 and June 2026. Those only forecast 2026 label
rounds, which D5 leaves out, so they are no longer built.
*Check:* every development output stayed byte-identical, as it should when no feature reads a
later round.

**B11. FEWS NET's PR-AUC.** FEWS NET's projection is a phase, not a probability, so for PR-AUC its
projected phase is the score: counties projected in phase 4+ come first, then phase 3, then the
rest, and a tie counts as one step (scikit-learn's average precision). Each model's PR-AUC minus
FEWS NET's gets a bootstrap interval, like the other differences.
*Why:* D9 asks for a comparison on PR-AUC as well. The first development run compared the models
with FEWS NET at the same number of flags only.
*Caveat:* a score with a few levels is credited only for the order between phases, so the
comparison at the same number of flags stays the main one.

## 18 December 2026: decisions on the first development results

**D12. FEWS NET's alert rate is the only alert threshold.** There is no separate threshold from a
cost ratio of a missed emergency to a false alarm.
*Why:* flagging as many counties as the expert benchmark is easy to defend, and it leaves one
fewer choice to make before the test.

**D13. The test is scored once, after the final model is chosen.** The final model is chosen on
the development rounds only. [validation_design.md](validation_design.md) and this file are hashed,
and the hashes recorded, before the test rounds are scored.
*Why:* nothing learned from the test rounds may shape the model (risk 12 in
[features_and_leakage.md](features_and_leakage.md)).

**D14. Next model: small gradient boosting.** The same development windows and FEWS NET comparison,
with settings fixed and logged before the first run (B13) and any tuning only inside each
training window. Whether to add a seasonal rainfall forecast issued in May (NOAA NMME or
Copernicus C3S) is decided after its results; until then only their terms and access are checked,
with nothing downloaded.
*Why:* gradient boosting tests whether the model form limits the logistic regression. The October
gap in [development_results.md](development_results.md) points to missing information instead,
which a seasonal forecast might supply.

**D15. The 2026 UCDP Candidate events are no longer downloaded.**
*Why:* nothing has used them since D5.

**B12. One input is collected by hand: FEWS NET's publication dates.**
`data/fewsnet_outlook_publication_dates.csv` is the only input that no script downloads, an
exception to the project's rule that open data are downloaded by script. Agreed on 18 December
2026.
- *Why:* ReliefWeb's API needs a registered application name, so the dates were read from
  ReliefWeb's public listing pages instead.
- *Safeguards:* the table has 21 rows, each with the URL of the page its date comes from, so every
  date can be checked by hand; [data/README.md](../data/README.md) says how it was collected. One
  date looks nominal: the October 2017 Outlook was "originally published" on 1 October 2017,
  before its round's month ended. It affects no scored round.

**B13. Gradient boosting, fixed before its first run** (D14).
- **Models:** scikit-learn's `HistGradientBoostingClassifier` on exactly the inputs of the two
  logistic regressions (B5): `gb_core` and `gb_history`. Each comparison with a logistic
  regression then changes only the model form.
- **Settings:** trees of depth 2, so one tree combines at most two inputs (for example the label
  month and rainfall); at least 40 county-rounds in every leaf; learning rate 0.05; 100 trees; an
  L2 penalty of 5 on the leaf values; no early stopping; no class weights. Missing values are first
  filled with the training window's median, as for logistic regression, so that a missing price
  (all of 2019's forecast rounds) cannot stand in for the year.
- **No tuning.** Tuning inside each training window would be allowed, but none is used: these
  settings stay as they are after the first run.
- **Scored like the logistic regressions:** the same expanding windows, leave-one-state-out check,
  FEWS NET comparison, timing checks, calibration and secondary target. The flood check (B8) stays
  with logistic regression.
- *Why:* the first training window has 53 entries, and development 183 in all. Shallow, heavily
  shrunk trees can still find a threshold or an interaction that logistic regression cannot,
  without the freedom to memorise individual rounds.

## 18 December 2026: decisions on the gradient-boosting results

**D16. A seasonal rainfall forecast is tried before the final model is chosen.** It comes from NOAA's
North American Multi-Model Ensemble (NMME), from the public archive of NOAA's Climate Prediction
Center (CPC): no account, the May forecasts as issued for 2016-2024, US public domain. Copernicus C3S
is not used: it needs an account, and its May forecasts as issued start in 2018. The forecast is one
input with a rule for keeping it, both fixed before its first run (B15). The final model is chosen
on development after that run.
- *Why:* October is where the models fall furthest behind FEWS NET: logistic regression with FEWS
  NET's history catches 6.8% of October's entries, FEWS NET 20.5%. October's outcome depends on the
  June-September rains, and at the June round only a seasonal forecast can see them.

**B14. A second comparison: the same alert budget in every round.** Added on 18 December 2026,
after seeing the gradient-boosting results.
- **Why it was added:** at the pooled cut (B7), gradient boosting flagged no county in February 2019,
  June 2019 and February 2020: its forecasts there were below a cut set on all rounds together.
  Within each round it ranked counties about as well as logistic regression. A budget per round
  compares the forecasts on that ranking alone. Because it was added after seeing results, it is
  secondary: the pooled comparison stays primary (B7, D12).
- **Rule:** in every scored round, each model flags the top 19.4% of that round's at-risk counties
  (rounded to whole counties). A tie at the cut is split pro rata, as in B7. FEWS NET's projection
  flags the same number in each round, ranked by its projected phase as in B11 (phase 5, then 4,
  then 3 and below), with ties split pro rata. Every forecast, FEWS NET's included, then has the
  same budget in every round.
- **Reported:** recall and precision over the 12 scored rounds, and each model's recall minus FEWS
  NET's under the same rule, with 90% intervals over rounds (B7). Primary target only: at-risk
  counties are those not yet in phase 4+ at the forecast round.

**B15. The seasonal forecast input and the rule for keeping it, fixed before its first run** (D16).
- **Data:** CPC's NMME multi-model ensemble mean of monthly precipitation-rate anomalies, from the
  forecasts made in May, as issued (files dated 6-9 May of their year). NetCDF files exist for
  2018-2024. For 2016 and 2017 only GRIB files exist, so those two years come from GRIB. Both
  formats exist for 2018 and 2019: there the NetCDF values are used, and the two formats' county
  values are compared and reported.
- **Input** `nmme_rain_anom_jun_sep`: the forecast's mean rainfall anomaly for June to September, in
  mm a day, with each month weighted by its number of days. Each county gets the average of the 1°
  grid cells it overlaps, weighted by overlap area; a cell's area shrinks with the cosine of its
  latitude.
- **June round only:** the input carries the forecast made at the June round, which predicts the
  October round. It is 0 at the February and October rounds, which use no seasonal forecast. The
  May forecast counts as May data: it is out by 9 May, before the June round's cut-off at the end
  of May (B1).
- **Model** `lr_history_nmme`: logistic regression with core + FEWS NET history (B5), plus this one
  input, with the same settings. Nothing else changes. Gradient boosting does not get the input.
- **Keep rule,** applied once, on the 12 development rounds. The input is kept only if both hold:
  1. the PR-AUC of `lr_history_nmme` is not lower than that of `lr_history`, compared unrounded;
  2. October recall rises: the share of October's entries caught at the pooled 19.4% cut (each
     model's own cut, as in the table by month) is higher than `lr_history`'s (3 of 44, 6.8%).

  Otherwise it is reported as a negative result and not used. Either way, the model is reported in
  full, like the others: the FEWS NET comparison, the same budget per round (B14), leaving one
  state out, the timing checks, calibration and the secondary target.
- **Known before the run:**
  - CPC changed the member models in 2019 and 2021.
  - The files don't state the anomaly base period. CPC's current climatology files, created in
    2021, are 1992-2019 means, so the base may change between the 2020 and 2021 forecasts.
  - GRIB values are packed in steps of 1e-6 mm/s (0.09 mm a day per cell and month).
  - Development has four October rounds (44 entries), so only a large effect would show.
- **Inspected before writing this:** only the files' layout (months, units, grid). No forecast
  values were compared with outcomes.
- *Why:* one input, one season and one rule, all fixed before the run, so the result cannot be
  tuned to the development rounds.

## 18 December 2026: the final model and the test

Decided after the seasonal-forecast run, with every development result in
[development_results.md](development_results.md) known and no test row scored.

**D17. Final model: logistic regression, core + FEWS NET history**, without the seasonal forecast,
exactly as fixed in B5.
*Why:* on the 12 development rounds it is the best of the models on the primary comparisons: PR-AUC
0.259 (0.188 to 0.354); flagging as many counties as FEWS NET's projection, it caught 33.1% of the
entries, 3.8 points fewer than FEWS NET (-11.4 to +3.7). It holds up when a whole state is left out
(PR-AUC 0.249), and with the same budget in every round it is level with FEWS NET (+0.9 points, -3.5
to +6.5). It is also the simplest model here to explain: ten inputs, one coefficient each.
*Not chosen:* gradient boosting with the same inputs (PR-AUC 0.236, 8.5 points behind FEWS NET at
its number of flags); the seasonal-forecast variant, which failed its keep rule (B15); the core model
alone (0.209, 13.1 points behind).
*Known weak point:* October, where it caught 6.8% of the development entries against FEWS NET's
20.5%.

**D18. A second test line: logistic regression, core.** The open-data-only model is scored on the
test rounds beside the final model, with the same comparisons.
*Why:* the project's question is what open data alone can do before FEWS NET's own history of the
county is added, and the test is the only place to answer it once. It is a second line, not a second
chance: the headline is D17's model, fixed here before the freeze.

**B16. How the test is scored, fixed before the freeze** (D13, D17, D18).
- **Rounds:** the six test label rounds, February 2023 to October 2024. Each is scored by models
  trained on every label round from February 2016 up to its forecast round, the expanding window of
  development carried on (B7): the February 2023 labels are training rows for the June 2023 forecast,
  and so on, as they would be in use.
- **Forecasts scored:** the final model (D17), the second line (D18), and as references the seasonal
  transition rate and the base rate by month (B6); for the secondary target also persistence. Gradient
  boosting and the seasonal-forecast variant are not scored on the test: they were not chosen.
- **Headline:** the primary comparison of D9 and D12: recall when the final model flags as many
  county-rounds as FEWS NET's projection did, the difference from FEWS NET in points with its 90%
  interval, and PR-AUC with its interval.
- **Comparisons:** those of development, unchanged: the main table at the pooled 19.4% cut (B7); recall
  at FEWS NET's number of flags and PR-AUC against FEWS NET's projected phase (D9, B11); the same
  budget in every round, secondary (B14); results by label month and by round; calibration; the
  secondary target; and the timing check that drops the forecast rounds whose Outlook came out after
  the issue date (B1). Of the six test forecast rounds, five Outlooks are known to have been out in
  time and one was late (October 2022, for the February 2023 round); none is undated, so B9's second
  timing check would repeat the first and is not run. The leave-one-state-out check (D8) and the flood
  check (B8) were development checks and are not repeated.
- **Intervals:** 90% percentile bootstrap over the six rounds, 2,000 resamples, the same seed (B7).
  Six rounds give wide, uneven intervals; they are reported as they come.
- **October 2025, apart:** forecast at the October 2024 round, twelve months ahead (D4), by models
  trained on every label round up to October 2024, development and test. Each flags its top 19.4%
  of that round's at-risk counties. One round, so no interval. No FEWS NET comparison: the October
  2024 Outlook's projections end in May 2025.
- **IPC check** (validation_design.md, rule 5): the scored rounds that an IPC analysis falls within
  two months of, by the matching rule of `scripts/build_targets.py`: October 2023 with IPC's September
  2023 analysis, October 2024 with September 2024, and October 2025 with September 2025. The open IPC
  files give no official area phase for these analyses, so the phases are derived by IPC's 20% rule
  and marked as derived (D2). Reported on the same at-risk rows: how often the two labels agree on
  phase 4+; each forecast's PR-AUC under each label; the entries caught by the flags of its main
  scoring, and by the top 19.4% of each round (B14).
- **The freeze:** before the run, `scripts/run_test.py --freeze` records the SHA-256 of the two design
  documents (this file and validation_design.md), of the code that builds the rows, fits the models
  and scores them (`dataset.py`, `fewsnet.py`, `validation.py`, `models.py`, `metrics.py`,
  `freeze.py`, `run_development.py`, `run_test.py`), of `requirements.txt`, and of the input tables
  (`features.csv`, `fewsnet_county_phases.csv`, `targets_fewsnet.csv`, `targets_ipc.csv`,
  `check_fewsnet_vs_ipc.csv`, `fewsnet_publication_lags.csv`) in `outputs/test_freeze.csv`, with the
  time. The scoring run first checks every hash and stops if one differs, and refuses to run again
  where test predictions already exist. `scripts/report_test.py`, which only draws the figure and
  writes the page from the saved tables, is not frozen. Hashes are over the file with LF line endings,
  as git stores it, so `git show <commit>:<file> | sha256sum` gives them back.
- **Dry run first:** the whole script was run once on development rounds only, with the last six
  (February 2021 to October 2022) standing in for the test and October 2022 for the round apart, into
  a scratch folder that is not kept. Its predictions for those rounds were identical to the development
  run's. After it, only presentation changed: the wording of the timing sentence, the IPC section
  reading its pairs and phase source from the data, the second flag count in the IPC table, and the
  figure's axis.
- **After the score:** no change to any model, feature, or to this file and validation_design.md in
  the same session. Later decisions go under a new dated heading, and the next commit pins the frozen
  files.
- **Inspected before the freeze:** the number of at-risk rows per test round (44, 40, 39, 68, 62 and
  50) and for October 2025 (67); that FEWS NET's projection exists for every test row and for no
  October 2025 row; which IPC analyses fall within two months of the test rounds, their periods and
  phase source; and the publication status of the six test forecast rounds. No test label beyond the
  totals already in validation_design.md, and no forecast.

## 18 December 2026: decisions on the test results

This file was frozen at 21:24:34 (B16) and pinned by commit `9be92d7`, which holds the test results.
The entries below postdate the test score and change nothing that was scored.

**D19. The test results stand as reported.** The headline is the one B16 fixed, with the timing
check beside it. The README's test section stays as written for now; in the case-study phase the
README is restructured around the case study: a lead visual and a three-line result at the top,
with the detail in [test_results.md](test_results.md).

**D20. Modelling is closed.** The hybrid model that D10 left for later is not run, and no other
model or input is tried.
*Why:* the test has been scored once and stands (D13). Any further model would need a test period
that has not been used, and there is none. Two ideas go to future work, unplanned: upstream water
levels as an input (for example Lake Victoria altimetry, since the Nile's flood in South Sudan
follows the lake's level), and the hybrid model.

**D21. The case study.** Approved on 18 December 2026.
- Maps of historical backtests may name real counties (D5 allows backtests); every map is labelled
  "historical backtest".
- Two prototypes first, as standalone pages in the repo with no prose beyond labels: (1) a county
  map that plays through the six test rounds, with the model's forecast as the fill, FEWS NET's
  projection as hatching, a dot where the county entered phase 4+, and the February 2023 timing
  caveat on that round's frame; (2) precision against recall with a draggable alert budget and a
  "redraw the six rounds" button that resamples rounds, the bootstrap made visible.
- The pages use the shared dataviz house style built for the author's website, in the site's light
  and dark modes, read from the website repository and never edited here.
- A story beat on what FEWS NET's February 2024 Outlook said drove its June 2024 projection: three
  bullets with links, and nothing beyond what the Outlook says.

**B17. The data behind the prototype pages.** Logged 18 December 2026, before the pages were shown.
- `scripts/build_visual_data.py` writes `docs/visuals/data/map.json` and `rows.json`. It reads the
  test run's outputs only (`outputs/test_by_round.csv`, `test_timing.csv`, `test_vs_fewsnet.csv`,
  the row-level test predictions in `data/interim/`, the FEWS NET target panel, the publication-lag
  table) and the flood monitor's simplified COD-AB county boundaries. It fits and scores nothing, so
  the pages can show only the historical backtest (D5).
- **The map** (`docs/visuals/map.html`): one frame per test round, Feb 2023 to Oct 2024. Fill is the
  final model's (D17) probability that an at-risk county is in phase 4+ at the next round, in five
  classes of the house water ramp with breaks at 10%, 20%, the flag cut and 45%. The flag cut is the
  59th highest of the 303 test scores (36.0%): FEWS NET's 19.4% alert rate pooled over the test, the
  primary rule (D11, B14), so "flagged" reads straight off the fill. Hatching: FEWS NET's projection
  was phase 4+. Dot: the county entered phase 4+. Faded: already in phase 4+ at the forecast round, so
  not at risk. The Feb 2023 frame carries the timing caveat (its Outlook came out on 20 Dec 2022,
  after the issue date). The strip above the map gives each round's counts; the source line gives
  both budgets, since FEWS NET flagged 71 test rows (23.4%) against the model's 59: the model caught
  25 of 62 at 59 flags, 28 at 71, FEWS NET 35 at 71.
- **The precision-recall page** (`docs/visuals/pr.html`): the three test series (final model, the
  open-data model of D18, the seasonal transition rate) as curves over the 303 rows, FEWS NET's
  projection as one point, and a slider for the alert budget, which starts at FEWS NET's 71 flags.
  The browser recomputes recall and precision at every k with the pro-rata tie rule of
  `ssd_ews.metrics`. "Redraw the six rounds" resamples rounds with replacement, the bootstrap of B9
  done one draw at a time, and shows the committed interval (2,000 resamples) beside the live draws.
- Projection: plate carrée about the country's middle latitude, 1,000 units wide; boundaries
  simplified at 0.008° (about 900 m). Both pages name real counties and carry the tag "historical
  backtest" (D21). The house style is a verbatim copy of the website repository's `styles/viz/`
  files in `docs/visuals/style/` (provenance in `SOURCE.md` there); `pages.css` and `theme.js` are
  this repo's own layout and light/dark switch.
- *Superseded in part by D22:* the map's cut moved from the pooled 19.4% to FEWS NET's 71 flags.

**D22. Changes to the prototypes after the first screenshots.** Decided 18 December 2026.
- **One alert budget on the pages.** The map flags the model's 71 highest test scores, FEWS NET's
  number, so its totals match the headline table (the model caught 28 of the 62 entries, FEWS NET
  35). The pooled 19.4% rate (D12, B16) stays in the documents and tables.
- **The map opens on February 2023.** Counties already in phase 4+ get a neutral fill with a fine
  dot pattern, lighter than the lowest class in dark mode, so they cannot be read as a low forecast.
- **The chart's redraws** ghost only the final model's curve and FEWS NET's point; the other curves
  stay solid. Above the chart, a strip of 62 dots per forecast (final model, FEWS NET) fills as the
  budget moves, with a false-alarm count. FEWS NET's strip stays at its own 71 flags, since its
  projection has one operating point.
- **What the analysts said in February 2024**, checked against the South Sudan section of FEWS NET's
  East Africa Food Security Outlook, February to September 2024
  (<https://fews.net/east-africa/food-security-outlook/february-2024-0>):
  (1) Emergency (IPC Phase 4) areas expected to nearly double, from 17 to 34 counties, in the lean
  season; (2) nearly 600,000 South Sudanese returnees and refugees from Sudan and 100,000 from
  Ethiopia by the end of February, with arrivals expected to continue; (3) severe flooding expected
  under projected La Niña conditions, rising conflict ahead of the December 2024 elections, and poor
  economic conditions. The oil-pipeline rupture appears in the April 2024 update
  (<https://fews.net/east-africa/south-sudan/food-security-outlook-update/april-2024>), after the
  issue date. Of these drivers the model had no input for displacement (none, by licence: D6); it
  saw the economy only through sorghum prices to the end of January 2024, the data cut-off (D3); and
  it had no seasonal forecast, which was tried and rejected by its keep rule (B15).
- **The case-study page waits for a storyboard.**

**B18. The calibration strip, and the visuals as modules.** Logged 18 December 2026, under the
overnight brief, after D22 and before the case-study page.
- **The calibration strip** (`docs/visuals/calibration.html`): the 303 at-risk county-rounds of the
  test, sorted by the final model's forecast and cut into fifths (61, 60, 61, 60, 61 rows, highest
  first). Each fifth is a row of dots, one per county-round, filled where the county entered phase
  4+, with the fifth's mean forecast on the left and the share that entered on the right; a bar
  marks where the filled dots would end if the forecasts were exactly right. From the test
  predictions, mean forecast against share that entered: 45% and 43% (26 of 61); 30% and 30% (18 of
  60); 18% and 16% (10 of 61); 13% and 10% (6 of 60); 7% and 3% (2 of 61). The headline is the top
  fifth's pair. It is the calibration of [test_results.md](test_results.md) shown row by row;
  nothing is refit.
- **The three visuals are modules** (`map.js`, `pr.js`, `strips.js`, `calibration.js`, sharing
  `common.js`): each exports a mount function that builds the visual inside any element, so the
  standalone pages and the case-study page run one copy of the code. `rows.json` now carries each
  row's county, so the strip's dots can name their county on hover; nothing else in the data changed
  and `map.json` is unchanged. Every map keeps the "historical backtest" badge inside its figure, so
  an embedded map stays labelled (D5, D21).

**B19. The case-study page** (`case_study/index.qmd`). Built on 18 and 19 December 2026 under the
overnight brief, from the storyboard in it; a draft until the author has edited its text.
- **Layout: closeread**, the Quarto extension the author's website already uses (copied verbatim
  into `case_study/_extensions/`, MIT), with the steps in a sidebar on the left and one sticky
  stage on the right that switches between four visuals: the story map, the entry strips, the
  precision-recall chart and the calibration strip. A small IntersectionObserver in
  `case_study.js` moves the map between rounds as the steps pass the middle of the screen, reading
  each step's `round` attribute, so the page needs no Observable runtime. The hero at the top is the
  full map module with its controls. The page renders with verbatim copies of the site's Quarto
  theme (`docs/visuals/style/theme.scss` and `theme-dark.scss`, see `SOURCE.md` there), so that it
  can move to the site unchanged. The rendered HTML is not committed (`.gitignore`): it is a build
  output, and the page needs a server for its modules in any case.
- **Numbers on the page** come from the test tables and `docs/visuals/data/`: 71 flags, 28 and 35
  of the 62 entries; June 2024, 20 entries, FEWS NET caught 16 and the model 3 (the storyboard said
  2, the model's count at the README's pooled 19.4% budget; at FEWS NET's 71 flags, the page's one
  budget since D22, it is 3); the interval of −38 to +17 points; the top fifth's 45% and 43%; the
  seasonal forecast's keep rule (B15) and its result.
- **Wording changed from the storyboard**, for accuracy: "see it coming a round ahead", not "four
  months ahead" (a forecast is issued about three months before the round it forecasts, B1); "data
  cut the month before each forecast round" (D3); the analysts' three cards follow D22's verified
  bullets; "the model saw none of it" became "had none of it", qualified in the next sentence
  (displacement: none, by licence; no seasonal forecast; prices only to January). "How I built
  this" lists what was used: hand-written SVG and JavaScript in the house style, not D3.
- **Visible text:** 365 words of prose outside the visuals and the folded notes, 770 with the
  visuals' own labels, against the cornerstone's "about 300". The storyboard's own text is about
  290 words, so any cut is the author's.
- Links to the repository use its expected GitHub address; the repository is still private and
  local, so they do not resolve yet.

**B20. The README leads with the case study.** 19 December 2026, the restructuring D19 announced.
The README now opens with the question, a static frame of the map (the June 2024 round, light and
dark, made with `docs/visuals/figure.html`, a bare frame of any one visual for static figures) and
the result in three lines, then links to the case study and the documents. The two result tables
left the README: they were subsets of the generated tables in `docs/test_results.md` and
`docs/development_results.md`. The README's result bullets stay, with the same numbers as before,
folded under details. The June 2024 line gives the model's count at both budgets (2 of 6 flags at
the tables' pooled 19.4%, 3 of 10 at FEWS NET's 71), because the tables use the first and the case
study the second. The static figures are committed in `docs/visuals/figures/`, each under 300 KB.

**B21. The one-page brief** (`brief/brief.qmd`, rendered to `brief/brief.pdf`). 19 December 2026.
A4, Quarto with Typst: the title, the June 2024 frame of the map, the strips of the 62 entries, five
bullets (the question, the fair fight, the result, the June 2024 lesson, what's next) and the links.
Every number is the test tables' at FEWS NET's 71-flag budget, the budget the case study uses; the
rounded figures ("one at-risk county in five", "−38 to +17", "33 points") round the tables' 20.5%,
−38.0 to +16.7 and −33.3. The two figures are frames of `docs/visuals/figure.html`, taken 640 px
wide so that the labels print at a readable size (`figure.html` gained a `w` parameter for the
frame's width), and copied into `brief/figures/` because Typst reads files only inside the
document's own folder. The rendered PDF is committed (148 KB) because the brief is meant to be sent
as a file; `brief/.quarto/` is build output and ignored. The links use the repository's expected
GitHub address and the website's, as B19 does.

## 20 December 2026: publication-readiness pass

**B22. Ready to publish, nothing else changed.** 20 December 2026, from Jack's publication-prep
brief. The pass checked the licence (MIT, as the other repos), the data-licence and attribution
table (every source in `data/manifest.csv` has a row in the README, `data/README.md` and the case
study), gitleaks over the whole history (no leaks), work paths and local user names in every file
and commit (none), the author and committer of every commit (the noreply address), file sizes
(largest 361 KB), every link in the README, case study and brief (37 distinct; six only resolve
after publication), and the CI workflow (ruff, ruff format and pytest, as on the other repos). Two
wording changes: the README's status paragraph no longer calls the repo private and local, since
the next step is publication, and a CI badge was added at the top (it shows once the repo is
public). The house-style copies now all match the site's commit `48226ce`; the one change since
`10e9319` is a dark-mode rule for the site's flood dashboard frame, which this repo does not use.
The frozen files, models, features and test results are untouched.

**B23. The story's panels no longer block the controls or the arrow keys.** 20 December 2026, from
the coordinator's test of the page in the website. Two bugs in `case_study/`. First, closeread
stacks the sticky panels and fades the inactive ones to opacity 0, but they stayed on top and caught
every click and touch, so the budget slider (step 3) and the redraw buttons (step 7) could not be
used with a mouse or a finger; their controls also stayed in the Tab order. Fix in
`case_study.css`: an inactive panel gets `pointer-events: none` and `visibility: hidden`, the
latter delayed by closeread's 0.5 s fade so that the fade is unchanged, with `transition: none`
under reduced motion. Second, the page's own arrow-key handler returned early for form controls
without stopping the event, so closeread's handler moved the story: five presses on the slider took
the budget from 71 to 76 and the page from step 3 to step 5. Fix in `case_study.js`: stop the
event's propagation before that early return; the control's default action is unaffected. Checked
in headless Edge at 1280 px with a mouse and 390 px with touch emulation, before and after: the
drag now moves the budget from 71 to 273 and the precision-recall dots follow; the three redraw
buttons add 2, then 50, then clear to the 4 base paths; five arrow presses change the budget and
leave the scroll position and the active step unchanged; a control in a hidden panel refuses focus;
sampled every 60 ms, the old panel's opacity falls from 1 to 0 over 0.5 s before it hides. One
residual: in the half-second of the fade the old panel's controls can still take focus from the
keyboard. Screenshots in `_handoff/project-a/2026-12-20_bugfix/`. Nothing else changed.
