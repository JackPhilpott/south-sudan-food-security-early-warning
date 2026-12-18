"""Candidate targets and their base rates, from a county-by-round panel of area phases.

A *round* is one classification of every county: an IPC analysis's current period, or a FEWS NET
Food Security Outlook's current situation. For each county and round:

    p3plus        phase 3 or worse ("Crisis or worse")
    p4plus        phase 4 or worse ("Emergency or worse")
    deteriorated  phase at least one worse than in the previous round
    entered_p4    phase 4 or worse now, phase 3 or better in the previous round

The previous round is the series' immediately preceding round. If the county was not classified
in it, the two transition targets are missing for that county and round: they are never computed
across a skipped round.
"""

from __future__ import annotations

import pandas as pd


def months_between(a: str, b: str) -> int:
    """Whole months from month a to month b, both 'YYYY-MM' (or longer ISO dates)."""
    ya, ma = int(a[:4]), int(a[5:7])
    yb, mb = int(b[:4]), int(b[5:7])
    return (yb - ya) * 12 + (mb - ma)


def add_targets(panel: pd.DataFrame, unit: str = "county_code", round_col: str = "round") -> pd.DataFrame:
    """Add the previous round's phase and the four candidate targets to a unit-by-round panel.

    `panel` needs columns `unit`, `round_col` (sortable, starting 'YYYY-MM') and `phase` (1-5).
    Each unit may appear at most once per round.
    """
    if panel.duplicated([unit, round_col]).any():
        raise ValueError("the panel has more than one row for a unit and round")
    rounds = sorted(panel[round_col].unique())
    prev_round = dict(zip(rounds[1:], rounds[:-1], strict=True))
    df = panel.copy()
    df["prev_round"] = df[round_col].map(prev_round)
    prev = df[[unit, round_col, "phase"]].rename(columns={round_col: "prev_round", "phase": "prev_phase"})
    df = df.merge(prev, on=[unit, "prev_round"], how="left")
    df["months_since_prev"] = [
        months_between(p, r) if isinstance(p, str) else pd.NA
        for p, r in zip(df["prev_round"], df[round_col], strict=True)
    ]
    df["months_since_prev"] = df["months_since_prev"].astype("Int64")
    phase = df["phase"].astype("Int64")
    prev_phase = df["prev_phase"].astype("Int64")
    df["p3plus"] = phase >= 3
    df["p4plus"] = phase >= 4
    df["deteriorated"] = (phase - prev_phase) >= 1
    df["entered_p4"] = (phase >= 4) & (prev_phase <= 3)
    df["at_risk_p4"] = prev_phase <= 3
    return df.sort_values([round_col, unit]).reset_index(drop=True)


def base_rates(df: pd.DataFrame, by: str | list[str], round_col: str = "round") -> pd.DataFrame:
    """Counts and rates of the four targets, grouped by `by` (e.g. a year column).

    - p3plus and p4plus: share of classified county-rounds
    - deteriorated: share of county-rounds with a phase in the previous round too
    - entered_p4: events over county-rounds that were in phase 3 or better in the previous round
      (`entered_p4_rate`), and over all county-rounds with a previous phase (`entered_p4_share`)
    """
    has_prev = df["prev_phase"].notna()
    g = df.assign(
        has_prev=has_prev,
        det=df["deteriorated"].fillna(False).astype(bool) & has_prev,
        ent=df["entered_p4"].fillna(False).astype(bool) & has_prev,
        risk=df["at_risk_p4"].fillna(False).astype(bool) & has_prev,
    ).groupby(by)
    out = pd.DataFrame(
        {
            "rounds": g[round_col].nunique(),
            "county_rounds": g.size(),
            "p3plus": g["p3plus"].sum(),
            "p4plus": g["p4plus"].sum(),
            "with_prev": g["has_prev"].sum(),
            "deteriorated": g["det"].sum(),
            "at_risk_p4": g["risk"].sum(),
            "entered_p4": g["ent"].sum(),
        }
    )
    out["p3plus_rate"] = out["p3plus"] / out["county_rounds"]
    out["p4plus_rate"] = out["p4plus"] / out["county_rounds"]
    out["deteriorated_rate"] = out["deteriorated"] / out["with_prev"]
    out["entered_p4_rate"] = out["entered_p4"] / out["at_risk_p4"]
    out["entered_p4_share"] = out["entered_p4"] / out["with_prev"]
    return out.reset_index()


def with_total(rates: pd.DataFrame, df: pd.DataFrame, by: str, round_col: str = "round") -> pd.DataFrame:
    """`rates` plus a final 'all' row computed over the whole panel."""
    total = base_rates(df.assign(**{by: "all"}), by, round_col)
    return pd.concat([rates.astype({by: str}), total], ignore_index=True)
