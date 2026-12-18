"""Score the final model and the second test line on the test rounds, once; then October 2025 and the
IPC check (docs/decisions.md: D13, D17, D18 and B16).

Inputs: those of scripts/run_development.py, plus outputs/targets_ipc.csv and
outputs/check_fewsnet_vs_ipc.csv (build_targets.py).

Each test round, February 2023 to October 2024, is scored by models trained on every label round
from February 2016 up to its forecast round: the expanding window of development carries on.
Intervals are 90% bootstrap intervals over rounds (2,000 resamples). October 2025 comes after a
12-month gap and is scored apart. The IPC check compares the forecasts for the October rounds with
IPC's September analyses.

Writes outputs/test_*.csv and the row-level predictions to data/interim/ (not committed);
scripts/report_test.py then writes docs/test_results.md and the figure.

Usage:
    python scripts/run_test.py --freeze        record the SHA-256 of the design docs, the scoring
                                               code and the input tables in outputs/test_freeze.csv
    python scripts/run_test.py                 score, only if every recorded hash still matches and
                                               this copy holds no test predictions yet
    python scripts/run_test.py --dry-run DIR   every step on development rounds instead, writing to
                                               DIR: the last six as the "test", October 2022 apart
"""

import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import run_development as dev  # noqa: E402  (the development run's scoring functions, unchanged)

from ssd_ews import dataset, freeze, metrics  # noqa: E402

FREEZE = ROOT / "outputs" / "test_freeze.csv"
FROZEN = [
    # the design (D13)
    "docs/validation_design.md",
    "docs/decisions.md",
    # the code that builds the rows, fits the models and scores them
    "src/ssd_ews/dataset.py",
    "src/ssd_ews/fewsnet.py",
    "src/ssd_ews/validation.py",
    "src/ssd_ews/models.py",
    "src/ssd_ews/metrics.py",
    "src/ssd_ews/freeze.py",
    "scripts/run_development.py",
    "scripts/run_test.py",
    "requirements.txt",
    # the input tables
    "data/interim/features.csv",
    "data/interim/fewsnet_county_phases.csv",
    "outputs/targets_fewsnet.csv",
    "outputs/targets_ipc.csv",
    "outputs/check_fewsnet_vs_ipc.csv",
    "outputs/fewsnet_publication_lags.csv",
]
FINAL, SECOND = "lr_history", "lr_core"  # D17, D18
MODELS = ["month_rate", "seasonal", SECOND, FINAL]  # month_rate is the Brier skill reference (B6)
COMPARED = MODELS[1:]
P4PLUS = ["month_rate", "persistence", "seasonal", SECOND, FINAL]
N_TEST_ROUNDS = 6
PREDICTIONS = "test_predictions_entered_p4.csv"


# --- rows ------------------------------------------------------------------------------------------


def scope(df: pd.DataFrame) -> pd.DataFrame:
    """Development, test and the round reported apart; nothing later (D5)."""
    keep = df["label_round"].between(dataset.DEV_FIRST, dataset.TEST_LAST) | df["label_round"].isin(
        dataset.SEPARATE
    )
    return df[keep].reset_index(drop=True)


def test_rounds(df: pd.DataFrame) -> list[str]:
    rounds = sorted(r for r in df["label_round"].unique() if dataset.TEST_FIRST <= r <= dataset.TEST_LAST)
    if len(rounds) != N_TEST_ROUNDS:
        sys.exit(f"expected {N_TEST_ROUNDS} test rounds, found {len(rounds)}")
    return rounds


# --- scores ----------------------------------------------------------------------------------------


def with_flags(pred: pd.DataFrame, names: list[str]) -> pd.DataFrame:
    """Each forecast's flags two ways. `flag_<n>`: the primary ranking, its top 19.4% of all scored
    rows (B7). `budget_<n>`: the top 19.4% of each round's rows (B14). A tie at the cut is split pro
    rata. FEWS NET's `flag_ml2` is its own projection of phase 4+; `budget_ml2` ranks its projected
    phase within each round, and is missing where it made no projection."""
    k = int(round(dev.ALERT_RATE * len(pred)))
    out = pred.copy()
    for n in names:
        out[f"flag_{n}"] = metrics.flag_weights(pred[n], k)
    out["flag_ml2"] = pred["ml2_flag"]
    for n, score in [*((n, n) for n in names), ("ml2", "ml2_phase")]:
        out[f"budget_{n}"] = np.nan
        for _, g in pred.groupby("label_round"):
            if g[score].notna().all():
                kr = int(round(dev.ALERT_RATE * len(g)))
                out.loc[g.index, f"budget_{n}"] = metrics.flag_weights(g[score], kr)
    return out


def one_round(pred: pd.DataFrame, names: list[str]) -> pd.DataFrame:
    """Scores for a round reported on its own: flags are its top 19.4%; no interval."""
    y = pred["y"]
    rows = []
    for n in names:
        a = metrics.at_alert_rate(y, pred[n], dev.ALERT_RATE)
        rows.append(
            {
                "model": n,
                "rows": len(pred),
                "events": int(y.sum()),
                "flags": a["k"],
                "hits": a["hits"],
                "recall": a["recall"],
                "precision": a["precision"],
                "average_precision": metrics.average_precision(y, pred[n]),
                "mean_forecast": float(pred[n].mean()),
                "brier": metrics.brier(y, pred[n]),
                "brier_skill": metrics.brier_skill(y, pred[n], pred["month_rate"]),
            }
        )
    return pd.DataFrame(rows)


def ipc_pairs(rounds: list[str]) -> dict[str, str]:
    """{FEWS NET label round: IPC analysis} for the IPC analyses whose current period is within two
    months of a round, as matched in build_targets.py."""
    m = pd.read_csv(dev.OUT / "check_fewsnet_vs_ipc.csv", dtype=str)
    m = m[m["fewsnet_round"].isin(rounds)]
    if m["fewsnet_round"].duplicated().any():
        sys.exit("two IPC analyses match the same FEWS NET round")
    return dict(zip(m["fewsnet_round"], m["ipc_analysis"], strict=True))


def ipc_rows(pred: pd.DataFrame, pairs: dict[str, str]) -> pd.DataFrame:
    """The scored rows of the paired rounds that have an IPC phase, with `y_ipc` = IPC phase 4+."""
    t = pd.read_csv(dev.OUT / "targets_ipc.csv", dtype={"county_code": str, "round": str})
    t = t[t["round"].isin(set(pairs.values())) & t["phase"].notna()]
    label_round = {v: k for k, v in pairs.items()}
    ipc = pd.DataFrame(
        {
            "label_round": t["round"].map(label_round),
            "county_code": t["county_code"],
            "ipc_analysis": t["round"],
            "ipc_phase": t["phase"].astype(int),
            "ipc_phase_source": t["phase_source"],
        }
    )
    m = pred[pred["label_round"].isin(pairs)].merge(
        ipc, on=["label_round", "county_code"], how="inner", validate="one_to_one"
    )
    m["y_ipc"] = (m["ipc_phase"] >= 4).astype(int)
    return m


def ipc_agreement(m: pd.DataFrame, part: str) -> pd.DataFrame:
    """How often FEWS NET's label and IPC's phase agree on phase 4+, by round and in all."""
    rows = []
    for key, g in [*m.groupby("label_round"), ("all", m)]:
        y, z = g["y"].astype(bool), g["y_ipc"].astype(bool)
        rows.append(
            {
                "part": part,
                "label_round": key,
                "ipc_analysis": "+".join(sorted(g["ipc_analysis"].unique())),
                "ipc_phase_source": "+".join(sorted(g["ipc_phase_source"].unique())),
                "rows": len(g),
                "fewsnet_entries": int(y.sum()),
                "ipc_entries": int(z.sum()),
                "both": int((y & z).sum()),
                "fewsnet_only": int((y & ~z).sum()),
                "ipc_only": int((~y & z).sum()),
                "neither": int((~y & ~z).sum()),
            }
        )
    return pd.DataFrame(rows)


def ipc_check(m: pd.DataFrame, names: list[str], part: str) -> pd.DataFrame:
    """Each forecast against each label on the same rows: PR-AUC, the entries caught by the flags it
    raised in its main scoring, and those caught with the same budget in every round. FEWS NET's
    projection is ranked by its projected phase, where it made one for every row."""
    forecasts = [(n, n) for n in names]
    if m["ml2_phase"].notna().all():
        forecasts.append(("ml2", "ml2_phase"))
    rows = []
    for label, col in [("fewsnet", "y"), ("ipc", "y_ipc")]:
        y = m[col].to_numpy(dtype=float)
        for n, score in forecasts:
            w = m[f"flag_{n}"].to_numpy(dtype=float)
            b = m[f"budget_{n}"].to_numpy(dtype=float)
            rows.append(
                {
                    "part": part,
                    "label": label,
                    "model": n,
                    "rows": len(m),
                    "events": int(y.sum()),
                    "average_precision": metrics.average_precision(y, m[score]),
                    "flags": float(w.sum()),
                    "hits": float(y @ w),
                    "budget_flags": float(b.sum()),
                    "budget_hits": float(y @ b),
                }
            )
    return pd.DataFrame(rows)


# --- run -------------------------------------------------------------------------------------------


def ready_to_score() -> None:
    if not FREEZE.exists():
        sys.exit("outputs/test_freeze.csv is missing: record the freeze first (--freeze, B16)")
    diff = freeze.changed(ROOT, FREEZE)
    if diff:
        sys.exit(
            "the test is not scored: these files differ from their hashes in outputs/test_freeze.csv: "
            + ", ".join(diff)
            + ". To reproduce the test score, check out the commit that added the test results."
        )
    if (dev.INTERIM / PREDICTIONS).exists():
        sys.exit(f"data/interim/{PREDICTIONS} exists: the test has been scored here already (B16)")


def do_freeze() -> int:
    when = datetime.now().astimezone().isoformat(timespec="seconds")
    for r in freeze.record(ROOT, FROZEN, FREEZE, when):
        print(f"  {r['sha256']}  {r['file']}", flush=True)
    print(f"wrote {FREEZE.relative_to(ROOT).as_posix()}, recorded {when}", flush=True)
    return 0


def score(dry_dir: Path | None) -> int:
    if dry_dir is None:
        ready_to_score()
        out_dir, pred_dir = dev.OUT, dev.INTERIM
    else:
        dry_dir.mkdir(parents=True, exist_ok=True)
        out_dir = pred_dir = dry_dir

    panel, feats, ml2 = dev.load()
    ent = dataset.rows(panel, feats, ml2, "entered_p4")
    p4 = dataset.rows(panel, feats, ml2, "p4plus")
    if dry_dir is None:
        frame, frame4 = scope(ent), scope(p4)
        rounds, apart = test_rounds(frame), dataset.SEPARATE
    else:  # development rows only: no test row is even loaded into the frame
        frame, frame4 = dataset.development(ent), dataset.development(p4)
        rounds, apart = sorted(frame["label_round"].unique())[-N_TEST_ROUNDS:], [dataset.DEV_LAST]
    print(
        f"entered_p4: scoring {len(rounds)} rounds, {rounds[0]} to {rounds[-1]}; apart: {apart[0]}",
        flush=True,
    )

    # Everything is computed first and written at the end.
    out: dict[str, pd.DataFrame] = {}
    pred = with_flags(dev.predict(frame, rounds, MODELS), COMPARED)
    boot = metrics.bootstrap_rounds
    out["test_scores.csv"] = dev.long_form(boot(pred, dev.score_stat(MODELS), n=dev.N_BOOT))
    out["test_vs_fewsnet.csv"] = dev.long_form(boot(pred, dev.ml2_stat(COMPARED), n=dev.N_BOOT))
    budget = dev.round_budget(pred, MODELS)
    out["test_round_budget_by_round.csv"] = budget
    out["test_round_budget.csv"] = dev.long_form(boot(budget, dev.round_budget_stat(MODELS), n=dev.N_BOOT))
    out["test_by_month.csv"] = dev.by_month(pred, COMPARED)
    out["test_by_round.csv"] = dev.at_pooled_cut(pred, COMPARED, "label_round")
    out["test_reliability.csv"], out["test_calibration.csv"] = dev.reliability(pred, COMPARED)

    # Timing check (B1): drop the rounds whose FEWS NET Outlook came out after the issue date.
    timing = dev.outlook_timing(pred)
    status = {r: k for k, rs in timing.items() for r in rs}
    out["test_timing.csv"] = (
        pred[["forecast_round", "label_round"]]
        .drop_duplicates()
        .assign(outlook=lambda t: t["forecast_round"].map(status))
    )
    kept = pred[~pred["forecast_round"].isin(timing["late"])]
    out["test_sensitivity.csv"] = pd.concat(
        [
            dev.long_form(boot(kept, dev.score_stat(MODELS), n=dev.N_BOOT)).assign(check=dev.LATE_OUT),
            dev.long_form(boot(kept, dev.ml2_stat(COMPARED), n=dev.N_BOOT)).assign(
                check=f"{dev.LATE_OUT}, vs FEWS NET"
            ),
        ],
        ignore_index=True,
    )

    print("secondary target, phase 4+ at the next round:", flush=True)
    pred4 = dev.predict(frame4, rounds, P4PLUS)
    out["test_scores_p4plus.csv"] = dev.long_form(boot(pred4, dev.score_stat(P4PLUS), n=dev.N_BOOT))
    out["test_vs_fewsnet_p4plus.csv"] = dev.long_form(boot(pred4, dev.ml2_stat(P4PLUS[1:]), n=dev.N_BOOT))

    print(f"reported apart: {apart[0]}", flush=True)
    sep = with_flags(dev.predict(frame, apart, MODELS), COMPARED)
    out["test_oct2025.csv"] = one_round(sep, MODELS)

    print("IPC check:", flush=True)
    agree, check = [], []
    for part, p in [("test", pred), ("oct2025", sep)]:
        pairs = ipc_pairs(sorted(p["label_round"].unique()))
        print(f"  {part}: {', '.join(f'{k} with IPC {v}' for k, v in pairs.items())}", flush=True)
        m = ipc_rows(p, pairs)
        agree.append(ipc_agreement(m, part))
        check.append(ipc_check(m, COMPARED, part))
    out["test_ipc_agreement.csv"] = pd.concat(agree, ignore_index=True)
    out["test_ipc_check.csv"] = pd.concat(check, ignore_index=True)

    # Full precision, so the figure drawn from these files matches the tables.
    pred.to_csv(pred_dir / PREDICTIONS, index=False, lineterminator="\n")
    pred4.to_csv(pred_dir / "test_predictions_p4plus.csv", index=False, lineterminator="\n")
    sep.to_csv(pred_dir / "test_predictions_oct2025.csv", index=False, lineterminator="\n")
    for name, df in out.items():
        df.to_csv(out_dir / name, index=False, lineterminator="\n", float_format="%.6f")
        print(f"  wrote {name} ({len(df)} rows)", flush=True)
    return 0


def main() -> int:
    args = sys.argv[1:]
    if args == ["--freeze"]:
        return do_freeze()
    if len(args) == 2 and args[0] == "--dry-run":
        return score(Path(args[1]).resolve())
    if args:
        sys.exit(__doc__)
    return score(None)


if __name__ == "__main__":
    sys.exit(main())
