"""WFP market prices: one commodity's monthly price in each market, placed in a county.

WFP's South Sudan series (HDX "South Sudan - Food Prices") give one price per market and month.
Markets are placed in counties by their coordinates. Coverage grows over time (8 markets with
sorghum prices in 2011-2014, 22 in 2022), which is why features use changes and medians rather
than which markets report.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from ssd_ews import geo

SORGHUM = "Sorghum (white, imported)"  # retail, per 3.5 kg: the longest staple series
EXCHANGE_RATE = "Exchange rate (unofficial)"  # South Sudanese pounds per US dollar, from Oct 2016


def read_wfp(path: Path, counties: pd.DataFrame, commodity: str, pricetype: str = "Retail") -> pd.DataFrame:
    """market_id, county_code, state_code, month, price for one commodity and price type."""
    d = pd.read_csv(path, low_memory=False)
    d = d[~d["date"].astype(str).str.startswith("#")]  # HXL hashtag row under the header
    d = d[(d["commodity"] == commodity) & (d["pricetype"] == pricetype)].copy()
    if d["unit"].nunique() > 1:
        raise ValueError(f"{commodity} {pricetype} comes in several units: {sorted(d['unit'].unique())}")
    d["price"] = pd.to_numeric(d["price"])
    d = d[d["price"] > 0]
    d["county_code"] = geo.locate(d["longitude"], d["latitude"], counties)
    state = dict(zip(counties["county_code"], counties["state_code"], strict=True))
    out = pd.DataFrame(
        {
            "market_id": d["market_id"].astype(int),
            "county_code": d["county_code"],
            "state_code": d["county_code"].map(state),
            "month": d["date"].astype(str).str[:7],
            "price": d["price"].astype(float),
        }
    )
    out = out.groupby(["market_id", "county_code", "state_code", "month"], as_index=False)["price"].median()
    return out


def log_change(markets: pd.DataFrame, start: str, end: str) -> pd.DataFrame:
    """Per market: log(price at `end`) - log(price at `start`), for markets with both months."""
    a = markets[markets["month"] == start].set_index("market_id")["price"]
    b = markets[markets["month"] == end].set_index("market_id")
    both = b.index.intersection(a.index)
    out = b.loc[both, ["county_code", "state_code"]].copy()
    out["log_change"] = np.log(b.loc[both, "price"]) - np.log(a.loc[both])
    return out.reset_index()
