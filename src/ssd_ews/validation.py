"""Validation splits inside the development period.

Expanding window by round: to score label round r, whose forecast round is f, a model is trained
on every row whose label round is f or earlier, the labels a forecaster at f would already have.
So the training labels never postdate the forecast, and each round is scored by a model that has
never seen it or anything after it.

Leave-one-state-out: the same, but the training rows also exclude one state group (the 10 states,
Abyei with Warrap), and only that group's rows of round r are scored. It asks how well the model
carries to an area it has not seen, with time order kept.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence

import pandas as pd


def expanding_window(df: pd.DataFrame, rounds: Sequence[str]) -> Iterator[tuple[str, pd.Index, pd.Index]]:
    """(label round, training index, scored index) for each label round in `rounds`."""
    for r in rounds:
        scored = df.index[df["label_round"] == r]
        if scored.empty:
            raise ValueError(f"no rows for label round {r}")
        (f,) = df.loc[scored, "forecast_round"].unique()
        train = df.index[df["label_round"] <= f]
        if train.empty:
            raise ValueError(f"no training rows before label round {r}")
        yield r, train, scored


def leave_group_out(
    df: pd.DataFrame, rounds: Sequence[str], group: str
) -> Iterator[tuple[str, str, pd.Index, pd.Index]]:
    """(label round, held-out group, training index, scored index): expanding window by round,
    training without the held-out group and scoring only its rows."""
    for r, train, scored in expanding_window(df, rounds):
        for g in sorted(df.loc[scored, group].unique()):
            yield r, g, train[df.loc[train, group] != g], scored[df.loc[scored, group] == g]
