# South Sudan food-insecurity early warning

**Status: work in progress (data scoping).** No model yet. This repo is private and local.

Which South Sudan counties will slide into a food-security emergency next? Every few months the
Integrated Food Security Phase Classification (IPC) and the Famine Early Warning Systems Network
(FEWS NET) classify each of South Sudan's 79 counties on a five-phase scale, from 1 (minimal) to 5
(famine). Humanitarian agencies plan around those maps, but each map describes the present or the
analysts' own projection. This project asks whether open data available at one round (rainfall,
vegetation, flooding, prices, conflict) can flag the counties that will be in phase 4
(Emergency) or worse at the next round, and how such a forecast compares with FEWS NET's own
projections.

*Figure: to come with the first model.*

## How it works (so far)

1. **Download** each open source with its own script into `data/raw/` (not committed). Every
   file's SHA-256 is pinned in [`data/manifest.csv`](data/manifest.csv) on its first download;
   later downloads stop if a source has changed.
2. **Build the target panels** (`scripts/build_targets.py`): every county's phase in every IPC
   analysis (2017-2025) and every FEWS NET Outlook (2011-2026), matched to the 79 COD-AB county
   codes, with four candidate targets and their base rates.

Since February 2016, FEWS NET's rounds show 275 counties entering phase 4+ from phase 1-3, out of
1,792 county-rounds in which they could (15.3%). In the 28 rounds where FEWS NET's own
projection lines up with the next round, it flagged 19.4% of the at-risk county-rounds and caught
127 of the 271 entries. The tables are in
[docs/base_rates.md](docs/base_rates.md).

Design documents (proposals, not decisions yet):

- [Data inventory](docs/data_inventory.md): sources, coverage, access and licences
- [Targets](docs/targets.md): the candidate targets, their base rates and a recommendation
- [Features and leakage](docs/features_and_leakage.md): what each source could add, and when it is available
- [Validation design](docs/validation_design.md): time-based split, leave-area-out check, metrics and baselines

## Quick start

```bash
python -m venv .venv
source .venv/Scripts/activate                        # Git Bash on Windows; .venv/bin/activate elsewhere
pip install -r requirements.txt
python scripts/download_all.py                       # 18 files, 83 MB, into data/raw/
python scripts/build_targets.py                      # tables in outputs/ and docs/base_rates.md
pytest
```

`docker build -t ssd-early-warning .` builds an image that runs the tests.

## Data sources, licences and limitations

| Data | Used for | Licence |
| :- | :- | :- |
| [IPC acute food insecurity, South Sudan](https://data.humdata.org/dataset/south-sudan-acute-food-insecurity-country-data) and [IPC 2017-2023](https://data.humdata.org/dataset/ipc-country-data) (National IPC Technical Working Group, via HDX) | official classifications, external check | CC0 |
| [FEWS NET Data Warehouse](https://fdw.fews.net/) acute food insecurity classifications, South Sudan | targets; FEWS NET's projections as a benchmark | [FEWS NET attribution policy](https://help.fews.net/fdp/data-and-information-use-and-attribution-policy). Source: Famine Early Warning Systems Network |
| [WFP market prices, South Sudan](https://data.humdata.org/dataset/wfp-food-prices-for-south-sudan) (via HDX) | price features (planned) | CC BY-IGO |
| [UCDP GED 26.1 and Candidate events](https://ucdp.uu.se/downloads/) | conflict features (planned) | CC BY 4.0. Davies, Pettersson and Öberg (2026); Sundberg and Melander (2013); Hegre et al. (2020) |
| [COD-PS South Sudan](https://data.humdata.org/dataset/cod-ps-ssd) (NBS and UNFPA, via HDX) | population | CC BY-IGO |
| County tables of [south-sudan-flood-drought-monitor](https://github.com/JackPhilpott/south-sudan-flood-drought-monitor) v1.0 (CHIRPS, MODIS, Sentinel-1/2; COD-AB boundaries) | rainfall, vegetation and flood features (planned); county codes | ODbL 1.0 (boundaries CC BY-IGO) |

Not used: ACLED (its terms are not an open licence) and IOM DTM (its HDX terms forbid derivative
works). See the [data inventory](docs/data_inventory.md).

**Limitations so far.** IPC's open files have no official area phase after October 2022, so those
phases are derived with IPC's 20% rule, which matches 94.3% of official current-period phases for
2017-2022. The targets are analysts' classifications, not measurements. The boundaries and names
shown and the designations used do not imply official endorsement or acceptance by the United
Nations. Final status of the Abyei area is not yet determined.

## Related repos

- [south-sudan-flood-drought-monitor](https://github.com/JackPhilpott/south-sudan-flood-drought-monitor):
  the county rainfall, vegetation and flood tables used here.

Built with AI-assisted development, reviewed and tested by me.
