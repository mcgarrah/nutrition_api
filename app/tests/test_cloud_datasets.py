"""Reject corrupt or unexpectedly large cloud snapshots before publication."""
import hashlib
import io
import json
import lzma
import sqlite3

import pytest

from scripts import prepare_cloud_datasets as cloud


def snapshot(tmp_path, name="fdc"):
    db_path = tmp_path / "source.sqlite3"
    with sqlite3.connect(db_path) as db:
        db.execute(f"CREATE TABLE {name}_metadata (key TEXT, value TEXT)")
        db.execute(f"INSERT INTO {name}_metadata VALUES (?, ?)",
                   ("dataset", "snapshot-2026-10-29"))
    data = lzma.compress(db_path.read_bytes())
    entry = {"name": name, "url": "https://github.com/example/repo/releases/download/v1/db.xz",
             "archive_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
             "max_database_bytes": 1000000, "dataset_date": "2026-10-29"}
    return entry, data


def test_verified_snapshot_is_readable(tmp_path):
    entry, data = snapshot(tmp_path)
    archive = tmp_path / "db.xz"
    archive.write_bytes(data)
    target = tmp_path / "result.sqlite3"
    assert cloud.expand(entry, archive, target) == target.stat().st_size


@pytest.mark.parametrize("field,value", [
    ("max_database_bytes", 1),
    ("dataset_date", "2099-01-01"),
])
def test_wrong_date_or_expansion_limit_fails(tmp_path, field, value):
    entry, data = snapshot(tmp_path)
    entry[field] = value
    archive = tmp_path / "db.xz"
    archive.write_bytes(data)
    with pytest.raises(ValueError):
        cloud.expand(entry, archive, tmp_path / "result.sqlite3")


@pytest.mark.parametrize("bad_size", [False, True])
def test_download_rejects_changed_asset(monkeypatch, tmp_path, bad_size):
    entry, data = snapshot(tmp_path)
    if bad_size:
        entry["archive_bytes"] -= 1
    else:
        entry["sha256"] = "0" * 64
    response = io.BytesIO(data)
    response.url = entry["url"]
    monkeypatch.setattr(cloud, "urlopen", lambda *a, **k: response)
    monkeypatch.setattr(cloud.time, "sleep", lambda _: None)
    with pytest.raises(ValueError):
        cloud.download(entry, tmp_path / "download.xz")


def test_oversized_manifest_rejected_before_network(tmp_path, monkeypatch):
    entry, _ = snapshot(tmp_path)
    second = dict(entry, name="off", max_database_bytes=cloud.DATA_BUDGET)
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"schema_version": 1, "datasets": [entry, second]}))
    monkeypatch.setattr(cloud, "download", lambda *a: pytest.fail("Download ran"))
    with pytest.raises(ValueError, match="budget"):
        cloud.prepare(manifest, tmp_path / "output")


def test_failed_snapshot_preserves_existing_database(tmp_path, monkeypatch):
    entry, _ = snapshot(tmp_path)
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"schema_version": 1,
                                   "datasets": [entry, dict(entry, name="off")]}))
    output = tmp_path / "output"
    output.mkdir()
    old = output / "fdc.sqlite3"
    old.write_bytes(b"previous verified database")

    def fail(*args):
        raise ValueError("Corrupt asset")

    monkeypatch.setattr(cloud, "download", fail)
    with pytest.raises(ValueError, match="Corrupt"):
        cloud.prepare(manifest, output)
    assert old.read_bytes() == b"previous verified database"
    assert list(output.iterdir()) == [old]
