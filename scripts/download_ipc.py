"""Download IPC acute food insecurity for South Sudan (CC0, via HDX): the area-level file for analyses from
March 2022, the latest analysis as GeoJSON with each area's phase, the 2017-2023 workbook of all
countries (South Sudan analyses from January 2017, with each area's phase) and HDX HAPI's copy of
the same figures with COD-AB county codes.

Usage:  python scripts/download_ipc.py [--repin]
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ssd_ews.download import download_source  # noqa: E402

if __name__ == "__main__":
    sys.exit(download_source("ipc", sys.argv[1:]))
