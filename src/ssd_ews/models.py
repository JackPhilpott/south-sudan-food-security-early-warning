"""The development models: naive baselines, logistic regression and gradient boosting.

Every model is fitted on a training window's rows and predicts a probability for new rows. All
preprocessing (imputation, scaling) is fitted inside the window, so nothing about the scored rows
leaks into it. FEWS NET's own projection (ML2) is a benchmark, never a feature.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

# Fixed before the first development run (docs/decisions.md):
# the six inputs listed for logistic regression in docs/validation_design.md ...
CORE = [
    "phase_t",
    "month_feb",
    "month_jun",
    "rain_season_pct",
    "ndvi_anom_3m",
    "log_deaths_6m",
    "sorghum_logchg_3m",
]
# ... plus three things FEWS NET's classification at the forecast round already says
HISTORY = [*CORE, "assistance_t", "p4_rounds_last6", "neigh_p4_share_t"]
# ... and, for the 2019+ sensitivity check only, the largest new flooding of the last six months
FLOOD = [*CORE, "flood_new_pct_6m_max"]
# History plus the May seasonal forecast's June-September rainfall anomaly, used at the June round
# only; fixed before its first run, with a rule for keeping it (docs/decisions.md, B15)
NMME = [*HISTORY, "nmme_rain_anom_jun_sep"]
L2_ALPHA = 1.0  # scikit-learn's default L2 strength (C = 1); not tuned

# Gradient boosting, fixed before its first run (docs/decisions.md, B13); not tuned.
GB_SETTINGS = {
    "max_depth": 2,  # one tree combines at most two inputs
    "min_samples_leaf": 40,  # county-rounds in every leaf
    "learning_rate": 0.05,
    "max_iter": 100,  # trees
    "l2_regularization": 5.0,  # on the leaf values
    "early_stopping": False,
}


class RateTable:
    """The training share of events in each cell of `by`, shrunk towards the overall share.

    With `by` = [phase group, label month] this is the seasonal transition rate: the naive
    forecast that uses only the current classification and the calendar. With [label month]
    alone it is the reference for the Brier skill score.
    """

    def __init__(self, by: list[str], prior_rows: float = 1.0):
        self.by, self.prior_rows = by, prior_rows

    def fit(self, X: pd.DataFrame, y: pd.Series) -> RateTable:
        self.overall_ = float(np.mean(y))
        g = pd.DataFrame({"y": np.asarray(y)}, index=X.index).join(X[self.by]).groupby(self.by)["y"]
        self.table_ = (g.sum() + self.prior_rows * self.overall_) / (g.count() + self.prior_rows)
        return self

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        keys = pd.MultiIndex.from_frame(X[self.by]) if len(self.by) > 1 else pd.Index(X[self.by[0]])
        p = self.table_.reindex(keys).to_numpy(dtype=float)
        return np.where(np.isnan(p), self.overall_, p)


class Logistic:
    """L2-regularised logistic regression on `features`, after median imputation and scaling."""

    def __init__(self, features: list[str], alpha: float = L2_ALPHA):
        self.features = features
        self.pipe = Pipeline(
            [
                ("impute", SimpleImputer(strategy="median")),
                ("scale", StandardScaler()),
                ("lr", LogisticRegression(alpha=alpha, max_iter=2000)),
            ]
        )

    def fit(self, X: pd.DataFrame, y: pd.Series) -> Logistic:
        self.pipe.fit(X[self.features], np.asarray(y))
        return self

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        return self.pipe.predict_proba(X[self.features])[:, 1]

    def coefficients(self) -> pd.Series:
        """Coefficients per standard deviation of each input (log-odds)."""
        return pd.Series(self.pipe.named_steps["lr"].coef_[0], index=self.features)


class GradientBoosting:
    """Small gradient-boosted trees on `features` (B13), after median imputation, so that a
    missing value cannot act as a signal of its own."""

    def __init__(self, features: list[str]):
        self.features = features
        self.pipe = Pipeline(
            [
                ("impute", SimpleImputer(strategy="median")),
                ("gb", HistGradientBoostingClassifier(**GB_SETTINGS, random_state=0)),
            ]
        )

    def fit(self, X: pd.DataFrame, y: pd.Series) -> GradientBoosting:
        self.pipe.fit(X[self.features], np.asarray(y))
        return self

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        return self.pipe.predict_proba(X[self.features])[:, 1]


class Persistence:
    """Next phase = current phase: probability 1 if the county is in phase 4+ now, else 0."""

    def fit(self, X: pd.DataFrame, y: pd.Series) -> Persistence:
        return self

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        return (X["phase_t"].to_numpy(dtype=float) >= 4).astype(float)


def make(name: str):
    """A fresh, unfitted model by name."""
    factories = {
        "month_rate": lambda: RateTable(["label_month"]),
        "seasonal": lambda: RateTable(["phase_group", "label_month"]),
        "persistence": Persistence,
        "lr_core": lambda: Logistic(CORE),
        "lr_history": lambda: Logistic(HISTORY),
        "lr_flood": lambda: Logistic(FLOOD),
        "lr_history_nmme": lambda: Logistic(NMME),
        "gb_core": lambda: GradientBoosting(CORE),
        "gb_history": lambda: GradientBoosting(HISTORY),
    }
    return factories[name]()
