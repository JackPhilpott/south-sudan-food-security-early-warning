import hashlib

import pytest

from ssd_ews import freeze as F


def test_hash_ignores_crlf_line_endings(tmp_path):
    (tmp_path / "lf.md").write_bytes(b"a\nb\n")
    (tmp_path / "crlf.md").write_bytes(b"a\r\nb\r\n")
    assert F.sha256_lf(tmp_path / "lf.md") == F.sha256_lf(tmp_path / "crlf.md")
    assert F.sha256_lf(tmp_path / "lf.md") == (hashlib.sha256(b"a\nb\n").hexdigest(), 4)


def test_record_then_check(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "design.md").write_text("rule\n", encoding="utf-8")
    (tmp_path / "data.csv").write_text("x\n1\n", encoding="utf-8")
    dest = tmp_path / "freeze.csv"
    rows = F.record(tmp_path, ["docs/design.md", "data.csv"], dest, "2026-12-18T21:00:00+03:00")
    assert [r["file"] for r in rows] == ["docs/design.md", "data.csv"]
    assert F.read(dest) == rows
    assert F.changed(tmp_path, dest) == []

    (tmp_path / "data.csv").write_text("x\n2\n", encoding="utf-8")
    (tmp_path / "docs" / "design.md").unlink()
    assert F.changed(tmp_path, dest) == ["docs/design.md", "data.csv"]


def test_a_freeze_is_recorded_once(tmp_path):
    (tmp_path / "a.md").write_text("a\n", encoding="utf-8")
    dest = tmp_path / "freeze.csv"
    F.record(tmp_path, ["a.md"], dest, "t1")
    with pytest.raises(FileExistsError):
        F.record(tmp_path, ["a.md"], dest, "t2")
    assert F.read(dest)[0]["recorded"] == "t1"


def test_read_rejects_other_files(tmp_path):
    p = tmp_path / "other.csv"
    p.write_text("file,sha256\na.md,00\n", encoding="utf-8")
    with pytest.raises(ValueError):
        F.read(p)
