"""Features for forecasts made at FEWS NET rounds, using only data up to each forecast's cut-off.

Every function returns one row per county and forecast round (`county_code`, `forecast_round`).
Monthly series are read only through the windows in `ssd_ews.timeline`, which end at the month
before the round. Normals never use a year after the month they are compared with:

    rainfall  fixed normal, 1991-2014, ending before the first forecast (October 2015)
    NDVI      the same calendar month over the previous ten years. Against a fixed 2001-2014
              normal, the mean 3-month anomaly of the development forecast rounds is +0.30 SD in
              2015-2019 and +1.44 SD in 2020-2022; against the previous ten years, +0.04 and
              +0.91 (outputs/check_ndvi_drift.csv). Part of the rise is the wet years, part a
              slow trend that a fixed normal lets accumulate

Features from FEWS NET's classification at the forecast round itself (current phase, the "!"
mark, earlier rounds, neighbouring counties) are known when the forecast is issued, so they are
not cut at the month before the round; they never use a later round.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pandas as pd

from ssd_ews import conflict as C
from ssd_ews import geo
from ssd_ews import prices as P
from ssd_ews import timeline as T

RAIN_NORMAL_YEARS = (1991, 2014)
NDVI_TRAILING_YEARS = 10  # NDVI normal: the same month in the previous 10 years
NDVI_MIN_YEARS = 8  # fewer previous years than this: no anomaly
DRY_NORMAL_MM = 30.0  # a 3-month window whose normal is below this is dry season: no % of normal
HISTORY_ROUNDS = 6  # two years of FEWS NET rounds since 2016
KEY = ["county_code", "forecast_round"]


# --- helpers ---------------------------------------------------------------------------------


def wide(monthly: pd.DataFrame, value: str) -> pd.DataFrame:
    """county x month table of one value from a long table with county_code and month."""
    return monthly.pivot(index="county_code", columns="month", values=value).sort_index(axis=1)


def window(table: pd.DataFrame, months: Sequence[str], how: str) -> pd.Series:
    """Sum, mean or max over `months` for each row; missing if any month is missing."""
    if any(m not in table.columns for m in months):
        return pd.Series(np.nan, index=table.index)
    block = table[list(months)]
    if how == "sum":
        return block.sum(axis=1, skipna=False)
    if how == "mean":
        return block.mean(axis=1, skipna=False)
    if how == "max":
        return block.max(axis=1, skipna=False)
    raise ValueError(f"unknown aggregation {how!r}")


def climatology(monthly: pd.DataFrame, value: str, years: tuple[int, int]) -> pd.DataFrame:
    """Mean and standard deviation of `value` by county and calendar month over `years`."""
    year = monthly["month"].str[:4].astype(int)
    ref = monthly[(year >= years[0]) & (year <= years[1])]
    ref = ref.assign(cal_month=ref["month"].str[5:7].astype(int))
    g = ref.groupby(["county_code", "cal_month"])[value]
    return pd.DataFrame({"mean": g.mean(), "sd": g.std(ddof=1), "years": g.count()})


def _normal_sum(normal: pd.DataFrame, months: Sequence[str]) -> pd.Series:
    """Sum of the calendar-month normals for `months`, per county (`normal`: county x 1..12)."""
    return normal[[int(m[5:7]) for m in months]].sum(axis=1)


def _frame(r: str, **cols: pd.Series) -> pd.DataFrame:
    df = pd.DataFrame(cols)
    df.index.name = "county_code"
    return df.reset_index().assign(forecast_round=r)


# --- rainfall, vegetation, floods (flood monitor) -----------------------------------------------


def rainfall(rain: pd.DataFrame, rounds: Sequence[str]) -> pd.DataFrame:
    """rain_season_pct: the latest main season (`timeline.season_months`) as % of normal;
    rain_3m_pct: the last 3 months as % of normal, missing in the dry season."""
    normal = climatology(rain, "rain_mm", RAIN_NORMAL_YEARS)["mean"].unstack("cal_month")
    obs = wide(rain, "rain_mm")
    out = []
    for r in rounds:
        season, last3 = T.season_months(r), T.window_months(r, 3)
        n3 = _normal_sum(normal, last3)
        pct3 = 100 * window(obs, last3, "sum") / n3
        out.append(
            _frame(
                r,
                rain_season_pct=100 * window(obs, season, "sum") / _normal_sum(normal, season),
                rain_3m_pct=pct3.where(n3 >= DRY_NORMAL_MM),
            )
        )
    return pd.concat(out, ignore_index=True)


def trailing_anomaly(monthly: pd.DataFrame, value: str, years: int, min_years: int) -> pd.DataFrame:
    """Add `z`: each month's standardised anomaly against the same calendar month in the previous
    `years` years (mean and standard deviation of those years only; missing with fewer than
    `min_years`)."""
    df = monthly.assign(year=monthly["month"].str[:4].astype(int), cal_month=monthly["month"].str[5:7])
    df = df.sort_values(["county_code", "cal_month", "year"]).reset_index(drop=True)
    g = df.groupby(["county_code", "cal_month"])[value]
    past = g.shift(1)  # previous years of the same calendar month (no gaps in the flood monitor's table)
    roll = past.groupby([df["county_code"], df["cal_month"]]).rolling(years, min_periods=min_years)
    mean = roll.mean().reset_index(level=[0, 1], drop=True)
    sd = roll.std(ddof=1).reset_index(level=[0, 1], drop=True)
    return df.assign(z=(df[value] - mean) / sd).drop(columns=["year", "cal_month"])


def ndvi(nd: pd.DataFrame, rounds: Sequence[str]) -> pd.DataFrame:
    """ndvi_anom_1m and ndvi_anom_3m: mean standardised anomaly (z) over the last 1 and 3 months,
    against the previous ten years of the same calendar month."""
    zt = wide(trailing_anomaly(nd, "ndvi", NDVI_TRAILING_YEARS, NDVI_MIN_YEARS), "z")
    out = [
        _frame(
            r,
            ndvi_anom_1m=window(zt, T.window_months(r, 1), "mean"),
            ndvi_anom_3m=window(zt, T.window_months(r, 3), "mean"),
        )
        for r in rounds
    ]
    return pd.concat(out, ignore_index=True)


def flood(fl: pd.DataFrame, area: pd.Series, rounds: Sequence[str]) -> pd.DataFrame:
    """flood_new_pct_6m_max: the largest monthly new-water area, % of the county, over 6 months.

    Open water starts in January 2019, so this is missing for cut-offs before June 2019.
    """
    f = fl.assign(new_pct=100 * fl["new_km2"] / fl["county_code"].map(area))
    t = wide(f, "new_pct")
    out = [_frame(r, flood_new_pct_6m_max=window(t, T.window_months(r, 6), "max")) for r in rounds]
    return pd.concat(out, ignore_index=True)


# --- conflict (UCDP GED) -------------------------------------------------------------------------


def conflict(
    events: pd.DataFrame,
    counties: pd.DataFrame,
    neighbours: dict[str, list[str]],
    rounds: Sequence[str],
    months: list[str],
) -> pd.DataFrame:
    """Deaths and events in UCDP GED over the 6 or 12 months to the cut-off.

    deaths_6m, events_6m, deaths_12m: the county (events placed at county level or better);
    neigh_deaths_6m: the neighbouring counties; state_deaths_6m: the state (events placed at state
    level or better), Abyei with Warrap. `months` is the span GED covers.
    """
    codes = list(counties["county_code"])
    groups = counties["state_code"].map(geo.state_group)
    ev = events.assign(state_group=events["state_code"].map(geo.state_group))
    cm = C.monthly(ev, "county_code", C.COUNTY_PRECISION, months, codes)
    sm = C.monthly(ev, "state_group", C.STATE_PRECISION, months, sorted(groups.unique()))
    out = []
    for r in rounds:
        w6, w12 = T.window_months(r, 6), T.window_months(r, 12)
        d6 = window(cm["deaths"], w6, "sum")
        neigh = pd.Series({c: d6[neighbours[c]].sum(skipna=False) for c in codes})
        state = pd.Series(groups.map(window(sm["deaths"], w6, "sum")).to_numpy(), index=codes)
        out.append(
            _frame(
                r,
                deaths_6m=d6,
                events_6m=window(cm["events"], w6, "sum"),
                deaths_12m=window(cm["deaths"], w12, "sum"),
                neigh_deaths_6m=neigh,
                state_deaths_6m=state,
            )
        )
    return pd.concat(out, ignore_index=True)


# --- prices (WFP) --------------------------------------------------------------------------------


def _state_or_national(changes: pd.DataFrame, counties: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """Each county's state median log change, or the national median if its state has none."""
    groups = counties.set_index("county_code")["state_code"].map(geo.state_group)
    if changes.empty:
        return pd.Series(np.nan, index=groups.index), pd.Series("none", index=groups.index)
    by_state = (
        changes.assign(g=changes["state_code"].map(geo.state_group)).groupby("g")["log_change"].median()
    )
    value = groups.map(by_state)
    level = pd.Series(np.where(value.notna(), "state", "national"), index=groups.index)
    value = value.fillna(changes["log_change"].median())
    return value, level.where(value.notna(), "none")


def prices(
    markets: pd.DataFrame, fx: pd.DataFrame, counties: pd.DataFrame, rounds: Sequence[str]
) -> pd.DataFrame:
    """Log changes in the sorghum retail price to the cut-off month, over 3 and 12 months.

    sorghum_logchg_3m / _12m: median over the markets of the county's state (Abyei with Warrap)
    that report both months, else over all markets; sorghum_level says which. fx_logchg_3m:
    national median change in the unofficial exchange rate (from October 2016).
    """
    out = []
    for r in rounds:
        w4, w13 = T.window_months(r, 4), T.window_months(r, 13)
        v3, level = _state_or_national(P.log_change(markets, w4[0], w4[-1]), counties)
        v12, _ = _state_or_national(P.log_change(markets, w13[0], w13[-1]), counties)
        fx3 = P.log_change(fx, w4[0], w4[-1])["log_change"].median()
        out.append(
            _frame(
                r,
                sorghum_logchg_3m=v3,
                sorghum_logchg_12m=v12,
                sorghum_level=level,
                fx_logchg_3m=pd.Series(fx3, index=v3.index),
            )
        )
    return pd.concat(out, ignore_index=True)


# --- FEWS NET classification at the forecast round -----------------------------------------------


def fewsnet_history(
    cs: pd.DataFrame, counties: pd.DataFrame, neighbours: dict[str, list[str]], rounds: Sequence[str]
) -> pd.DataFrame:
    """What FEWS NET's current situation says at the forecast round and before it.

    phase_t, assistance_t: the county's phase and "!" mark at the round; phase_tm1: its phase at
    the round before; p4_rounds_last6: rounds in phase 4+ among the last 6 up to the round;
    neigh_p4_share_t: share of classified neighbouring counties in phase 4+ at the round;
    state_p4_share_t: the same for the other counties of its state (Abyei with Warrap).
    """
    codes = list(counties["county_code"])
    all_rounds = sorted(cs["round"].unique())
    phase = cs.pivot(index="county_code", columns="round", values="phase").reindex(codes).astype(float)
    assist = cs.pivot(index="county_code", columns="round", values="assistance").reindex(codes).astype(float)
    groups = counties.set_index("county_code")["state_code"].map(geo.state_group)
    out = []
    for r in rounds:
        i = all_rounds.index(r)
        p4 = (phase[r] >= 4).astype(float).where(phase[r].notna())
        neigh = pd.Series({c: p4[neighbours[c]].mean() for c in codes})
        state = pd.Series(
            {c: p4[groups.index[(groups == groups[c]) & (groups.index != c)]].mean() for c in codes}
        )
        last = all_rounds[max(0, i - HISTORY_ROUNDS + 1) : i + 1]
        out.append(
            _frame(
                r,
                phase_t=phase[r],
                assistance_t=assist[r],
                phase_tm1=phase[all_rounds[i - 1]] if i > 0 else pd.Series(np.nan, index=codes),
                p4_rounds_last6=(phase[last] >= 4).sum(axis=1).astype(float),
                neigh_p4_share_t=neigh,
                state_p4_share_t=state,
            )
        )
    return pd.concat(out, ignore_index=True)


# --- population (COD-PS) -------------------------------------------------------------------------


def read_population(path: Path) -> pd.Series:
    """County population estimates for 2025 (COD-PS), indexed by county code."""
    p = pd.read_excel(path, sheet_name="Pop_Stats_Summary")
    return p.set_index("Admin2_Pcode")["Population - 2025"].astype(float).rename("population")


def population(pop: pd.Series, counties: pd.DataFrame) -> pd.DataFrame:
    c = counties.set_index("county_code")
    return pd.DataFrame(
        {
            "county_code": c.index,
            "log_pop": np.log(pop.reindex(c.index).to_numpy()),
            "log_density": np.log(pop.reindex(c.index).to_numpy() / c["area_km2"].to_numpy()),
        }
    )
