import check_publication_dates as C
import pandas as pd


def test_reliefweb_first_then_warehouse_from_2022_only():
    fdw = pd.DataFrame(
        {
            "round": ["2015-10", "2020-10", "2021-02", "2022-06", "2023-02"],
            "fdw_created": ["2020-11-25", "2021-09-10", "2021-09-10", "2022-08-29", "2023-03-27"],
        }
    )
    rw = pd.DataFrame({"round": ["2020-10", "2022-06"], "reliefweb_published": ["2021-02-22", "2022-08-30"]})
    df = C.lags(rw, fdw).set_index("round")
    assert df.loc["2020-10", ["published", "source"]].tolist() == ["2021-02-22", "reliefweb"]
    assert df.loc["2022-06", "published"] == "2022-08-30"  # ReliefWeb wins over the warehouse
    assert df.loc["2023-02", ["published", "source"]].tolist() == ["2023-03-27", "warehouse"]
    # Before 2022 the warehouse date is a batch load, not a publication date.
    assert df.loc["2021-02", "source"] == "none" and pd.isna(df.loc["2021-02", "published"])
    assert df.loc["2020-10", "days_after_round_month"] == 114
    assert not df.loc["2020-10", "out_by_issue"]
    assert df.loc["2023-02", "out_by_issue"]
