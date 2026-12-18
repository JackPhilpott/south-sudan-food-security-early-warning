import numpy as np
import pandas as pd
import pytest

from ssd_ews import metrics as M


def test_top_k_without_ties():
    y = [1, 0, 1, 0, 0]
    s = [0.9, 0.8, 0.7, 0.2, 0.1]
    assert M.expected_hits_top_k(y, s, 1) == 1
    assert M.expected_hits_top_k(y, s, 3) == 2
    a = M.at_alert_rate(y, s, 0.4)  # k = 2
    assert (a["k"], a["recall"], a["precision"]) == (2, 0.5, 0.5)


def test_ties_at_the_cut_are_split_pro_rata():
    # Four rows tied at 0.5 with one event among them; flag 3 rows: 1 above the cut + 2 of the 4 tied.
    y = [1, 0, 1, 0, 0, 0]
    s = [0.9, 0.5, 0.5, 0.5, 0.5, 0.1]
    assert M.expected_hits_top_k(y, s, 3) == pytest.approx(1 + 2 * 1 / 4)
    w = M.flag_weights(s, 3)
    assert w.sum() == pytest.approx(3)
    assert w.tolist() == [1, 0.5, 0.5, 0.5, 0.5, 0]
    # A constant score is a random ranking: expected recall equals the alert rate.
    assert M.at_k([1, 0, 0, 1, 0], [0.2] * 5, 2)["recall"] == pytest.approx(2 / 5)
    with pytest.raises(ValueError):
        M.flag_weights(s, 7)


def test_average_precision_and_brier():
    assert M.average_precision([0, 1, 0, 1], [0.1, 0.9, 0.2, 0.8]) == 1.0
    assert np.isnan(M.average_precision([0, 0], [0.1, 0.2]))
    assert M.brier([1, 0], [0.8, 0.2]) == pytest.approx(0.04)
    assert M.brier_skill([1, 0], [1.0, 0.0], [0.5, 0.5]) == 1.0
    assert M.brier_skill([1, 0], [0.5, 0.5], [0.5, 0.5]) == 0.0


def test_reliability_bins_are_equal_size():
    p = np.linspace(0.01, 0.99, 10)
    y = (p > 0.5).astype(int)
    r = M.reliability(y, p, bins=5)
    assert r["rows"].tolist() == [2] * 5
    assert r["observed"].tolist() == [0, 0, 0.5, 1, 1]


def test_calibration_recovers_known_miscalibration():
    rng = np.random.default_rng(1)
    x = rng.normal(-1.5, 1.2, 40_000)
    true_p = 1 / (1 + np.exp(-x))
    y = rng.random(len(x)) < true_p
    good = M.calibration(y, true_p)
    assert good["calibration_slope"] == pytest.approx(1, abs=0.05)
    assert good["calibration_intercept"] == pytest.approx(0, abs=0.05)
    # Forecasts twice as extreme on the logit scale: slope near 0.5.
    extreme = 1 / (1 + np.exp(-2 * x))
    assert M.calibration(y, extreme)["calibration_slope"] == pytest.approx(0.5, abs=0.05)
    # Forecasts too low on average: positive calibration-in-the-large.
    low = 1 / (1 + np.exp(-(x - 1)))
    assert M.calibration(y, low)["calibration_intercept"] == pytest.approx(1, abs=0.1)


def test_bootstrap_resamples_whole_rounds_and_is_reproducible():
    df = pd.DataFrame({"label_round": ["r1"] * 3 + ["r2"] * 2, "y": [1, 1, 1, 0, 0]})
    stat = lambda d: {"rows": float(len(d)), "rate": float(d["y"].mean())}  # noqa: E731
    a = M.bootstrap_rounds(df, stat, n=200, seed=3).set_index("statistic")
    b = M.bootstrap_rounds(df, stat, n=200, seed=3).set_index("statistic")
    pd.testing.assert_frame_equal(a, b)
    # Whole rounds: a resample has 4, 5 or 6 rows (2+2, 3+2, 3+3), never a fraction of a round.
    assert a.loc["rows", "low"] >= 4 and a.loc["rows", "high"] <= 6
    assert a.loc["rate", "estimate"] == pytest.approx(0.6)


def test_hits_per_round_gives_every_round_its_own_budget():
    # Round a: 10 rows, k = 2, the top row is the only event. Round b: 5 rows, k = 1, three rows
    # tie at the top and one of them is the event, so the flag is split pro rata: 1/3 of a hit.
    y = [1, 0, 0, 0, 0, 0, 0, 0, 0, 0] + [1, 0, 0, 0, 0]
    score = [0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1, 0.0] + [0.05, 0.05, 0.05, 0.01, 0.0]
    rounds = ["a"] * 10 + ["b"] * 5
    t = M.hits_per_round(y, score, rounds, 0.2).set_index("round")
    assert t.loc["a", "flags"] == 2 and t.loc["b", "flags"] == 1
    assert t.loc["a", "hits"] == pytest.approx(1.0)
    assert t.loc["b", "hits"] == pytest.approx(1 / 3)
    # Pooled instead, round b's scores sit below round a's, so the top 3 of 15 rows are all in a.
    assert M.at_alert_rate(y, score, 0.2)["hits"] == pytest.approx(1.0)
