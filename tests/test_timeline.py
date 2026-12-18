import pytest

from ssd_ews import timeline as T


def test_cutoff_is_the_month_before_the_round_and_issue_the_month_after():
    assert T.cutoff_month("2016-02") == "2016-01"
    assert T.cutoff_month("2016-02-01") == "2016-01"  # longer dates are cut to the month
    assert T.cutoff_month("2020-01") == "2019-12"
    assert T.issue_month("2020-10") == "2020-11"
    assert T.issue_month("2022-12") == "2023-01"


def test_windows_end_at_the_cutoff():
    assert T.window_months("2019-06", 3) == ["2019-03", "2019-04", "2019-05"]
    assert T.window_months("2016-02", 1) == ["2016-01"]
    assert T.window_months("2016-02", 13)[0] == "2015-01"
    with pytest.raises(ValueError):
        T.window_months("2016-02", 0)


def test_season_is_the_latest_main_season_known_at_the_cutoff():
    # February and June rounds: the previous year's full May-October season.
    assert T.season_months("2020-02") == [f"2019-{m:02d}" for m in range(5, 11)]
    assert T.season_months("2020-06") == [f"2019-{m:02d}" for m in range(5, 11)]
    # October rounds: May to the cut-off in September.
    assert T.season_months("2020-10") == [f"2020-{m:02d}" for m in range(5, 10)]
    for r in ["2016-02", "2016-06", "2016-10", "2024-10"]:
        assert max(T.season_months(r)) <= T.cutoff_month(r)


def test_check_cutoff_rejects_later_months():
    T.check_cutoff(["2019-03", "2019-05"], "2019-06")
    with pytest.raises(ValueError, match="2019-06"):
        T.check_cutoff(["2019-05", "2019-06"], "2019-06")


def test_publication_lag_and_issue_date():
    assert T.days_after_month("2016-02", "2016-02-29") == 0
    assert T.days_after_month("2016-02", "2016-03-30") == 30
    assert T.days_after_month("2017-10", "2017-10-01") == -30
    assert T.issued_on_time("2024-10", "2024-11-13")
    assert T.issued_on_time("2016-02", "2016-03-30")
    assert not T.issued_on_time("2016-06", "2016-08-18")
    assert not T.issued_on_time("2020-10", "2021-02-22")
