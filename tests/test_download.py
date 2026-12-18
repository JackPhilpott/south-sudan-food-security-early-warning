import hashlib

import pytest

from ssd_ews import download as D


def entry(file="ipc/a.csv", sha="ab" * 32, n="10"):
    return {
        "source": "ipc",
        "file": file,
        "url": "https://x/a.csv",
        "bytes": n,
        "sha256": sha,
        "retrieved_utc": "2026-12-18T00:00:00Z",
        "note": "",
    }


def test_sha256_file_matches_hashlib(tmp_path):
    p = tmp_path / "f.bin"
    p.write_bytes(b"hello world" * 1000)
    assert D.sha256_file(p, chunk_size=7) == hashlib.sha256(b"hello world" * 1000).hexdigest()


def test_manifest_round_trip_sorted_with_lf_endings(tmp_path):
    path = tmp_path / "manifest.csv"
    rows = {"b.csv": entry("b.csv"), "a.csv": entry("a.csv")}
    D.write_manifest(rows, path)
    raw = path.read_bytes()
    assert b"\r\n" not in raw
    assert raw.splitlines()[1].startswith(b"ipc,a.csv")
    assert D.read_manifest(path) == {k: rows[k] for k in ["a.csv", "b.csv"]}


def test_read_manifest_missing_file_is_empty(tmp_path):
    assert D.read_manifest(tmp_path / "none.csv") == {}


def test_check_pin_pins_a_new_file():
    m = {}
    r = D.check_pin(m, entry())
    assert r.status == "pinned" and m["ipc/a.csv"]["sha256"] == "ab" * 32


def test_check_pin_matches_case_insensitively():
    m = {"ipc/a.csv": entry(sha="AB" * 32)}
    assert D.check_pin(m, entry(sha="ab" * 32)).status == "match"


def test_check_pin_mismatch_leaves_manifest_alone():
    m = {"ipc/a.csv": entry(sha="ab" * 32)}
    r = D.check_pin(m, entry(sha="cd" * 32))
    assert r.status == "mismatch" and "--repin" in r.message
    assert m["ipc/a.csv"]["sha256"] == "ab" * 32


def test_check_pin_repin_replaces_entry():
    m = {"ipc/a.csv": entry(sha="ab" * 32)}
    assert D.check_pin(m, entry(sha="cd" * 32), repin=True).status == "repinned"
    assert m["ipc/a.csv"]["sha256"] == "cd" * 32


def test_unpinned_files_finds_missing_changed_and_unlisted(tmp_path):
    (tmp_path / "ok.csv").write_bytes(b"a")
    (tmp_path / "changed.csv").write_bytes(b"new")
    (tmp_path / "unlisted.csv").write_bytes(b"x")
    manifest = {
        "ok.csv": entry("ok.csv", sha=hashlib.sha256(b"a").hexdigest().upper()),
        "changed.csv": entry("changed.csv", sha=hashlib.sha256(b"old").hexdigest()),
        "missing.csv": entry("missing.csv"),
    }
    files = ["ok.csv", "changed.csv", "missing.csv", "unlisted.csv"]
    assert D.unpinned_files(files, manifest, raw=tmp_path) == ["changed.csv", "missing.csv", "unlisted.csv"]


def package(*resources, success=True):
    return {"success": success, "result": {"name": "ds", "resources": list(resources)}}


def test_find_resource_by_name():
    r = D.find_resource(package({"name": "a.csv", "url": "https://h/a.csv"}, {"name": "b"}), "a.csv")
    assert r["url"] == "https://h/a.csv"


@pytest.mark.parametrize(
    "pkg",
    [
        package({"name": "b.csv", "url": "https://h/b"}),
        package({"name": "a.csv", "url": "https://h/1"}, {"name": "a.csv", "url": "https://h/2"}),
        package({"name": "a.csv", "url": "http://h/a"}),
        package(success=False),
    ],
)
def test_find_resource_refuses_missing_duplicate_insecure_or_failed(pkg):
    with pytest.raises(ValueError):
        D.find_resource(pkg, "a.csv")


def test_source_files_builds_urls_from_base_and_path():
    cfg = {
        "sources": {
            "fm": {"base_url": "https://raw/x/", "files": [{"file": "fm/a.csv", "path": "out/a.csv"}]}
        }
    }
    assert D.source_files(cfg, "fm")[0]["url"] == "https://raw/x/out/a.csv"


def test_source_files_needs_a_location():
    cfg = {"sources": {"s": {"files": [{"file": "s/a.csv"}]}}}
    with pytest.raises(ValueError):
        D.source_files(cfg, "s")
