"""Prepare pinned, verified SQLite snapshots at image build time.

Downloads are limited to 1 MiB/s. No credentials or runtime network fetches
are needed. Archives and incomplete databases are removed on failure.
"""
import argparse
import hashlib
import json
import lzma
import os
from pathlib import Path
import sqlite3
import tempfile
import time
from urllib.parse import urlparse
from urllib.request import urlopen

RATE = 1024 * 1024
DATA_BUDGET = 3 * 1024 ** 3
TABLES = {"fdc": "fdc_metadata", "off": "off_metadata"}


def download(entry, target):
    url = entry["url"]
    if urlparse(url).scheme != "https" or urlparse(url).hostname != "github.com":
        raise ValueError("Snapshots must use HTTPS GitHub release URLs")
    digest = hashlib.sha256()
    size = 0
    started = time.monotonic()
    with urlopen(url, timeout=60) as response, target.open("wb") as dest:
        if urlparse(response.url).scheme != "https":
            raise ValueError("Snapshot redirect must remain HTTPS")
        while chunk := response.read(64 * 1024):
            size += len(chunk)
            if size > entry["archive_bytes"]:
                raise ValueError("Archive exceeds pinned size")
            digest.update(chunk)
            dest.write(chunk)
            time.sleep(max(0, size / RATE - (time.monotonic() - started)))
    if size != entry["archive_bytes"] or digest.hexdigest() != entry["sha256"]:
        raise ValueError("Archive size or SHA-256 does not match manifest")


def expand(entry, archive, target):
    size = 0
    with lzma.open(archive, "rb") as source, target.open("wb") as dest:
        while chunk := source.read(1024 * 1024):
            size += len(chunk)
            if size > entry["max_database_bytes"]:
                raise ValueError("Expanded database exceeds size limit")
            dest.write(chunk)
    with sqlite3.connect(f"{target.as_uri()}?mode=ro", uri=True) as db:
        if db.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
            raise ValueError("Snapshot failed SQLite quick_check")
        metadata = dict(db.execute(f"SELECT key, value FROM {TABLES[entry['name']]}"))
        if not any(entry["dataset_date"] in str(v) for v in metadata.values()):
            raise ValueError("Snapshot dataset date does not match manifest")
    return size


def prepare(manifest_path, output):
    manifest = json.loads(manifest_path.read_text())
    entries = manifest["datasets"]
    if manifest["schema_version"] != 1 or sorted(e["name"] for e in entries) != ["fdc", "off"]:
        raise ValueError("Manifest must pin exactly one FDC and one OFF snapshot")
    if sum(e["max_database_bytes"] for e in entries) > DATA_BUDGET:
        raise ValueError("Dataset limits exceed cloud disk budget")
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    for entry in entries:
        print(f"Preparing {entry['name']} {entry['dataset_date']}", flush=True)
        with tempfile.TemporaryDirectory(prefix="snapshot-", dir=output) as scratch:
            archive = Path(scratch) / "snapshot.xz"
            partial = Path(scratch) / "snapshot.sqlite3"
            download(entry, archive)
            size = expand(entry, archive, partial)
            os.replace(partial, output / f"{entry['name']}.sqlite3")
        print(f"Verified {entry['name']}: {size} bytes", flush=True)
    total = sum(p.stat().st_size for p in output.glob("*.sqlite3"))
    if total > DATA_BUDGET:
        raise ValueError("Databases exceed cloud disk budget including GPC")
    print(f"Total SQLite bytes: {total}; budget: {DATA_BUDGET}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    prepare(args.manifest, args.output)
