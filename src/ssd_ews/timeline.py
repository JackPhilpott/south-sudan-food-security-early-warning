"""The forecast timeline: which months of data a forecast made at a FEWS NET round may use.

A forecast is made at FEWS NET round t, whose current situation is for month m, and predicts the
classification at the next round, t+1 (month m+4 since 2016).

- **Data cut-off.** Every monthly series is used up to and including month m-1, the month before
  the round (`cutoff_month`). All feature windows below end there, and only here.
- **Issue.** The forecast is issued at the end of month m+1 (`issue_month`). Its inputs include
  round t's own classification, which FEWS NET publishes in its Outlook for round t. Of 25
  Outlooks dated for 2016-2026, 20 came out by the end of month m+1 and 5 later
  (`data/fewsnet_outlook_publication_dates.csv`, `scripts/check_publication_dates.py`).

Months are 'YYYY-MM' strings throughout; longer ISO dates are cut to their month.
"""

from __future__ import annotations

from collections.abc import Iterable

import pandas as pd

MAIN_SEASON = (5, 10)  # May to October, the main rainy season in most of South Sudan


def to_period(month: str) -> pd.Period:
    return pd.Period(str(month)[:7], freq="M")


def shift(month: str, k: int) -> str:
    """The month k months after `month` (k may be negative)."""
    return str(to_period(month) + k)


def cutoff_month(round_: str) -> str:
    """The last month of data a forecast made at `round_` may use: the month before the round."""
    return shift(round_, -1)


def issue_month(round_: str) -> str:
    """The month at whose end the forecast made at `round_` is issued: the month after the round."""
    return shift(round_, 1)


def window_months(round_: str, n: int) -> list[str]:
    """The n months up to and including the cut-off, oldest first."""
    if n < 1:
        raise ValueError("a window needs at least one month")
    end = to_period(cutoff_month(round_))
    return [str(end - k) for k in range(n - 1, -1, -1)]


def season_months(round_: str) -> list[str]:
    """The most recent main rainy season (May to October) as far as it is known at the cut-off.

    If the cut-off falls in July or later, the current year's season so far (May to the cut-off,
    at most October); otherwise the previous year's full season. For FEWS NET's rounds:
    February -> May-October of the previous year; June -> the same; October -> May-September.
    """
    cut = to_period(cutoff_month(round_))
    first, last = MAIN_SEASON
    if cut.month >= first + 2:
        year, end = cut.year, min(cut.month, last)
    else:
        year, end = cut.year - 1, last
    months = [f"{year}-{mo:02d}" for mo in range(first, end + 1)]
    check_cutoff(months, round_)
    return months


def days_after_month(month: str, date: str) -> int:
    """Days from the last day of `month` to `date`: 0 on the last day, negative before it."""
    last_day = to_period(month).end_time.normalize()
    return (pd.Timestamp(str(date)[:10]) - last_day).days


def issued_on_time(round_: str, published: str) -> bool:
    """Whether an Outlook for `round_` published on `published` was out by the issue date."""
    return str(published)[:7] <= issue_month(round_)


def check_cutoff(months: Iterable[str], round_: str) -> None:
    """Raise if any month is after the cut-off for a forecast made at `round_`."""
    cut = cutoff_month(round_)
    late = sorted({str(m)[:7] for m in months if str(m)[:7] > cut})
    if late:
        raise ValueError(f"months after the cut-off {cut} for round {round_}: {', '.join(late)}")
