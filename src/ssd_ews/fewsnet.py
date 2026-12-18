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


OUTLOOK = "Food Security Outlook, South Sudan"


def current_situation(df: pd.DataFrame) -> pd.DataFrame:
    """The current-situation classification of each county in each Food Security Outlook."""
    cs = df[(df["scenario"] == "CS") & (df["source_document"] == OUTLOOK)]
    return cs.sort_values(["period_start", "county_code"]).reset_index(drop=True)


def ml2_projections(df: pd.DataFrame) -> pd.DataFrame:
    """Each Outlook's medium-term projection (ML2), keyed by the round it projects.

    Columns: county_code; `round`, the month the projection starts ('YYYY-MM'); `forecast_round`,
    the round of the Outlook that made it; `ml2_phase`; `ml2_assistance`. Since 2016 an Outlook's
    ML2 period starts in the month of the next Outlook's current situation, so for a target row
    whose previous round equals `forecast_round` it is FEWS NET's own forecast of that row.
    """
    ml2 = df[(df["scenario"] == "ML2") & (df["source_document"] == OUTLOOK)]
    return pd.DataFrame(
        {
            "county_code": ml2["county_code"],
            "round": ml2["period_start"].str[:7],
            "forecast_round": ml2["reporting_date"].str[:7],
            "ml2_phase": ml2["phase"],
            "ml2_assistance": ml2["assistance"],
        }
    ).reset_index(drop=True)


def warehouse_dates(path: Path) -> pd.DataFrame:
    """When each Outlook's current situation entered the FEWS NET Data Warehouse.

    One row per round: `round` ('YYYY-MM') and `fdw_created`, the date of its earliest record.
    The API gives no publication date; from 2022 this date is a close proxy for one (see
    scripts/check_publication_dates.py), while earlier rounds were loaded in batches years later.
    """
    cols = ["scenario", "source_document", "unit_type", "projection_start", "created"]
    f = pd.read_csv(path, encoding="utf-8-sig", usecols=cols, low_memory=False)
    f = f[(f["scenario"] == "CS") & (f["source_document"] == OUTLOOK) & (f["unit_type"] == "fsc_admin")]
    out = f.groupby(f["projection_start"].str[:7])["created"].min().str[:10]
    return out.rename_axis("round").rename("fdw_created").reset_index()
