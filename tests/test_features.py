import numpy as np
import pandas as pd
import pytest
from shapely.geometry import box

from ssd_ews import features as F

MONTHS = [str(p) for p in pd.period_range("1991-01", "2025-12", freq="M")]


def monthly(value_by_month, counties=("A", "B"), col="v"):
    return pd.DataFrame(
        [{"county_code": c, "month": m, col: value_by_month(c, m)} for c in counties for m in MONTHS]
    )


def counties_frame():
    # Two square counties side by side, in different states; A is "Abyei-like" in its own state.
    return pd.DataFrame(
        {
            "county_code": ["A", "B", "C"],
            "county_name": ["A", "B", "C"],
            "state_code": ["S1", "S1", "S2"],
            "area_km2": [100.0, 200.0, 100.0],
            "geometry": [box(0, 0, 1, 1), box(1, 0, 2, 1), box(5, 5, 6, 6)],
        }
    )


def test_window_is_missing_if_any_month_is_missing():
    t = pd.DataFrame({"2020-01": [1.0, 2.0], "2020-02": [np.nan, 3.0]}, index=["A", "B"])
    out = F.window(t, ["2020-01", "2020-02"], "sum")
    assert np.isnan(out["A"]) and out["B"] == 5
    assert F.window(t, ["2020-01", "2020-03"], "max").isna().all()


def test_rainfall_normal_uses_reference_years_only():
    # 10 mm every month in 1991-2014, then 1000 mm: a normal that used later years would be wrong.
    rain = monthly(lambda c, m: 10.0 if m < "2015" else 1000.0, col="rain_mm")
    out = F.rainfall(rain, ["2016-10"]).set_index("county_code")
    assert out.loc["A", "rain_season_pct"] == pytest.approx(100 * 1000 / 10)


def test_rainfall_ignores_months_after_the_cutoff():
    base = monthly(lambda c, m: 50.0, col="rain_mm")
    later = base.copy()
    later.loc[later["month"] >= "2019-06", "rain_mm"] = 9999.0  # after the cut-off (May) of round 2019-06
    a = F.rainfall(base, ["2019-06"])
    b = F.rainfall(later, ["2019-06"])
    pd.testing.assert_frame_equal(a, b)
    assert a["rain_3m_pct"].iloc[0] == pytest.approx(100)


def test_rain_3m_pct_is_missing_in_the_dry_season():
    rain = monthly(lambda c, m: 5.0 if int(m[5:7]) in (11, 12, 1) else 100.0, col="rain_mm")
    out = F.rainfall(rain, ["2016-02", "2016-10"]).set_index("forecast_round")
    assert np.isnan(out.loc["2016-02", "rain_3m_pct"].iloc[0])  # Nov-Jan normal of 15 mm
    assert out.loc["2016-10", "rain_3m_pct"].iloc[0] == pytest.approx(100)


def test_trailing_anomaly_uses_previous_years_only():
    # The same calendar month is 0.5 for ten years, then jumps to 0.9 in 2011.
    rows = [
        {"county_code": "A", "month": f"{y}-03", "ndvi": 0.5 + 0.01 * (y % 2) if y < 2011 else 0.9}
        for y in range(2001, 2013)
    ]
    z = F.trailing_anomaly(pd.DataFrame(rows), "ndvi", 10, 8).set_index("month")["z"]
    assert np.isnan(z["2008-03"])  # only 7 previous years
    past = np.array([0.5 + 0.01 * (y % 2) for y in range(2001, 2011)])
    assert z["2011-03"] == pytest.approx((0.9 - past.mean()) / past.std(ddof=1))
    # 2012 is compared with 2002-2011, which now includes the jump.
    past12 = np.append(past[1:], 0.9)
    assert z["2012-03"] == pytest.approx((0.9 - past12.mean()) / past12.std(ddof=1))


def test_conflict_windows_neighbours_and_state():
    c = counties_frame()
    events = pd.DataFrame(
        {
            "id": [1, 2, 3, 4, 5],
            "month": ["2019-03", "2019-05", "2019-06", "2019-04", "2019-04"],
            "county_code": ["A", "A", "A", "B", "B"],
            "state_code": ["S1", "S1", "S1", "S1", "S1"],
            "where_prec": [1, 3, 1, 4, 2],
            "type_of_violence": [1, 1, 1, 1, 1],
            "deaths": [10, 5, 1000, 7, 2],
        }
    )
    months = [str(p) for p in pd.period_range("2011-01", "2025-12", freq="M")]
    neighbours = {"A": ["B"], "B": ["A"], "C": []}
    out = F.conflict(events, c, neighbours, ["2019-06"], months).set_index("county_code")
    # Cut-off May 2019: the June event (1,000 deaths) is not seen, and B's state-level event
    # is not a county event.
    assert out.loc["A", "deaths_6m"] == 15
    assert out.loc["A", "events_6m"] == 2
    assert out.loc["B", "deaths_6m"] == 2
    assert out.loc["A", "neigh_deaths_6m"] == 2
    assert out.loc["B", "neigh_deaths_6m"] == 15
    assert out.loc["A", "state_deaths_6m"] == 24  # 10 + 5 + 7 + 2, state-level events included
    assert out.loc["C", "deaths_6m"] == 0
    assert out.loc["C", "neigh_deaths_6m"] == 0


def test_conflict_outside_the_dataset_span_is_missing_not_zero():
    c = counties_frame()
    events = pd.DataFrame(
        columns=["id", "month", "county_code", "state_code", "where_prec", "type_of_violence", "deaths"]
    )
    out = F.conflict(events, c, {"A": [], "B": [], "C": []}, ["2026-06"], ["2025-11", "2025-12"])
    assert out["deaths_6m"].isna().all()


def test_prices_state_median_with_national_fallback():
    c = counties_frame()
    markets = pd.DataFrame(
        {
            "market_id": [1, 1, 2, 2, 9, 9],
            "county_code": ["A", "A", "B", "B", "C", "C"],
            "state_code": ["S1", "S1", "S1", "S1", "S2", "S2"],
            "month": ["2019-02", "2019-05", "2019-02", "2019-05", "2019-02", "2019-06"],
            "price": [100.0, 200.0, 100.0, 400.0, 100.0, 100000.0],
        }
    )
    fx = markets.iloc[0:0]
    out = F.prices(markets, fx, c, ["2019-06"]).set_index("county_code")
    s1 = np.median([np.log(2), np.log(4)])
    assert out.loc["A", "sorghum_logchg_3m"] == pytest.approx(s1)
    assert out.loc["A", "sorghum_level"] == "state"
    # S2's only market has no May price, so C takes the national median; June is after the cut-off.
    assert out.loc["C", "sorghum_logchg_3m"] == pytest.approx(s1)
    assert out.loc["C", "sorghum_level"] == "national"
    assert out["fx_logchg_3m"].isna().all()


def test_fewsnet_history_uses_the_forecast_round_and_earlier_only():
    c = counties_frame()
    cs = pd.DataFrame(
        {
            "county_code": ["A", "B", "C"] * 3,
            "round": ["2019-02"] * 3 + ["2019-06"] * 3 + ["2019-10"] * 3,
            "phase": [4, 3, 2, 3, 4, 2, 5, 5, 5],
            "assistance": [False, True, False, False, False, False, False, False, False],
        }
    )
    neighbours = {"A": ["B"], "B": ["A", "C"], "C": ["B"]}
    out = F.fewsnet_history(cs, c, neighbours, ["2019-06"]).set_index("county_code")
    assert out.loc["A", "phase_t"] == 3
    assert out.loc["A", "phase_tm1"] == 4
    assert out.loc["A", "p4_rounds_last6"] == 1  # 2019-02 only: the 2019-10 round is later
    assert out.loc["A", "neigh_p4_share_t"] == 1.0
    assert out.loc["B", "neigh_p4_share_t"] == 0.0
    assert out.loc["A", "state_p4_share_t"] == 1.0  # B, the other county of S1
    assert np.isnan(out.loc["C", "state_p4_share_t"])  # alone in its state
    first = F.fewsnet_history(cs, c, neighbours, ["2019-02"]).set_index("county_code")
    assert first["phase_tm1"].isna().all()
    assert first.loc["B", "assistance_t"] == 1.0


def test_flood_new_water_share_of_county():
    rows = [{"county_code": "A", "month": f"2019-{m:02d}", "new_km2": float(m)} for m in range(1, 13)]
    out = F.flood(pd.DataFrame(rows), pd.Series({"A": 100.0}), ["2019-10", "2019-06"]).set_index(
        "forecast_round"
    )
    assert out.loc["2019-10", "flood_new_pct_6m_max"] == pytest.approx(9.0)  # September, 9 km2 of 100
    assert np.isnan(out.loc["2019-06", "flood_new_pct_6m_max"])  # needs December 2018
