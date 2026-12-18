import numpy as np
import pandas as pd
import pytest

from ssd_ews import dataset


def panel():
    """Target-panel rows as scripts/build_targets.py writes them (booleans come back as strings)."""
    return pd.DataFrame(
        {
            "county_code": ["A", "B", "A", "B", "A", "B"],
            "round": ["2022-06", "2022-06", "2022-10", "2022-10", "2023-02", "2023-02"],
            "phase": [3, 4, 4, 4, 3, 2],
            "prev_round": ["2022-02", "2022-02", "2022-06", "2022-06", "2022-10", "2022-10"],
            "prev_phase": [3.0, 3.0, 3.0, 4.0, 4.0, 4.0],
            "months_since_prev": [4, 4, 4, 4, 4, 4],
            "entered_p4": ["False", "True", "True", "False", "False", "False"],
            "p4plus": ["False", "True", "True", "True", "False", "False"],
        }
    )


def features():
    rounds = ["2022-02", "2022-06", "2022-10"]
    phase = {("A", "2022-02"): 3, ("B", "2022-02"): 3, ("A", "2022-06"): 3, ("B", "2022-06"): 4,
             ("A", "2022-10"): 4, ("B", "2022-10"): 4}  # fmt: skip
    return pd.DataFrame(
        [
            {"county_code": c, "forecast_round": r, "phase_t": float(phase[(c, r)]), "deaths_6m": 0.0}
            for r in rounds
            for c in ["A", "B"]
        ]
    )


def ml2():
    return pd.DataFrame(
        {
            "county_code": ["A", "B", "A"],
            "round": ["2022-06", "2022-06", "2022-10"],
            "forecast_round": ["2022-02", "2022-02", "2022-02"],  # the last one was made two rounds back
            "ml2_phase": [4, 3, 4],
        }
    )


def test_entered_p4_rows_are_the_at_risk_counties_with_their_forecast_round_features():
    df = dataset.rows(panel(), features(), ml2(), "entered_p4")
    assert df[["county_code", "label_round"]].values.tolist() == [
        ["A", "2022-06"],
        ["B", "2022-06"],
        ["A", "2022-10"],
    ]
    assert df["y"].tolist() == [0, 1, 1]
    assert df["forecast_round"].tolist() == ["2022-02", "2022-02", "2022-06"]
    assert df["month_jun"].tolist() == [1.0, 1.0, 0.0]
    # ML2 only where it was made at the forecast round itself.
    assert df["ml2_flag"].tolist()[:2] == [1.0, 0.0]
    assert np.isnan(df["ml2_flag"].iat[2])


def test_p4plus_rows_include_counties_already_in_phase_4():
    df = dataset.rows(panel(), features(), ml2(), "p4plus")
    assert len(df) == 6
    assert df.loc[(df["county_code"] == "B") & (df["label_round"] == "2022-10"), "y"].item() == 1


def test_development_drops_the_test_rounds():
    df = dataset.rows(panel(), features(), ml2(), "p4plus")
    assert "2023-02" in set(df["label_round"])
    dev = dataset.development(df)
    assert dev["label_round"].max() == "2022-10"
    assert dataset.DEV_LAST < dataset.TEST_FIRST


def test_a_disagreeing_phase_stops_the_build():
    f = features()
    f.loc[(f["county_code"] == "A") & (f["forecast_round"] == "2022-06"), "phase_t"] = 2.0
    with pytest.raises(ValueError, match="disagrees"):
        dataset.rows(panel(), f, ml2(), "entered_p4")


def test_unknown_labels_stop_the_build():
    p = panel()
    p.loc[0, "entered_p4"] = "maybe"
    with pytest.raises(ValueError, match="unexpected label"):
        dataset.rows(p, features(), ml2(), "entered_p4")
