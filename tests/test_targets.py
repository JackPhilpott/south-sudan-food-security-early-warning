import pandas as pd
import pytest

from ssd_ews import targets


def panel(rows):
    return pd.DataFrame(rows, columns=["county_code", "round", "phase"])


def test_months_between():
    assert targets.months_between("2024-10", "2025-10") == 12
    assert targets.months_between("2016-10-01", "2017-02-01") == 4


def test_add_targets_transitions():
    df = targets.add_targets(
        panel(
            [
                ("A", "2020-02", 3),
                ("A", "2020-06", 4),
                ("A", "2020-10", 4),
                ("B", "2020-02", 2),
                ("B", "2020-06", 3),
                ("B", "2020-10", 2),
            ]
        )
    ).set_index(["county_code", "round"])
    a = df.loc["A"]
    assert a["prev_phase"].isna().iloc[0]
    assert a.loc["2020-06", ["deteriorated", "entered_p4", "p4plus"]].tolist() == [True, True, True]
    # Staying in phase 4 is not a new entry, and the county is not at risk of entering.
    assert a.loc["2020-10", ["deteriorated", "entered_p4", "at_risk_p4"]].tolist() == [False, False, False]
    b = df.loc["B"]
    assert b.loc["2020-06", ["deteriorated", "entered_p4", "p3plus"]].tolist() == [True, False, True]
    assert bool(b.loc["2020-10", "deteriorated"]) is False
    assert df["months_since_prev"].dropna().unique().tolist() == [4]


def test_no_transition_across_a_round_the_county_missed():
    df = targets.add_targets(
        panel(
            [
                ("A", "2018-02", 3),
                ("B", "2018-02", 3),
                ("B", "2018-06", 3),
                ("A", "2018-10", 4),
                ("B", "2018-10", 4),
            ]
        )
    ).set_index(["county_code", "round"])
    assert pd.isna(df.loc[("A", "2018-10"), "prev_phase"])
    assert pd.isna(df.loc[("A", "2018-10"), "entered_p4"])
    assert bool(df.loc[("B", "2018-10"), "entered_p4"]) is True


def test_duplicate_rows_are_refused():
    with pytest.raises(ValueError):
        targets.add_targets(panel([("A", "2020-02", 3), ("A", "2020-02", 4)]))


def test_base_rates_counts_and_denominators():
    df = targets.add_targets(
        panel(
            [
                ("A", "2020-02", 3),
                ("A", "2020-06", 4),
                ("B", "2020-02", 4),
                ("B", "2020-06", 4),
                ("C", "2020-02", 2),
                ("C", "2020-06", 2),
            ]
        )
    )
    df["year"] = 2020
    r = targets.base_rates(df, "year").iloc[0]
    assert (r["county_rounds"], r["p3plus"], r["p4plus"]) == (6, 4, 3)
    assert (r["with_prev"], r["deteriorated"], r["at_risk_p4"], r["entered_p4"]) == (3, 1, 2, 1)
    assert r["entered_p4_rate"] == pytest.approx(0.5)
    assert r["entered_p4_share"] == pytest.approx(1 / 3)
    total = targets.with_total(targets.base_rates(df, "year"), df, "year")
    assert total["year"].tolist() == ["2020", "all"]
