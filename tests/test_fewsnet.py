import pandas as pd

from ssd_ews import fewsnet

COLS = [
    "unit_type",
    "geographic_unit_full_name",
    "fnid",
    "scenario_name",
    "projection_start",
    "projection_end",
    "reporting_date",
    "source_document",
    "classification_scale",
    "value",
    "is_allowing_for_assistance",
]
OUTLOOK = "Food Security Outlook, South Sudan"


def write(tmp_path, rows):
    path = tmp_path / "ipcphase.csv"
    pd.DataFrame(rows, columns=COLS).to_csv(path, index=False, encoding="utf-8-sig")
    return path


def row(unit, fnid, scen, start, value, doc=OUTLOOK, assist=False, unit_type="fsc_admin"):
    return [
        unit_type,
        f"{unit}, Unity, South Sudan",
        fnid,
        scen,
        start,
        start,
        start,
        doc,
        "IPC 2.0",
        value,
        assist,
    ]


def test_reads_scenarios_with_trailing_spaces_and_drops_unclassified(tmp_path, counties):
    path = write(
        tmp_path,
        [
            row("Raga", "SS2011C12102", "Current Situation", "2016-02-01", 3),
            row("Raga", "SS2011C12102", "Near Term Projection ", "2016-02-01", 4),  # API's trailing space
            row("Raga", "SS2011C12102", "Medium Term Projection ", "2016-06-01", None),  # not projected
            row("South Sudan", "SS", "Most Likely", "2016-02-01", 4, unit_type="admin0"),
        ],
    )
    df = fewsnet.read_ipcphase(path, counties)
    assert df["scenario"].tolist() == ["CS", "ML1"]
    assert (df["county_code"] == "SS0902").all()


def test_split_units_take_the_most_severe_phase(tmp_path, counties):
    path = write(
        tmp_path,
        [
            row("Koch", "SS2014C1130302", "Current Situation", "2015-04-01", 3),
            row("Koch Town", "SS2014C1130301", "Current Situation", "2015-04-01", 4, assist=True),
            row("Mayendit", "SS2014C1130502", "Current Situation", "2015-04-01", 4),
        ],
    )
    county = fewsnet.to_county(fewsnet.read_ipcphase(path, counties)).set_index("county_code")
    assert county.loc["SS0603", "phase"] == 4
    assert bool(county.loc["SS0603", "assistance"]) is True
    assert county.loc["SS0603", "units"] == "Koch + Koch Town"
    assert county.loc["SS0605", "phase"] == 4


def test_current_situation_comes_from_outlooks_only(tmp_path, counties):
    path = write(
        tmp_path,
        [
            row("Koch", "SS2011C11303", "Current Situation", "2016-02-01", 3),
            row(
                "Koch",
                "SS2011C11303",
                "Current Situation",
                "2016-03-01",
                4,
                doc="Key Message Update, South Sudan",
            ),
        ],
    )
    cs = fewsnet.current_situation(fewsnet.to_county(fewsnet.read_ipcphase(path, counties)))
    assert cs["period_start"].tolist() == ["2016-02-01"]
