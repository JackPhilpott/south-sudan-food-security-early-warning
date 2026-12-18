"""Write the small JSON files behind the case-study pages in docs/visuals/ (decisions D21, B17).

Reads the committed test tables (outputs/test_*.csv), the row-level test predictions that
scripts/run_test.py wrote (data/interim/test_predictions_entered_p4.csv), the FEWS NET target
panel and the flood monitor's simplified COD-AB county boundaries. Writes:

    docs/visuals/data/map.json    for every test round and at-risk county: the final model's
                                  forecast, FEWS NET's projection and the outcome; the county
                                  outlines projected to a 1000-unit-wide plane
    docs/visuals/data/rows.json   the 303 test rows for the precision-recall page

Nothing here fits or scores a model: every number is read from the test run's outputs, so the
pages show the historical backtest and nothing else (D5).

Usage:  python scripts/build_visual_data.py
"""

import json
import math
import sys
from pathlib import Path

import pandas as pd
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ssd_ews import timeline  # noqa: E402

OUT = ROOT / "outputs"
DEST = ROOT / "docs" / "visuals" / "data"
PRED = ROOT / "data" / "interim" / "test_predictions_entered_p4.csv"
GEO = ROOT / "data" / "raw" / "flood_monitor" / "ssd_admin2_simplified.geojson"
ALERT_RATE = 0.194
FINAL, SECOND, BASE = "lr_history", "lr_core", "seasonal"
SERIES = {
    "h": "Logistic regression, open data + FEWS NET history (final model)",
    "c": "Logistic regression, open data",
    "s": "Seasonal transition rate",
}

# Plate carrée about the country's middle latitude, 1000 units wide, y down.
LON0, LAT_TOP, LAT_BOTTOM, LON1 = 24.15, 12.24, 3.48, 35.96
LAT_MID = (LAT_TOP + LAT_BOTTOM) / 2
COS = math.cos(math.radians(LAT_MID))
WIDTH = 1000.0
SCALE = WIDTH / ((LON1 - LON0) * COS)
HEIGHT = round((LAT_TOP - LAT_BOTTOM) * SCALE, 1)
SIMPLIFY_DEG = 0.008  # about 900 m: well under one unit of the plane


def project(lon: float, lat: float) -> tuple[float, float]:
    return round((lon - LON0) * COS * SCALE, 1), round((LAT_TOP - lat) * SCALE, 1)


def path(geom) -> str:
    """An SVG path for a polygon or multipolygon, one subpath per ring."""
    polys = [geom] if geom.geom_type == "Polygon" else list(geom.geoms)
    parts = []
    for poly in polys:
        for ring in [poly.exterior, *poly.interiors]:
            pts = [project(x, y) for x, y in ring.coords]
            parts.append("M" + " ".join(f"{x:g},{y:g}" for x, y in pts[:-1]) + "Z")
    return "".join(parts)


def counties() -> list[dict]:
    features = json.loads(GEO.read_text(encoding="utf-8"))["features"]
    out = []
    for f in features:
        p = f["properties"]
        geom = shape(f["geometry"]).simplify(SIMPLIFY_DEG, preserve_topology=True)
        cx, cy = project(*geom.representative_point().coords[0])
        out.append(
            {
                "code": p["county_code"],
                "name": p["county_name"],
                "state": p["state_name"],
                "d": path(geom),
                "cx": cx,
                "cy": cy,
            }
        )
    return sorted(out, key=lambda c: c["code"])


def num(x: float, digits: int) -> float | int:
    v = round(float(x), digits)
    return int(v) if v == int(v) else v


def hits_at(scores: pd.Series, y: pd.Series, k: int) -> float:
    """Entries caught when the k highest scores are flagged, a tie at the cut split pro rata (the
    rule in ssd_ews.metrics, restated here on the test predictions)."""
    cut = float(scores.sort_values(ascending=False).iloc[k - 1])
    above, tie = scores > cut, scores == cut
    return float(y[above].sum()) + (k - int(above.sum())) * float(y[tie].sum()) / int(tie.sum())


def committed() -> dict:
    """The committed test comparison with FEWS NET (outputs/test_vs_fewsnet.csv), for the page to
    show beside its live redraws: estimate, low and high of the 90% interval, 2,000 resamples."""
    v = pd.read_csv(OUT / "test_vs_fewsnet.csv")
    out = {}
    for model, metric in [(FINAL, "recall_minus_ml2"), (FINAL, "recall"), ("ml2", "recall")]:
        r = v[(v["model"].fillna("") == model) & (v["metric"] == metric)].iloc[0]
        out[f"{model}|{metric}"] = {
            "estimate": round(float(r["estimate"]), 4),
            "low": round(float(r["low"]), 4),
            "high": round(float(r["high"]), 4),
        }
    return out


def main() -> int:
    if not PRED.exists():
        sys.exit("data/interim/test_predictions_entered_p4.csv is missing: run scripts/run_test.py first")
    pred = pd.read_csv(PRED, dtype={"label_round": str, "forecast_round": str, "county_code": str})
    panel = pd.read_csv(
        OUT / "targets_fewsnet.csv", dtype={"county_code": str, "round": str, "prev_round": str}
    )
    by_round = pd.read_csv(OUT / "test_by_round.csv", dtype={"label_round": str}).set_index("label_round")
    timing = pd.read_csv(OUT / "test_timing.csv", dtype=str).set_index("forecast_round")
    lags = pd.read_csv(OUT / "fewsnet_publication_lags.csv", dtype=str).set_index("round")
    geo = counties()
    codes = {c["code"] for c in geo}

    rounds = sorted(pred["label_round"].unique())
    k = int(round(ALERT_RATE * len(pred)))
    cut = float(pred[FINAL].sort_values(ascending=False).iloc[k - 1])
    if pred[f"flag_{FINAL}"].between(0.01, 0.99).any():
        sys.exit("a tie at the model's cut: the map would need fractional flags")

    out_rounds = []
    for r in rounds:
        g = pred[pred["label_round"] == r]
        f = g["forecast_round"].iat[0]
        cls = panel[(panel["round"] == r) & panel["prev_phase"].notna()]
        p4 = sorted(cls.loc[cls["prev_phase"] >= 4, "county_code"])
        if set(p4) | set(g["county_code"]) != codes or set(p4) & set(g["county_code"]):
            sys.exit(f"{r}: at-risk and phase 4+ counties do not partition the 79")
        s = by_round.loc[r]
        out_rounds.append(
            {
                "round": r,
                "forecast_round": f,
                "issue_month": timeline.issue_month(f),
                "outlook": timing.loc[f, "outlook"],
                "outlook_published": lags.loc[f, "published"] if f in lags.index else None,
                "at_risk": int(s["rows"]),
                "entries": int(s["events"]),
                "model_flags": num(s[f"{FINAL}_alerts"], 2),
                "model_hits": num(s[f"{FINAL}_hits"], 2),
                "fewsnet_flags": int(s["ml2_alerts"]),
                "fewsnet_hits": int(s["ml2_hits"]),
                "phase4_already": p4,
                "counties": {
                    row.county_code: {
                        "p": num(getattr(row, FINAL), 3),
                        "flag": int(getattr(row, f"flag_{FINAL}")),
                        "ml2": int(row.ml2_phase),
                        "y": int(row.y),
                    }
                    for row in g.itertuples()
                },
            }
        )

    map_json = {
        "meta": {
            "title": "Entry into Emergency (phase 4+) at the next FEWS NET round: historical backtest",
            "alert_rate": ALERT_RATE,
            "flags": k,
            "cut": round(cut, 4),
            "rows": int(len(pred)),
            "entries": int(pred["y"].sum()),
            "fewsnet_flags": int(pred["ml2_flag"].sum()),
            "fewsnet_hits": int((pred["ml2_flag"] * pred["y"]).sum()),
            "model_hits": num((pred[f"flag_{FINAL}"] * pred["y"]).sum(), 2),
            "model_hits_at_fewsnet_flags": num(
                hits_at(pred[FINAL], pred["y"], int(pred["ml2_flag"].sum())), 2
            ),
            "viewbox": [0, 0, WIDTH, HEIGHT],
            "source": "scripts/build_visual_data.py, from outputs/test_*.csv and the test run's predictions",
        },
        "rounds": out_rounds,
        "counties": geo,
    }
    DEST.mkdir(parents=True, exist_ok=True)
    (DEST / "map.json").write_text(
        json.dumps(map_json, separators=(",", ":")), encoding="utf-8", newline="\n"
    )

    idx = {r: i for i, r in enumerate(rounds)}
    rows_json = {
        "meta": {
            "rows": int(len(pred)),
            "entries": int(pred["y"].sum()),
            "fewsnet_flags": int(pred["ml2_flag"].sum()),
            "fewsnet_hits": int((pred["ml2_flag"] * pred["y"]).sum()),
            "alert_rate": ALERT_RATE,
            "note": "the page resamples the six rounds live; `committed` is from 2,000 resamples in Python",
            "committed": committed(),
        },
        "rounds": rounds,
        "series": SERIES,
        "columns": ["round", "y", "h", "c", "s", "fewsnet_flag"],
        "rows": [
            [
                idx[row.label_round],
                int(row.y),
                round(float(getattr(row, FINAL)), 6),
                round(float(getattr(row, SECOND)), 6),
                round(float(getattr(row, BASE)), 6),
                int(row.ml2_flag),
            ]
            for row in pred.itertuples()
        ],
    }
    (DEST / "rows.json").write_text(
        json.dumps(rows_json, separators=(",", ":")), encoding="utf-8", newline="\n"
    )
    for name in ["map.json", "rows.json"]:
        print(f"  wrote docs/visuals/data/{name} ({(DEST / name).stat().st_size:,} bytes)", flush=True)
    print(f"  model cut {cut:.4f} ({k} flags of {len(pred)}); viewBox 0 0 {WIDTH:g} {HEIGHT:g}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
