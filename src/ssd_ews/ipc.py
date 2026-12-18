"""Read IPC acute food insecurity classifications for South Sudan into one long table.

Two files cover different years:

- the IPC workbook of all countries, 2017-2023 (HDX `ipc-country-data`): South Sudan analyses from
  January 2017 to October 2022, with each area's official phase and its population by phase;
- the South Sudan area file (HDX `south-sudan-acute-food-insecurity-country-data`): analyses from
  March 2022, with population by phase but **not** the area's official phase.

For the second file the area phase is derived with IPC's 20% rule (`area_phase_20pct`). Where both
files cover the same analysis (March and October 2022) the workbook's official phase is kept.

Output columns (one row per analysis, area and validity period):
    analysis_date   month the analysis was published as, e.g. 2022-10
    period          current, first_projection or second_projection
    period_start, period_end
    area, county_code
    phase           official area phase where published, otherwise derived
    phase_source    official or derived_20pct
    phase_20pct     the 20% rule applied to the population figures (for every row with figures)
    pop, pop_p1 ... pop_p5
    file            which of the two files the row came from
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from ssd_ews.counties import county_code

PERIODS = {
    "current": "current",
    "first projection": "first_projection",
    "second projection": "second_projection",
}
PHASE_COLS = [f"pop_p{p}" for p in range(1, 6)]


def area_phase_20pct(pop_by_phase, threshold: float = 0.2) -> int | None:
    """IPC's 20% rule: the most severe phase p for which at least 20% of people are in phase p or worse.

    `pop_by_phase` holds the number (or share) of people in phases 1 to 5. Returns None when there
    are no figures. Checked against the official area phases of 2,238 South Sudan area-periods in
    the 2017-2023 workbook, it agrees with 2,049 (91.6%), and with 728 of 772 current periods
    (94.3%); see outputs/check_ipc_20pct_rule.csv.
    """
    pop = np.asarray(pop_by_phase, dtype=float)
    if pop.shape != (5,) or np.isnan(pop).any() or pop.sum() <= 0:
        return None
    share_worse = pop[::-1].cumsum()[::-1] / pop.sum()  # share in phase >= p, for p = 1..5
    phases = [p + 1 for p in range(5) if share_worse[p] >= threshold - 1e-9]
    return max(phases)


def _month(label: str) -> str:
    """'Oct 2022' -> '2022-10'."""
    return pd.to_datetime(label.strip(), format="%b %Y").strftime("%Y-%m")


def _period_bounds(text: str) -> tuple[str, str]:
    """'Dec 2022 - Mar 2023' -> ('2022-12-01', '2023-03-31')."""
    start, end = (pd.to_datetime(s.strip(), format="%b %Y") for s in text.split(" - "))
    return start.strftime("%Y-%m-%d"), (end + pd.offsets.MonthEnd(0)).strftime("%Y-%m-%d")


def read_workbook(path: Path, counties: dict[str, str]) -> pd.DataFrame:
    """South Sudan rows of the IPC 2017-2023 all-countries workbook, one row per area and period.

    The sheet has three blocks of 16 columns (current, first projection, second projection), each
    with population analysed, area phase, analysis period and the number and share in phases 1-5.
    """
    raw = pd.read_excel(path, sheet_name="IPC", header=None, skiprows=12)
    ss = raw[raw[0].astype(str).str.strip().eq("South Sudan") & raw[2].notna()]
    rows = []
    for offset, period in [(0, "current"), (16, "first_projection"), (32, "second_projection")]:
        block = ss[ss[10 + offset].notna()]
        for _, r in block.iterrows():
            start, end = _period_bounds(str(r[10 + offset]))
            pops = [r[11 + offset + 2 * k] for k in range(5)]
            rows.append(
                {
                    "analysis_date": _month(str(r[5])),
                    "analysis_name": str(r[4]).strip(),
                    "period": period,
                    "period_start": start,
                    "period_end": end,
                    "area": str(r[2]).strip(),
                    "phase_official": pd.to_numeric(r[9 + offset], errors="coerce"),
                    "pop": r[7 + offset],
                    **dict(zip(PHASE_COLS, pops, strict=True)),
                }
            )
    out = pd.DataFrame(rows)
    out["file"] = "ipc_all_countries_2017_2023.xlsx"
    return _finish(out, counties)


def read_area_long(path: Path, counties: dict[str, str]) -> pd.DataFrame:
    """The South Sudan IPC area file (long format: one row per area, period and phase group)."""
    d = pd.read_csv(path)
    d = d[d["Phase"].isin(["all", "1", "2", "3", "4", "5"])]
    wide = d.pivot_table(
        index=["Date of analysis", "Area", "Validity period", "From", "To"],
        columns="Phase",
        values="Number",
        aggfunc="first",
    ).reset_index()
    out = pd.DataFrame(
        {
            "analysis_date": wide["Date of analysis"].map(_month),
            "analysis_name": "Acute Food Insecurity " + wide["Date of analysis"],
            "period": wide["Validity period"].map(PERIODS),
            "period_start": wide["From"],
            "period_end": wide["To"],
            "area": wide["Area"].str.strip(),
            "phase_official": np.nan,
            "pop": wide["all"],
            **{f"pop_p{p}": wide[str(p)] for p in range(1, 6)},
        }
    )
    out["file"] = "ipc_ssd_area_long.csv"
    return _finish(out, counties)


def _finish(df: pd.DataFrame, counties: dict[str, str]) -> pd.DataFrame:
    df["county_code"] = df["area"].map(lambda a: county_code(a, counties))
    df = df[df["county_code"].notna()].copy()
    df[PHASE_COLS + ["pop"]] = df[PHASE_COLS + ["pop"]].apply(pd.to_numeric, errors="coerce")
    df["phase_20pct"] = [area_phase_20pct(row) for row in df[PHASE_COLS].to_numpy()]
    df["phase_20pct"] = df["phase_20pct"].astype("Int64")
    return df


def combine(workbook: pd.DataFrame, area_long: pd.DataFrame) -> pd.DataFrame:
    """One table from both files.

    Where both files have the same analysis, period and area, the workbook's row (with the
    official phase) is kept; areas only the newer file has are added with the derived phase.
    """
    keys = ["analysis_date", "period", "area_key"]
    wb = workbook.assign(area_key=workbook["area"].str.lower())
    al = area_long.assign(area_key=area_long["area"].str.lower())
    seen = wb[keys].drop_duplicates()
    extra = al.merge(seen, on=keys, how="left", indicator=True)
    extra = extra[extra["_merge"] == "left_only"].drop(columns="_merge")
    df = pd.concat([wb, extra], ignore_index=True).drop(columns="area_key")
    official = df["phase_official"].notna()
    df["phase"] = df["phase_official"].where(official, df["phase_20pct"]).astype("Int64")
    df["phase_source"] = np.where(official, "official", "derived_20pct")
    cols = [
        "analysis_date",
        "analysis_name",
        "period",
        "period_start",
        "period_end",
        "area",
        "county_code",
        "phase",
        "phase_source",
        "phase_20pct",
        "pop",
        *PHASE_COLS,
        "file",
    ]
    return df[cols].sort_values(["analysis_date", "period", "county_code", "area"]).reset_index(drop=True)


def to_county(df: pd.DataFrame) -> pd.DataFrame:
    """One row per county where IPC splits a county into several areas (Baliet and Akoka).

    The county takes the most severe phase of its areas, and the sum of their populations.
    """
    keys = ["analysis_date", "analysis_name", "period", "period_start", "period_end", "county_code"]
    agg = {
        "phase": "max",
        "phase_20pct": "max",
        "phase_source": "first",
        "pop": "sum",
        **{c: "sum" for c in PHASE_COLS},
        "area": lambda s: " + ".join(sorted(s)),
    }
    return df.groupby(keys, as_index=False).agg(agg)
