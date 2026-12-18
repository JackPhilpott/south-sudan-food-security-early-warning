"""Write docs/test_results.md and outputs/figures/test_precision_recall.png from the test outputs.

Reads what scripts/run_test.py wrote (outputs/test_*.csv, data/interim/test_predictions_*.csv) and
the development scores, for comparison. Presentation only: it fits and scores nothing, so it is not
part of the freeze (docs/decisions.md, B16).

Usage:  python scripts/report_test.py [--dry-run DIR]
"""

import math
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import run_development as dev  # noqa: E402
import run_test as test  # noqa: E402

from ssd_ews import metrics  # noqa: E402

FINAL, SECOND = test.FINAL, test.SECOND
NAMES = dev.NAMES
SHORT = {FINAL: "LR + history", SECOND: "LR core", "seasonal": "Seasonal rate", "ml2": "FEWS NET"}
FOCUS = [FINAL, SECOND]
_pct, _pts, _num, _dif = dev._pct, dev._pts, dev._num, dev._dif
_ci, _val, _table = dev._ci, dev._val, dev._table


def _round(r: str) -> str:
    return pd.Period(r, freq="M").strftime("%b %Y")


# --- figure ----------------------------------------------------------------------------------------


def figure(pred: pd.DataFrame, dest: Path) -> None:
    """Precision against recall on the test rows, each curve one forecast, FEWS NET as a point."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    plt.rcParams.update({"font.size": 9, "svg.hashsalt": "ssd-ews", "path.simplify": False})
    pct = matplotlib.ticker.PercentFormatter(1, decimals=0)
    d = pred[pred["ml2_flag"].notna()]
    rate = d["y"].mean()
    k = int(d["ml2_flag"].sum())
    hits = float(d["y"] @ d["ml2_flag"])
    mr, mp = hits / d["y"].sum(), hits / k
    first, last = _round(d["label_round"].min()), _round(d["label_round"].max())

    fig, ax = plt.subplots(figsize=(6.6, 5.3), dpi=150)
    fig.patch.set_facecolor(dev.SURFACE)
    dev._style(ax)
    ax.axhline(rate, color="#9e9e9e", linewidth=0.8)
    curves = {}
    for key, n in [("seasonal", "seasonal"), ("core", SECOND), ("history", FINAL)]:
        # Recall and precision for every number of flags, ties split as in the metrics.
        curves[key] = (n, [metrics.at_k(d["y"], d[n], j) for j in range(1, len(d) + 1)])
    # The axis stops a little above the highest precision reached from five flags on, so the curves
    # fill the plot; a spike at one or two flags may go off the top.
    top = max([mp, *(q["precision"] for _, pts in curves.values() for q in pts[4:])])
    top = min(1.0, math.ceil(top * 11.5) / 10)
    ax.text(
        0.99,
        rate - 0.035 * top,
        f"no skill: the event rate, {rate:.0%}",
        color=dev.INK2,
        fontsize=8,
        ha="right",
    )
    for key, (n, pts) in curves.items():
        ax.plot(
            [q["recall"] for q in pts],
            [q["precision"] for q in pts],
            color=dev.SERIES[key],
            linewidth=1.6,
            solid_joinstyle="round",
        )
        a = metrics.at_k(d["y"], d[n], k)
        ax.plot(
            a["recall"],
            a["precision"],
            "o",
            color=dev.SERIES[key],
            markersize=6.5,
            markeredgecolor=dev.SURFACE,
            markeredgewidth=1.2,
            zorder=4,
        )
        ax.annotate(
            f"{a['recall']:.0%}",
            (a["recall"], a["precision"]),
            xytext=(0, 7),
            textcoords="offset points",
            fontsize=8,
            color=dev.INK,
            ha="center",
        )
    ax.plot(
        mr, mp, "D", color=dev.INK, markersize=7, markeredgecolor=dev.SURFACE, markeredgewidth=1.2, zorder=5
    )
    ax.annotate(
        f"FEWS NET: {mr:.0%}",
        (mr, mp),
        xytext=(14, 16),
        textcoords="offset points",
        fontsize=8,
        color=dev.INK,
        arrowprops={"arrowstyle": "-", "color": dev.INK2, "linewidth": 0.7, "shrinkB": 4},
    )
    ax.set_xlim(0, 1)
    ax.set_ylim(0, top)
    ax.xaxis.set_major_formatter(pct)
    ax.yaxis.set_major_formatter(pct)
    ax.set_xlabel("Recall: share of entries into phase 4+ that were flagged", color=dev.INK, fontsize=9)
    ax.set_ylabel("Precision: share of flags that were right", color=dev.INK, fontsize=9)
    fig.suptitle(
        "Entry into Emergency (phase 4+) at the next FEWS NET round, logistic regression\n"
        f"Test rounds {first} to {last}, {len(d):,} at-risk county-rounds, scored once. Dots: flagging\n"
        f"as many counties as FEWS NET did ({k / len(d):.0%}); labels give recall",
        x=0.02,
        y=0.985,
        ha="left",
        fontsize=9.5,
        color=dev.INK,
    )
    diamond = Line2D([], [], marker="D", color=dev.INK, linestyle="none", markersize=6)
    handles = [Line2D([], [], color=dev.SERIES[s], linewidth=2.0) for s in dev.SERIES] + [diamond]
    labels = [dev.SERIES_LABELS[s] for s in dev.SERIES] + ["FEWS NET's own projection"]
    fig.legend(
        handles,
        labels,
        loc="upper left",
        bbox_to_anchor=(0.02, 0.86),
        ncol=2,
        frameon=False,
        fontsize=8,
        labelcolor=dev.INK,
        handlelength=1.8,
        columnspacing=1.6,
    )
    fig.subplots_adjust(left=0.11, right=0.97, bottom=0.1, top=0.74)
    dest.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(dest, facecolor=dev.SURFACE, metadata={"Software": None})
    plt.close(fig)


# --- page ------------------------------------------------------------------------------------------


def write_page(src: Path, dest: Path, fig_link: str, freeze_file: Path | None) -> None:
    def read(name: str, **kw) -> pd.DataFrame:
        return pd.read_csv(src / name, **kw)

    s, v, rb = read("test_scores.csv"), read("test_vs_fewsnet.csv"), read("test_round_budget.csv")
    mo, rd = read("test_by_month.csv"), read("test_by_round.csv", dtype={"label_round": str})
    cal, rel = read("test_calibration.csv"), read("test_reliability.csv")
    se, tm = read("test_sensitivity.csv"), read("test_timing.csv", dtype=str)
    s4, v4 = read("test_scores_p4plus.csv"), read("test_vs_fewsnet_p4plus.csv")
    oc = read("test_oct2025.csv")
    ia = read("test_ipc_agreement.csv", dtype={"label_round": str, "ipc_analysis": str})
    ic = read("test_ipc_check.csv")
    ds, dv = pd.read_csv(dev.OUT / "dev_scores.csv"), pd.read_csv(dev.OUT / "dev_vs_fewsnet.csv")
    drb = pd.read_csv(dev.OUT / "dev_round_budget.csv")
    models, compared = test.MODELS, test.COMPARED

    rounds = sorted(rd["label_round"])
    first, last = _round(rounds[0]), _round(rounds[-1])
    rows, events = int(_val(s, "", "rows")), int(_val(s, "", "events"))
    k = int(_val(v, "ml2", "alerts"))

    if freeze_file is not None and freeze_file.exists():
        fz = pd.read_csv(freeze_file, dtype=str).set_index("file")
        when, sha = fz["recorded"].iloc[0], fz["sha256"]
        freeze_text = [
            f"**Scored once, against a frozen design.** At {when.replace('T', ' ')}, before the test rounds",
            "were scored, `scripts/run_test.py --freeze` recorded the SHA-256 of the design documents, the",
            "code that builds the rows, fits the models and scores them, and the input tables:",
            f"{len(fz)} files in [`outputs/test_freeze.csv`](../outputs/test_freeze.csv). The scoring run",
            "checks every hash first and stops if any differs (D13, B16). The two design documents:",
            "",
            f"- [validation_design.md](validation_design.md): `{sha['docs/validation_design.md']}`",
            f"- [decisions.md](decisions.md): `{sha['docs/decisions.md']}`",
            "",
            "Each hash is over the file with LF line endings, as git stores it: `git show <commit>:<file> |",
            "sha256sum` gives it back.",
            "",
        ]
    else:
        freeze_text = ["**Dry run** on development rounds: no freeze, no test row.", ""]

    main = _table(
        [
            "Forecast",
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
            for n in models
        ],
    )
    vs = _table(
        [
            "Forecast",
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
            for n in compared
        ]
        + [[NAMES["ml2"], _ci(v, "ml2", "recall", _pct), "", _pct(_val(v, "ml2", "precision")), ""]],
    )
    vs_ap = _table(
        ["Forecast", "PR-AUC", "Difference from FEWS NET"],
        [[NAMES[n], _ci(v, n, "average_precision", _num), _ci(v, n, "ap_minus_ml2", _dif)] for n in compared]
        + [[NAMES["ml2"], _ci(v, "ml2", "average_precision", _num), ""]],
    )

    def side(label: str, frame_dev: pd.DataFrame, frame_test: pd.DataFrame, model: str, metric: str, fmt):
        return [label, _ci(frame_dev, model, metric, fmt), _ci(frame_test, model, metric, fmt)]

    both = _table(
        [
            "",
            "Development: 12 rounds, Feb 2019 to Oct 2022",
            f"Test: {len(rounds)} rounds, {first} to {last}",
        ],
        [
            [
                "At-risk county-rounds, entries",
                f"{int(_val(ds, '', 'rows')):,}, {int(_val(ds, '', 'events'))}",
                f"{rows:,}, {events}",
            ],
            [
                "FEWS NET's flags",
                f"{int(_val(dv, 'ml2', 'alerts'))} ({_pct(_val(dv, 'ml2', 'alert_rate'))})",
                f"{k} ({_pct(_val(v, 'ml2', 'alert_rate'))})",
            ],
            side("FEWS NET: recall", dv, v, "ml2", "recall", _pct),
            side(f"{SHORT[FINAL]}: recall, as many flags as FEWS NET", dv, v, FINAL, "recall", _pct),
            side("... difference from FEWS NET, points", dv, v, FINAL, "recall_minus_ml2", _pts),
            side(f"{SHORT[SECOND]}: recall, as many flags as FEWS NET", dv, v, SECOND, "recall", _pct),
            side("... difference from FEWS NET, points", dv, v, SECOND, "recall_minus_ml2", _pts),
            side("FEWS NET: PR-AUC, ranked by projected phase", dv, v, "ml2", "average_precision", _num),
            side(f"{SHORT[FINAL]}: PR-AUC", dv, v, FINAL, "average_precision", _num),
            side(f"{SHORT[SECOND]}: PR-AUC", dv, v, SECOND, "average_precision", _num),
            side(
                f"Same budget every round: {SHORT[FINAL]} minus FEWS NET",
                drb,
                rb,
                FINAL,
                "recall_minus_ml2",
                _pts,
            ),
            side(
                f"Same budget every round: {SHORT[SECOND]} minus FEWS NET",
                drb,
                rb,
                SECOND,
                "recall_minus_ml2",
                _pts,
            ),
        ],
    )
    budget = _table(
        ["Forecast", "Recall", "Precision", "Difference from FEWS NET, points"],
        [
            [
                NAMES[n],
                _ci(rb, n, "recall", _pct),
                _pct(_val(rb, n, "precision")),
                _ci(rb, n, "recall_minus_ml2", _pts),
            ]
            for n in models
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
    month = _table(
        ["Label month", "Rows", "Entries", *[SHORT[n] for n in FOCUS], "FEWS NET", "FEWS NET flags"],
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
                *[f"{r[f'{n}_{c}']:.1f}".removesuffix(".0") for n in FOCUS for c in ("alerts", "hits")],
                f"{r['ml2_alerts']:.0f}",
                f"{r['ml2_hits']:.0f}",
            ]
            for _, r in rd.iterrows()
        ],
    )
    calib = _table(
        [
            "Forecast",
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
    late = tm[tm["outlook"] == "late"]
    undated = tm[tm["outlook"] == "undated"]
    n_on_time = len(tm) - len(late) - len(undated)
    t_late, t_vs = se[se["check"] == dev.LATE_OUT], se[se["check"] == f"{dev.LATE_OUT}, vs FEWS NET"]
    timing = _table(
        [
            "Forecast",
            "PR-AUC",
            "Recall, 19.4% flagged",
            "Recall, as many flags as FEWS NET",
            "Difference from FEWS NET, points",
        ],
        [
            [
                NAMES[n],
                _ci(t_late, n, "average_precision", _num),
                _ci(t_late, n, "recall", _pct),
                _pct(_val(t_vs, n, "recall")),
                _ci(t_vs, n, "recall_minus_ml2", _pts),
            ]
            for n in compared
        ]
        + [[NAMES["ml2"], "", "", _ci(t_vs, "ml2", "recall", _pct), ""]],
    )
    p4 = _table(
        [
            "Forecast",
            "PR-AUC",
            "PR-AUC difference from FEWS NET",
            "Brier skill",
            "Recall, as many flags as FEWS NET",
            "Difference from FEWS NET, points",
        ],
        [
            [
                NAMES[n],
                _ci(s4, n, "average_precision", _num),
                "" if n == "month_rate" else _ci(v4, n, "ap_minus_ml2", _dif),
                _ci(s4, n, "brier_skill", _num),
                "" if n == "month_rate" else _ci(v4, n, "recall", _pct),
                "" if n == "month_rate" else _ci(v4, n, "recall_minus_ml2", _pts),
            ]
            for n in test.P4PLUS
        ]
        + [
            [
                NAMES["ml2"],
                _ci(v4, "ml2", "average_precision", _num),
                "",
                "",
                _ci(v4, "ml2", "recall", _pct),
                "",
            ]
        ],
    )
    o = oc.set_index("model")
    oct25 = _table(
        ["Forecast", "Entries caught", "Recall", "Precision", "PR-AUC", "Mean forecast", "Brier skill"],
        [
            [
                NAMES[n],
                f"{o.loc[n, 'hits']:.1f}".removesuffix(".0") + f" of {int(o.loc[n, 'events'])}",
                _pct(o.loc[n, "recall"]),
                _pct(o.loc[n, "precision"]),
                _num(o.loc[n, "average_precision"]),
                _pct(o.loc[n, "mean_forecast"]),
                "0 (reference)" if n == "month_rate" else _num(o.loc[n, "brier_skill"]),
            ]
            for n in models
        ],
    )

    # IPC check: the phase source and the pairs of rounds come from the data.
    sources = set("+".join(ia["ipc_phase_source"]).split("+"))
    if sources == {"derived_20pct"}:
        source_text = (
            "The open IPC files give no official area phase for these analyses, so each county's phase is "
            "derived from its population by phase with IPC's 20% rule and marked as derived."
        )
        labels = {"fewsnet": "FEWS NET", "ipc": "IPC (derived, 20% rule)"}
    elif sources == {"official"}:
        source_text = "IPC's phases here are the official area phases."
        labels = {"fewsnet": "FEWS NET", "ipc": "IPC (official)"}
    else:
        source_text = (
            "IPC's phases are official where published and otherwise derived with the 20% rule, as marked."
        )
        labels = {"fewsnet": "FEWS NET", "ipc": "IPC"}

    def _count(hits: float, events: int, flags: float) -> str:
        share = _pct(hits / events) if events else ""
        return (
            f"{hits:.1f}".removesuffix(".0")
            + f" of {events} ({share}), {flags:.1f}".removesuffix(".0")
            + " flags"
        )

    def ipc_part(part: str, title: str) -> list[str]:
        a = ia[ia["part"] == part]
        per_round = a[a["label_round"] != "all"]
        total = a[a["label_round"] == "all"].iloc[0]
        pairs = "; ".join(
            f"the {_round(r['label_round'])} round with IPC's {_round(r['ipc_analysis'])} analysis"
            for _, r in per_round.iterrows()
        )
        shown = per_round if len(per_round) == 1 else a
        agreement = _table(
            [
                "Label round",
                "IPC analysis",
                "IPC phase",
                "Rows",
                "FEWS NET entries",
                "IPC entries",
                "Both",
                "FEWS NET only",
                "IPC only",
            ],
            [
                [
                    r["label_round"],
                    r["ipc_analysis"],
                    r["ipc_phase_source"].replace("derived_20pct", "derived (20% rule)"),
                    str(r["rows"]),
                    str(r["fewsnet_entries"]),
                    str(r["ipc_entries"]),
                    str(r["both"]),
                    str(r["fewsnet_only"]),
                    str(r["ipc_only"]),
                ]
                for _, r in shown.iterrows()
            ],
        )
        c = ic[ic["part"] == part]
        cell = {(r["label"], r["model"]): r for _, r in c.iterrows()}
        check_rows = []
        for n in dict.fromkeys(c["model"]):
            for i, label in enumerate(labels):
                r = cell[(label, n)]
                check_rows.append(
                    [
                        NAMES[n] if i == 0 else "",
                        labels[label],
                        _num(r["average_precision"]),
                        _count(r["hits"], int(r["events"]), r["flags"]),
                        _count(r["budget_hits"], int(r["events"]), r["budget_flags"]),
                    ]
                )
        check = _table(
            [
                "Forecast",
                "Label",
                "PR-AUC",
                "Caught by the flags of the main scoring",
                "Caught with the same budget in every round",
            ],
            check_rows,
        )
        return [
            f"**{title}:** {pairs}; {int(total['rows'])} at-risk rows with an IPC phase.",
            "",
            agreement,
            "",
            check,
        ]

    o_rows, o_events = int(o.loc[FINAL, "rows"]), int(o.loc[FINAL, "events"])
    o_flags = int(o.loc[FINAL, "flags"])

    gap = v[(v["model"] == FINAL) & (v["metric"] == "recall_minus_ml2")].iloc[0]
    head_line = (
        f"**Headline (fixed in B16).** Flagging as many county-rounds as FEWS NET's projection did ({k}),"
        f" the final model caught {_pct(_val(v, FINAL, 'recall'))} of the {int(_val(v, '', 'events'))}"
        f" entries and FEWS NET {_pct(_val(v, 'ml2', 'recall'))}: {abs(100 * gap['estimate']):.1f} points"
        f" {'fewer' if gap['estimate'] < 0 else 'more'}, with an interval of {_pts(gap['low'])} to"
        f" {_pts(gap['high'])}. Its PR-AUC was {_ci(v, FINAL, 'average_precision', _num)}, against FEWS"
        f" NET's {_num(_val(v, 'ml2', 'average_precision'))} with its projected phase as the score."
    )

    parts = [
        "# Test results",
        "",
        "Generated by `scripts/report_test.py` from the CSV files `scripts/run_test.py` wrote to `outputs/`;",
        "do not edit by hand. The decisions behind every choice here are in [decisions.md](decisions.md);",
        "B16 fixed how the test is scored.",
        "",
        *freeze_text,
        f"**What was scored.** The {len(rounds)} test label rounds, {first} to {last}, each by models",
        "trained on every label round from February 2016 up to its forecast round (the expanding window",
        "of development, carried on). The final model is logistic regression with core + FEWS NET history",
        "(D17); the second line is the core model without FEWS NET's history (D18). The seasonal transition",
        "rate and the base rate by month are references. Intervals in parentheses are 90% bootstrap",
        f"intervals over the {len(rounds)} rounds (2,000 resamples), so they are wide and uneven. PR-AUC is",
        "average precision; a forecast with no skill scores the event rate.",
        "",
        head_line,
        "",
        "## Entry into phase 4+ at the next round",
        "",
        f"{rows:,} county-rounds in phase 1-3 at the forecast round, of which {events} entered phase 4+ at",
        f"the next round ({_pct(events / rows)}, the no-skill PR-AUC).",
        "",
        main,
        "",
        "![Precision against recall on the test rounds for the two logistic regressions and the seasonal "
        f"baseline, with FEWS NET's own projection as one point]({fig_link})",
        "",
        "## Against FEWS NET's own projection",
        "",
        "FEWS NET's projection made at the forecast round exists for "
        f"{int(_val(v, '', 'rows')):,} of these rows.",
        f"It flagged {k} of them ({_pct(_val(v, 'ml2', 'alert_rate'))}) as phase 4+ at the next round. Each",
        f"forecast here flags its {k} highest-risk rows.",
        "",
        vs,
        "",
        "On PR-AUC, FEWS NET's projected phase is its score, which credits it only for the order between",
        "phases (B11), so the comparison at the same number of flags is the main one.",
        "",
        vs_ap,
        "",
        "## Development and test side by side",
        "",
        both,
        "",
        "## The same alert budget in every round",
        "",
        "Secondary (B14). In every round each forecast flags the top 19.4% of that round's at-risk counties",
        f"({int(_val(rb, '', 'flags'))} flags over the {int(_val(rb, '', 'rounds'))} rounds); FEWS NET's",
        "projection is ranked by its projected phase, and a tie at the cut is split pro rata.",
        "",
        budget,
        "",
        "## By season",
        "",
        "Flags as in the main table (each forecast's top 19.4% of all test rows); recall within each label",
        "month.",
        "",
        month,
        "",
        "## By round",
        "",
        "Flags split pro rata at a tie show as fractions.",
        "",
        by_round,
        "",
        "## Calibration",
        "",
        "Calibration intercept: 0 if the forecasts are right on average, above 0 if too low. Slope: 1 if",
        "their spread is right, below 1 if too extreme. Bins: five of equal size, by forecast.",
        "",
        calib,
        "",
        "## Timing check",
        "",
        "A forecast needs FEWS NET's Outlook for its forecast round by the issue date, the end of the month",
        f"after the round (B1). Of the {len(tm)} test forecast rounds, {n_on_time} "
        + ("Outlook was" if n_on_time == 1 else "Outlooks were")
        + f" out by then, {len(late)} "
        + ("was" if len(late) == 1 else "were")
        + " late"
        + (
            " ("
            + "; ".join(
                f"{_round(r['forecast_round'])}, for the {_round(r['label_round'])} round"
                for _, r in late.iterrows()
            )
            + ")"
            if len(late)
            else ""
        )
        + f" and {len(undated)} "
        + ("has" if len(undated) == 1 else "have")
        + " no publication date. "
        + (
            f"Without the late {'round' if len(late) == 1 else 'rounds'}"
            if len(late)
            else "With no late round, this check repeats the main table"
        )
        + f" ({int(_val(t_late, '', 'rows')):,} rows, {int(_val(t_late, '', 'events'))} entries):",
        "",
        timing,
        "",
        "## Secondary target: phase 4+ at the next round",
        "",
        f"Every county classified at both rounds: {int(_val(s4, '', 'rows')):,} rows, "
        f"{int(_val(s4, '', 'events'))} in phase 4+ at the next round ({_pct(_val(s4, '', 'event_rate'))}).",
        f"FEWS NET flagged {int(_val(v4, 'ml2', 'alerts'))} ({_pct(_val(v4, 'ml2', 'alert_rate'))}).",
        "",
        p4,
        "",
        "## October 2025, reported apart",
        "",
        "October 2025 follows a 12-month gap in FEWS NET's rounds, so its forecast is made at the October",
        "2024 round, a year ahead rather than four months (D4). The models are trained on every label",
        f"round up to October 2024, development and test. {o_rows} counties were at risk, and {o_events}",
        f"entered phase 4+; each forecast flags its {o_flags} highest-risk counties (19.4%). FEWS NET's",
        "October 2024 Outlook projected only to May 2025, so there is no FEWS NET comparison for this",
        "round. One round: no interval. A tie at the cut is split pro rata, so entries caught can be a",
        "fraction.",
        "",
        oct25,
        "",
        "## IPC check",
        "",
        "The training and test labels are FEWS NET's classifications (D2). Where an IPC analysis falls",
        "within two months of a scored round, that round's forecasts are also scored against IPC's",
        "classification, on the same at-risk rows (phase 1-3 at FEWS NET's forecast round).",
        f"{source_text} An IPC entry is a row whose IPC phase is 4 or worse. Each forecast's flags are",
        "those of its main scoring (its top 19.4% of all the rows in its part) and, as a second count, the",
        "top 19.4% of each round (B14); FEWS NET's projection is ranked by its projected phase. No",
        "intervals: too few rounds.",
        "",
        *ipc_part("test", "Test rounds"),
        "",
        *ipc_part("oct2025", "October 2025"),
        "",
    ]
    dest.write_text("\n".join(parts), encoding="utf-8", newline="\n")


def main() -> int:
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "--dry-run":
        src = Path(args[1]).resolve()
        pred_dir, page, fig, link, freeze_file = (
            src,
            src / "test_results.md",
            src / "test_precision_recall.png",
            "test_precision_recall.png",
            None,
        )
    elif not args:
        src, pred_dir = dev.OUT, dev.INTERIM
        page, fig = ROOT / "docs" / "test_results.md", dev.FIG / "test_precision_recall.png"
        link, freeze_file = "../outputs/figures/test_precision_recall.png", test.FREEZE
    else:
        sys.exit(__doc__)
    pred = pd.read_csv(pred_dir / test.PREDICTIONS, dtype={"label_round": str, "forecast_round": str})
    figure(pred, fig)
    print(f"  wrote {fig.name}", flush=True)
    write_page(src, page, link, freeze_file)
    print(f"  wrote {page.name}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
