"""UCDP Georeferenced Event Dataset (GED): lethal events in South Sudan by county and month.

GED records events with at least one death, each with coordinates and a location precision
(`where_prec`): 1 exact place, 2 within about 25 km, 3 a second-order unit (county), 4 a
first-order unit (state), 5-7 coarser. Events are placed in counties by their coordinates:

- events coded to South Sudan (country 626) in any county;
- events coded to Sudan (625) only when they fall in Abyei, which UCDP codes to either country.
  Other Sudan-coded points inside South Sudan's polygons are border geocoding, mostly from before
  independence in 2011.

An event counts in the month it ended (`date_end`), so a month's total uses only events that were
over by the end of that month.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

import pandas as pd

from ssd_ews import geo

SOUTH_SUDAN, SUDAN = 626, 625
ABYEI = "SS0001"
COUNTY_PRECISION = 3  # exact place, within 25 km, or a county: good enough for county totals
STATE_PRECISION = 4  # also events placed only at state level: good enough for state totals
COLUMNS = ["id", "country_id", "latitude", "longitude", "where_prec", "type_of_violence", "best", "date_end"]


def read_ged(path: Path, counties: pd.DataFrame) -> pd.DataFrame:
    """South Sudan's GED events with county_code, state_code, month, precision and deaths."""
    path = Path(path)
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as z:
            (name,) = [n for n in z.namelist() if n.endswith(".csv")]
            with z.open(name) as f:
                d = pd.read_csv(f, usecols=COLUMNS, low_memory=False)
    else:
        d = pd.read_csv(path, usecols=COLUMNS, low_memory=False)
    return place_events(d, counties)


def place_events(d: pd.DataFrame, counties: pd.DataFrame) -> pd.DataFrame:
    d = d[d["country_id"].isin([SOUTH_SUDAN, SUDAN])].copy()
    d["county_code"] = geo.locate(d["longitude"], d["latitude"], counties)
    keep = ((d["country_id"] == SOUTH_SUDAN) & d["county_code"].notna()) | (
        (d["country_id"] == SUDAN) & (d["county_code"] == ABYEI)
    )
    d = d[keep]
    state = dict(zip(counties["county_code"], counties["state_code"], strict=True))
    return pd.DataFrame(
        {
            "id": d["id"],
            "month": d["date_end"].astype(str).str[:7],
            "county_code": d["county_code"],
            "state_code": d["county_code"].map(state),
            "where_prec": d["where_prec"].astype(int),
            "type_of_violence": d["type_of_violence"].astype(int),
            "deaths": d["best"].astype(int),
        }
    ).reset_index(drop=True)


def monthly(events: pd.DataFrame, by: str, max_precision: int, months: list[str], units: list[str]) -> dict:
    """{'events': wide, 'deaths': wide}: unit x month tables, zero where nothing was recorded.

    Only events with `where_prec` <= `max_precision` count. `months` is the full span covered by
    the dataset, so a month outside it is missing rather than zero.
    """
    e = events[events["where_prec"] <= max_precision]
    out = {}
    for name, values in [("events", None), ("deaths", "deaths")]:
        if values is None:
            t = e.groupby([by, "month"]).size()
        else:
            t = e.groupby([by, "month"])[values].sum()
        wide = t.unstack("month").reindex(index=units, columns=months).fillna(0.0)
        out[name] = wide.astype(float)
    return out
