"""Match the area names used by IPC and FEWS NET to South Sudan's 79 COD-AB counties.

The county list comes from the flood monitor's simplified COD-AB boundaries
(data/raw/flood_monitor/ssd_admin2_simplified.geojson), so every table in this repo uses the same
county codes as the flood monitor's rainfall, NDVI and flood tables.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

# Names that differ from COD-AB after normalisation, and sub-county areas, mapped to the COD-AB
# county they belong to. docs/targets.md explains each one.
ALIASES = {
    # spelling
    "raga": "raja",
    "lopalafon": "lafon",
    "yeicounty": "yei",
    "abyeiregion": "abyei",
    # IPC analyses Wau county without Wau town from March 2022
    "waururalonly": "wau",
    # FEWS NET split two counties in its 2014-2017 units
    "kochtown": "koch",
    "northernmayendit": "mayendit",
    # IPC area from September 2023, carved out of Baliet: Baliet's IPC population fell from 57,866
    # (October 2022) to 29,751 (September 2023) when Akoka (23,060) first appeared.
    "akoka": "baliet",
}

# IPC rows that are population groups, not areas.
NOT_AREAS = {"returnees"}


def normalise(name: str) -> str:
    """Lower case, letters only: 'Kajo-Keji' and 'Kajo-keji' both become 'kajokeji'."""
    return re.sub(r"[^a-z]", "", str(name).lower())


def load_counties(geojson: Path) -> dict[str, str]:
    """{normalised county name: county code} from the COD-AB county boundaries."""
    features = json.loads(Path(geojson).read_text(encoding="utf-8"))["features"]
    return {normalise(f["properties"]["county_name"]): f["properties"]["county_code"] for f in features}


def county_code(name: str, counties: dict[str, str]) -> str | None:
    """The COD-AB county code for an IPC or FEWS NET area name, or None for a population group.

    Raises KeyError for a name that is neither a county, an alias nor a known population group, so
    a new area name in a future analysis stops the build instead of being dropped quietly.
    """
    key = normalise(name)
    if key in NOT_AREAS:
        return None
    key = ALIASES.get(key, key)
    if key not in counties:
        raise KeyError(f"area {name!r} matches no COD-AB county; add it to ALIASES or NOT_AREAS")
    return counties[key]
