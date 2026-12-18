"""Scores for probabilistic early-warning forecasts of a rare event.

- **Recall and precision at a fixed alert rate:** flag the share `rate` of rows with the highest
  scores. Baselines give many rows the same score, so a tie at the cut is split pro rata: the
  expected result of breaking the tie at random.
- **Average precision (PR-AUC):** ranking quality when events are rare; no skill = the event rate.
- **Brier score and skill:** accuracy of the probabilities, against a reference forecast.
- **Calibration:** reliability in equal-size bins; calibration slope (1 = right spread) and
  calibration-in-the-large intercept (0 = right average level), both on the logit scale.
- **Bootstrap over rounds:** events cluster in time, so intervals resample whole rounds.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score


def flag_weights(score: Sequence[float], k: int) -> np.ndarray:
    """How much each row is flagged when the k highest scores are: 1 above the cut, 0 below,
    and an equal share for the rows tied at the cut (the expectation of a random tie-break)."""
    s = np.asarray(score, dtype=float)
    if not 0 <= k <= len(s):
        raise ValueError(f"k={k} outside 0..{len(s)}")
    if k == 0:
        return np.zeros(len(s))
    cut = np.sort(s)[::-1][k - 1]
    above, tie = s > cut, s == cut
    w = above.astype(float)
    w[tie] = (k - above.sum()) / tie.sum()
    return w


def expected_hits_top_k(y: Sequence[int], score: Sequence[float], k: int) -> float:
    """Events among the k highest scores, splitting a tie at the cut pro rata."""
    return float(np.asarray(y, dtype=float) @ flag_weights(score, k))


def at_alert_rate(y: Sequence[int], score: Sequence[float], rate: float) -> dict[str, float]:
    """Recall and precision when the top `rate` share of rows is flagged (k rounded to whole rows)."""
    y = np.asarray(y, dtype=float)
    k = int(round(rate * len(y)))
    hits = expected_hits_top_k(y, score, k)
    return {
        "k": k,
        "hits": hits,
        "recall": hits / y.sum() if y.sum() else np.nan,
        "precision": hits / k if k else np.nan,
    }


def at_k(y: Sequence[int], score: Sequence[float], k: int) -> dict[str, float]:
    y = np.asarray(y, dtype=float)
    hits = expected_hits_top_k(y, score, k)
    return {
        "k": k,
        "hits": hits,
        "recall": hits / y.sum() if y.sum() else np.nan,
        "precision": hits / k if k else np.nan,
    }


def hits_per_round(
    y: Sequence[int], score: Sequence[float], rounds: Sequence[str], rate: float
) -> pd.DataFrame:
    """The same alert budget in every round (B14): each round flags the top `rate` share of its own
    rows (k rounded to whole rows, a tie at the cut split pro rata). One row per round, in order:
    round, rows, events, flags (k) and hits."""
    d = pd.DataFrame(
        {
            "y": np.asarray(y, dtype=float),
            "score": np.asarray(score, dtype=float),
            "round": np.asarray(rounds),
        }
    )
    out = []
    for r, g in d.groupby("round", sort=True):
        a = at_alert_rate(g["y"], g["score"], rate)
        out.append({"round": r, "rows": len(g), "events": g["y"].sum(), "flags": a["k"], "hits": a["hits"]})
    return pd.DataFrame(out)


def average_precision(y: Sequence[int], score: Sequence[float]) -> float:
    y = np.asarray(y)
    return float(average_precision_score(y, score)) if 0 < y.sum() < len(y) else np.nan


def brier(y: Sequence[int], p: Sequence[float]) -> float:
    y, p = np.asarray(y, dtype=float), np.asarray(p, dtype=float)
    return float(np.mean((p - y) ** 2))


def brier_skill(y: Sequence[int], p: Sequence[float], p_ref: Sequence[float]) -> float:
    """1 - Brier(p) / Brier(reference): 0 = no better than the reference, 1 = perfect."""
    ref = brier(y, p_ref)
    return 1 - brier(y, p) / ref if ref > 0 else np.nan


def reliability(y: Sequence[int], p: Sequence[float], bins: int = 5) -> pd.DataFrame:
    """Rows sorted by p and cut into `bins` groups of (nearly) equal size."""
    y, p = np.asarray(y, dtype=float), np.asarray(p, dtype=float)
    order = np.argsort(p, kind="stable")
    rows = []
    for i, idx in enumerate(np.array_split(order, bins), start=1):
        rows.append(
            {
                "bin": i,
                "rows": len(idx),
                "events": int(y[idx].sum()),
                "mean_predicted": float(p[idx].mean()),
                "observed": float(y[idx].mean()),
            }
        )
    return pd.DataFrame(rows)


def _logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def _expit(x: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-x))


def calibration(y: Sequence[int], p: Sequence[float], iterations: int = 50) -> dict[str, float]:
    """Calibration slope and calibration-in-the-large, by Newton-Raphson on the logit scale.

    slope: b in logit P(y=1) = a + b * logit(p). Below 1, the forecasts are too extreme.
    intercept: a in logit P(y=1) = a + logit(p), slope fixed at 1. Above 0, too low on average.
    """
    y, x = np.asarray(y, dtype=float), _logit(np.asarray(p, dtype=float))
    X = np.column_stack([np.ones_like(x), x])
    beta = np.array([0.0, 1.0])
    for _ in range(iterations):
        mu = _expit(X @ beta)
        w = mu * (1 - mu)
        step = np.linalg.solve(X.T @ (X * w[:, None]) + 1e-12 * np.eye(2), X.T @ (y - mu))
        beta = beta + step
        if np.abs(step).max() < 1e-10:
            break
    a = 0.0
    for _ in range(iterations):
        mu = _expit(a + x)
        step = (y - mu).sum() / max((mu * (1 - mu)).sum(), 1e-12)
        a += step
        if abs(step) < 1e-10:
            break
    return {"calibration_intercept": float(a), "calibration_slope": float(beta[1])}


def bootstrap_rounds(
    df: pd.DataFrame,
    stat: Callable[[pd.DataFrame], dict[str, float]],
    round_col: str = "label_round",
    n: int = 2000,
    seed: int = 20261218,
    level: float = 0.90,
) -> pd.DataFrame:
    """Percentile intervals for every value `stat` returns, resampling whole rounds.

    Returns one row per statistic: estimate (on `df` itself), low, high and the number of
    resamples in which it could be computed.
    """
    rng = np.random.default_rng(seed)
    groups = {r: g for r, g in df.groupby(round_col, sort=True)}
    names = list(groups)
    point = stat(df)
    draws = {key: [] for key in point}
    for _ in range(n):
        pick = rng.choice(len(names), size=len(names), replace=True)
        sample = pd.concat([groups[names[i]] for i in pick], ignore_index=True)
        for key, value in stat(sample).items():
            draws[key].append(value)
    lo, hi = (1 - level) / 2, 1 - (1 - level) / 2
    rows = []
    for key, value in point.items():
        d = np.asarray(draws[key], dtype=float)
        d = d[np.isfinite(d)]
        rows.append(
            {
                "statistic": key,
                "estimate": value,
                "low": float(np.quantile(d, lo)) if len(d) else np.nan,
                "high": float(np.quantile(d, hi)) if len(d) else np.nan,
                "resamples": len(d),
            }
        )
    return pd.DataFrame(rows)
