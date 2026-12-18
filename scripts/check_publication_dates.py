"""Check when FEWS NET's Outlooks came out, against the forecast's issue date.

The FEWS NET API gives no publication dates. This script combines two sources:

    data/fewsnet_outlook_publication_dates.csv   ReliefWeb's "Originally published" date for the
                                                 Outlooks it reposted (collected 18 Dec 2026)
    data/raw/fewsnet/fewsnet_ipcphase_ss.csv     the date each Outlook's current situation entered
                                                 the FEWS NET Data Warehouse

and writes outputs/fewsnet_publication_lags.csv: one row per Outlook round used to make a forecast
(October 2015 to June 2026), with the date used, its source, the days after the end of the round's
month, and whether it was out by the issue date (the end of the following month).

The warehouse date stands in for a missing ReliefWeb date only from February 2022: earlier
rounds were loaded into the warehouse in batches years later.

Usage:  python scripts/check_publication_dates.py
"""

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ssd_ews import download, fewsnet, timeline  # noqa: E402

RAW = ROOT / "data" / "raw"
FIRST_ROUND, LAST_ROUND = "2015-10", "2026-06"
WAREHOUSE_FROM = "2022-02"


def lags(rw: pd.DataFrame, fdw: pd.DataFrame) -> pd.DataFrame:
    df = fdw.merge(rw[["round", "reliefweb_published"]], on="round", how="left")
    df = df[(df["round"] >= FIRST_ROUND) & (df["round"] <= LAST_ROUND)].copy()
    use_rw = df["reliefweb_published"].notna()
    use_fdw = ~use_rw & (df["round"] >= WAREHOUSE_FROM)
    df["published"] = df["reliefweb_published"].where(use_rw, df["fdw_created"].where(use_fdw))
    df["source"] = "none"
    df.loc[use_rw, "source"] = "reliefweb"
    df.loc[use_fdw, "source"] = "warehouse"
    dated = df["published"].notna()
    df["days_after_round_month"] = pd.array([pd.NA] * len(df), dtype="Int64")
    df.loc[dated, "days_after_round_month"] = [
        timeline.days_after_month(r, p)
        for r, p in zip(df.loc[dated, "round"], df.loc[dated, "published"], strict=True)
    ]
    df["out_by_issue"] = pd.array([pd.NA] * len(df), dtype="boolean")
    df.loc[dated, "out_by_issue"] = [
        timeline.issued_on_time(r, p)
        for r, p in zip(df.loc[dated, "round"], df.loc[dated, "published"], strict=True)
    ]
    return df[
        [
            "round",
            "reliefweb_published",
            "fdw_created",
            "published",
            "source",
            "days_after_round_month",
            "out_by_issue",
        ]
    ].reset_index(drop=True)


def main() -> int:
    inputs = ["fewsnet/fewsnet_ipcphase_ss.csv"]
    bad = download.unpinned_files(inputs, download.read_manifest(), RAW)
    if bad:
        sys.exit(f"Missing or changed inputs; run scripts/download_fewsnet.py first: {', '.join(bad)}")
    rw = pd.read_csv(ROOT / "data" / "fewsnet_outlook_publication_dates.csv", dtype=str)
    fdw = fewsnet.warehouse_dates(RAW / "fewsnet" / "fewsnet_ipcphase_ss.csv")
    df = lags(rw, fdw)
    out = ROOT / "outputs" / "fewsnet_publication_lags.csv"
    df.to_csv(out, index=False, lineterminator="\n")

    dated = df[df["published"].notna()]
    both = df[df["reliefweb_published"].notna() & (df["round"] >= WAREHOUSE_FROM)]
    gap = [
        (pd.Timestamp(f) - pd.Timestamp(r)).days
        for f, r in zip(both["fdw_created"], both["reliefweb_published"], strict=True)
    ]
    print(f"wrote {out.relative_to(ROOT)} ({len(df)} rounds, {len(dated)} dated)")
    print(
        f"  ReliefWeb dates: {int((df['source'] == 'reliefweb').sum())}; warehouse dates: "
        f"{int((df['source'] == 'warehouse').sum())}; no date: {int((df['source'] == 'none').sum())}"
    )
    print(f"  warehouse minus ReliefWeb, rounds with both since {WAREHOUSE_FROM}: {gap} days")
    after = int((dated["days_after_round_month"] > 0).sum())
    on_time = int(dated["out_by_issue"].sum())
    print(f"  out after the round's month ended: {after} of {len(dated)}")
    print(f"  out by the end of the following month (the issue date): {on_time} of {len(dated)}")
    late = dated[~dated["out_by_issue"].astype(bool)]
    print(
        "  later than that: "
        + ", ".join(
            f"{r} ({p}, {s})" for r, p, s in late[["round", "published", "source"]].itertuples(index=False)
        )
    )
    print("  days after the round's month, median: " + str(int(dated["days_after_round_month"].median())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
