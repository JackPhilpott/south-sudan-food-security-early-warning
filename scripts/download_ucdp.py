"""Download UCDP Georeferenced Event Dataset 26.1 (global, 1989-2025, 39 MB zip) and the 2026 Candidate
Events releases (CC BY 4.0). The UCDP API needs a token; the bulk files do not.

Usage:  python scripts/download_ucdp.py [--repin]
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ssd_ews.download import download_source  # noqa: E402

if __name__ == "__main__":
    sys.exit(download_source("ucdp", sys.argv[1:]))
