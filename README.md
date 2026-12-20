# South Sudan food-insecurity early warning

[![CI](https://github.com/JackPhilpott/south-sudan-food-security-early-warning/actions/workflows/ci.yml/badge.svg)](https://github.com/JackPhilpott/south-sudan-food-security-early-warning/actions/workflows/ci.yml)

**Status.** The development rounds and the test rounds (February 2023 to October 2024) are scored;
the test was scored once, against a frozen design, and modelling is closed. The case-study page is
a draft that will move to [jackphilpott.github.io](https://jackphilpott.github.io).

Which South Sudan counties will slide into a food-security emergency next? Every few months the
Integrated Food Security Phase Classification (IPC) and the Famine Early Warning Systems Network
(FEWS NET) classify each of South Sudan's 79 counties on a five-phase scale, from 1 (minimal) to 5
(famine). Humanitarian agencies plan around those maps, but each map describes the present or the
analysts' own projection. This project asks whether open data available at one round (rainfall,
vegetation, flooding, prices, conflict) can flag the counties that will enter phase 4
(Emergency) or worse at the next round, and how such a forecast compares with FEWS NET's own
projection.

**Publishing rule:** this project publishes historical backtests only. It never publishes a live
or current forecast that names real counties.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/visuals/figures/map_2024-06_dark.png">
  <img src="docs/visuals/figures/map_2024-06_light.png" width="1000" alt="County map of South Sudan for the June 2024 round of the historical backtest. The fill is the model's forecast, hatching is FEWS NET's projection of phase 4 or worse, and a dot marks each county that entered phase 4 or worse at that round.">
</picture>

*The June 2024 round of the historical backtest, the model's worst. Fill: the model's chance that an
at-risk county is in phase 4+ at the next round. Hatching: FEWS NET projected phase 4+. Dot: the
county entered. Both flag 71 of the 303 test rows. The [case study](case_study/) plays all six
rounds; the pages in [docs/visuals/](docs/visuals/) are the same visuals on their own.*

## The result in three lines

1. **Flagging as many county-rounds as FEWS NET's projection did (71 of 303), the model caught 28
   of the 62 entries (45.2%) and FEWS NET 35 (56.5%):** 11.3 points fewer, with a 90% interval over
   the six rounds of -38.0 to +16.7. On PR-AUC the model ranks the rows a little better (0.443
   against 0.376), a comparison that credits FEWS NET only for the order between phases.
2. **One round carries the model's result, and one is the big miss.** February 2023 rests on an
   Outlook that came out after the issue date, so neither forecast could have been issued on time;
   without it the model caught 33.3% of the remaining 42 entries and FEWS NET 66.7%. In June 2024,
   20 counties entered: FEWS NET flagged 19 and caught 16; the model flagged 6 and caught 2 at the
   tables' 19.4% budget (10 and 3 at FEWS NET's 71 flags, the case study's budget). The analysts
   could see a wave of returnees from Sudan's war; no open input carried it.
3. **The probabilities were honest:** calibration slope 1.14, intercept -0.14; in the top fifth of
   forecasts (mean 45%), 43% of the counties entered.

Every table, interval and check: [docs/test_results.md](docs/test_results.md) (the one-time test
run) and [docs/development_results.md](docs/development_results.md) (the 12 development rounds).
Every choice, with its date and reason: [docs/decisions.md](docs/decisions.md). The whole
story on one A4 page: [brief/brief.pdf](brief/brief.pdf).

## How it works

1. **Download** each open source with its own script into `data/raw/` (not committed). Every
   file's SHA-256 is pinned in [`data/manifest.csv`](data/manifest.csv) on its first download;
   later downloads stop if a source has changed.
2. **Build the target panels** (`scripts/build_targets.py`): every county's phase in every IPC
   analysis (2017-2025) and every FEWS NET Outlook (2011-2026), matched to the 79 COD-AB county
   codes, with four candidate targets and their base rates.
3. **Check when FEWS NET's Outlooks came out** (`scripts/check_publication_dates.py`). This sets
   the forecast's issue date: the end of the month after the round.
4. **Build the features** (`scripts/build_features.py`): one row per county and forecast round.
   Every monthly series stops at the end of the month before the round, through one tested
   function, and no normal uses a later year.
5. **Score the development rounds** (`scripts/run_development.py`). Each round is scored by models
   trained only on the label rounds before it (expanding window). The models are two baselines,
   two logistic regressions and two small gradient-boosting models with the same inputs, whose
   settings were fixed before their first run. A third logistic regression adds NOAA's May
   seasonal rainfall forecast, with a rule for keeping it fixed before its first run. There is
   also a leave-one-state-out check, and FEWS NET's projection is the benchmark: at the same alert
   rate, with the same budget in every round, and on PR-AUC. The script writes the
   tables in `outputs/`, the figures and [docs/development_results.md](docs/development_results.md).
6. **Score the test rounds once** (`scripts/run_test.py`). The final model was chosen on the
   development rounds and logged first. `--freeze` then recorded the SHA-256 of the design
   documents, the scoring code and the input tables in [`outputs/test_freeze.csv`](outputs/test_freeze.csv);
   the scoring run checks every hash and stops if one differs. It scores the final model and the
   open-data model on the six test rounds with the same comparisons as development, scores October
   2025 apart, and checks the October forecasts against IPC's September analyses.
   `scripts/report_test.py` writes [docs/test_results.md](docs/test_results.md) and its figure.
7. **Show it** (`scripts/build_visual_data.py`): the small JSON files behind the three visuals in
   [docs/visuals/](docs/visuals/), read from the test run's outputs only, and the case-study page
   ([case_study/index.qmd](case_study/index.qmd), Quarto with closeread) that mounts them.

The target is a county in phase 1-3 at one FEWS NET round that is in phase 4+ at the next, four
months later. Since February 2016 that happened in 275 of 1,792 county-rounds where it could
(15.3%).

<details>
<summary>What the test rounds show, in detail</summary>

The final model is logistic regression on the open-data inputs plus FEWS NET's history of the
county; the open-data model without that history was scored beside it. In the six test rounds, 62
of 303 at-risk county-rounds entered phase 4+ (20.5%, the score of a model with no skill).
Intervals are 90% bootstrap intervals over the six rounds, so they are wide. The tables are in
[docs/test_results.md](docs/test_results.md).

![Precision against recall on the six test rounds for two logistic regressions and the seasonal baseline, with FEWS NET's own projection as one point](outputs/figures/test_precision_recall.png)

*Each curve is one model; the dot is where it flags as many counties as FEWS NET did, and the
diamond is FEWS NET's own projection. Drawn by `scripts/report_test.py`.*

- **FEWS NET's projection caught more of the entries:** 35 of 62, against the model's 28 with the
  same number of flags. The interval on the difference runs from 38 points behind to 17 ahead, so
  six rounds cannot settle it. On PR-AUC the model ranks the test rows a little better than FEWS
  NET's projected phase does (0.443 against 0.376, interval -0.18 to +0.31), but that comparison
  credits FEWS NET only for the order between phases. The open-data model alone caught 40.3%
  (-16.1 points, -45.6 to +16.3); the seasonal transition rate 23.0%.
- **One round carries the model's result.** In February 2023 the model caught 14 of 20 entries
  with 17 flags, FEWS NET 7 with 13. That round's forecasts rest on FEWS NET's October 2022
  classification, whose Outlook came out on 20 December 2022, after the issue date the project
  set, so neither forecast could have been issued on time. Without that round the model caught
  33.3% of the remaining 42 entries and FEWS NET 66.7%: 33 points fewer (-41 to -7).
- **June 2024 is the big miss.** 20 of 62 at-risk counties entered phase 4+. FEWS NET flagged 19
  and caught 16; the model flagged 6 and caught 2. Even ranking that round's counties on their
  own, its top 12 held 3 of the 20 entries, FEWS NET's about 10. The model's inputs did not see
  what FEWS NET's analysts saw coming in early 2024.
- **The probabilities were well calibrated:** slope 1.14, intercept -0.14; in the top fifth of
  forecasts (mean 45%), 43% of counties entered phase 4+. Brier skill 0.144 (-0.104 to 0.307).
- **With the same budget in every round** (secondary), FEWS NET's ranking caught 40.6% and the
  model 29.0% (-11.6 points, -31.1 to +10.2).
- **October 2025, reported apart** (a forecast a year ahead, after the gap in FEWS NET's rounds):
  4 of 67 at-risk counties entered phase 4+; the model's 13 flags caught 3 of them, the open-data
  model's 1.
- **IPC check.** IPC's September analyses fall within two months of the October 2023 and October
  2024 rounds. On those 88 rows FEWS NET's classification records 6 entries and IPC's 8, with 4 in
  common; IPC's phases there are derived by the 20% rule. Numbers this small show little: the
  model's PR-AUC is 0.127 against FEWS NET's label and 0.252 against IPC's, and its flags caught 1
  of the 6 and 2 of the 8.

</details>

<details>
<summary>What the development rounds showed</summary>

In the 12 development rounds, 130 of 685 at-risk county-rounds entered phase 4+ (19.0%, the score
of a model with no skill). Intervals are 90% bootstrap intervals over rounds. The tables are in
[docs/development_results.md](docs/development_results.md).

- **Against FEWS NET.** On the same rows FEWS NET's own projection flagged 140 county-rounds and
  caught 36.9% of the entries. Flagging as many, the best model (logistic regression, open data +
  FEWS NET's history of the county) caught 33.1%, 3.8 points fewer (interval -11.4 to +3.7). The
  open-data model alone caught 23.8%, 13.1 points fewer (-22.6 to -5.8). Ranked by its projected
  phase, FEWS NET's PR-AUC is 0.262 (0.185 to 0.338), level with the best model's 0.259 (0.188 to
  0.354).
- **October is the weak spot.** The October rounds had 44 entries; the best model put only 4 of
  its flags there and caught 6.8% of them, against FEWS NET's 20.5%.
- **Gradient boosting did not beat logistic regression.** With the same inputs it scored lower
  overall (PR-AUC 0.236, 0.185 to 0.325) and caught 28.5% of the entries at FEWS NET's number of
  flags, 8.5 points fewer than FEWS NET (-17.3 to -2.9). In the first, smallest training windows
  its forecasts stayed close to the low base rate, so it raised no flags in three of the first four
  rounds. It did catch 20.5% of October's entries.
- **A seasonal rainfall forecast did not help: a negative result.** NOAA's May forecast of
  June-September rainfall was added to the best model as one input, with a rule fixed before the
  run: keep it only if PR-AUC does not fall and more of October's entries are caught. PR-AUC barely
  moved (0.260), but October recall fell from 6.8% to 4.5% (2 of 44 entries), so the input is not
  used. The model learned that a wetter forecast went with fewer entries; the May 2020 forecast was
  wet, and October 2020 brought 13 entries among 48 at-risk counties.
- **With the same budget in every round** (a secondary comparison, added after seeing the
  gradient-boosting results), every forecast flags the top 19.4% of each round's at-risk counties,
  FEWS NET's ranked by its projected phase. FEWS NET then catches 31.4% of the entries and the best model
  32.3% (+0.9 points, -3.5 to +6.5); gradient boosting comes within 2.3 points (-7.5 to +2.5). This
  takes away FEWS NET's own choice of how many counties to flag in each round, so it compares only
  the ranking within rounds.

</details>

Design documents:

- [Decision log](docs/decisions.md): every decision, with its date and reason
- [Test results](docs/test_results.md): generated from the one-time test run
- [Development results](docs/development_results.md): generated by the development run
- [Validation design](docs/validation_design.md): time-based split, leave-one-state-out check, metrics and baselines
- [Features and leakage](docs/features_and_leakage.md): the features, the forecast timeline and how leakage is avoided
- [Targets](docs/targets.md): the candidate targets and their base rates
- [Data inventory](docs/data_inventory.md): sources, coverage, access and licences

## Quick start

```bash
python -m venv .venv
source .venv/Scripts/activate                        # Git Bash on Windows; .venv/bin/activate elsewhere
pip install -r requirements.txt
python scripts/download_all.py                       # 27 files, 91 MB, into data/raw/
python scripts/build_targets.py                      # target panels and docs/base_rates.md
python scripts/check_publication_dates.py            # outputs/fewsnet_publication_lags.csv
python scripts/build_features.py                     # data/interim/features.csv
python scripts/run_development.py                    # development scores, figures, results page
python scripts/run_test.py                           # test rounds: checks outputs/test_freeze.csv, then scores
python scripts/report_test.py                        # docs/test_results.md and the test figure
python scripts/build_visual_data.py                  # docs/visuals/data/*.json for the visuals
pytest
```

The build steps after the download take about three and a half minutes on a laptop: 149 s for the
development chain and 59 s for the test score in the last full runs. The test was frozen and scored once on 18
December 2026; `run_test.py` reproduces the committed test tables as long as every frozen file still
hashes the same, and stops otherwise.
`docker build -t ssd-early-warning .` builds an image that runs the tests.

The visuals live in [docs/visuals/](docs/visuals/): a county map that plays through the six test
rounds (`map.html`), precision against recall with a draggable alert budget and a "redraw the six
rounds" bootstrap (`pr.html`), a calibration strip (`calibration.html`), and a bare frame of any
one of them for static figures (`figure.html`). Each is a small JavaScript module (`map.js`,
`pr.js`, `strips.js`, `calibration.js`) that the case study mounts as well. Serve the repo root
(`python -m http.server`) and open `docs/visuals/map.html`; all of them show the historical
backtest and nothing else. The case study renders with `quarto render case_study/index.qmd`
(Quarto 1.4 or later; the closeread extension is included) and opens from the same server at
`case_study/index.html`. The one-page brief renders with `quarto render brief/brief.qmd` (Quarto
with Typst); its two figures are frames of `figure.html` at 640 px, copied into `brief/figures/`.

## Data sources, licences and limitations

| Data | Used for | Licence |
| :- | :- | :- |
| [IPC acute food insecurity, South Sudan](https://data.humdata.org/dataset/south-sudan-acute-food-insecurity-country-data) and [IPC 2017-2023](https://data.humdata.org/dataset/ipc-country-data) (National IPC Technical Working Group, via HDX) | official classifications, external check | CC0 |
| [FEWS NET Data Warehouse](https://fdw.fews.net/) acute food insecurity classifications, South Sudan | targets; FEWS NET's history of each county as features; FEWS NET's projections as the benchmark | [FEWS NET attribution policy](https://help.fews.net/fdp/data-and-information-use-and-attribution-policy). Source: Famine Early Warning Systems Network |
| Publication dates of FEWS NET's Outlooks on [ReliefWeb](https://reliefweb.int/), in [`data/fewsnet_outlook_publication_dates.csv`](data/fewsnet_outlook_publication_dates.csv) | the forecast's issue date | dates only, with a link to each page; collected 18 December 2026 |
| [WFP market prices, South Sudan](https://data.humdata.org/dataset/wfp-food-prices-for-south-sudan) (via HDX) | price features | CC BY-IGO |
| [UCDP GED 26.1](https://ucdp.uu.se/downloads/) | conflict features | CC BY 4.0. Davies, Pettersson and Öberg (2026); Sundberg and Melander (2013); Hegre et al. (2020) |
| [COD-PS South Sudan](https://data.humdata.org/dataset/cod-ps-ssd) (NBS and UNFPA, via HDX) | population | CC BY-IGO |
| County tables of [south-sudan-flood-drought-monitor](https://github.com/JackPhilpott/south-sudan-flood-drought-monitor) v1.0 (CHIRPS, MODIS, Sentinel-1/2; COD-AB boundaries) | rainfall, vegetation and flood features; county codes and neighbours; the map's boundaries | ODbL 1.0 (boundaries CC BY-IGO) |
| [NOAA CPC North American Multi-Model Ensemble (NMME)](https://www.cpc.ncep.noaa.gov/products/NMME/), the forecasts made in May as issued, 2016-2024 | the seasonal forecast experiment (not kept) | US public domain. Kirtman et al. (2014); the NMME project and data dissemination are supported by NOAA, NSF, NASA and DOE |

Not used: ACLED (its terms are not an open licence), IOM DTM (its HDX terms forbid derivative
works) and Copernicus C3S seasonal forecasts (they need an account). See the [data inventory](docs/data_inventory.md).

The case study's scroll layout is [closeread](https://github.com/qmd-lab/closeread) 1.0.1 (MIT),
copied into `case_study/_extensions/`. The charts and maps are hand-written SVG and JavaScript in
the house style of [jackphilpott.github.io](https://jackphilpott.github.io), whose files are copied
into `docs/visuals/style/` (provenance in [`SOURCE.md`](docs/visuals/style/SOURCE.md) there).

**Limitations.**

- The targets are analysts' classifications, not measurements: the model learns to anticipate
  FEWS NET's classification.
- The 12 scored development rounds hold 130 entries and the six test rounds 62, which come in
  waves, so every result carries a wide interval, and one test round (February 2023) carries most
  of the model's test result.
- The backtest uses final, revised data (UCDP GED, CHIRPS, WFP prices) that a forecaster at the
  time would not have had.
- Four of the 12 development forecast rounds have no known publication date for FEWS NET's
  Outlook, and one of the six test forecast rounds (October 2022) came out after the issue date.
- IPC's open files have no official area phase after October 2022, so those phases are derived
  with IPC's 20% rule, which matches 94.3% of official current-period phases for 2017-2022.
- The boundaries and names shown and the designations used do not imply official endorsement or
  acceptance by the United Nations. Final status of the Abyei area is not yet determined.

## Future work

Modelling is closed: the test was scored once and stands ([decisions D13 and D20](docs/decisions.md)).
Two ideas are noted, unplanned:

- Upstream water levels as an input, for example Lake Victoria altimetry: the White Nile that floods
  the Sudd is the lake's outflow.
- The hybrid model: FEWS NET's projection as an input beside the open data, which the main model
  keeps out by design.

## Related repos

- [south-sudan-flood-drought-monitor](https://github.com/JackPhilpott/south-sudan-flood-drought-monitor):
  the county rainfall, vegetation and flood tables used here.

Built with AI-assisted development, reviewed and tested by me.
