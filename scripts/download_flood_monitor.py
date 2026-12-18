"""Download County-by-month rainfall, NDVI and open-water tables and the county boundaries from
south-sudan-flood-drought-monitor v1.0, read from GitHub at a fixed commit (ODbL 1.0).

Usage:  python scripts/download_flood_monitor.py [--repin]
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ssd_ews.download import download_source  # noqa: E402

if __name__ == "__main__":
    sys.exit(download_source("flood_monitor", sys.argv[1:]))
