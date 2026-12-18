"""County polygons: which county a point falls in, and which counties are neighbours.

Uses the flood monitor's simplified COD-AB county boundaries (79 counties, longitude/latitude).
Simplification leaves slivers between neighbours, so adjacency allows a small gap and a point just
outside every polygon goes to the nearest county within a small distance.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import shapely
from shapely.geometry import shape

NEIGHBOUR_GAP_DEG = 0.02  # about 2 km: counties this close count as neighbours
NEAREST_MAX_DEG = 0.05  # about 5 km: a point this close to a county is placed in it
# Abyei (one county, its own "state" code SS00) is grouped with Warrap, its neighbour, wherever
# counties are grouped by state: for state-level features and for leave-one-state-out checks.
STATE_GROUPS = {"SS00": "SS08"}


def state_group(state_code: str) -> str:
    return STATE_GROUPS.get(state_code, state_code)


def load_counties(path: Path) -> pd.DataFrame:
    """One row per county: county_code, county_name, state_code, area_km2, geometry (shapely)."""
    features = json.loads(Path(path).read_text(encoding="utf-8"))["features"]
    return pd.DataFrame(
        {
            "county_code": [f["properties"]["county_code"] for f in features],
            "county_name": [f["properties"]["county_name"] for f in features],
            "state_code": [f["properties"]["state_code"] for f in features],
            "area_km2": [float(f["properties"]["area_km2"]) for f in features],
            "geometry": [shape(f["geometry"]) for f in features],
        }
    )


def neighbours(counties: pd.DataFrame, gap: float = NEIGHBOUR_GAP_DEG) -> dict[str, list[str]]:
    """{county code: sorted codes of the counties within `gap` degrees of it}."""
    geoms = list(counties["geometry"])
    codes = np.asarray(counties["county_code"])
    tree = shapely.STRtree(geoms)
    out = {}
    for i, g in enumerate(geoms):
        hits = tree.query(g.buffer(gap), predicate="intersects")
        out[codes[i]] = sorted(codes[j] for j in hits if j != i)
    return out


def locate(lon, lat, counties: pd.DataFrame, max_distance: float = NEAREST_MAX_DEG) -> np.ndarray:
    """The county code of each point, or None if it is not within `max_distance` of any county.

    A point inside a polygon gets that county; a point in a gap between simplified polygons, or
    just over the border, gets the nearest county if it is close enough.
    """
    geoms = list(counties["geometry"])
    codes = np.asarray(counties["county_code"], dtype=object)
    pts = shapely.points(np.asarray(lon, dtype=float), np.asarray(lat, dtype=float))
    tree = shapely.STRtree(geoms)
    out = np.full(len(pts), None, dtype=object)
    pi, gi = tree.query(pts, predicate="within")
    out[pi] = codes[gi]
    missing = np.flatnonzero(pd.isna(out))
    if len(missing):
        pi, gi = tree.query_nearest(pts[missing], max_distance=max_distance, all_matches=False)
        out[missing[pi]] = codes[gi]
    return out
