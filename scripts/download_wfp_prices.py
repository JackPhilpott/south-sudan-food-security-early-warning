"""Download WFP market prices and market list for South Sudan (CC BY-IGO, via HDX).

Usage:  python scripts/download_wfp_prices.py [--repin]
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ssd_ews.download import download_source  # noqa: E402

if __name__ == "__main__":
    sys.exit(download_source("wfp_prices", sys.argv[1:]))
