"""Freeze files before a one-time score: record their SHA-256 first, check them just before scoring.

The test rounds are scored once, against the design as it stood before (docs/decisions.md, D13 and
B16). `record` writes each file's hash to a CSV that it never overwrites; `changed` lists the files
that no longer match it.

A hash is taken over the file's bytes with CRLF line endings turned into LF, so a Windows checkout,
where git may write CRLF, hashes like the copy git stores. For a committed file it equals
`git show <commit>:<file> | sha256sum`.
"""

from __future__ import annotations

import csv
import hashlib
from collections.abc import Iterable
from pathlib import Path

FIELDS = ["file", "sha256", "bytes", "recorded"]


def sha256_lf(path: Path) -> tuple[str, int]:
    """SHA-256 (lowercase hex) and length of the file's bytes, with CRLF turned into LF."""
    data = Path(path).read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest(), len(data)


def record(root: Path, files: Iterable[str], dest: Path, when: str) -> list[dict[str, str]]:
    """Hash every file (a path relative to `root`) into `dest`, stamped `when`. Refuses to
    overwrite `dest`: a freeze is recorded once."""
    if dest.exists():
        raise FileExistsError(f"{dest.name} exists already: the files were frozen before")
    rows = []
    for f in files:
        digest, size = sha256_lf(root / f)
        rows.append({"file": f, "sha256": digest, "bytes": str(size), "recorded": when})
    with open(dest, "x", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return rows


def read(path: Path) -> list[dict[str, str]]:
    with open(path, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    if not rows or list(rows[0]) != FIELDS:
        raise ValueError(f"{Path(path).name} is not a freeze record")
    return rows


def changed(root: Path, record_path: Path) -> list[str]:
    """The recorded files that are missing or whose hash differs from the record."""
    out = []
    for r in read(record_path):
        p = root / r["file"]
        if not p.exists() or sha256_lf(p)[0] != r["sha256"]:
            out.append(r["file"])
    return out
