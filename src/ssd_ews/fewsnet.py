"""Read FEWS NET's acute food insecurity classifications for South Sudan, by county.

FEWS NET publishes an IPC-compatible phase for every county three times a year in its Food
Security Outlook reports (four times a year in 2011-2015): the current situation (CS) and two
projections, near term (ML1) and medium term (ML2). Key Message Updates and Outlook Updates in
between revise the projections only.

FEWS NET used two sets of units for South Sudan. Its 2011 units are the 79 COD-AB counties. Its
2014 units (July 2014 to February 2017) split Koch and Mayendit into two units each; the county
takes the more severe phase of its two units, as for IPC.

Output columns (one row per county, report and scenario):
    county_code, fnid, unit_name
    scenario          CS, ML1 or ML2
    period_start, period_end   the month(s) the classification is for
    reporting_date    when the report was published
    source_document, classification_scale
    phase             1-5
    assistance        True where FEWS NET marks the phase as reached only thanks to humanitarian
                      assistance (the "!" on its maps): without it the phase would be at least one worse
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ssd_ews.counties import county_code

SCENARIOS = {"Current Situation": "CS", "Near Term Projection": "ML1", "Medium Term Projection": "ML2"}


def read_ipcphase(path: Path, counties: dict[str, str]) -> pd.DataFrame:
    f = pd.read_csv(path, encoding="utf-8-sig", low_memory=False)
    f["scenario_name"] = f["scenario_name"].str.strip()  # the API writes 'Near Term Projection '
    f = f[
        (f["unit_type"] == "fsc_admin") & f["scenario_name"].isin(list(SCENARIOS)) & f["value"].notna()
    ].copy()
    f["unit_name"] = f["geographic_unit_full_name"].str.split(",").str[0].str.strip()
    f["county_code"] = f["unit_name"].map(lambda n: county_code(n, counties))
    out = pd.DataFrame(
        {
            "county_code": f["county_code"],
            "fnid": f["fnid"],
            "unit_name": f["unit_name"],
            "scenario": f["scenario_name"].map(SCENARIOS),
            "period_start": f["projection_start"],
            "period_end": f["projection_end"],
            "reporting_date": f["reporting_date"],
            "source_document": f["source_document"],
            "classification_scale": f["classification_scale"],
            "phase": f["value"].astype(int),
            "assistance": f["is_allowing_for_assistance"].astype(str).str.lower().eq("true"),
        }
    )
    return out.sort_values(["scenario", "period_start", "reporting_date", "county_code"]).reset_index(
        drop=True
    )


def to_county(df: pd.DataFrame) -> pd.DataFrame:
    """One row per county, report and scenario: split units take the most severe phase."""
    keys = [
        "county_code",
        "scenario",
        "period_start",
        "period_end",
        "reporting_date",
        "source_document",
        "classification_scale",
    ]
    out = df.groupby(keys, as_index=False).agg(
        phase=("phase", "max"),
        assistance=("assistance", "any"),
        units=("unit_name", lambda s: " + ".join(sorted(s))),
    )
    return out


def current_situation(df: pd.DataFrame) -> pd.DataFrame:
    """The current-situation classification of each county in each Food Security Outlook."""
    cs = df[(df["scenario"] == "CS") & (df["source_document"] == "Food Security Outlook, South Sudan")]
    return cs.sort_values(["period_start", "county_code"]).reset_index(drop=True)
