"""Build the county-by-round target panels, their base rates, two checks and a benchmark.

Reads the downloads in data/raw/ (run scripts/download_ipc.py, download_fewsnet.py and
download_flood_monitor.py first) and writes:

    data/interim/ipc_area_phases.csv        every IPC area, analysis and period (incl. projections)
    data/interim/fewsnet_county_phases.csv  every FEWS NET county classification (CS, ML1, ML2)
    outputs/targets_ipc.csv                 county x IPC analysis (current period) with the targets
    outputs/targets_fewsnet.csv             county x FEWS NET Outlook (current situation) with the targets
    outputs/base_rates_ipc_by_year.csv
    outputs/base_rates_fewsnet_by_year.csv
    outputs/base_rates_fewsnet_by_month.csv   by the calendar month of the round (season)
    outputs/base_rates_fewsnet_by_month_since_2016.csv   the same, rounds from February 2016
    outputs/check_ipc_20pct_rule.csv        derived vs official IPC area phase, 2017-2022
    outputs/check_fewsnet_vs_ipc.csv        FEWS NET current situation vs IPC current period
    outputs/benchmark_fewsnet_ml2.csv       FEWS NET's own projection of the next round, as a benchmark
    docs/base_rates.md                      all of the above tables as one markdown page

Usage:  python scripts/build_targets.py
"""

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ssd_ews import counties as C  # noqa: E402
from ssd_ews import download, fewsnet, ipc, report, targets  # noqa: E402

RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
OUT = ROOT / "outputs"
INPUTS = [
    "flood_monitor/ssd_admin2_simplified.geojson",
    "ipc/ipc_all_countries_2017_2023.xlsx",
    "ipc/ipc_ssd_area_long.csv",
    "fewsnet/fewsnet_ipcphase_ss.csv",
]


def write(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, lineterminator="\n", float_format="%.6f")
    print(f"  wrote {path.relative_to(ROOT)} ({len(df)} rows)", flush=True)


def ipc_panel(counties: dict[str, str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    wb = ipc.read_workbook(RAW / "ipc" / "ipc_all_countries_2017_2023.xlsx", counties)
    al = ipc.read_area_long(RAW / "ipc" / "ipc_ssd_area_long.csv", counties)
    areas = ipc.combine(wb, al)
    write(areas, INTERIM / "ipc_area_phases.csv")

    # Check the 20% rule against the official phases (workbook rows only).
    check = wb.assign(agree=wb["phase_official"] == wb["phase_20pct"].astype("Float64"))
    check = check[check["phase_official"].notna() & check["phase_20pct"].notna()]
    rule = (
        check.assign(
            rule_lower=check["phase_20pct"].astype(float) < check["phase_official"],
            rule_higher=check["phase_20pct"].astype(float) > check["phase_official"],
        )
        .groupby(["analysis_date", "period"])
        .agg(
            areas=("agree", "size"),
            agree=("agree", "sum"),
            rule_lower=("rule_lower", "sum"),
            rule_higher=("rule_higher", "sum"),
        )
        .reset_index()
    )
    rule.loc[len(rule)] = ["all", "all", *rule[["areas", "agree", "rule_lower", "rule_higher"]].sum()]
    rule["agree_rate"] = rule["agree"] / rule["areas"]
    write(rule, OUT / "check_ipc_20pct_rule.csv")

    cur = ipc.to_county(areas[(areas["period"] == "current") & areas["phase"].notna()])
    cur = cur.rename(columns={"analysis_date": "round"})
    panel = targets.add_targets(
        cur[["county_code", "round", "period_start", "period_end", "phase", "phase_source", "area"]]
    )
    panel["year"] = panel["round"].str[:4].astype(int)
    return areas, panel


def fewsnet_panel(counties: dict[str, str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    fw = fewsnet.to_county(fewsnet.read_ipcphase(RAW / "fewsnet" / "fewsnet_ipcphase_ss.csv", counties))
    write(fw, INTERIM / "fewsnet_county_phases.csv")
    cs = fewsnet.current_situation(fw)
    cs = cs.assign(round=cs["period_start"].str[:7])
    panel = targets.add_targets(
        cs[["county_code", "round", "phase", "assistance", "units", "classification_scale"]]
    )
    panel["year"] = panel["round"].str[:4].astype(int)
    panel["month"] = panel["round"].str[5:7].astype(int)
    return fw, panel


def _sources(values) -> str:
    """'official', 'derived_20pct', or 'derived_20pct+official' when both occur."""
    return "+".join(sorted(set(values)))


def phase_sources(ipc_targets: pd.DataFrame, by: str) -> pd.Series:
    """Where the IPC phases behind each value of `by` (and 'all') come from: official, or derived
    with IPC's 20% rule."""
    s = ipc_targets.groupby(ipc_targets[by].astype(str))["phase_source"].agg(_sources)
    s["all"] = _sources(ipc_targets["phase_source"])
    return s


def fewsnet_vs_ipc(ipc_targets: pd.DataFrame, fw_targets: pd.DataFrame) -> pd.DataFrame:
    """Match each IPC analysis to the FEWS NET round whose month is nearest its current period."""
    fw_rounds = sorted(fw_targets["round"].unique())
    rows = []
    for rnd, g in ipc_targets.groupby("round"):
        start, end = g["period_start"].iat[0][:7], g["period_end"].iat[0][:7]
        dist = {
            r: 0
            if start <= r <= end
            else min(abs(targets.months_between(r, start)), abs(targets.months_between(r, end)))
            for r in fw_rounds
        }
        best = min(dist, key=lambda r: (dist[r], r))
        if dist[best] > 2:
            continue
        m = g.merge(fw_targets[fw_targets["round"] == best], on="county_code", suffixes=("_ipc", "_fews"))
        rows.append(
            {
                "ipc_analysis": rnd,
                "ipc_phase_source": _sources(g["phase_source"]),
                "ipc_current_period": f"{start} to {end}",
                "fewsnet_round": best,
                "months_apart": dist[best],
                "counties": len(m),
                "same_phase": int((m["phase_ipc"] == m["phase_fews"]).sum()),
                "fewsnet_higher": int((m["phase_fews"] > m["phase_ipc"]).sum()),
                "fewsnet_lower": int((m["phase_fews"] < m["phase_ipc"]).sum()),
                "same_p3plus": int((m["p3plus_ipc"] == m["p3plus_fews"]).sum()),
                "same_p4plus": int((m["p4plus_ipc"] == m["p4plus_fews"]).sum()),
            }
        )
    out = pd.DataFrame(rows)
    total = out[
        ["counties", "same_phase", "fewsnet_higher", "fewsnet_lower", "same_p3plus", "same_p4plus"]
    ].sum()
    every = _sources("+".join(out["ipc_phase_source"]).split("+"))
    out.loc[len(out)] = {"ipc_analysis": "all", "ipc_phase_source": every, **total.to_dict()}
    for c in ["same_phase", "same_p3plus", "same_p4plus"]:
        out[f"{c}_rate"] = out[c] / out["counties"]
    return out


def fewsnet_ml2_benchmark(fw: pd.DataFrame, fw_targets: pd.DataFrame) -> pd.DataFrame:
    """How well FEWS NET's own medium-term projection anticipated the next round.

    Each Outlook's ML2 projection starts in the month of the next Outlook's current situation, so
    it is FEWS NET's forecast for the next round, made with the information available at the
    current one. This is a benchmark for later models, not a model: a county counts as flagged for
    `entered_p4` when it is in phase 3 or better now and ML2 puts it in phase 4 or worse.
    """
    ml2 = fewsnet.ml2_projections(fw)[["county_code", "round", "forecast_round", "ml2_phase"]]
    m = fw_targets.merge(ml2, on=["county_code", "round"])
    # Keep projections made at the previous round only (not, say, an Outlook two rounds back).
    m = m[m["forecast_round"] == m["prev_round"]]
    risk = m[m["at_risk_p4"].fillna(False).astype(bool)]
    risk = risk.assign(flag=risk["ml2_phase"] >= 4, event=risk["entered_p4"].astype(bool))
    risk = risk.assign(hit=risk["flag"] & risk["event"])

    def summarise(g: pd.DataFrame) -> pd.Series:
        return pd.Series(
            {
                "rounds": g["round"].nunique(),
                "at_risk": len(g),
                "events": int(g["event"].sum()),
                "flagged": int(g["flag"].sum()),
                "hits": int(g["hit"].sum()),
            }
        )

    rows = [summarise(g).rename(str(y)) for y, g in risk.groupby(risk["round"].str[:4])]
    for since in ["2014-04", "2016-02", "2019-02"]:
        rows.append(summarise(risk[risk["round"] >= since]).rename(f"since {since}"))
    out = pd.DataFrame(rows).rename_axis("period").reset_index()
    out["recall"] = out["hits"] / out["events"]
    out["precision"] = out["hits"] / out["flagged"]
    out["alert_rate"] = out["flagged"] / out["at_risk"]
    out["same_phase_all_counties"] = [
        (m.loc[sel, "ml2_phase"] == m.loc[sel, "phase"]).mean()
        for sel in [
            m["round"].str[:4] == p if not p.startswith("since") else m["round"] >= p[6:]
            for p in out["period"]
        ]
    ]
    return out


def main() -> int:
    bad = download.unpinned_files(INPUTS, download.read_manifest(), RAW)
    if bad:
        sys.exit(
            "These inputs are missing or don't match data/manifest.csv; run the download scripts "
            f"first: {', '.join(bad)}"
        )
    counties = C.load_counties(RAW / "flood_monitor" / "ssd_admin2_simplified.geojson")
    print("IPC:", flush=True)
    _, ipc_t = ipc_panel(counties)
    write(ipc_t, OUT / "targets_ipc.csv")
    ipc_rates = targets.with_total(targets.base_rates(ipc_t, "year"), ipc_t, "year")
    ipc_rates.insert(1, "phase_source", ipc_rates["year"].map(phase_sources(ipc_t, "year")))
    write(ipc_rates, OUT / "base_rates_ipc_by_year.csv")

    print("FEWS NET:", flush=True)
    fw, fw_t = fewsnet_panel(counties)
    write(fw_t, OUT / "targets_fewsnet.csv")
    write(
        targets.with_total(targets.base_rates(fw_t, "year"), fw_t, "year"),
        OUT / "base_rates_fewsnet_by_year.csv",
    )
    write(
        targets.with_total(targets.base_rates(fw_t, "month"), fw_t, "month"),
        OUT / "base_rates_fewsnet_by_month.csv",
    )
    recent = fw_t[fw_t["round"] >= "2016-02"]  # three rounds a year, the recommended window
    write(
        targets.with_total(targets.base_rates(recent, "month"), recent, "month"),
        OUT / "base_rates_fewsnet_by_month_since_2016.csv",
    )

    print("Checks:", flush=True)
    write(fewsnet_vs_ipc(ipc_t, fw_t), OUT / "check_fewsnet_vs_ipc.csv")
    write(fewsnet_ml2_benchmark(fw, fw_t), OUT / "benchmark_fewsnet_ml2.csv")
    report.write_base_rates_page(OUT, ROOT / "docs" / "base_rates.md")
    print("  wrote docs/base_rates.md", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
