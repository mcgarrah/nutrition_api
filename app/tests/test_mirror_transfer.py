"""Offline coverage for bounded transfers and release-upload credential scope."""
import io
import json
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import mirror_transfer as transfer  # noqa: E402


def test_copy_stream_caps_rate_and_preserves_bytes(monkeypatch):
    clock = [0.0]
    sleeps = []

    def sleep(delay):
        sleeps.append(delay)
        clock[0] += delay

    monkeypatch.setattr(transfer.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(transfer.time, "sleep", sleep)
    content = b"x" * (transfer.BYTES_PER_SECOND + 123)
    dest = io.BytesIO()
    assert transfer.copy_stream(io.BytesIO(content), dest) == len(content)
    assert dest.getvalue() == content
    assert sum(sleeps) == pytest.approx(len(content) / transfer.BYTES_PER_SECOND)


def test_upload_uses_verified_github_host_and_streams_secret_privately(tmp_path, monkeypatch):
    archive = tmp_path / "fdc.sqlite3.xz"
    archive.write_bytes(b"archive")
    release = {
        "upload_url": (
            "https://uploads.github.com/repos/mcgarrah/nutrition_api/"
            "releases/1/assets{?name,label}"
        ),
        "assets": [],
    }
    commands = []

    def output(command, **kwargs):
        commands.append(command)
        return "test-token" if command[1:3] == ["auth", "token"] else json.dumps(release)

    monkeypatch.setattr(transfer.subprocess, "check_output", output)
    conn = Mock()
    conn.getresponse.return_value.status = 201
    conn.getresponse.return_value.read.return_value = json.dumps({"size": 7}).encode()
    connect = Mock(return_value=conn)
    monkeypatch.setattr(transfer.http.client, "HTTPSConnection", connect)
    transfer.upload_release_asset("fdc-2026-10-29", archive)
    connect.assert_called_once_with("uploads.github.com", timeout=120)
    conn.send.assert_called_once_with(b"archive")
    conn.close.assert_called_once()
    assert "test-token" not in str(commands)


def test_upload_rejects_unexpected_host_before_request(tmp_path, monkeypatch):
    monkeypatch.setattr(transfer.subprocess, "check_output", lambda *a, **k: json.dumps({
        "upload_url": "https://untrusted.example/assets", "assets": []}))
    connect = Mock()
    monkeypatch.setattr(transfer.http.client, "HTTPSConnection", connect)
    with pytest.raises(ValueError):
        transfer.upload_release_asset("tag", tmp_path / "archive")
    connect.assert_not_called()


def test_fdc_only_never_invokes_off(monkeypatch):
    import refresh_mirrors as refresh
    visited = []

    def update(mirror, dry_run):
        if mirror.name == "Open Food Facts":
            raise RuntimeError("OFF cannot complete")
        visited.append(mirror.name)
        return False

    monkeypatch.setattr(refresh, "refresh_one", update)
    monkeypatch.setattr(sys, "argv", ["refresh_mirrors.py", "--fdc-only"])
    assert refresh.main() == 0
    assert visited == ["USDA FDC"]
