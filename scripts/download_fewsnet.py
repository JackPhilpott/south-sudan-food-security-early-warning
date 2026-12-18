"""Download FEWS NET acute food insecurity classifications for South Sudan, by county, from 2011, and its
population estimates, from the FEWS NET Data Warehouse API (no key). The API returns the live
series, so a new FEWS NET report changes the file and the SHA-256 check stops: re-pin with --repin.

Usage:  python scripts/download_fewsnet.py [--repin]
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ssd_ews.download import download_source  # noqa: E402

if __name__ == "__main__":
    sys.exit(download_source("fewsnet", sys.argv[1:]))
