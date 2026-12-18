"""Download NOAA CPC's NMME May forecasts of monthly rainfall anomalies, 2016-2024 (11 files, 23 MB;
US public domain). The multi-model ensemble mean as issued: GRIB for 2016-2019, NetCDF for
2018-2024 (docs/decisions.md, B15). No account needed.

Usage:  python scripts/download_nmme.py [--repin]
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ssd_ews.download import download_source  # noqa: E402

if __name__ == "__main__":
    sys.exit(download_source("nmme", sys.argv[1:]))
