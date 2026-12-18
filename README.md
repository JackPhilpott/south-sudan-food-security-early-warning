# South Sudan food-insecurity early warning

**Status: work in progress.** Development results only: the test rounds (February 2023 to October
2024) have not been scored. This repo is private and local.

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

![Precision against recall in the development rounds for logistic regression and gradient boosting, each with the seasonal baseline and FEWS NET's own projection as one point](outputs/figures/dev_precision_recall.png)

*Development rounds, February 2019 to October 2022. Left, logistic regression; right, gradient
boosting with the same inputs. Each curve is one model; the diamond is FEWS NET's own projection.
Drawn by `scripts/run_development.py`.*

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

The target is a county in phase 1-3 at one FEWS NET round that is in phase 4+ at the next, four
months later. Since February 2016 that happened in 275 of 1,792 county-rounds where it could
(15.3%).

### What the development rounds show so far

In the 12 development rounds, 130 of 685 at-risk county-rounds entered phase 4+ (19.0%, the score
of a model with no skill). Intervals are 90% bootstrap intervals over rounds.

| Model | PR-AUC | Entries caught, flagging 19.4% |
| :- | -: | -: |
| Seasonal transition rate (phase and month only) | 0.199 (0.144 to 0.281) | 9.2% |
| Logistic regression, open data | 0.209 (0.160 to 0.277) | 22.3% |
| Logistic regression, open data + FEWS NET's history of the county | 0.259 (0.188 to 0.354) | 29.2% |
| Gradient boosting, open data + FEWS NET's history of the county | 0.236 (0.185 to 0.325) | 26.7% |

- **Against FEWS NET.** On the same rows FEWS NET's own projection flagged 140 county-rounds and
  caught 36.9% of the entries. Flagging as many, the best model caught 33.1%, 3.8 points fewer
  (interval -11.4 to +3.7). The open-data model alone caught 23.8%, 13.1 points fewer (-22.6 to
  -5.8). Ranked by its projected phase, FEWS NET's PR-AUC is 0.262 (0.185 to 0.338), level with
  the best model's.
- **October is the weak spot.** The October rounds had 44 entries; the best model put only 4 of
  its flags there and caught 6.8% of them, against FEWS NET's 20.5%.
- **Gradient boosting did not beat logistic regression.** With the same inputs it scored lower
  overall and caught 28.5% of the entries at FEWS NET's number of flags, 8.5 points fewer than
  FEWS NET (-17.3 to -2.9). In the first, smallest training windows its forecasts stayed close to
  the low base rate, so it raised no flags in three of the first four rounds. It did catch 20.5% of
  October's entries.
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

All results, with checks by state, season, calibration and publication timing, are in
[docs/development_results.md](docs/development_results.md).

Design documents:

- [Decision log](docs/decisions.md): every decision, with its date and reason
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
pytest
```

The four build steps after the download take about two and a half minutes on a laptop (149 s in the
last full run).
`docker build -t ssd-early-warning .` builds an image that runs the tests.

## Data sources, licences and limitations

| Data | Used for | Licence |
| :- | :- | :- |
| [IPC acute food insecurity, South Sudan](https://data.humdata.org/dataset/south-sudan-acute-food-insecurity-country-data) and [IPC 2017-2023](https://data.humdata.org/dataset/ipc-country-data) (National IPC Technical Working Group, via HDX) | official classifications, external check | CC0 |
| [FEWS NET Data Warehouse](https://fdw.fews.net/) acute food insecurity classifications, South Sudan | targets; FEWS NET's history of each county as features; FEWS NET's projections as the benchmark | [FEWS NET attribution policy](https://help.fews.net/fdp/data-and-information-use-and-attribution-policy). Source: Famine Early Warning Systems Network |
| Publication dates of FEWS NET's Outlooks on [ReliefWeb](https://reliefweb.int/), in [`data/fewsnet_outlook_publication_dates.csv`](data/fewsnet_outlook_publication_dates.csv) | the forecast's issue date | dates only, with a link to each page; collected 18 December 2026 |
| [WFP market prices, South Sudan](https://data.humdata.org/dataset/wfp-food-prices-for-south-sudan) (via HDX) | price features | CC BY-IGO |
| [UCDP GED 26.1](https://ucdp.uu.se/downloads/) | conflict features | CC BY 4.0. Davies, Pettersson and Öberg (2026); Sundberg and Melander (2013); Hegre et al. (2020) |
| [COD-PS South Sudan](https://data.humdata.org/dataset/cod-ps-ssd) (NBS and UNFPA, via HDX) | population | CC BY-IGO |
| County tables of [south-sudan-flood-drought-monitor](https://github.com/JackPhilpott/south-sudan-flood-drought-monitor) v1.0 (CHIRPS, MODIS, Sentinel-1/2; COD-AB boundaries) | rainfall, vegetation and flood features; county codes and neighbours | ODbL 1.0 (boundaries CC BY-IGO) |
| [NOAA CPC North American Multi-Model Ensemble (NMME)](https://www.cpc.ncep.noaa.gov/products/NMME/), the forecasts made in May as issued, 2016-2024 | the seasonal forecast experiment (not kept) | US public domain. Kirtman et al. (2014); the NMME project and data dissemination are supported by NOAA, NSF, NASA and DOE |

Not used: ACLED (its terms are not an open licence), IOM DTM (its HDX terms forbid derivative
works) and Copernicus C3S seasonal forecasts (they need an account). See the [data inventory](docs/data_inventory.md).

**Limitations.**

- The targets are analysts' classifications, not measurements: the model learns to anticipate
  FEWS NET's classification.
- The 12 scored development rounds hold 130 entries, which come in waves, so every result
  carries a wide interval.
- The backtest uses final, revised data (UCDP GED, CHIRPS, WFP prices) that a forecaster at the
  time would not have had.
- Four of the 12 development forecast rounds have no known publication date for FEWS NET's
  Outlook.
- IPC's open files have no official area phase after October 2022, so those phases are derived
  with IPC's 20% rule, which matches 94.3% of official current-period phases for 2017-2022.
- The boundaries and names shown and the designations used do not imply official endorsement or
  acceptance by the United Nations. Final status of the Abyei area is not yet determined.

## Related repos

- [south-sudan-flood-drought-monitor](https://github.com/JackPhilpott/south-sudan-flood-drought-monitor):
  the county rainfall, vegetation and flood tables used here.

Built with AI-assisted development, reviewed and tested by me.
