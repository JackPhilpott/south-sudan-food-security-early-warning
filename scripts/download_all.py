"""Run every download script in turn and report which sources failed.

Usage:  python scripts/download_all.py [--repin]
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ssd_ews.download import download_source  # noqa: E402

SOURCES = ["ipc", "fewsnet", "wfp_prices", "ucdp", "population", "flood_monitor", "nmme"]

if __name__ == "__main__":
    failed = []
    for source in SOURCES:
        print(f"{source}:", flush=True)
        if download_source(source, sys.argv[1:]):
            failed.append(source)
    if failed:
        sys.exit(f"SHA-256 mismatch in: {', '.join(failed)}")
