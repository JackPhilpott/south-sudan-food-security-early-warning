import numpy as np
import pandas as pd
import pytest

from ssd_ews import models, validation


def rows():
    """Six label rounds, four counties in two states; forecast round = the previous label round."""
    labels = ["2019-02", "2019-06", "2019-10", "2020-02", "2020-06", "2020-10"]
    forecasts = ["2018-10", *labels[:-1]]
    out = []
    for lr, fr in zip(labels, forecasts, strict=True):
        for i, (c, g) in enumerate([("A", "S1"), ("B", "S1"), ("C", "S2"), ("D", "S2")]):
            out.append(
                {
                    "county_code": c,
                    "state_group": g,
                    "label_round": lr,
                    "forecast_round": fr,
                    "y": int(i == 0),
                }
            )
    return pd.DataFrame(out)


def test_expanding_window_trains_only_on_labels_known_at_the_forecast():
    df = rows()
    splits = list(validation.expanding_window(df, ["2019-10", "2020-10"]))
    assert [s[0] for s in splits] == ["2019-10", "2020-10"]
    for r, train, scored in splits:
        f = df.loc[scored, "forecast_round"].iat[0]
        assert df.loc[train, "label_round"].max() <= f
        assert (df.loc[scored, "label_round"] == r).all()
    r, train, _ = splits[0]
    assert sorted(df.loc[train, "label_round"].unique()) == ["2019-02", "2019-06"]
    with pytest.raises(ValueError):
        list(validation.expanding_window(df, ["2019-02"]))  # nothing before the first round


def test_leave_group_out_holds_out_the_group_in_training_too():
    df = rows()
    for _r, g, train, scored in validation.leave_group_out(df, ["2020-06"], "state_group"):
        assert (df.loc[scored, "state_group"] == g).all()
        assert (df.loc[train, "state_group"] != g).all()
        assert df.loc[train, "label_round"].max() <= "2020-02"


def test_rate_table_shrinks_towards_the_overall_rate_and_handles_new_cells():
    X = pd.DataFrame({"phase_group": [3, 3, 3, 2], "label_month": [2, 2, 2, 6]})
    y = pd.Series([1, 1, 0, 0])
    m = models.RateTable(["phase_group", "label_month"], prior_rows=1).fit(X, y)
    overall = 0.5
    p = m.predict_proba(pd.DataFrame({"phase_group": [3, 2, 3], "label_month": [2, 6, 10]}))
    assert p[0] == pytest.approx((2 + overall) / (3 + 1))
    assert p[1] == pytest.approx((0 + overall) / (1 + 1))
    assert p[2] == pytest.approx(overall)  # a cell never seen in training


def test_logistic_fits_inside_the_window_and_imputes_missing_inputs():
    rng = np.random.default_rng(0)
    n = 400
    X = pd.DataFrame({f: rng.normal(size=n) for f in models.CORE})
    y = (X["phase_t"] + 0.3 * rng.normal(size=n) > 0.8).astype(int)
    m = models.Logistic(models.CORE).fit(X, y)
    X_new = X.head(5).copy()
    X_new.loc[X_new.index[0], "sorghum_logchg_3m"] = np.nan
    p = m.predict_proba(X_new)
    assert np.isfinite(p).all() and ((p > 0) & (p < 1)).all()
    coef = m.coefficients()
    assert coef.idxmax() == "phase_t"


def test_persistence_and_make():
    X = pd.DataFrame({"phase_t": [2, 3, 4, 5]})
    assert models.Persistence().fit(X, None).predict_proba(X).tolist() == [0, 0, 1, 1]
    assert isinstance(models.make("lr_history"), models.Logistic)
    assert models.make("lr_history").features == models.HISTORY
    assert set(models.CORE) < set(models.HISTORY) and set(models.CORE) < set(models.FLOOD)


def test_gradient_boosting_settings_are_the_ones_logged_in_b13():
    # docs/decisions.md, B13: fixed before the first run. Changing them needs a new B entry.
    assert models.GB_SETTINGS == {
        "max_depth": 2,
        "min_samples_leaf": 40,
        "learning_rate": 0.05,
        "max_iter": 100,
        "l2_regularization": 5.0,
        "early_stopping": False,
    }


def test_gradient_boosting_fills_gaps_and_repeats_exactly():
    rng = np.random.default_rng(0)
    X = pd.DataFrame({f: rng.normal(size=400) for f in models.CORE})
    y = (X["phase_t"] + rng.normal(scale=0.5, size=400) > 1).astype(int)
    X.loc[::7, "sorghum_logchg_3m"] = np.nan  # gaps are filled with the training median
    p1 = models.make("gb_core").fit(X, y).predict_proba(X)
    p2 = models.make("gb_core").fit(X, y).predict_proba(X)
    assert p1.shape == (400,) and ((p1 > 0) & (p1 < 1)).all()
    np.testing.assert_array_equal(p1, p2)
    # It learns the signal in the current phase: higher phase, higher risk on average.
    assert p1[X["phase_t"] > 1].mean() > p1[X["phase_t"] < 0].mean()
