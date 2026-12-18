import json

import pytest


@pytest.fixture
def counties(tmp_path):
    """A small COD-AB-like county list, written as GeoJSON and loaded as {normalised name: code}."""
    from ssd_ews.counties import load_counties

    names = {
        "SS0701": "Baliet",
        "SS0603": "Koch",
        "SS0605": "Mayendit",
        "SS0902": "Raja",
        "SS0206": "Lafon",
        "SS0903": "Wau",
        "SS0001": "Abyei",
        "SS0102": "Kajo-keji",
        "SS0106": "Yei",
    }
    gj = {
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "properties": {"county_code": c, "county_name": n}, "geometry": None}
            for c, n in names.items()
        ],
    }
    path = tmp_path / "counties.geojson"
    path.write_text(json.dumps(gj), encoding="utf-8")
    return load_counties(path)
