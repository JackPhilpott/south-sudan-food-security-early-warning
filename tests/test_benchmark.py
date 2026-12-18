import build_targets as BT
import numpy as np
import pandas as pd
import pytest
import run_development as RD


def test_fewsnet_pr_auc_ranks_by_projected_phase_with_ties():
    d = pd.DataFrame(
        {
            "y": [1, 0, 1, 0, 0, 1, 0, 0, 1],
            "ml2_phase": [4, 4, 3, 3, 3, 2, 2, 1, np.nan],
            "model": [0.9, 0.2, 0.8, 0.1, 0.3, 0.7, 0.05, 0.01, 0.0],
        }
    )
    d["ml2_flag"] = (d["ml2_phase"] >= 4).astype(float).where(d["ml2_phase"].notna())
    out = RD.ml2_stat(["model"])(d)
    # The last row has no projection, so it is left out of every comparison.
    assert out["rows"] == 8
    # One step per projected phase: (recall gain) x (precision) at phase 4+, 3+ and 2+.
    assert out["ml2|average_precision"] == pytest.approx(1 / 3 * 1 / 2 + 1 / 3 * 2 / 5 + 1 / 3 * 3 / 7)
    # The model ranks the three entries first.
    assert out["model|average_precision"] == pytest.approx(1.0)
    assert out["model|ap_minus_ml2"] == pytest.approx(1.0 - out["ml2|average_precision"])


def test_phase_sources_mark_derived_years_and_the_total():
    t = pd.DataFrame(
        {
            "year": [2022, 2022, 2023, 2024],
            "phase_source": ["official", "official", "derived_20pct", "derived_20pct"],
        }
    )
    assert BT.phase_sources(t, "year").to_dict() == {
        "2022": "official",
        "2023": "derived_20pct",
        "2024": "derived_20pct",
        "all": "derived_20pct+official",
    }
