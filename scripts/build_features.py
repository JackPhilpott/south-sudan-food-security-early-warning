"""Build the feature table: one row per county and FEWS NET forecast round.

Reads the pinned downloads in data/raw/ and the FEWS NET panel written by scripts/build_targets.py,
and writes:

    data/interim/features.csv        county x forecast round (October 2015 to October 2024), every
                                     feature. Not committed: it mixes sources under different
                                     licences, including the flood monitor's ODbL tables.
    outputs/feature_coverage.csv     share of county-rounds that have each feature, by year of
                                     the forecast round
    outputs/nmme_by_year.csv         the May seasonal forecast's June-September rainfall anomaly
                                     across counties, by year (B15)
    outputs/check_nmme_grib_vs_netcdf.csv   the same forecast read from both of CPC's formats,
                                     2018 and 2019

Every monthly series stops at the month before the forecast round (src/ssd_ews/timeline.py).

Usage:  python scripts/build_features.py   (after scripts/build_targets.py)
"""

import sys
from functools import reduce
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ssd_ews import conflict, download, features, geo, nmme, prices  # noqa: E402

RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
OUT = ROOT / "outputs"
INPUTS = [
    "flood_monitor/rainfall.csv",
    "flood_monitor/ndvi.csv",
    "flood_monitor/flood.csv",
    "flood_monitor/ssd_admin2_simplified.geojson",
    "ucdp/ged261-csv.zip",
    "wfp_prices/wfp_food_prices_ssd.csv",
    "population/ssd_2024_population_estimates_data.xlsx",
    "fewsnet/fewsnet_ipcphase_ss.csv",
    *nmme.files(),
]
FIRST_FORECAST_ROUND = "2015-10"  # the round before the first label round, February 2016
# The round before October 2025, the last label round in scope. The 2026 rounds are left out
# (docs/decisions.md, D5), so no features are built for the rounds that would forecast them.
LAST_FORECAST_ROUND = "2024-10"
GED_MONTHS = [str(p) for p in pd.period_range("2011-01", "2025-12", freq="M")]  # GED 26.1, final data


def main() -> int:
    bad = download.unpinned_files(INPUTS, download.read_manifest(), RAW)
    if bad:
        sys.exit(f"Missing or changed inputs; run the download scripts first: {', '.join(bad)}")
    panel = OUT / "targets_fewsnet.csv"
    if not panel.exists():
        sys.exit("outputs/targets_fewsnet.csv is missing; run scripts/build_targets.py first")

    counties = geo.load_counties(RAW / "flood_monitor" / "ssd_admin2_simplified.geojson")
    neigh = geo.neighbours(counties)
    cs = pd.read_csv(panel, dtype={"county_code": str, "round": str})[
        ["county_code", "round", "phase", "assistance"]
    ]
    rounds = [r for r in sorted(cs["round"].unique()) if FIRST_FORECAST_ROUND <= r <= LAST_FORECAST_ROUND]
    print(f"{len(rounds)} forecast rounds, {rounds[0]} to {rounds[-1]}; {len(counties)} counties", flush=True)

    fm = RAW / "flood_monitor"
    rain = pd.read_csv(fm / "rainfall.csv", dtype={"month": str})
    nd = pd.read_csv(fm / "ndvi.csv", dtype={"month": str})
    fl = pd.read_csv(fm / "flood.csv", dtype={"month": str})
    events = conflict.read_ged(RAW / "ucdp" / "ged261-csv.zip", counties)
    wfp = RAW / "wfp_prices" / "wfp_food_prices_ssd.csv"
    markets = prices.read_wfp(wfp, counties, prices.SORGHUM)
    fx = prices.read_wfp(wfp, counties, prices.EXCHANGE_RATE)
    pop = features.read_population(RAW / "population" / "ssd_2024_population_estimates_data.xlsx")
    print(
        f"  UCDP events placed: {len(events)}; sorghum markets: {markets['market_id'].nunique()}; "
        f"exchange-rate markets: {fx['market_id'].nunique()}",
        flush=True,
    )

    area = counties.set_index("county_code")["area_km2"]
    nmme_values, nmme_years, nmme_check = nmme_inputs(counties)
    parts = [
        features.fewsnet_history(cs, counties, neigh, rounds),
        features.rainfall(rain, rounds),
        features.ndvi(nd, rounds),
        features.flood(fl, area, rounds),
        features.conflict(events, counties, neigh, rounds, GED_MONTHS),
        features.prices(markets, fx, counties, rounds),
        nmme.feature(nmme_values, rounds, counties["county_code"].tolist()),
    ]
    df = reduce(lambda a, b: a.merge(b, on=features.KEY, how="outer", validate="one_to_one"), parts)
    df = df.merge(features.population(pop, counties), on="county_code", how="left", validate="many_to_one")
    states = counties.set_index("county_code")["state_code"]
    df.insert(2, "state_code", df["county_code"].map(states))
    df.insert(3, "state_group", df["state_code"].map(geo.state_group))
    df = df.sort_values(["forecast_round", "county_code"]).reset_index(drop=True)
    if len(df) != len(rounds) * len(counties):
        sys.exit(f"expected {len(rounds) * len(counties)} rows, got {len(df)}")

    INTERIM.mkdir(parents=True, exist_ok=True)
    df.to_csv(INTERIM / "features.csv", index=False, lineterminator="\n", float_format="%.6f")
    print(f"  wrote data/interim/features.csv ({len(df)} rows, {df.shape[1]} columns)", flush=True)

    value_cols = [
        c for c in df.columns if c not in [*features.KEY, "state_code", "state_group", "sorghum_level"]
    ]
    cov = df[value_cols].notna().groupby(df["forecast_round"].str[:4]).mean()
    cov.insert(0, "county_rounds", df.groupby(df["forecast_round"].str[:4]).size())
    for level in ["state", "national"]:
        cov[f"sorghum_from_{level}"] = (
            (df["sorghum_level"] == level).groupby(df["forecast_round"].str[:4]).mean()
        )
    cov = cov.rename_axis("forecast_year").reset_index()
    cov.to_csv(OUT / "feature_coverage.csv", index=False, lineterminator="\n", float_format="%.4f")
    print(f"  wrote outputs/feature_coverage.csv ({len(cov)} rows)", flush=True)

    drift = ndvi_drift(nd, rounds)
    drift.to_csv(OUT / "check_ndvi_drift.csv", index=False, lineterminator="\n", float_format="%.4f")
    print(f"  wrote outputs/check_ndvi_drift.csv ({len(drift)} rows)", flush=True)

    for name, t in [("nmme_by_year.csv", nmme_years), ("check_nmme_grib_vs_netcdf.csv", nmme_check)]:
        t.to_csv(OUT / name, index=False, lineterminator="\n", float_format="%.4f")
        print(f"  wrote outputs/{name} ({len(t)} rows)", flush=True)
    return 0


def nmme_inputs(counties: pd.DataFrame) -> tuple[dict[int, pd.Series], pd.DataFrame, pd.DataFrame]:
    """The May forecast's June-September rainfall anomaly by county and year (B15): from NetCDF
    where CPC has it (2018 on), else from GRIB. For 2018 and 2019 both formats are read, and their
    county values compared."""
    weights = {
        c: nmme.cell_weights(g) for c, g in zip(counties["county_code"], counties["geometry"], strict=True)
    }
    values, years, check = {}, [], []
    for year in nmme.YEARS:
        read = {}
        if year in nmme.NETCDF_YEARS:
            read["NetCDF"] = nmme.read_netcdf(RAW / nmme.netcdf_file_name(year))
        if year in nmme.GRIB_YEARS:
            read["GRIB"] = nmme.read_grib1(RAW / nmme.grib_file(year))
        county = {}
        for fmt, fields in read.items():
            nmme.check_values(fields, year)
            county[fmt] = nmme.county_values(nmme.season_anomaly(fields, year), weights)
        used = "NetCDF" if "NetCDF" in county else "GRIB"
        v = values[year] = county[used]
        years.append(
            {
                "year": year,
                "format": used,
                "counties": len(v),
                "mean_mm_day": v.mean(),
                "min_mm_day": v.min(),
                "max_mm_day": v.max(),
            }
        )
        if len(county) == 2:
            g, n = county["GRIB"], county["NetCDF"]
            check.append(
                {
                    "year": year,
                    "counties": len(n),
                    "mean_netcdf": n.mean(),
                    "mean_grib": g.mean(),
                    "mean_abs_diff": (g - n).abs().mean(),
                    "max_abs_diff": (g - n).abs().max(),
                    "correlation": g.corr(n),
                }
            )
    print(f"  NMME May forecasts: {len(values)} years, {min(values)} to {max(values)}", flush=True)
    return values, pd.DataFrame(years), pd.DataFrame(check)


def ndvi_drift(nd: pd.DataFrame, rounds: list[str]) -> pd.DataFrame:
    """Why NDVI anomalies use a trailing normal: the 3-month anomaly against a fixed 2001-2014
    normal and against the previous ten years, averaged over the development forecast rounds
    (to June 2022) by year and by period."""
    clim = features.climatology(nd, "ndvi", (2001, 2014))
    fixed = nd.assign(cal_month=nd["month"].str[5:7].astype(int)).join(clim, on=["county_code", "cal_month"])
    fixed["z"] = (fixed["ndvi"] - fixed["mean"]) / fixed["sd"]
    trailing = features.trailing_anomaly(nd, "ndvi", features.NDVI_TRAILING_YEARS, features.NDVI_MIN_YEARS)
    dev_rounds = [r for r in rounds if r <= "2022-06"]  # forecast rounds of the development labels
    rows = []
    for name, table in [("fixed_2001_2014", fixed), ("previous_10_years", trailing)]:
        zt = features.wide(table, "z")
        for r in dev_rounds:
            v = features.window(zt, features.T.window_months(r, 3), "mean")
            rows.append({"normal": name, "forecast_round": r, "z": float(v.mean())})
    d = pd.DataFrame(rows)
    d["year"] = d["forecast_round"].str[:4]
    d["period"] = np.where(d["year"] <= "2019", "2015-2019", "2020-2022")
    by_year = d.pivot_table(index="year", columns="normal", values="z", aggfunc="mean").reset_index()
    by_period = d.pivot_table(index="period", columns="normal", values="z", aggfunc="mean").reset_index()
    return pd.concat([by_year, by_period.rename(columns={"period": "year"})], ignore_index=True)


if __name__ == "__main__":
    sys.exit(main())
