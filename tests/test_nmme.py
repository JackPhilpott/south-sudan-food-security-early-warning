import numpy as np
import pandas as pd
import pytest
from scipy.io import netcdf_file
from shapely.geometry import box

from ssd_ews import nmme

NI, NJ = 360, 181


def _u(v: int, n: int) -> bytes:
    return v.to_bytes(n, "big")


def _s(v: int, n: int) -> bytes:
    """GRIB1 sign-magnitude integer."""
    return _u((1 << (8 * n - 1)) | -v if v < 0 else v, n)


def _grib1(p1: int, packed: np.ndarray, *, nbits=4, ref=b"\xc1\x20\x00\x00", decimal=1, param=59, flag=0x80):
    """A GRIB1 message like CPC's: a monthly mean on the global 1° grid, simple packing.
    ref is IBM float -2.0, so a packed value x decodes to (-2 + x) / 10**decimal."""
    pds = (
        _u(28, 3) + bytes([2, 7, 195, 3, flag, param, 1]) + _u(0, 2)
        + bytes([16, 5, 8, 0, 0, 3, p1, p1 + 1, 3]) + _u(7, 2) + bytes([0, 21, 0]) + _s(decimal, 2)
    )  # fmt: skip
    gds = (
        _u(32, 3) + bytes([0, 255, 0]) + _u(NI, 2) + _u(NJ, 2) + _s(90000, 3) + _s(0, 3) + bytes([128])
        + _s(-90000, 3) + _s(-1000, 3) + _u(1000, 2) + _u(1000, 2) + bytes([0]) + bytes(4)
    )  # fmt: skip
    bits = ((packed.reshape(-1, 1) >> np.arange(nbits - 1, -1, -1)) & 1).astype(np.uint8)
    data = np.packbits(bits.ravel()).tobytes()
    bds = _u(11 + len(data), 3) + bytes([0]) + _s(0, 2) + ref + bytes([nbits]) + data
    body = pds + gds + bds + b"7777"
    return b"GRIB" + _u(8 + len(body), 3) + bytes([1]) + body


def test_ibm_float_decodes_known_values():
    assert nmme.ibm_float(bytes.fromhex("42640000")) == 100.0
    assert nmme.ibm_float(bytes.fromhex("c276a000")) == -118.625
    assert nmme.ibm_float(bytes.fromhex("c1200000")) == -2.0


def test_read_grib1_unpacks_values_and_target_months(tmp_path):
    june = np.arange(NI * NJ) % 16
    july = (np.arange(NI * NJ) // 7) % 16
    path = tmp_path / "f.grb"
    path.write_bytes(_grib1(1, june) + _grib1(2, july))
    fields = nmme.read_grib1(path)
    assert list(fields) == ["2016-06", "2016-07"]  # reference May 2016, P1 = 1 and 2
    assert fields["2016-06"].shape == (NJ, NI)
    np.testing.assert_allclose(fields["2016-06"].ravel(), (-2 + june) / 10)
    np.testing.assert_allclose(fields["2016-07"].ravel(), (-2 + july) / 10)


@pytest.mark.parametrize("kwargs", [{"param": 61}, {"flag": 0xC0}])
def test_read_grib1_stops_on_layouts_it_does_not_handle(tmp_path, kwargs):
    path = tmp_path / "f.grb"
    path.write_bytes(_grib1(1, np.zeros(NI * NJ, dtype=int), **kwargs))
    with pytest.raises(ValueError):
        nmme.read_grib1(path)


def test_read_netcdf_maps_target_months(tmp_path):
    path = tmp_path / "f.nc"
    with netcdf_file(path, "w") as f:
        for name, n in [("lon", NI), ("lat", NJ), ("target", 12)]:
            f.createDimension(name, n)
        f.createVariable("lon", "f", ("lon",))[:] = np.arange(NI)
        f.createVariable("lat", "f", ("lat",))[:] = 90 - np.arange(NJ)
        t = f.createVariable("target", "f", ("target",))
        t[:] = 712 + np.arange(12)  # May 2019 onwards
        t.units = "months since 1960-01-01 00:00:00"
        v = f.createVariable("fcst", "f", ("target", "lat", "lon"))
        v[:] = (np.arange(12) * 1e-6)[:, None, None] * np.ones((12, NJ, NI))
        v.units = "mm/s"
    fields = nmme.read_netcdf(path)
    assert list(fields)[:2] == ["2019-05", "2019-06"] and list(fields)[-1] == "2020-04"
    np.testing.assert_allclose(fields["2019-09"], 4e-6, rtol=1e-6)


def test_season_anomaly_weights_months_by_days():
    fields = {f"2019-{m:02d}": np.full((NJ, NI), k * 1e-5) for k, m in enumerate(nmme.SEASON, start=1)}
    expected = 86400 * (30 * 1 + 31 * 2 + 31 * 3 + 30 * 4) * 1e-5 / 122
    np.testing.assert_allclose(nmme.season_anomaly(fields, 2019), expected)


def test_cell_weights_use_overlap_area_and_latitude():
    w = nmme.cell_weights(box(24.0, 5.0, 25.0, 6.0))  # a quarter of each of four cells
    assert sorted(zip(w["row"], w["col"], strict=True)) == [(84, 24), (84, 25), (85, 24), (85, 25)]
    assert w["weight"].sum() == pytest.approx(1.0)
    by_row = w.groupby("row")["weight"]
    assert (by_row.nunique() == 1).all()  # same latitude, same weight
    assert by_row.first()[85] / by_row.first()[84] == pytest.approx(
        np.cos(np.radians(5)) / np.cos(np.radians(6))
    )


def test_county_values_and_missing_cells():
    field = np.zeros((NJ, NI))
    field[85, 24], field[84, 24] = 1.0, 3.0
    w = {"A": pd.DataFrame({"row": [85, 84], "col": [24, 24], "weight": [0.75, 0.25]})}
    assert nmme.county_values(field, w)["A"] == pytest.approx(1.5)
    field[84, 24] = np.nan
    with pytest.raises(ValueError):
        nmme.county_values(field, w)


def test_check_values_rejects_fill_values():
    fields = {f"2019-{m:02d}": np.zeros((NJ, NI)) for m in nmme.SEASON}
    nmme.check_values(fields, 2019)
    fields["2019-08"][85, 30] = 9.999e20
    with pytest.raises(ValueError):
        nmme.check_values(fields, 2019)


def test_feature_is_used_at_june_rounds_only():
    values = {2019: pd.Series({"A": 0.5, "B": -0.2})}
    out = nmme.feature(values, ["2019-02", "2019-06", "2019-10"], ["A", "B"]).set_index(
        ["forecast_round", "county_code"]
    )[nmme.COLUMN]
    assert out[("2019-06", "A")] == 0.5 and out[("2019-06", "B")] == -0.2
    assert (out.drop(index="2019-06", level=0) == 0).all()


def test_feature_respects_the_cutoff(monkeypatch):
    monkeypatch.setattr(nmme, "ISSUE_MONTH", 6)  # a forecast made in June is after the June round's cut-off
    with pytest.raises(ValueError):
        nmme.feature({2019: pd.Series({"A": 0.5})}, ["2019-06"], ["A"])
