"""Download open data into data/raw/ and pin each file's SHA-256 in data/manifest.csv.

The pattern follows msna-sampling: a file's SHA-256 is recorded the first time it is downloaded,
and every later download is checked against it. A mismatch stops the script, because it means the
source has republished and the tables built from it would quietly change. `--repin` accepts the
new file after you have looked at it.

Pure helpers (hashing, the manifest, picking an HDX resource) have no network access and are
unit-tested. `fetch` and `hdx_resource` touch the network.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
MANIFEST = ROOT / "data" / "manifest.csv"
CONFIG = ROOT / "config.yml"
HDX_API = "https://data.humdata.org/api/3/action/package_show"
USER_AGENT = "ssd-food-security-early-warning/0.1 (open-data download script)"
MANIFEST_FIELDS = ["source", "file", "url", "bytes", "sha256", "retrieved_utc", "note"]
TIMEOUT_S = 120
ATTEMPTS = 6


# ---------------------------------------------------------------- pure helpers


def sha256_file(path: Path, chunk_size: int = 1 << 20) -> str:
    """The SHA-256 of a file, as lowercase hex."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(chunk_size):
            h.update(chunk)
    return h.hexdigest()


def read_manifest(path: Path = MANIFEST) -> dict[str, dict]:
    """The manifest as {file: row}. An absent manifest is empty."""
    if not path.exists():
        return {}
    with open(path, newline="", encoding="utf-8") as f:
        return {row["file"]: row for row in csv.DictReader(f)}


def write_manifest(rows: dict[str, dict], path: Path = MANIFEST) -> None:
    """Write the manifest sorted by file, with LF line endings so it hashes the same everywhere."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=MANIFEST_FIELDS, lineterminator="\n")
        w.writeheader()
        for key in sorted(rows):
            w.writerow({k: rows[key].get(k, "") for k in MANIFEST_FIELDS})


@dataclass
class PinResult:
    status: str  # "pinned" (new entry), "match", "repinned" or "mismatch"
    message: str


def check_pin(manifest: dict[str, dict], entry: dict, repin: bool = False) -> PinResult:
    """Compare a downloaded file's entry with the manifest, and update the manifest if allowed.

    `entry` has the manifest fields for the file just downloaded. The manifest dict is changed in
    place for "pinned" and "repinned"; it is left alone on "match" and "mismatch".
    """
    key = entry["file"]
    old = manifest.get(key)
    if old is None:
        manifest[key] = entry
        return PinResult("pinned", f"pinned {key} ({entry['sha256'][:12]}...)")
    if old["sha256"].strip().lower() == entry["sha256"].strip().lower():
        return PinResult("match", f"{key}: SHA-256 matches the manifest")
    if repin:
        manifest[key] = entry
        return PinResult("repinned", f"re-pinned {key}: {old['sha256'][:12]}... -> {entry['sha256'][:12]}...")
    return PinResult(
        "mismatch",
        f"SHA-256 mismatch for {key}:\n"
        f"  manifest {old['sha256']} ({old['bytes']} bytes, {old['retrieved_utc']})\n"
        f"  download {entry['sha256']} ({entry['bytes']} bytes)\n"
        "The source has changed (probably republished or updated). Look at the new file, rebuild the\n"
        "tables, compare them, and only then run the script again with --repin.",
    )


def unpinned_files(files: list[str], manifest: dict[str, dict], raw: Path = RAW) -> list[str]:
    """The files (paths under data/raw/) that are missing or don't match their pinned SHA-256.

    The build calls this first, so it never reads a file the manifest doesn't vouch for, such as
    a new version left in data/raw/ by a download that stopped on a mismatch.
    """
    bad = []
    for f in files:
        path = raw / f
        if f not in manifest or not path.exists() or sha256_file(path) != manifest[f]["sha256"].lower():
            bad.append(f)
    return bad


def find_resource(package: dict, name: str) -> dict:
    """The one resource called `name` in an HDX `package_show` response."""
    if not package.get("success"):
        raise ValueError(f"HDX API call failed: {package.get('error')}")
    resources = package["result"].get("resources", [])
    matches = [r for r in resources if r.get("name") == name]
    if len(matches) != 1:
        found = ", ".join(sorted(r.get("name", "?") for r in resources)) or "none"
        raise ValueError(
            f"expected exactly one resource named {name!r} in HDX dataset "
            f"{package['result'].get('name')!r}, found {len(matches)}; resources: {found}"
        )
    resource = matches[0]
    if not str(resource.get("url", "")).startswith("https://"):
        raise ValueError(f"resource {name!r} has no https download URL: {resource.get('url')!r}")
    return resource


def source_files(config: dict, source: str) -> list[dict]:
    """The file list of one source in config.yml, with each file's download URL or HDX lookup."""
    src = config["sources"][source]
    out = []
    for f in src["files"]:
        f = dict(f)
        if "path" in f:
            f["url"] = f"{src['base_url'].rstrip('/')}/{f['path']}"
        if "url" not in f and not ("hdx_dataset" in f and "hdx_resource" in f):
            raise ValueError(f"{source}: {f['file']} needs a url, a path or an HDX dataset and resource")
        out.append(f)
    return out


def parse_args(argv: list[str] | None, description: str) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument(
        "--repin",
        action="store_true",
        help="accept files whose SHA-256 differs from data/manifest.csv and record the new one",
    )
    return parser.parse_args(argv)


# ---------------------------------------------------------------- network


def _request(url: str, headers: dict | None = None, method: str = "GET") -> urllib.request.Request:
    return urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})}, method=method)


def hdx_resource(dataset: str, name: str) -> dict:
    """Look up a file on HDX by dataset and resource name."""
    with urllib.request.urlopen(_request(f"{HDX_API}?id={dataset}"), timeout=TIMEOUT_S) as r:
        package = json.load(r)
    return find_resource(package, name)


def fetch(url: str, dest: Path) -> None:
    """Download `url` to `dest`, resuming an interrupted download where the server allows it.

    The file is written to `<dest>.part` and moved into place only when complete.
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    part.unlink(missing_ok=True)
    for attempt in range(1, ATTEMPTS + 1):
        have = part.stat().st_size if part.exists() else 0
        headers = {"Range": f"bytes={have}-"} if have else {}
        try:
            with urllib.request.urlopen(_request(url, headers), timeout=TIMEOUT_S) as r:
                total = r.headers.get("Content-Length")
                mode = "ab" if have and r.status == 206 else "wb"
                with open(part, mode) as f:
                    while chunk := r.read(1 << 16):
                        f.write(chunk)
            if total is None or part.stat().st_size >= int(total) + (have if mode == "ab" else 0):
                part.replace(dest)
                return
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            print(f"  attempt {attempt} failed ({e}); retrying", flush=True)
            time.sleep(min(30, 2**attempt))
    raise RuntimeError(f"could not download {url} after {ATTEMPTS} attempts")


def download_source(source: str, argv: list[str] | None = None) -> int:
    """Download every file of one source in config.yml and check or pin its SHA-256.

    Returns 0 if every file matches or was pinned, 1 if any file did not match the manifest.
    """
    args = parse_args(argv, f"Download the {source} files into data/raw/.")
    config = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    manifest = read_manifest()
    failed = False
    for f in source_files(config, source):
        dest = RAW / f["file"]
        pinned = manifest.get(f["file"])
        if pinned and dest.exists() and sha256_file(dest) == pinned["sha256"]:
            print(f"  already downloaded: {f['file']} (SHA-256 matches the manifest)", flush=True)
            continue
        note = ""
        if "hdx_dataset" in f:
            res = hdx_resource(f["hdx_dataset"], f["hdx_resource"])
            url = res["url"]
            note = (
                f"HDX {f['hdx_dataset']} / {f['hdx_resource']}, last modified {res.get('last_modified', '?')}"
            )
        else:
            url = f["url"]
        print(f"  downloading {f['file']}", flush=True)
        fetch(url, dest)
        entry = {
            "source": source,
            "file": f["file"],
            "url": url,
            "bytes": str(dest.stat().st_size),
            "sha256": sha256_file(dest),
            "retrieved_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "note": note,
        }
        result = check_pin(manifest, entry, repin=args.repin)
        print(f"  {result.message}", flush=True)
        failed |= result.status == "mismatch"
    write_manifest(manifest)
    return 1 if failed else 0
