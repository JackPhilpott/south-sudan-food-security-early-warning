import numpy as np
import pandas as pd
import pytest

from ssd_ews import ipc


@pytest.mark.parametrize(
    "pop, phase",
    [
        ([5, 30, 45, 20, 0], 4),  # exactly 20% in phase 4+: phase 4
        ([50, 35, 10, 5, 0], 2),  # 15% in 3+: not enough for phase 3
        ([0, 0, 30, 45, 25], 5),  # 25% in phase 5: famine
        ([10, 70, 15, 5, 0], 3),  # 20% in 3+ only when 4 is added to 3: cumulative rule
        ([100, 0, 0, 0, 0], 1),
        ([3060, 18361, 27541, 12241, 0], 4),  # Abiemnhom, March 2026 second projection
    ],
)
def test_area_phase_20pct(pop, phase):
    assert ipc.area_phase_20pct(pop) == phase


@pytest.mark.parametrize("pop", [[np.nan, 1, 1, 1, 1], [0, 0, 0, 0, 0], [1, 2, 3]])
def test_area_phase_20pct_without_figures(pop):
    assert ipc.area_phase_20pct(pop) is None


def test_period_bounds_spans_whole_months():
    assert ipc._period_bounds("Dec 2022 - Feb 2023") == ("2022-12-01", "2023-02-28")
    assert ipc._month("Oct 2022") == "2022-10"


def area_long_csv(tmp_path):
    rows = []
    for area, pops in [
        ("Baliet", [10, 20, 40, 30, 0]),
        ("Akoka", [50, 40, 10, 0, 0]),
        ("Returnees", [0, 50, 50, 0, 0]),
    ]:
        total = sum(pops)
        rows.append(
            [
                "Sep 2025",
                "SSD",
                1,
                "Upper Nile",
                area,
                "current",
                "2025-09-01",
                "2025-11-30",
                "all",
                total,
                1.0,
            ]
        )
        rows.append(
            [
                "Sep 2025",
                "SSD",
                1,
                "Upper Nile",
                area,
                "current",
                "2025-09-01",
                "2025-11-30",
                "3+",
                sum(pops[2:]),
                sum(pops[2:]) / total,
            ]
        )
        for p, n in enumerate(pops, start=1):
            rows.append(
                [
                    "Sep 2025",
                    "SSD",
                    1,
                    "Upper Nile",
                    area,
                    "current",
                    "2025-09-01",
                    "2025-11-30",
                    str(p),
                    n,
                    n / total,
                ]
            )
    cols = [
        "Date of analysis",
        "Country",
        "Total country population",
        "Level 1",
        "Area",
        "Validity period",
        "From",
        "To",
        "Phase",
        "Number",
        "Percentage",
    ]
    path = tmp_path / "area_long.csv"
    pd.DataFrame(rows, columns=cols).to_csv(path, index=False)
    return path


def test_read_area_long_derives_phases_and_drops_population_groups(tmp_path, counties):
    df = ipc.read_area_long(area_long_csv(tmp_path), counties)
    assert set(df["area"]) == {"Baliet", "Akoka"}
    assert df.set_index("area")["phase_20pct"].to_dict() == {"Baliet": 4, "Akoka": 2}
    assert (df["county_code"] == "SS0701").all()
    assert df["period"].unique().tolist() == ["current"]


def test_to_county_takes_the_most_severe_area_and_sums_people(tmp_path, counties):
    df = ipc.read_area_long(area_long_csv(tmp_path), counties)
    df = ipc.combine(df.iloc[0:0], df)
    county = ipc.to_county(df)
    assert len(county) == 1
    row = county.iloc[0]
    assert row["phase"] == 4 and row["pop"] == 200 and row["area"] == "Akoka + Baliet"


def frame(analysis, area, official, pops, file):
    return {
        "analysis_date": analysis,
        "analysis_name": "x",
        "period": "current",
        "period_start": "2022-10-01",
        "period_end": "2022-11-30",
        "area": area,
        "county_code": "SS0903",
        "phase_official": official,
        "pop": sum(pops),
        **{f"pop_p{p}": n for p, n in enumerate(pops, start=1)},
        "phase_20pct": ipc.area_phase_20pct(pops),
        "file": file,
    }


def test_combine_keeps_official_phase_and_adds_missing_areas():
    wb = pd.DataFrame([frame("2022-10", "Wau (Rural Only)", 4.0, [10, 30, 50, 10, 0], "wb")])
    al = pd.DataFrame(
        [
            frame("2022-10", "wau (rural only)", np.nan, [10, 30, 50, 10, 0], "al"),  # same area: dropped
            frame("2022-10", "Abyei region", np.nan, [10, 30, 30, 30, 0], "al"),  # only here: added
            frame("2023-09", "Wau (Rural Only)", np.nan, [10, 30, 50, 10, 0], "al"),  # newer analysis
        ]
    )
    out = ipc.combine(wb, al)
    assert len(out) == 3
    first = out[(out["analysis_date"] == "2022-10") & (out["area"] == "Wau (Rural Only)")].iloc[0]
    assert first["phase"] == 4 and first["phase_source"] == "official" and first["phase_20pct"] == 3
    assert out.loc[out["area"] == "Abyei region", "phase_source"].iat[0] == "derived_20pct"
