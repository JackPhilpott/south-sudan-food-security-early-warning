# Data

`data/raw/` and `data/interim/` are not committed. The scripts in `scripts/` fetch the raw files
again, and `data/manifest.csv` records what they fetched.

## The manifest

[`manifest.csv`](manifest.csv) has one row per downloaded file: source, path under `data/raw/`,
URL, size in bytes, SHA-256, download time (UTC) and, for HDX files, the dataset, resource name and
HDX's "last modified" date.

- The first download of a file **pins** its SHA-256 in the manifest.
- Every later download is checked against it. A file that is already there and matches is not
  downloaded again.
- If a source has changed (HDX republishes, a new FEWS NET report appears in the live API), the
  script stops with both hashes. Look at the new file, rebuild the tables, compare, and then rerun
  the script with `--repin` to record the new hash.
- HDX files are found by dataset and resource name through the HDX API, because HDX gives a file
  a new ID when it is republished.

## Sources

| Script | Files in `data/raw/` | Source and licence |
| :- | :- | :- |
| `download_ipc.py` | `ipc/ipc_ssd_area_long.csv`, `ipc/ipc_ssd.geojson`, `ipc/ipc_all_countries_2017_2023.xlsx`, `ipc/hdx_hapi_food_security_ssd.csv` | IPC, National IPC Technical Working Group, via HDX. CC0 |
| `download_fewsnet.py` | `fewsnet/fewsnet_ipcphase_ss.csv`, `fewsnet/fewsnet_ipcpopulationsize_ss_cs.csv` | FEWS NET Data Warehouse API. Attribution: Famine Early Warning Systems Network, under its [data use and attribution policy](https://help.fews.net/fdp/data-and-information-use-and-attribution-policy) |
| `download_wfp_prices.py` | `wfp_prices/wfp_food_prices_ssd.csv`, `wfp_prices/wfp_markets_ssd.csv` | WFP, via HDX. CC BY-IGO |
| `download_ucdp.py` | `ucdp/ged261-csv.zip` | Uppsala Conflict Data Program. CC BY 4.0 |
| `download_population.py` | `population/ssd_2024_population_estimates_data.xlsx`, `population/ssd_admpop_adm2_2022_v2.csv` | South Sudan NBS and UNFPA (COD-PS), via HDX. CC BY-IGO |
| `download_flood_monitor.py` | `flood_monitor/county_monthly.csv`, `rainfall.csv`, `ndvi.csv`, `flood.csv`, `ssd_admin2_simplified.geojson` | south-sudan-flood-drought-monitor v1.0, commit `fe32d5f`. Outputs ODbL 1.0; boundaries from OCHA COD-AB, CC BY-IGO |
| `download_nmme.py` | `nmme/prate.<year>050800.ENSMEAN.ensmean.anom.1x1.grb` (2016-2019), `nmme/NMME.prate.<year>05.ENSMEAN.anom.nc` (2018-2024) | NOAA Climate Prediction Center, North American Multi-Model Ensemble (NMME): the May forecasts as issued, multi-model mean of monthly rainfall anomalies. US public domain. CPC asks users to cite Kirtman et al. (2014), [doi:10.1175/BAMS-D-12-00050.1](https://doi.org/10.1175/BAMS-D-12-00050.1), and to note that the NMME project and data dissemination are supported by NOAA, NSF, NASA and DOE, with the help of NCEP, IRI and NCAR personnel in maintaining the archive |

`scripts/download_all.py` runs all seven. See [docs/data_inventory.md](../docs/data_inventory.md)
for what each source covers and its gaps.

## FEWS NET publication dates

[`fewsnet_outlook_publication_dates.csv`](fewsnet_outlook_publication_dates.csv) is the one input
that no script fetches. It has one row for each FEWS NET South Sudan Food Security Outlook found on
ReliefWeb: the round, the "Originally published" date on its ReliefWeb page, and the page's URL
(21 rows, February 2016 to February 2026). It was collected on 18 December 2026 from ReliefWeb's
public listing pages; ReliefWeb's API needs a registered application name, so it was not used.
Each date can be checked at its link. `scripts/check_publication_dates.py` combines these dates
with the FEWS NET Data Warehouse's own.
