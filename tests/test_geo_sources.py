import json

import numpy as np
import pandas as pd
import pytest

from ssd_ews import conflict, fewsnet, geo, prices


@pytest.fixture
def grid(tmp_path):
    """Three counties: A and B share an edge, C is apart; A is Abyei (code SS0001)."""
    squares = {"SS0001": (0, 0), "SS0801": (1, 0), "SS0101": (5, 5)}
    feats = [
        {
            "type": "Feature",
            "properties": {"county_code": c, "county_name": c, "state_code": c[:4], "area_km2": 100.0},
            "geometry": {
                "type": "Polygon",
                "coordinates": [[[x, y], [x + 1, y], [x + 1, y + 1], [x, y + 1], [x, y]]],
            },
        }
        for c, (x, y) in squares.items()
    ]
    path = tmp_path / "counties.geojson"
    path.write_text(json.dumps({"type": "FeatureCollection", "features": feats}), encoding="utf-8")
    return geo.load_counties(path)


def test_locate_inside_nearby_and_far(grid):
    codes = geo.locate([0.5, 1.5, 2.03, 3.0], [0.5, 0.5, 0.5, 0.5], grid)
    assert codes.tolist() == ["SS0001", "SS0801", "SS0801", None]  # 2.03 is 0.03 degrees from B


def test_neighbours_and_state_groups(grid):
    n = geo.neighbours(grid)
    assert n["SS0001"] == ["SS0801"]
    assert n["SS0101"] == []
    assert geo.state_group("SS00") == "SS08"
    assert geo.state_group("SS03") == "SS03"


def test_ged_events_placed_by_location(grid):
    d = pd.DataFrame(
        {
            "id": [1, 2, 3, 4],
            "country_id": [626, 625, 625, 626],
            "latitude": [0.5, 0.5, 0.5, 9.0],
            "longitude": [1.5, 0.5, 1.5, 9.0],
            "where_prec": [1, 2, 3, 1],
            "type_of_violence": [1, 2, 3, 1],
            "best": [5, 6, 7, 8],
            "date_end": ["2019-03-31 00:00:00.000", "2019-04-01", "2019-04-01", "2019-04-01"],
        }
    )
    e = conflict.place_events(d, grid)
    # Kept: South Sudan-coded in B, Sudan-coded in Abyei. Dropped: Sudan-coded in B, a point outside.
    assert e["id"].tolist() == [1, 2]
    assert e["county_code"].tolist() == ["SS0801", "SS0001"]
    assert e["month"].tolist() == ["2019-03", "2019-04"]
    wide = conflict.monthly(e, "county_code", 1, ["2019-03", "2019-04"], ["SS0001", "SS0801"])
    assert wide["deaths"].loc["SS0801", "2019-03"] == 5
    assert wide["deaths"].loc["SS0001", "2019-04"] == 0  # precision 2 is excluded at max_precision 1


def test_wfp_reader_and_log_change(tmp_path, grid):
    rows = [
        [
            "#date",
            "#adm1",
            "#adm2",
            "#loc",
            "#id",
            "#lat",
            "#lon",
            "#cat",
            "#item",
            "#id",
            "#unit",
            "#flag",
            "#type",
            "#currency",
            "#value",
            "#value+usd",
        ],
        [
            "2019-02-15",
            "x",
            "x",
            "M1",
            1,
            0.5,
            1.5,
            "c",
            prices.SORGHUM,
            510,
            "3.5 KG",
            "actual",
            "Retail",
            "SSP",
            100,
            1,
        ],
        [
            "2019-05-15",
            "x",
            "x",
            "M1",
            1,
            0.5,
            1.5,
            "c",
            prices.SORGHUM,
            510,
            "3.5 KG",
            "actual",
            "Retail",
            "SSP",
            300,
            1,
        ],
        [
            "2019-05-15",
            "x",
            "x",
            "M1",
            1,
            0.5,
            1.5,
            "c",
            prices.SORGHUM,
            510,
            "50 KG",
            "actual",
            "Wholesale",
            "SSP",
            9,
            1,
        ],
    ]
    cols = [
        "date",
        "admin1",
        "admin2",
        "market",
        "market_id",
        "latitude",
        "longitude",
        "category",
        "commodity",
        "commodity_id",
        "unit",
        "priceflag",
        "pricetype",
        "currency",
        "price",
        "usdprice",
    ]
    path = tmp_path / "prices.csv"
    pd.DataFrame(rows, columns=cols).to_csv(path, index=False)
    m = prices.read_wfp(path, grid, prices.SORGHUM)
    assert m["month"].tolist() == ["2019-02", "2019-05"]
    assert (m["county_code"] == "SS0801").all()
    ch = prices.log_change(m, "2019-02", "2019-05")
    assert ch["log_change"].item() == pytest.approx(np.log(3))
    assert prices.log_change(m, "2019-01", "2019-05").empty


def test_ml2_projections_and_warehouse_dates(tmp_path):
    fw = pd.DataFrame(
        {
            "county_code": ["A", "A"],
            "scenario": ["ML2", "CS"],
            "period_start": ["2019-06-01", "2019-02-01"],
            "reporting_date": ["2019-02-01", "2019-02-01"],
            "source_document": [fewsnet.OUTLOOK, fewsnet.OUTLOOK],
            "phase": [4, 3],
            "assistance": [False, False],
        }
    )
    m = fewsnet.ml2_projections(fw)
    assert m[["round", "forecast_round", "ml2_phase"]].values.tolist() == [["2019-06", "2019-02", 4]]
    raw = pd.DataFrame(
        {
            "scenario": ["CS", "CS", "ML2", "CS"],
            "source_document": [
                fewsnet.OUTLOOK,
                fewsnet.OUTLOOK,
                fewsnet.OUTLOOK,
                "Key Message Update, South Sudan",
            ],
            "unit_type": ["fsc_admin"] * 4,
            "projection_start": ["2023-02-01", "2023-02-01", "2023-06-01", "2023-03-01"],
            "created": [
                "2023-03-27T20:26:36",
                "2023-03-27T20:26:35",
                "2023-01-01T00:00:00",
                "2023-04-01T00:00:00",
            ],
        }
    )
    path = tmp_path / "ipcphase.csv"
    raw.to_csv(path, index=False)
    w = fewsnet.warehouse_dates(path)
    assert w.values.tolist() == [["2023-02", "2023-03-27"]]
