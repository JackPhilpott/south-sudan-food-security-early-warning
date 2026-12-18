"""NOAA NMME seasonal forecasts: the May forecast's June-September rainfall anomaly by county (B15).

NOAA's Climate Prediction Center (CPC) publishes the multi-model ensemble mean of each month's
precipitation-rate anomaly (mm/s) on a global 1° grid: latitude 90 to -90, longitude 0 to 359,
cells centred on whole degrees. The May forecasts exist as NetCDF (classic format) from 2018 and
only as GRIB edition 1 before that. Both are read here without extra libraries: NetCDF with scipy,
GRIB with the small decoder below. The decoder reads only what CPC's files use (a regular
latitude-longitude grid, simple packing, no bitmap) and stops on anything else.

`nmme_rain_anom_jun_sep` is the forecast's mean anomaly over June to September in mm a day, each
month weighted by its days, averaged over the grid cells a county overlaps (weighted by overlap
area). It is used at the June forecast round only and is 0 at the other rounds.
"""

from __future__ import annotations

import calendar
from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.io import netcdf_file
from shapely.geometry import box

from ssd_ews import timeline as T

COLUMN = "nmme_rain_anom_jun_sep"
SEASON = (6, 7, 8, 9)  # June to September
ISSUE_MONTH = 5  # the forecast made in May, out by 9 May (B15)
FORECAST_ROUND_MONTH = 6  # used by the forecast made at the June round only
YEARS = range(2016, 2025)
GRIB_YEARS = range(2016, 2020)  # NetCDF exists from 2018; 2018-2019 are read in both formats
NETCDF_YEARS = range(2018, 2025)
SECONDS_PER_DAY = 86400
GRIB_PRATE = 59  # GRIB1 table 2: precipitation rate, kg m-2 s-1 (= mm/s)
MAX_ABS_MM_S = 1e-3  # 86 mm a day: an anomaly beyond this is a fill value, not a forecast
GRID = (181, 360)


def grib_file(year: int) -> str:
    return f"nmme/prate.{year}050800.ENSMEAN.ensmean.anom.1x1.grb"


def netcdf_file_name(year: int) -> str:
    return f"nmme/NMME.prate.{year}05.ENSMEAN.anom.nc"


def files() -> list[str]:
    return [*(grib_file(y) for y in GRIB_YEARS), *(netcdf_file_name(y) for y in NETCDF_YEARS)]


# --- reading -----------------------------------------------------------------------------------


def _uint(b: bytes) -> int:
    return int.from_bytes(b, "big")


def _sint(b: bytes) -> int:
    """GRIB1 signed integers: the top bit is the sign, the other bits the magnitude."""
    v = _uint(b)
    top = 1 << (8 * len(b) - 1)
    return -(v - top) if v & top else v


def ibm_float(b: bytes) -> float:
    """An IBM single-precision float, as GRIB1 stores reference values: a sign bit, a base-16
    exponent biased by 64 and a 24-bit fraction."""
    sign = -1.0 if b[0] & 0x80 else 1.0
    return sign * (_uint(b[1:4]) / float(1 << 24)) * 16.0 ** ((b[0] & 0x7F) - 64)


def _grib1_message(msg: bytes) -> tuple[str, np.ndarray]:
    """(target month 'YYYY-MM', field) from one GRIB1 message holding a monthly mean."""
    pds = msg[8:]
    n_pds = _uint(pds[0:3])
    if not pds[7] & 0x80 or pds[7] & 0x40:
        raise ValueError("expected a grid description and no bitmap")
    if pds[8] != GRIB_PRATE:
        raise ValueError(f"expected precipitation rate (parameter {GRIB_PRATE}), got {pds[8]}")
    unit, p1, p2, time_range = pds[17], pds[18], pds[19], pds[20]
    if unit != 3 or time_range != 3 or p2 != p1 + 1:
        raise ValueError("expected a monthly mean: unit month, average from P1 to P1 + 1")
    ref = pd.Period(year=(pds[24] - 1) * 100 + pds[12], month=pds[13], freq="M")
    decimal_scale = _sint(pds[26:28])

    gds = msg[8 + n_pds :]
    n_gds = _uint(gds[0:3])
    ni, nj = _uint(gds[6:8]), _uint(gds[8:10])
    grid = (gds[5], ni, nj, _sint(gds[10:13]), _sint(gds[13:16]), _sint(gds[17:20]), gds[27])
    if grid != (0, 360, 181, 90000, 0, -90000, 0):
        raise ValueError(f"expected CPC's global 1° latitude-longitude grid from 90N, 0E; got {grid}")

    bds = gds[n_gds:]
    n_bds = _uint(bds[0:3])
    if bds[3] >> 4:
        raise ValueError("expected simple packing of grid-point values")
    binary_scale, ref_value, nbits = _sint(bds[4:6]), ibm_float(bds[6:10]), bds[10]
    n = ni * nj
    if nbits == 0:
        packed = np.zeros(n)
    else:
        bits = np.unpackbits(np.frombuffer(bds[11:n_bds], dtype=np.uint8))
        if len(bits) < n * nbits:
            raise ValueError("GRIB data section too short")
        weights = 1 << np.arange(nbits - 1, -1, -1, dtype=np.int64)
        packed = bits[: n * nbits].reshape(n, nbits).astype(np.int64) @ weights
    values = (ref_value + packed * 2.0**binary_scale) / 10.0**decimal_scale
    return str(ref + p1), values.reshape(nj, ni)


def read_grib1(path: Path) -> dict[str, np.ndarray]:
    """{target month 'YYYY-MM': field in mm/s} from a CPC GRIB1 file of monthly means."""
    data = Path(path).read_bytes()
    fields: dict[str, np.ndarray] = {}
    pos = data.find(b"GRIB")
    while pos >= 0:
        if data[pos + 7] != 1:
            raise ValueError("not GRIB edition 1")
        msg = data[pos : pos + _uint(data[pos + 4 : pos + 7])]
        if msg[-4:] != b"7777":
            raise ValueError("GRIB message does not end in 7777")
        month, field = _grib1_message(msg)
        if month in fields:
            raise ValueError(f"two GRIB messages for {month}")
        fields[month] = field
        pos = data.find(b"GRIB", pos + len(msg))
    if not fields:
        raise ValueError(f"no GRIB messages in {path}")
    return fields


def read_netcdf(path: Path) -> dict[str, np.ndarray]:
    """{target month 'YYYY-MM': field in mm/s} from a CPC NMME NetCDF file."""
    with netcdf_file(path, "r", mmap=False) as f:
        target = f.variables["target"]
        units = (target.units.decode(), f.variables["fcst"].units.decode())
        lat = np.array(f.variables["lat"][:], dtype=float)
        lon = np.array(f.variables["lon"][:], dtype=float)
        months = np.array(target[:], dtype=float)
        fcst = np.array(f.variables["fcst"][:], dtype=float)
    # CPC's files say 00:00:00 or 12:00:00 on 1 January 1960; either way whole months count from
    # January 1960.
    if not units[0].startswith("months since 1960-01-01") or units[1] != "mm/s":
        raise ValueError(f"unexpected units {units}")
    if not np.array_equal(months, np.round(months)):
        raise ValueError("target months are not whole months")
    if not (np.array_equal(lat, 90.0 - np.arange(181)) and np.array_equal(lon, np.arange(360.0))):
        raise ValueError("expected CPC's global 1° grid from 90N, 0E")
    base = pd.Period("1960-01", freq="M")
    return {str(base + int(m)): fcst[i] for i, m in enumerate(months)}


# --- the input -----------------------------------------------------------------------------------


def season_anomaly(fields: Mapping[str, np.ndarray], year: int) -> np.ndarray:
    """Mean anomaly over June to September of `year`, in mm a day; each month weighted by its days."""
    days = np.array([calendar.monthrange(year, m)[1] for m in SEASON], dtype=float)
    stack = np.stack([fields[f"{year}-{m:02d}"] for m in SEASON])
    return SECONDS_PER_DAY * np.tensordot(days / days.sum(), stack, axes=1)


def cell_weights(geometry) -> pd.DataFrame:
    """The grid cells a county overlaps: row (latitude 90 to -90) and column (longitude 0 to 359) in
    CPC's grid, and weight: overlap area in square degrees times the cosine of the cell's latitude
    (so the cell's true area), summing to 1."""
    minx, miny, maxx, maxy = geometry.bounds
    rows = []
    for lat in range(int(np.floor(miny + 0.5)), int(np.ceil(maxy - 0.5)) + 1):
        for lon in range(int(np.floor(minx + 0.5)), int(np.ceil(maxx - 0.5)) + 1):
            area = geometry.intersection(box(lon - 0.5, lat - 0.5, lon + 0.5, lat + 0.5)).area
            if area > 0:
                rows.append({"row": 90 - lat, "col": lon % 360, "weight": area * np.cos(np.radians(lat))})
    w = pd.DataFrame(rows, columns=["row", "col", "weight"])
    if w.empty:
        raise ValueError("county overlaps no grid cell")
    w["weight"] /= w["weight"].sum()
    return w


def county_values(field: np.ndarray, weights: Mapping[str, pd.DataFrame]) -> pd.Series:
    """Each county's area-weighted mean of `field`."""
    if field.shape != GRID:
        raise ValueError(f"expected a {GRID} grid, got {field.shape}")
    out = {}
    for code, w in weights.items():
        v = field[w["row"].to_numpy(), w["col"].to_numpy()]
        if not np.isfinite(v).all():
            raise ValueError(f"missing forecast values in county {code}")
        out[code] = float(v @ w["weight"].to_numpy())
    return pd.Series(out, dtype=float)


def check_values(fields: Mapping[str, np.ndarray], year: int) -> None:
    """Stop if a season month is missing or holds fill values in South Sudan's box."""
    for m in SEASON:
        f = fields.get(f"{year}-{m:02d}")
        if f is None:
            raise ValueError(f"no forecast for {year}-{m:02d}")
        ssd = f[90 - 13 : 90 - 2, 23:37]  # 13N to 3N, 23E to 36E
        if not (np.isfinite(ssd).all() and (np.abs(ssd) < MAX_ABS_MM_S).all()):
            raise ValueError(f"fill values in South Sudan in the forecast for {year}-{m:02d}")


def feature(values: Mapping[int, pd.Series], rounds: Sequence[str], counties: Sequence[str]) -> pd.DataFrame:
    """`nmme_rain_anom_jun_sep` for every county and forecast round: at a June round, that year's
    May forecast (May data, so within the round's cut-off); 0 at the other rounds."""
    out = []
    for r in rounds:
        year, month = int(r[:4]), int(r[5:7])
        if month == FORECAST_ROUND_MONTH:
            T.check_cutoff([f"{year}-{ISSUE_MONTH:02d}"], r)
            v = values[year].reindex(list(counties))
            if v.isna().any():
                raise ValueError(f"no forecast value for some counties at round {r}")
            col = v.to_numpy(dtype=float)
        else:
            col = np.zeros(len(counties))
        out.append(pd.DataFrame({"county_code": list(counties), "forecast_round": r, COLUMN: col}))
    return pd.concat(out, ignore_index=True)
