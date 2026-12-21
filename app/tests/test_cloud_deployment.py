"""Offline checks for the cloud startup and health contracts."""
import subprocess

from fastapi.testclient import TestClient
import pytest

from app.core import fdc_local, off_local
from app.main import app, lifespan


@pytest.mark.asyncio
async def test_cloud_startup_never_checks_gs1(monkeypatch, gpc_db, tmp_path):
    monkeypatch.setenv("GPC_AUTO_UPDATE", "0")
    monkeypatch.setenv("REQUIRE_LOCAL_DATASETS", "1")
    for module in (fdc_local, off_local):
        path = tmp_path / f"{module.__name__}.sqlite3"
        path.write_bytes(b"fixture")
        monkeypatch.setattr(module, "DB_PATH", path)

    def forbidden(*args, **kwargs):
        raise AssertionError("Cloud startup attempted an importer subprocess")

    monkeypatch.setattr(subprocess, "run", forbidden)
    async with lifespan(app):
        assert TestClient(app).get("/readyz").status_code == 200


@pytest.mark.asyncio
async def test_cloud_missing_data_fails_before_import(monkeypatch):
    monkeypatch.setenv("REQUIRE_LOCAL_DATASETS", "1")
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("Importer ran"))
    with pytest.raises(RuntimeError, match="Required local datasets"):
        async with lifespan(app):
            pass
    assert TestClient(app).get("/readyz").status_code == 503


def test_liveness_is_independent_of_missing_data_and_upstreams(monkeypatch):
    monkeypatch.setenv("REQUIRE_LOCAL_DATASETS", "1")
    client = TestClient(app)
    for _ in range(50):
        assert client.get("/healthz").json() == {"status": "ok"}
    assert client.get("/readyz").status_code == 503


def test_local_readiness_preserves_live_only_install(monkeypatch):
    monkeypatch.delenv("REQUIRE_LOCAL_DATASETS", raising=False)
    assert TestClient(app).get("/readyz").status_code == 200
