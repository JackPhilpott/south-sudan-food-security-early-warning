# Data inventory

Checked on 18 December 2026. One row per candidate source. "Downloaded" means a script in
`scripts/` fetches it into the git-ignored `data/raw/` and pins its SHA-256 in
[`data/manifest.csv`](../data/manifest.csv). Coverage figures come from the downloaded files,
not from catalogue pages.

## Summary

| Source | What it is | Spatial unit | Time unit | Coverage | Access | Licence | Status |
| :- | :- | :- | :- | :- | :- | :- | :- |
| IPC acute food insecurity, South Sudan | Official area phase (1-5) and people by phase, current period and two projections | County (IPC "area"); a few sub-county areas | Analysis rounds, irregular | 13 county-level rounds with a current period, Jan 2017 to Sep 2025; projections to Jul 2026 | HDX direct download, no key. IPC API needs a key | [CC0](https://data.humdata.org/dataset/south-sudan-acute-food-insecurity-country-data) | Downloaded |
| FEWS NET acute food insecurity | FEWS NET's IPC-compatible area phase: current situation (CS) and near- and medium-term projections (ML1, ML2) | County (79) | Outlook rounds: 4 a year 2011-2015, 3 a year (Feb, Jun, Oct) since 2016 | 49 rounds, Jan 2011 to Jun 2026; projections to May 2027 | FEWS NET Data Warehouse API, no key | [FEWS NET attribution policy](https://help.fews.net/fdp/data-and-information-use-and-attribution-policy); HDX lists CC BY 4.0 | Downloaded |
| WFP market prices | Monthly retail (some wholesale) prices by market: cereals, pulses, oil, fuel, goats, wages, exchange rate | Market (point), with county | Month | Jan 2006 to Nov 2026 | HDX direct download | [CC BY-IGO](https://data.humdata.org/dataset/wfp-food-prices-for-south-sudan) | Downloaded |
| UCDP Georeferenced Event Dataset (GED) | Lethal events of organised violence, geocoded, with deaths | Point (village to country precision) | Day | GED 26.1: 1989-2025 (South Sudan from Aug 2011); Candidate events: Jan-Oct 2026, no longer downloaded (D15) | Direct download, no key. The UCDP API now needs a token | [CC BY 4.0](https://ucdp.uu.se/downloads/) | Downloaded |
| ACLED | Conflict and protest events | Point | Day | 2011-2026 | Account and ACLED terms | ACLED Terms of Use (HDX: "Other") | **Excluded**: not an open licence; noted only |
| IOM DTM mobility tracking | IDPs and returnees by location (baseline rounds); IDP totals by county (DTM API) | Location, payam, county | Rounds (about 2 a year) | Baseline rounds 2018-2025; API figures 2014-2025 | HDX download; the DTM API needs a key | IOM terms on HDX: non-commercial use only, **no redistribution or derivative works** | **Not downloaded**: licence, see below |
| Flood monitor tables (this portfolio) | County-month rainfall (CHIRPS), NDVI (MODIS), open water and new water (Sentinel-1/2), with anomalies and flags | County (79, COD-AB) | Month | Rainfall 1991-2025, NDVI 2001-2025, open water 2019-2025 | GitHub, fixed commit of v1.0 (`fe32d5f`); no Earth Engine | [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) for the outputs; CHIRPS public domain, MODIS unrestricted | Downloaded |
| CHIRPS and MODIS directly | Rainfall and vegetation rasters | Grid | Pentad, 16 days | Any | Direct download or Earth Engine | Public domain / unrestricted | Not needed: the flood monitor's tables cover 1991/2001-2025 |
| NOAA NMME seasonal forecasts (CPC) | Multi-model mean forecast of monthly rainfall anomalies for the coming months | Grid, 1° | Month, issued about the 8th | May forecasts as issued, 2016-2024 (GRIB 2016-2019, NetCDF 2018-2024) | CPC's public HTTPS archive, no account | US public domain; cite Kirtman et al. (2014) | Downloaded (D16, B15) |
| Copernicus C3S seasonal forecasts | Multi-system seasonal forecasts, monthly | Grid, 1° | Month, published about the 13th (since March 2023, the 6th to 10th) | May forecasts as issued from 2018; May 2017 only pre-operational, 2016 only as hindcast | Climate Data Store account, API token, terms accepted by hand | CC BY 4.0, plus a licence for non-European models | Not used: needs an account (D16) |
| Population: COD-PS | County population estimates (NBS and UNFPA) for 2022 and 2025 | County | Year | 2022, 2025 | HDX direct download | [CC BY-IGO](https://data.humdata.org/dataset/cod-ps-ssd) | Downloaded |
| Population: WorldPop R2025A | Gridded population, constrained, 100 m and 1 km | Grid | Year | 2015-2030 | Direct download | [CC BY 4.0](https://data.humdata.org/dataset/worldpop-population-counts-2015-2030-ssd) | Not downloaded yet (needs zonal statistics; see below) |
| County boundaries: COD-AB | The 79 counties and their codes | County | - | 2023 edition | Via the flood monitor's simplified copy | [CC BY-IGO](https://data.humdata.org/dataset/cod-ab-ssd) | Downloaded |

## Notes by source

### IPC (official)

- **Files.** Two HDX datasets cover different years:
  - [`ipc-country-data`](https://data.humdata.org/dataset/ipc-country-data): a workbook of all
    countries, 2017-2023. Its South Sudan rows hold 11 analyses from January 2017 to October 2022
    (78 counties in most, 73-77 in a few), with each area's **official phase** and its population
    by phase.
  - [`south-sudan-acute-food-insecurity-country-data`](https://data.humdata.org/dataset/south-sudan-acute-food-insecurity-country-data):
    analyses from March 2022 to March 2026, with population by phase but **no area phase**. Its
    GeoJSON gives the official phase for the latest analysis only (March 2026 update, second
    projection).
  - HDX HAPI's copy of the second file adds a COD-AB county code to each area; it is used only to
    confirm the name matching.
- **Area phase for September 2023 onward** is derived with IPC's 20% rule (the most severe phase
  that at least 20% of people are in, or worse). Against the official phases in the workbook it
  agrees in 728 of 772 current periods (94.3%); where it differs it is nearly always one phase
  lower than the official one (42 of 44). See [base_rates.md](base_rates.md).
- **Rounds with a county-level current period:** Jan, May and Sep 2017; Jan and Sep 2018; Jan and
  Aug 2019; Jan 2020; Mar and Oct 2022; Sep 2023; Sep 2024; Sep 2025. The gaps between rounds run
  from 4 to 26 months. The files hold no county-level analysis between January 2020 and March
  2022; May 2019, April 2025 and March 2026 are projection updates only.
- **Area names.** 78 counties, plus:
  - Abyei, listed from March 2022 but with figures only in September 2023;
  - Wau without Wau town ("Wau (Rural Only)"), from March 2022;
  - Akoka, from September 2023, carved out of Baliet: Baliet's IPC population fell from 57,866 to
    29,751 when Akoka first appeared with 23,060;
  - "Returnees", a population group, not an area, so it is dropped.
- **Gaps.** The humanitarian-assistance mark ("!") is not in these files. Analyses before 2017 are
  not in the open files. The IPC API (`api.ipcinfo.org`, free key on request) would give official
  phases for 2023-2025 too; not used for now (decision D7).

### FEWS NET

- **What it is.** FEWS NET's own analysis, on the IPC scale, not the official IPC. Its 2011 units
  are the same 79 counties as COD-AB (two spellings differ: Raga for Raja, Lopa/Lafon for Lafon).
  From July 2014 to February 2017 it split Koch and Mayendit into two units each; the county takes
  the more severe of the two (the two parts differed in 4 of 58 classifications).
- **Rounds.** Current situation in January, April, July and October 2011-2015, then February, June
  and October. January 2014 was not classified (every county "Not Projected"); Leer and Mayendit
  were not classified in June 2018. The file has no Outlook between October 2024 and October 2025, so
  that transition spans 12 months.
- **Scale changes.** IPC 2.0 to 2018, IPC 3.0 2019-2021, IPC 3.1 from June 2022.
- **Publication dates.** The API's `reporting_date` is the first day of the period, not the day
  the report came out, so a forecast setup has to assume a publication lag (see
  [features_and_leakage.md](features_and_leakage.md)).
- **Projections.** Every Outlook's ML2 starts in the month of the next Outlook's current situation,
  so it is FEWS NET's forecast of the next round: a ready-made expert benchmark.
- **Licence.** FEWS NET's policy allows use of the data "direct or manipulated" with attribution
  as given in the metadata, without implying FEWS NET's endorsement; HDX lists FEWS NET datasets
  as CC BY 4.0. Data from third parties may carry their own terms (none flagged for these
  classifications). The live API returns the whole series, so each new FEWS NET report changes the
  file and the SHA-256 check stops the download until it is re-pinned.

### WFP market prices

- **Markets.** 3 in 2006, 8 in 2011-2014, 12-13 in 2015-2019, then 19-34 from 2020, in 8 to 27 of
  the 79 counties. Most counties have no market, so prices would be a state-level or
  nearest-market signal.
- **Series.** Imported white sorghum from 2006 and white maize from 2007 are the long series.
  Local sorghum, goats and non-agricultural wages start in 2018, the unofficial exchange rate in
  October 2016, so terms of trade (goat or a day's wage in kilograms of sorghum) exist only from
  2018.
- **Gaps.** Prices are in South Sudanese pounds through hyperinflation (2016-2017) and later
  devaluations, so only ratios and changes are comparable. Most rows are monthly aggregates of
  weekly data (`priceflag` "aggregate"). HDX updates the file about once a month.
- **Not downloaded, possible extras:** World Bank Real-Time Food Prices (modelled, CC BY 4.0) and
  FEWS NET staple food prices (CC BY 4.0) on HDX.

### UCDP GED

- **South Sudan:** 1,054 events from August 2011 to December 2025, 10 to 157 a year, so most
  county-months have none. 2026 Candidate events: 42 for January to September, 3 for October
  (counted when first downloaded; no longer downloaded, since nothing uses them: D15).
- **Location precision:** 146 events (14%) are placed only at state level or coarser
  (`where_prec` 4-6) and can't be assigned to a county.
- **Scope:** events with at least one death in organised violence. Cattle raiding without deaths
  and looting are missing.
- **Versions:** GED is released once a year and revised; in real time only the monthly Candidate
  events existed. A backtest on GED final uses better data than a forecaster had.
- **Citation:** Davies, Pettersson and Öberg (2026), Organized violence 1989-2025, Journal of
  Peace Research; Sundberg and Melander (2013); Hegre et al. (2020) for Candidate.

### ACLED (excluded)

Noted only. ACLED's data are available under ACLED's own Terms of Use and
Attribution Policy, not an open licence (HDX lists the licence as "Other"); HDX carries only
monthly aggregates for South Sudan. UCDP covers the same ground under CC BY 4.0.

### IOM DTM (not downloaded)

The HDX copies of DTM South Sudan data (baseline assessments, rounds 2-16, 2018-2025, and the DTM
API extract, 2014-2025) carry IOM's terms: the materials "may be viewed, downloaded, and printed
for non-commercial use only, without ... any right to sell, resell, redistribute or create
derivative works therefrom". County features built from them and published in a public repo would
be derivative works, so DTM is not used (decision D6 in [decisions.md](decisions.md)). Open alternatives for a
displacement signal: OCHA's humanitarian needs figures by county (CC BY 4.0, yearly) and UNHCR
refugee and returnee data (CC BY-IGO), both on HDX; neither is downloaded.

### Flood monitor tables

- **Files:** `county_monthly.csv` (2019-2025, every indicator and flag), `rainfall.csv` (CHIRPS,
  1991-2025), `ndvi.csv` (MODIS, 2001-2025), `flood.csv` (open water, persistent and new water,
  2019-2025) and the simplified county boundaries, all read from GitHub at the v1.0 commit.
- **No Earth Engine needed** for anything up to December 2025. The FEWS NET rounds of February and
  June 2026 would need rainfall and NDVI for 2026, which these tables don't have.
- **Licence:** the flood monitor releases its `outputs/` under ODbL 1.0 because the flood layers
  use MERIT Hydro, so any published table derived from the flood extent must also be ODbL 1.0, with
  attribution. The rainfall and NDVI tables derive from CHIRPS (public domain) and MODIS
  (unrestricted).

### NMME seasonal forecasts

- **Files:** CPC's multi-model ensemble mean of monthly precipitation-rate anomalies (mm/s, 1° grid)
  from the forecasts made in May, in its `NMME/realtime_anom/ENSMEAN/` folders. The GRIB files cover
  June to December and the NetCDF files May to April. The 2016 and 2017 forecasts exist only as
  GRIB edition 1; NetCDF starts in May 2018. Every file is dated 6-9 May of its own year, so these
  are the forecasts as issued.
- **Read without new libraries:** NetCDF (classic format) with scipy, and GRIB with a small decoder
  in `src/ssd_ews/nmme.py` that reads only CPC's layout and stops on anything else.
- **The two formats differ in level.** In 2018 and 2019, where both exist, the GRIB county values
  average about 0.19 mm a day less than the NetCDF ones, though they correlate at 0.92 and 0.99
  across counties (`outputs/check_nmme_grib_vs_netcdf.csv`). The 2016 and 2017 values, from GRIB,
  may be low by about as much. They enter only as training rows.
- **Anomaly base:** the files don't state it. CPC's current climatology files, created in 2021, are
  1992-2019 means, so the base may change between the 2020 and 2021 forecasts. CPC also changed the
  member models in 2019 and 2021.
- **Licence:** US public domain (NOAA National Weather Service). CPC asks users to cite Kirtman et
  al. (2014) and to acknowledge NOAA, NSF, NASA and DOE ([data/README.md](../data/README.md)).

### Population

- **COD-PS** gives 2022 and 2025 county estimates with COD-AB codes (79 counties in the 2025 file,
  78 without Abyei in 2022).
  Static, but enough for density and as a denominator. IPC's own files also give the population
  each analysis used for each county.
- **WorldPop R2025A** would give a yearly series 2015-2030 but needs zonal statistics over the
  rasters (rasterio) and is labelled an alpha release; not needed for county phases.

### Also seen on HDX, not used

- IPC acute malnutrition, South Sudan (CC BY 4.0): an IPC output, so a leakage risk as a feature.
- OCHA humanitarian needs (people in need, CC BY 4.0): food-security needs figures draw on IPC
  results, so also a leakage risk.
- Danish Refugee Council displacement forecasts (CC BY 4.0, from November 2025): forecasts, too
  short a series.
