"""Modelling rows: one per county and label round, with the features of its forecast round.

A row's forecast round is the FEWS NET round before its label round (`prev_round` in the target
panel). Its features come from the forecast round (monthly data up to the month before it, see
`timeline`), and its label is the county's phase at the label round:

    entered_p4  counties in phase 1-3 at the forecast round; 1 if in phase 4+ at the label round
    p4plus      every county classified at both rounds; 1 if in phase 4+ at the label round

The split by label round (docs/decisions.md):

    development  February 2016 to October 2022: fitting and every choice
    test         February 2023 to October 2024: scored once, at the end
    separate     October 2025: after a 12-month gap, reported on its own
"""

from __future__ import annotations

import numpy as np
import pandas as pd

DEV_FIRST, DEV_LAST = "2016-02", "2022-10"
TEST_FIRST, TEST_LAST = "2023-02", "2024-10"
SEPARATE = ["2025-10"]
VALID_FIRST = "2019-02"  # first development round scored by the expanding window
TARGETS = ("entered_p4", "p4plus")


def rows(panel: pd.DataFrame, features: pd.DataFrame, ml2: pd.DataFrame, target: str) -> pd.DataFrame:
    """Modelling rows for `target` from the FEWS NET target panel, features and ML2 projections.

    `ml2` comes from `fewsnet.ml2_projections`; `ml2_flag` is 1 where the projection made at the
    forecast round puts the county in phase 4+ at the label round (missing where FEWS NET made
    none for that pair of rounds).
    """
    if target not in TARGETS:
        raise ValueError(f"unknown target {target!r}")
    # Only rows whose forecast round has features (the feature table starts at October 2015).
    t = panel[panel["prev_round"].isin(set(features["forecast_round"])) & panel["prev_phase"].notna()].copy()
    if target == "entered_p4":
        t = t[t["prev_phase"] <= 3]
        y = t["entered_p4"]
    else:
        y = t["p4plus"]
    out = pd.DataFrame(
        {
            "county_code": t["county_code"],
            "label_round": t["round"],
            "forecast_round": t["prev_round"],
            "months_ahead": t["months_since_prev"].astype(int),
            "label_phase": t["phase"].astype(int),
            "y": _as_int01(y),
        }
    )
    out["label_month"] = out["label_round"].str[5:7].astype(int)
    out["month_feb"] = (out["label_month"] == 2).astype(float)
    out["month_jun"] = (out["label_month"] == 6).astype(float)
    out = out.merge(features, on=["county_code", "forecast_round"], how="left", validate="one_to_one")
    if not np.allclose(out["phase_t"], t["prev_phase"].to_numpy()):
        raise ValueError("the features' phase at the forecast round disagrees with the target panel")
    out["phase_group"] = out["phase_t"].clip(lower=2)  # phases 1 and 2 together
    out["log_deaths_6m"] = np.log1p(out["deaths_6m"])
    m = ml2.rename(columns={"round": "label_round"})[
        ["county_code", "label_round", "forecast_round", "ml2_phase"]
    ]
    out = out.merge(m, on=["county_code", "label_round", "forecast_round"], how="left", validate="one_to_one")
    out["ml2_flag"] = (out["ml2_phase"] >= 4).astype(float).where(out["ml2_phase"].notna())
    return out.sort_values(["label_round", "county_code"]).reset_index(drop=True)


def _as_int01(s: pd.Series) -> pd.Series:
    """True/False (as booleans or as the strings a CSV gives back) to 1/0; anything else raises."""
    mapped = s.map({True: 1, False: 0, "True": 1, "False": 0})
    if mapped.isna().any():
        raise ValueError(f"unexpected label values: {sorted(set(s[mapped.isna()].astype(str)))}")
    return mapped.astype(int)


def development(df: pd.DataFrame) -> pd.DataFrame:
    """The development rows only. Everything that scores models during development starts here."""
    dev = df[(df["label_round"] >= DEV_FIRST) & (df["label_round"] <= DEV_LAST)].reset_index(drop=True)
    assert dev["label_round"].max() <= DEV_LAST
    return dev
