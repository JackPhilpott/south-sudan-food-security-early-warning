"""Score the naive baselines, logistic regression and gradient boosting on the development rounds only.

Inputs, from the earlier scripts (see the README's quick start):
    outputs/targets_fewsnet.csv, data/interim/fewsnet_county_phases.csv   build_targets.py
    outputs/fewsnet_publication_lags.csv                                  check_publication_dates.py
    data/interim/features.csv                                             build_features.py

Only label rounds from February 2016 to October 2022 reach the models: the test rounds (February
2023 to October 2024) and October 2025 are dropped before anything is fitted or scored.

Expanding window by round: each of the 12 label rounds from February 2019 to October 2022 is scored
by models trained on every label round from February 2016 up to its forecast round. Intervals are
90% bootstrap intervals over rounds (2,000 resamples). The main alert rate is 19.4%, FEWS NET's own
since 2016.

Writes outputs/dev_*.csv, outputs/figures/dev_*.png and docs/development_results.md, and the
row-level predictions to data/interim/ (not committed).

Usage:  python scripts/run_development.py [--report-only]
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ssd_ews import dataset, fewsnet, metrics, models, validation  # noqa: E402

INTERIM = ROOT / "data" / "interim"
OUT = ROOT / "outputs"
FIG = OUT / "figures"
ALERT_RATE = 0.194  # FEWS NET's ML2 alert rate since February 2016 (outputs/benchmark_fewsnet_ml2.csv)
N_BOOT = 2000
LATE_OUT, ON_TIME_ONLY = "late Outlooks excluded", "only Outlooks known to be on time"
NMME_BASE, NMME_MODEL = "lr_history", "lr_history_nmme"  # the keep rule compares these two (B15)
ENTERED = ["month_rate", "seasonal", "lr_core", "lr_history", "gb_core", "gb_history", NMME_MODEL]
P4PLUS = [
    "month_rate",
    "persistence",
    "seasonal",
    "lr_core",
    "lr_history",
    "gb_core",
    "gb_history",
    NMME_MODEL,
]
LOSO = ["lr_core", "lr_history", "gb_core", "gb_history", NMME_MODEL]
LR_MODELS = ["lr_core", "lr_history", NMME_MODEL]  # coefficients
FOCUS = ["lr_history", "gb_history"]  # the models in the tables by month, round and state
FLOOD_FIRST_LABEL, FLOOD_FIRST_SCORED = "2020-02", "2021-02"  # open water starts in 2019
KEEP = [
    "label_round",
    "forecast_round",
    "county_code",
    "state_group",
    "label_month",
    "y",
    "ml2_phase",
    "ml2_flag",
]
NAMES = {
    "month_rate": "Base rate by month",
    "seasonal": "Seasonal transition rate",
    "persistence": "Persistence",
    "lr_core": "Logistic regression, core",
    "lr_history": "Logistic regression, core + FEWS NET history",
    "lr_flood": "Logistic regression, core + flooding",
    "gb_core": "Gradient boosting, core",
    "gb_history": "Gradient boosting, core + FEWS NET history",
    NMME_MODEL: "Logistic regression, core + FEWS NET history + seasonal forecast",
    "ml2": "FEWS NET projection (ML2)",
}
SHORT = {"lr_history": "LR + history", "gb_history": "GB + history"}
MONTHS = {2: "February", 6: "June", 10: "October"}
STATE_NAMES = {
    "SS01": "Central Equatoria",
    "SS02": "Eastern Equatoria",
    "SS03": "Jonglei",
    "SS04": "Lakes",
    "SS05": "Northern Bahr el Ghazal",
    "SS06": "Unity",
    "SS07": "Upper Nile",
    "SS08": "Warrap (with Abyei)",
    "SS09": "Western Bahr el Ghazal",
    "SS10": "Western Equatoria",
}


# --- data ------------------------------------------------------------------------------------------


def load() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    for p in [OUT / "targets_fewsnet.csv", INTERIM / "fewsnet_county_phases.csv", INTERIM / "features.csv"]:
        if not p.exists():
            sys.exit(f"{p.relative_to(ROOT)} is missing; run the build scripts first (README, quick start)")
    panel = pd.read_csv(
        OUT / "targets_fewsnet.csv", dtype={"county_code": str, "round": str, "prev_round": str}
    )
    feats = pd.read_csv(
        INTERIM / "features.csv",
        dtype={"county_code": str, "forecast_round": str, "state_code": str, "state_group": str},
    )
    fw = pd.read_csv(
        INTERIM / "fewsnet_county_phases.csv",
        dtype={"county_code": str, "period_start": str, "reporting_date": str},
    )
    return panel, feats, fewsnet.ml2_projections(fw)


# --- fitting ---------------------------------------------------------------------------------------


def predict(df: pd.DataFrame, rounds: list[str], names: list[str], coefs: list | None = None) -> pd.DataFrame:
    """Expanding-window predictions for every row of `rounds`, one column per model."""
    parts = []
    for r, train, scored in validation.expanding_window(df, rounds):
        out = df.loc[scored, KEEP].copy()
        for n in names:
            m = models.make(n).fit(df.loc[train], df.loc[train, "y"])
            out[n] = m.predict_proba(df.loc[scored])
            if coefs is not None and isinstance(m, models.Logistic):
                coefs.append(m.coefficients().rename(f"{n}|{r}"))
        parts.append(out)
    return pd.concat(parts, ignore_index=True)


def predict_loso(df: pd.DataFrame, rounds: list[str], names: list[str]) -> pd.DataFrame:
    parts = []
    for _, _, train, scored in validation.leave_group_out(df, rounds, "state_group"):
        out = df.loc[scored, KEEP].copy()
        for n in names:
            out[n] = models.make(n).fit(df.loc[train], df.loc[train, "y"]).predict_proba(df.loc[scored])
        parts.append(out)
    return pd.concat(parts, ignore_index=True)


# --- scores ----------------------------------------------------------------------------------------


def score_stat(names: list[str], ref: str = "month_rate", rate: float = ALERT_RATE):
    def stat(d: pd.DataFrame) -> dict[str, float]:
        out = {"rows": float(len(d)), "events": float(d["y"].sum()), "event_rate": float(d["y"].mean())}
        for n in names:
            a = metrics.at_alert_rate(d["y"], d[n], rate)
            out[f"{n}|average_precision"] = metrics.average_precision(d["y"], d[n])
            out[f"{n}|recall"] = a["recall"]
            out[f"{n}|precision"] = a["precision"]
            out[f"{n}|brier"] = metrics.brier(d["y"], d[n])
            out[f"{n}|brier_skill"] = metrics.brier_skill(d["y"], d[n], d[ref])
        return out

    return stat


def ml2_stat(names: list[str], rate: float = ALERT_RATE):
    """Each model against FEWS NET's projection on the rows where FEWS NET made one: the model
    flags as many rows as FEWS NET did (its own alert rate), and also the fixed `rate`.

    PR-AUC: FEWS NET's projection is a phase, not a probability, so its projected phase is the
    score. Counties projected in phase 4+ come first, then phase 3, and so on; a tie counts as one
    step of the curve."""

    def stat(d: pd.DataFrame) -> dict[str, float]:
        d = d[d["ml2_flag"].notna()]
        y, f = d["y"].to_numpy(dtype=float), d["ml2_flag"].to_numpy(dtype=float)
        k, hits, events = int(f.sum()), float(y @ f), float(y.sum())
        out = {
            "rows": float(len(d)),
            "events": events,
            "ml2|alerts": float(k),
            "ml2|alert_rate": k / len(d),
            "ml2|recall": hits / events if events else np.nan,
            "ml2|precision": hits / k if k else np.nan,
            "ml2|average_precision": metrics.average_precision(y, d["ml2_phase"]),
        }
        for n in names:
            ap = metrics.average_precision(y, d[n])
            out[f"{n}|average_precision"] = ap
            out[f"{n}|ap_minus_ml2"] = ap - out["ml2|average_precision"]
            a = metrics.at_k(y, d[n], k)
            out[f"{n}|recall"] = a["recall"]
            out[f"{n}|precision"] = a["precision"]
            out[f"{n}|recall_minus_ml2"] = a["recall"] - out["ml2|recall"]
            out[f"{n}|recall_at_fixed_rate"] = metrics.at_alert_rate(y, d[n], rate)["recall"]
        return out

    return stat


def long_form(boot: pd.DataFrame) -> pd.DataFrame:
    """statistic 'model|metric' -> columns model, metric; context rows get model ''."""
    parts = boot["statistic"].str.split("|", n=1)
    model = parts.str[0].where(parts.str.len() == 2, "")
    metric = parts.str[1].where(parts.str.len() == 2, boot["statistic"])
    return boot.assign(model=model, metric=metric)[
        ["model", "metric", "estimate", "low", "high", "resamples"]
    ]


def at_pooled_cut(pred: pd.DataFrame, names: list[str], by: str, rate: float = ALERT_RATE) -> pd.DataFrame:
    """Alerts and hits per group when each model flags its top `rate` share of all pooled rows."""
    k = int(round(rate * len(pred)))
    out = pred.groupby(by).agg(rows=("y", "size"), events=("y", "sum"))
    for n in names:
        w = pd.Series(metrics.flag_weights(pred[n], k), index=pred.index)
        g = pd.DataFrame({by: pred[by], "w": w, "hit": w * pred["y"]}).groupby(by)
        out[f"{n}_alerts"] = g["w"].sum()
        out[f"{n}_hits"] = g["hit"].sum()
    m = pred[pred["ml2_flag"].notna()]
    g = pd.DataFrame({by: m[by], "f": m["ml2_flag"], "hit": m["ml2_flag"] * m["y"], "y": m["y"]}).groupby(by)
    out["ml2_rows"] = g.size()
    out["ml2_events"] = g["y"].sum()
    out["ml2_alerts"] = g["f"].sum()
    out["ml2_hits"] = g["hit"].sum()
    return out.reset_index()


def by_month(pred: pd.DataFrame, names: list[str]) -> pd.DataFrame:
    t = at_pooled_cut(pred, names, "label_month")
    for n in names:
        t[f"{n}_recall"] = t[f"{n}_hits"] / t["events"]
        t[f"{n}_ap"] = [metrics.average_precision(g["y"], g[n]) for _, g in pred.groupby("label_month")]
    t["ml2_recall"] = t["ml2_hits"] / t["ml2_events"]
    t["ml2_alert_rate"] = t["ml2_alerts"] / t["ml2_rows"]
    t.insert(0, "month", t["label_month"].map(MONTHS))
    return t.drop(columns="label_month")


def round_budget(pred: pd.DataFrame, names: list[str], rate: float = ALERT_RATE) -> pd.DataFrame:
    """B14: hits in each scored round when every forecast flags the top `rate` share of that round's
    rows. FEWS NET's projection is ranked by its projected phase (B11); ties split pro rata."""
    if pred["ml2_phase"].isna().any():
        sys.exit("FEWS NET's projection is missing for some scored rows")
    t = None
    for n, score in [*((n, n) for n in names), ("ml2", "ml2_phase")]:
        h = metrics.hits_per_round(pred["y"], pred[score], pred["label_round"], rate)
        if t is None:
            t = h[["round", "rows", "events", "flags"]].rename(columns={"round": "label_round"})
        t[f"{n}_hits"] = h["hits"].to_numpy()
    return t


def round_budget_stat(names: list[str]):
    """Recall and precision over the rounds of a round_budget table. The bootstrap draws its rows,
    one per round, so a round drawn twice counts twice."""

    def stat(t: pd.DataFrame) -> dict[str, float]:
        events, flags = float(t["events"].sum()), float(t["flags"].sum())
        out = {"rounds": float(len(t)), "rows": float(t["rows"].sum()), "events": events, "flags": flags}
        for n in ["ml2", *names]:
            out[f"{n}|recall"] = t[f"{n}_hits"].sum() / events
            out[f"{n}|precision"] = t[f"{n}_hits"].sum() / flags
        for n in names:
            out[f"{n}|recall_minus_ml2"] = out[f"{n}|recall"] - out["ml2|recall"]
        return out

    return stat


def keep_rule(pred: pd.DataFrame) -> pd.DataFrame:
    """B15's rule, applied once: keep the seasonal forecast only if the history model's PR-AUC does
    not fall (compared unrounded) and its October recall at the pooled 19.4% cut rises."""
    ap = {n: metrics.average_precision(pred["y"], pred[n]) for n in (NMME_BASE, NMME_MODEL)}
    october = by_month(pred, [NMME_BASE, NMME_MODEL]).set_index("month").loc["October"]
    rec = {n: float(october[f"{n}_recall"]) for n in (NMME_BASE, NMME_MODEL)}
    rows = [
        {
            "test": "PR-AUC on the 12 development rounds, not lower",
            NMME_BASE: ap[NMME_BASE],
            NMME_MODEL: ap[NMME_MODEL],
            "passed": ap[NMME_MODEL] >= ap[NMME_BASE],
        },
        {
            "test": "October recall at the pooled 19.4% cut, higher",
            NMME_BASE: rec[NMME_BASE],
            NMME_MODEL: rec[NMME_MODEL],
            "passed": rec[NMME_MODEL] > rec[NMME_BASE],
        },
    ]
    rows.append({"test": "keep the input: both pass", "passed": all(r["passed"] for r in rows)})
    return pd.DataFrame(rows, columns=["test", NMME_BASE, NMME_MODEL, "passed"])


def leave_state_out(
    pred: pd.DataFrame, loso: pd.DataFrame, names: list[str]
) -> tuple[pd.DataFrame, pd.DataFrame]:
    m = pred.merge(
        loso[["label_round", "county_code", *names]],
        on=["label_round", "county_code"],
        suffixes=("", "_loso"),
    )
    assert len(m) == len(pred) == len(loso)
    overall = []
    for n in names:
        for kind, col in [("time split", n), ("leave one state out", f"{n}_loso")]:
            a = metrics.at_alert_rate(m["y"], m[col], ALERT_RATE)
            overall.append(
                {
                    "model": NAMES[n],
                    "validation": kind,
                    "average_precision": metrics.average_precision(m["y"], m[col]),
                    "recall": a["recall"],
                    "precision": a["precision"],
                }
            )
    cols = [c for n in names for c in (n, f"{n}_loso")]
    t = at_pooled_cut(m.rename(columns={}), cols, "state_group")
    states = t[["state_group", "rows", "events"]].copy()
    for n in names:
        states[f"{n}_recall_time"] = t[f"{n}_hits"] / t["events"]
        states[f"{n}_recall_loso"] = t[f"{n}_loso_hits"] / t["events"]
    states.insert(1, "state", states["state_group"].map(STATE_NAMES))
    return pd.DataFrame(overall), states.drop(columns="state_group")


def reliability(pred: pd.DataFrame, names: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    bins, cal = [], []
    for n in names:
        bins.append(metrics.reliability(pred["y"], pred[n]).assign(model=n))
        cal.append({"model": n, **metrics.calibration(pred["y"], pred[n])})
    return pd.concat(bins, ignore_index=True), pd.DataFrame(cal)


def coefficients(dev: pd.DataFrame, coefs: list[pd.Series]) -> pd.DataFrame:
    """Coefficients per standard deviation, fitted on every development row, and how often each
    has the same sign across the expanding windows."""
    windows = pd.DataFrame(coefs)
    rows = []
    for n in LR_MODELS:
        full = models.make(n).fit(dev, dev["y"]).coefficients()
        w = windows[windows.index.str.startswith(f"{n}|")][full.index]
        same = (np.sign(w) == np.sign(full)).mean()
        rows.append(
            pd.DataFrame(
                {
                    "model": n,
                    "feature": full.index,
                    "coefficient": full.to_numpy(),
                    "same_sign_share": same.to_numpy(),
                }
            )
        )
    return pd.concat(rows, ignore_index=True)


# --- figures ---------------------------------------------------------------------------------------

INK, INK2, GRID, SURFACE = "#191919", "#666666", "#e6e6e6", "#ffffff"
# Colour follows the inputs (categorical slots 1-3); each panel is one model form.
SERIES = {"seasonal": "#00b894", "core": "#f47230", "history": "#257de0"}
SERIES_LABELS = {
    "seasonal": "Seasonal transition rate (phase and month only)",
    "core": "Core inputs",
    "history": "Core + FEWS NET history",
}
FORMS = [("lr", "Logistic regression"), ("gb", "Gradient boosting")]


def _panel_models(prefix: str) -> list[tuple[str, str]]:
    """(series, model) in one panel: the seasonal baseline and one model form's two input sets."""
    return [("seasonal", "seasonal"), ("core", f"{prefix}_core"), ("history", f"{prefix}_history")]


def _style(ax) -> None:
    ax.set_facecolor(SURFACE)
    for side in ["top", "right"]:
        ax.spines[side].set_visible(False)
    for side in ["left", "bottom"]:
        ax.spines[side].set_color("#bdbdbd")
        ax.spines[side].set_linewidth(0.8)
    ax.tick_params(colors=INK2, labelsize=8.5, length=3, width=0.6)
    ax.grid(True, color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)


def _legend(fig, extra: list | None = None, y: float = 0.915) -> None:
    from matplotlib.lines import Line2D

    handles = [Line2D([], [], color=SERIES[k], linewidth=2.0) for k in SERIES]
    labels = [SERIES_LABELS[k] for k in SERIES]
    for handle, label in extra or []:
        handles.append(handle)
        labels.append(label)
    fig.legend(
        handles,
        labels,
        loc="upper left",
        bbox_to_anchor=(0.01, y),
        ncol=len(handles),
        frameon=False,
        fontsize=8,
        labelcolor=INK,
        handlelength=1.8,
        columnspacing=1.6,
    )


def figures(pred: pd.DataFrame, rel: pd.DataFrame) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    FIG.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.size": 9, "svg.hashsalt": "ssd-ews", "path.simplify": False})
    pct = matplotlib.ticker.PercentFormatter(1, decimals=0)

    # Precision-recall on the rows where FEWS NET made a projection, with FEWS NET's point.
    d = pred[pred["ml2_flag"].notna()]
    rate = d["y"].mean()
    k = int(d["ml2_flag"].sum())
    hits = float(d["y"] @ d["ml2_flag"])
    mr, mp = hits / d["y"].sum(), hits / k
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 5.1), dpi=150, sharey=True)
    fig.patch.set_facecolor(SURFACE)
    for ax, (prefix, form) in zip(axes, FORMS, strict=True):
        _style(ax)
        ax.axhline(rate, color="#9e9e9e", linewidth=0.8)
        ax.text(
            0.99, rate - 0.03, f"no skill: the event rate, {rate:.0%}", color=INK2, fontsize=8, ha="right"
        )
        for key, n in _panel_models(prefix):
            # Recall and precision for every number of flags, ties split as in the metrics, so the
            # curve passes through the dot.
            pts = [metrics.at_k(d["y"], d[n], j) for j in range(1, len(d) + 1)]
            ax.plot(
                [q["recall"] for q in pts],
                [q["precision"] for q in pts],
                color=SERIES[key],
                linewidth=1.6,
                solid_joinstyle="round",
            )
            a = metrics.at_k(d["y"], d[n], k)
            ax.plot(
                a["recall"],
                a["precision"],
                "o",
                color=SERIES[key],
                markersize=6.5,
                markeredgecolor=SURFACE,
                markeredgewidth=1.2,
                zorder=4,
            )
            ax.annotate(
                f"{a['recall']:.0%}",
                (a["recall"], a["precision"]),
                xytext=(0, 7),
                textcoords="offset points",
                fontsize=8,
                color=INK,
                ha="center",
            )
        ax.plot(mr, mp, "D", color=INK, markersize=7, markeredgecolor=SURFACE, markeredgewidth=1.2, zorder=5)
        ax.annotate(
            f"FEWS NET: {mr:.0%}",
            (mr, mp),
            xytext=(14, 16),
            textcoords="offset points",
            fontsize=8,
            color=INK,
            arrowprops={"arrowstyle": "-", "color": INK2, "linewidth": 0.7, "shrinkB": 4},
        )
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 0.6)
        ax.xaxis.set_major_formatter(pct)
        ax.yaxis.set_major_formatter(pct)
        ax.set_xlabel("Recall: share of entries into phase 4+ that were flagged", color=INK, fontsize=9)
        ax.set_title(form, loc="left", fontsize=9.5, color=INK, fontweight="bold")
    axes[0].set_ylabel("Precision: share of flags that were right", color=INK, fontsize=9)
    fig.suptitle(
        "Entry into Emergency (phase 4+) at the next FEWS NET round\n"
        f"Development rounds Feb 2019 to Oct 2022, {len(d):,} at-risk county-rounds. Dots: flagging as "
        f"many counties as FEWS NET did ({k / len(d):.0%}); labels give recall",
        x=0.01,
        y=0.985,
        ha="left",
        fontsize=9.5,
        color=INK,
    )
    diamond = Line2D([], [], marker="D", color=INK, linestyle="none", markersize=6)
    _legend(fig, [(diamond, "FEWS NET's own projection")])
    fig.subplots_adjust(left=0.07, right=0.985, bottom=0.115, top=0.8, wspace=0.09)
    fig.savefig(FIG / "dev_precision_recall.png", facecolor=SURFACE, metadata={"Software": None})
    plt.close(fig)

    # Reliability: mean forecast against observed share, five equal-size bins.
    top = float(max(rel["mean_predicted"].max(), rel["observed"].max())) * 1.1
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 5.0), dpi=150, sharey=True)
    fig.patch.set_facecolor(SURFACE)
    for ax, (prefix, form) in zip(axes, FORMS, strict=True):
        _style(ax)
        ax.plot([0, top], [0, top], color="#9e9e9e", linewidth=0.8)
        ax.text(top * 0.97, top * 0.91, "perfect calibration", color=INK2, fontsize=8, ha="right")
        for key, n in _panel_models(prefix):
            b = rel[rel["model"] == n]
            ax.plot(
                b["mean_predicted"],
                b["observed"],
                "-o",
                color=SERIES[key],
                linewidth=1.6,
                markersize=5.5,
                markeredgecolor=SURFACE,
                markeredgewidth=1.0,
            )
        ax.set_xlim(0, top)
        ax.set_ylim(0, top)
        ax.xaxis.set_major_formatter(pct)
        ax.yaxis.set_major_formatter(pct)
        ax.set_xlabel("Mean forecast probability in the bin", color=INK, fontsize=9)
        ax.set_title(form, loc="left", fontsize=9.5, color=INK, fontweight="bold")
    axes[0].set_ylabel("Share that entered phase 4+", color=INK, fontsize=9)
    fig.suptitle(
        "Calibration, development rounds Feb 2019 to Oct 2022\nfive bins of equal size",
        x=0.01,
        y=0.985,
        ha="left",
        fontsize=9.5,
        color=INK,
    )
    _legend(fig)
    fig.subplots_adjust(left=0.07, right=0.985, bottom=0.115, top=0.8, wspace=0.09)
    fig.savefig(FIG / "dev_reliability.png", facecolor=SURFACE, metadata={"Software": None})
    plt.close(fig)


# --- results page ----------------------------------------------------------------------------------

FEATURES = {
    "phase_t": "Phase at the forecast round",
    "month_feb": "Label round in February",
    "month_jun": "Label round in June",
    "rain_season_pct": "Latest main-season rainfall, % of normal",
    "ndvi_anom_3m": "NDVI anomaly, last 3 months",
    "log_deaths_6m": "Conflict deaths, last 6 months (log 1 + x)",
    "sorghum_logchg_3m": "Sorghum price change, last 3 months (log)",
    "assistance_t": '"!" assistance mark at the forecast round',
    "p4_rounds_last6": "Rounds in phase 4+ among the last six",
    "neigh_p4_share_t": "Share of neighbouring counties in phase 4+",
    "nmme_rain_anom_jun_sep": "Seasonal forecast: June-September rain anomaly (June round only)",
}


def _pct(v: float) -> str:
    return "" if pd.isna(v) else f"{100 * v:.1f}%"


def _pts(v: float) -> str:
    return "" if pd.isna(v) else f"{100 * v:+.1f}"


def _num(v: float) -> str:
    return "" if pd.isna(v) else f"{v:.3f}"


def _dif(v: float) -> str:
    return "" if pd.isna(v) else f"{v:+.3f}"


def _ci(t: pd.DataFrame, model: str, metric: str, fmt) -> str:
    r = t[(t["model"].fillna("") == model) & (t["metric"] == metric)].iloc[0]
    if metric == "brier_skill" and model == "month_rate":
        return "0 (reference)"
    return f"{fmt(r['estimate'])} ({fmt(r['low'])} to {fmt(r['high'])})"


def _val(t: pd.DataFrame, model: str, metric: str) -> float:
    return float(t[(t["model"].fillna("") == model) & (t["metric"] == metric)].iloc[0]["estimate"])


def _table(header: list[str], rows: list[list[str]]) -> str:
    sep = "| " + " | ".join(":-" if i == 0 else "-:" for i in range(len(header))) + " |"
    return "\n".join(["| " + " | ".join(header) + " |", sep, *("| " + " | ".join(r) + " |" for r in rows)])


def outlook_timing(pred: pd.DataFrame) -> dict[str, list[str]]:
    """Sort the scored forecast rounds by whether FEWS NET's Outlook for that round was out by the
    issue date: 'on_time', 'late' or 'undated' (no publication date found)."""
    lags = pd.read_csv(OUT / "fewsnet_publication_lags.csv", dtype=str).set_index("round")
    status = lags["out_by_issue"].map({"True": "on_time", "False": "late"}).fillna("undated")
    rounds = sorted(pred["forecast_round"].unique())
    missing = sorted(set(rounds) - set(status.index))
    if missing:
        sys.exit(f"no publication check for forecast rounds {', '.join(missing)}")
    return {k: [r for r in rounds if status[r] == k] for k in ["on_time", "late", "undated"]}


def _list(rounds: list[str]) -> str:
    if len(rounds) < 2:
        return rounds[0] if rounds else "none"
    return ", ".join(rounds[:-1]) + " and " + rounds[-1]


def write_page(dest: Path, pred: pd.DataFrame) -> None:
    s = pd.read_csv(OUT / "dev_scores.csv")
    v = pd.read_csv(OUT / "dev_vs_fewsnet.csv")
    mo = pd.read_csv(OUT / "dev_by_month.csv")
    rd = pd.read_csv(OUT / "dev_by_round.csv", dtype={"label_round": str})
    lo = pd.read_csv(OUT / "dev_leave_state_out.csv")
    ls = pd.read_csv(OUT / "dev_leave_state_out_by_state.csv")
    cal = pd.read_csv(OUT / "dev_calibration.csv")
    rel = pd.read_csv(OUT / "dev_reliability.csv")
    co = pd.read_csv(OUT / "dev_coefficients.csv")
    se = pd.read_csv(OUT / "dev_sensitivity.csv")
    s4 = pd.read_csv(OUT / "dev_scores_p4plus.csv")
    v4 = pd.read_csv(OUT / "dev_vs_fewsnet_p4plus.csv")
    rb = pd.read_csv(OUT / "dev_round_budget.csv")
    kr = pd.read_csv(OUT / "dev_nmme_keep_rule.csv")
    ny = pd.read_csv(OUT / "nmme_by_year.csv")
    nc = pd.read_csv(OUT / "check_nmme_grib_vs_netcdf.csv")
    names = ENTERED[1:]

    rows, events = int(_val(s, "", "rows")), int(_val(s, "", "events"))
    main = _table(
        [
            "Model",
            "PR-AUC",
            "Recall, 19.4% flagged",
            "Precision, 19.4% flagged",
            "Brier score",
            "Brier skill",
        ],
        [
            [
                NAMES[n],
                _ci(s, n, "average_precision", _num),
                _ci(s, n, "recall", _pct),
                _pct(_val(s, n, "precision")),
                _num(_val(s, n, "brier")),
                _ci(s, n, "brier_skill", _num),
            ]
            for n in ENTERED
        ],
    )
    k = int(_val(v, "ml2", "alerts"))
    vs_ap = _table(
        ["Model", "PR-AUC", "Difference from FEWS NET"],
        [[NAMES[n], _ci(v, n, "average_precision", _num), _ci(v, n, "ap_minus_ml2", _dif)] for n in names]
        + [[NAMES["ml2"], _ci(v, "ml2", "average_precision", _num), ""]],
    )
    vs = _table(
        [
            "Model",
            "Recall, as many flags as FEWS NET",
            "Difference from FEWS NET, points",
            "Precision",
            "Recall, 19.4% flagged",
        ],
        [
            [
                NAMES[n],
                _ci(v, n, "recall", _pct),
                _ci(v, n, "recall_minus_ml2", _pts),
                _pct(_val(v, n, "precision")),
                _pct(_val(v, n, "recall_at_fixed_rate")),
            ]
            for n in names
        ]
        + [[NAMES["ml2"], _ci(v, "ml2", "recall", _pct), "", _pct(_val(v, "ml2", "precision")), ""]],
    )
    month = _table(
        ["Label month", "Rows", "Entries", *[NAMES[n] for n in FOCUS], "FEWS NET", "FEWS NET flags"],
        [
            [
                r["month"],
                str(int(r["rows"])),
                f"{int(r['events'])} ({_pct(r['events'] / r['rows'])})",
                *[f"{_pct(r[f'{n}_recall'])} ({r[f'{n}_alerts']:.0f} flags)" for n in FOCUS],
                _pct(r["ml2_recall"]),
                f"{r['ml2_alerts']:.0f} ({_pct(r['ml2_alert_rate'])})",
            ]
            for _, r in mo.iterrows()
        ],
    )
    by_round = _table(
        [
            "Label round",
            "Rows",
            "Entries",
            *[h for n in FOCUS for h in (f"{SHORT[n]}: flags", "hits")],
            "FEWS NET: flags",
            "hits",
        ],
        [
            [
                r["label_round"],
                str(int(r["rows"])),
                str(int(r["events"])),
                *[f"{r[f'{n}_{c}']:.0f}" for n in FOCUS for c in ("alerts", "hits")],
                f"{r['ml2_alerts']:.0f}",
                f"{r['ml2_hits']:.0f}",
            ]
            for _, r in rd.iterrows()
        ],
    )
    loso = _table(
        ["Model", "Validation", "PR-AUC", "Recall, 19.4% flagged", "Precision"],
        [
            [
                r["model"],
                r["validation"],
                _num(r["average_precision"]),
                _pct(r["recall"]),
                _pct(r["precision"]),
            ]
            for _, r in lo.iterrows()
        ],
    )
    loso_states = _table(
        [
            "State",
            "Rows",
            "Entries",
            *[h for n in FOCUS for h in (f"{SHORT[n]}: time split", "left out")],
        ],
        [
            [
                r["state"],
                str(int(r["rows"])),
                str(int(r["events"])),
                *[_pct(r[f"{n}_recall_{c}"]) for n in FOCUS for c in ("time", "loso")],
            ]
            for _, r in ls.iterrows()
        ],
    )
    calib = _table(
        [
            "Model",
            "Calibration intercept",
            "Calibration slope",
            *[f"Bin {i}: forecast / observed" for i in range(1, 6)],
        ],
        [
            [
                NAMES[r["model"]],
                f"{r['calibration_intercept']:+.2f}",
                f"{r['calibration_slope']:.2f}",
                *[
                    f"{_pct(b['mean_predicted'])} / {_pct(b['observed'])}"
                    for _, b in rel[rel["model"] == r["model"]].sort_values("bin").iterrows()
                ],
            ]
            for _, r in cal.iterrows()
        ],
    )
    coef_rows = []
    for f, label in FEATURES.items():
        cells = [label]
        for n in LR_MODELS:
            c = co[(co["model"] == n) & (co["feature"] == f)]
            cells += (
                ["", ""]
                if c.empty
                else [f"{c['coefficient'].iat[0]:+.2f}", _pct(c["same_sign_share"].iat[0])]
            )
        coef_rows.append(cells)
    coefs = _table(
        [
            "Input",
            "LR core",
            "same sign",
            "LR + history",
            "same sign",
            "LR + history + forecast",
            "same sign",
        ],
        coef_rows,
    )
    budget = _table(
        ["Model", "Recall", "Precision", "Difference from FEWS NET, points"],
        [
            [
                NAMES[n],
                _ci(rb, n, "recall", _pct),
                _pct(_val(rb, n, "precision")),
                _ci(rb, n, "recall_minus_ml2", _pts),
            ]
            for n in ENTERED
        ]
        + [
            [
                NAMES["ml2"] + ", ranked by projected phase",
                _ci(rb, "ml2", "recall", _pct),
                _pct(_val(rb, "ml2", "precision")),
                "",
            ]
        ],
    )
    kept = bool(kr["passed"].iloc[-1])
    rule = _table(
        ["Test", SHORT[NMME_BASE], "+ seasonal forecast", "Passed"],
        [
            [
                r["test"],
                "" if pd.isna(r[NMME_BASE]) else (_num if "PR-AUC" in r["test"] else _pct)(r[NMME_BASE]),
                "" if pd.isna(r[NMME_MODEL]) else (_num if "PR-AUC" in r["test"] else _pct)(r[NMME_MODEL]),
                "yes" if r["passed"] else "no",
            ]
            for _, r in kr.iterrows()
        ],
    )
    nmme_years = _table(
        ["May forecast", "Read from", "County mean, mm a day", "Lowest county", "Highest county"],
        [
            [
                str(int(r["year"])),
                r["format"],
                f"{r['mean_mm_day']:+.2f}",
                f"{r['min_mm_day']:+.2f}",
                f"{r['max_mm_day']:+.2f}",
            ]
            for _, r in ny.iterrows()
        ],
    )
    formats = "; ".join(
        f"{int(r['year'])}: GRIB {r['mean_grib']:+.2f} against NetCDF {r['mean_netcdf']:+.2f} mm a day on "
        f"average, correlation {r['correlation']:.2f} across counties"
        for _, r in nc.iterrows()
    )

    def timing_table(check: str) -> str:
        t, vs = se[se["check"] == check], se[se["check"] == f"{check}, vs FEWS NET"]
        return _table(
            [
                "Model",
                "PR-AUC",
                "Recall, 19.4% flagged",
                "Recall, as many flags as FEWS NET",
                "Difference from FEWS NET, points",
            ],
            [
                [
                    NAMES[n],
                    _ci(t, n, "average_precision", _num),
                    _ci(t, n, "recall", _pct),
                    _pct(_val(vs, n, "recall")),
                    _ci(vs, n, "recall_minus_ml2", _pts),
                ]
                for n in names
            ]
            + [[NAMES["ml2"], "", "", _ci(vs, "ml2", "recall", _pct), ""]],
        )

    late = se[se["check"] == LATE_OUT]
    on_time = se[se["check"] == ON_TIME_ONLY]
    flood = se[se["check"].str.startswith("flooding")]
    flood_t = _table(
        ["Model", "PR-AUC", "Recall, 19.4% flagged", "Brier skill"],
        [
            [
                NAMES[n],
                _ci(flood, n, "average_precision", _num),
                _ci(flood, n, "recall", _pct),
                _ci(flood, n, "brier_skill", _num),
            ]
            for n in ["lr_core", "lr_flood"]
        ],
    )
    p4 = _table(
        [
            "Model",
            "PR-AUC",
            "PR-AUC difference from FEWS NET",
            "Brier score",
            "Brier skill",
            "Recall, as many flags as FEWS NET",
            "Difference from FEWS NET, points",
        ],
        [
            [
                NAMES[n],
                _ci(s4, n, "average_precision", _num),
                "" if n == "month_rate" else _ci(v4, n, "ap_minus_ml2", _dif),
                _num(_val(s4, n, "brier")),
                _ci(s4, n, "brier_skill", _num),
                "" if n == "month_rate" else _ci(v4, n, "recall", _pct),
                "" if n == "month_rate" else _ci(v4, n, "recall_minus_ml2", _pts),
            ]
            for n in P4PLUS
        ]
        + [
            [
                NAMES["ml2"],
                _ci(v4, "ml2", "average_precision", _num),
                "",
                "",
                "",
                _ci(v4, "ml2", "recall", _pct),
                "",
            ]
        ],
    )
    timing = outlook_timing(pred)
    n_scored = sum(len(v) for v in timing.values())
    parts = [
        "# Development results",
        "",
        "Generated by `scripts/run_development.py` from the CSV files in `outputs/`; do not edit by hand.",
        "The decisions behind every choice here are in [decisions.md](decisions.md).",
        "",
        "**What was scored.** The 12 development label rounds from February 2019 to October 2022, each by",
        "models trained on the label rounds from February 2016 up to its forecast round (expanding window).",
        "The models are naive baselines, two logistic regressions and two small gradient-boosted tree",
        "models with the same inputs, whose settings were fixed before their first run (B13). A third",
        "logistic regression adds a seasonal rainfall forecast, fixed before its first run together with",
        "a rule for keeping it (B15).",
        "The test rounds, February 2023 to October 2024, have not been scored. Intervals in parentheses are",
        "90% bootstrap intervals over rounds (2,000 resamples). PR-AUC is average precision; a model with",
        "no skill scores the event rate. Brier skill is against the training base rate by label month.",
        "",
        "## Entry into phase 4+ at the next round",
        "",
        f"{rows:,} county-rounds in phase 1-3 at the forecast round, of which {events} entered phase 4+",
        f"at the next round ({_pct(events / rows)}, the no-skill PR-AUC).",
        "",
        main,
        "",
        "![Precision against recall for logistic regression and gradient boosting, each with the seasonal "
        "baseline and FEWS NET's own projection as one point]"
        "(../outputs/figures/dev_precision_recall.png)",
        "",
        "## Against FEWS NET's own projection",
        "",
        "FEWS NET's medium-term projection made at the forecast round exists for "
        f"{int(_val(v, '', 'rows')):,} of these rows.",
        f"It flagged {k} of them ({_pct(_val(v, 'ml2', 'alert_rate'))}) as phase 4+ at the next round.",
        f"Each model here flags its {k} highest-risk rows.",
        "",
        vs,
        "",
        "On PR-AUC, FEWS NET's projected phase is its score: counties projected in phase 4+ come first,",
        "then phase 3, then the rest, and a tie counts as one step. That credits it only for the order",
        "between phases, so the comparison at the same number of flags above is the fairer one.",
        "",
        vs_ap,
        "",
        "## The same alert budget in every round",
        "",
        "A secondary comparison, added after the gradient-boosting results (B14). In every scored round,",
        "each forecast flags the top 19.4% of that round's at-risk counties "
        f"({int(_val(rb, '', 'flags'))} flags over the {int(_val(rb, '', 'rounds'))} rounds). FEWS NET's",
        "projection is ranked by its projected phase, and a tie at the cut is split pro rata. The pooled",
        "comparison above stays primary.",
        "",
        budget,
        "",
        "## Seasonal rainfall forecast",
        "",
        "One input, fixed before its first run together with a rule for keeping it (B15): NOAA NMME's",
        "May forecast of June-September rainfall (the multi-model mean anomaly, in mm a day), averaged",
        "over each county. Only the forecast made at the June round uses it; that forecast predicts the",
        "October round. It is added to the logistic regression with FEWS NET history, and nothing else",
        "changes.",
        "",
        rule,
        "",
        "**Kept.** Both tests pass, so the input stays in the model."
        if kept
        else "**Not kept: a negative result.** The model with the forecast is reported in the tables here, "
        "but the input is not used.",
        "",
        nmme_years,
        "",
        "CPC published the forecast as GRIB until 2019 and as NetCDF from 2018. Where both exist, the",
        f"NetCDF values are used. {formats}.",
        "",
        "## By season",
        "",
        "Flags as in the main table (each model's top 19.4% of all scored rows); recall within each",
        "label month, for the two history models.",
        "",
        month,
        "",
        "## By round",
        "",
        by_round,
        "",
        "## Leave one state out",
        "",
        "Each state (Abyei with Warrap) is scored by models trained without any of its rows. Recall by state",
        "uses each model's top 19.4% of all scored rows; the table by state shows the two history models.",
        "",
        loso,
        "",
        loso_states,
        "",
        "## Calibration",
        "",
        "Calibration intercept: 0 if the forecasts are right on average, above 0 if too low. Slope: 1 if",
        "their spread is right, below 1 if too extreme. Bins: five of equal size, by forecast.",
        "",
        calib,
        "",
        "![Mean forecast against observed share in five bins, for logistic regression and gradient "
        "boosting]"
        "(../outputs/figures/dev_reliability.png)",
        "",
        "## Sensitivity checks",
        "",
        "**When FEWS NET's Outlooks came out.** A forecast needs the Outlook for its forecast round by",
        "the issue date, the end of the month after the round (decision B1). Of the "
        f"{n_scored} scored forecast rounds,",
        f"{len(timing['on_time'])} Outlooks are known to have been out by then, {len(timing['late'])} were "
        f"late ({_list(timing['late'])})",
        f"and {len(timing['undated'])} have no publication date ({_list(timing['undated'])}).",
        "",
        f"Late rounds dropped ({int(_val(late, '', 'rows')):,} rows and "
        f"{int(_val(late, '', 'events'))} entries left):",
        "",
        timing_table(LATE_OUT),
        "",
        f"Only the rounds known to be on time ({int(_val(on_time, '', 'rows')):,} rows and "
        f"{int(_val(on_time, '', 'events'))} entries):",
        "",
        timing_table(ON_TIME_ONLY),
        "",
        "**Flooding.** The flood data start in 2019, so both models here are trained on label rounds",
        "from February 2020 and scored on February 2021 to October 2022 "
        f"({int(_val(flood, '', 'rows')):,} rows, {int(_val(flood, '', 'events'))} entries).",
        "",
        flood_t,
        "",
        "## Logistic regression coefficients",
        "",
        "Fitted on every development row (February 2016 to October 2022), per standard deviation of each",
        'input, on the log-odds scale. "Same sign" is the share of the 12 expanding windows whose',
        "coefficient has the same sign.",
        "",
        coefs,
        "",
        "## Secondary target: phase 4+ at the next round",
        "",
        f"Every county classified at both rounds: {int(_val(s4, '', 'rows')):,} rows, "
        f"{int(_val(s4, '', 'events'))} in phase 4+ at the next round ({_pct(_val(s4, '', 'event_rate'))}).",
        f"FEWS NET flagged {int(_val(v4, 'ml2', 'alerts'))} ({_pct(_val(v4, 'ml2', 'alert_rate'))}).",
        "",
        p4,
        "",
    ]
    dest.write_text("\n".join(parts), encoding="utf-8", newline="\n")


# --- main ------------------------------------------------------------------------------------------


def write(df: pd.DataFrame, name: str) -> None:
    df.to_csv(OUT / name, index=False, lineterminator="\n", float_format="%.6f")
    print(f"  wrote outputs/{name} ({len(df)} rows)", flush=True)


def report() -> None:
    """Draw the figures and the page from the saved predictions and tables. A full run and
    --report-only both come through here, so they give the same files."""
    pred = pd.read_csv(
        INTERIM / "dev_predictions_entered_p4.csv",
        dtype={"label_round": str, "forecast_round": str},
    )
    figures(pred, pd.read_csv(OUT / "dev_reliability.csv"))
    print("  wrote outputs/figures/dev_precision_recall.png, dev_reliability.png", flush=True)
    write_page(ROOT / "docs" / "development_results.md", pred)
    print("  wrote docs/development_results.md", flush=True)


def main() -> int:
    if "--report-only" in sys.argv[1:]:
        report()  # without refitting
        return 0
    panel, feats, ml2 = load()
    dev = dataset.development(dataset.rows(panel, feats, ml2, "entered_p4"))
    dev4 = dataset.development(dataset.rows(panel, feats, ml2, "p4plus"))
    rounds = sorted(r for r in dev["label_round"].unique() if r >= dataset.VALID_FIRST)
    print(
        f"entered_p4: {len(dev)} development rows, {int(dev['y'].sum())} entries; "
        f"scoring {len(rounds)} rounds, {rounds[0]} to {rounds[-1]}",
        flush=True,
    )

    coefs: list[pd.Series] = []
    pred = predict(dev, rounds, ENTERED, coefs)
    # Full precision, so the figures drawn from this file match the tables computed in memory.
    pred.to_csv(INTERIM / "dev_predictions_entered_p4.csv", index=False, lineterminator="\n")
    names = ENTERED[1:]
    write(long_form(metrics.bootstrap_rounds(pred, score_stat(ENTERED), n=N_BOOT)), "dev_scores.csv")
    write(long_form(metrics.bootstrap_rounds(pred, ml2_stat(names), n=N_BOOT)), "dev_vs_fewsnet.csv")
    budget = round_budget(pred, ENTERED)
    write(budget, "dev_round_budget_by_round.csv")
    write(
        long_form(metrics.bootstrap_rounds(budget, round_budget_stat(ENTERED), n=N_BOOT)),
        "dev_round_budget.csv",
    )
    write(keep_rule(pred), "dev_nmme_keep_rule.csv")
    write(by_month(pred, names), "dev_by_month.csv")
    rounds_t = at_pooled_cut(pred, names, "label_round")
    write(rounds_t, "dev_by_round.csv")

    print("leave one state out:", flush=True)
    loso = predict_loso(dev, rounds, LOSO)
    overall, states = leave_state_out(pred, loso, LOSO)
    write(overall, "dev_leave_state_out.csv")
    write(states, "dev_leave_state_out_by_state.csv")

    rel, cal = reliability(pred, names)
    write(rel, "dev_reliability.csv")
    write(cal, "dev_calibration.csv")
    write(coefficients(dev, coefs), "dev_coefficients.csv")

    print("sensitivity checks:", flush=True)
    timing = outlook_timing(pred)
    subsets = {
        LATE_OUT: pred[~pred["forecast_round"].isin(timing["late"])],
        ON_TIME_ONLY: pred[pred["forecast_round"].isin(timing["on_time"])],
    }
    sens = []
    for check, part in subsets.items():
        sens.append(
            long_form(metrics.bootstrap_rounds(part, score_stat(ENTERED), n=N_BOOT)).assign(check=check)
        )
        sens.append(
            long_form(metrics.bootstrap_rounds(part, ml2_stat(names), n=N_BOOT)).assign(
                check=f"{check}, vs FEWS NET"
            )
        )
    fl = dev[dev["label_round"] >= FLOOD_FIRST_LABEL].reset_index(drop=True)
    if fl["flood_new_pct_6m_max"].isna().any():
        sys.exit("flood feature missing in the 2019+ rows")
    fl_rounds = [r for r in rounds if r >= FLOOD_FIRST_SCORED]
    pf = predict(fl, fl_rounds, ["month_rate", "lr_core", "lr_flood"])
    sens.append(
        long_form(
            metrics.bootstrap_rounds(pf, score_stat(["month_rate", "lr_core", "lr_flood"]), n=N_BOOT)
        ).assign(check=f"flooding, label rounds {FLOOD_FIRST_SCORED} to {rounds[-1]}")
    )
    write(pd.concat(sens, ignore_index=True), "dev_sensitivity.csv")
    print(
        f"  forecast rounds: late {', '.join(timing['late'])}; undated {', '.join(timing['undated'])}",
        flush=True,
    )

    print("secondary target, phase 4+ at the next round:", flush=True)
    pred4 = predict(dev4, rounds, P4PLUS)
    pred4.to_csv(INTERIM / "dev_predictions_p4plus.csv", index=False, lineterminator="\n")
    write(long_form(metrics.bootstrap_rounds(pred4, score_stat(P4PLUS), n=N_BOOT)), "dev_scores_p4plus.csv")
    write(
        long_form(metrics.bootstrap_rounds(pred4, ml2_stat(P4PLUS[1:]), n=N_BOOT)),
        "dev_vs_fewsnet_p4plus.csv",
    )

    report()
    return 0


if __name__ == "__main__":
    sys.exit(main())
