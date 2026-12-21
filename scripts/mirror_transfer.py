"""Rate-limited dataset transfers for the shared cluster network."""
import http.client
import json
import shutil
import subprocess
import time
import urllib.parse
from pathlib import Path

BYTES_PER_SECOND = 1024 * 1024
CHUNK_SIZE = 64 * 1024


def copy_stream(source, destination):
    """Copy at at most 1 MiB/s, including backups on shared storage."""
    started = time.monotonic()
    total = 0
    while chunk := source.read(CHUNK_SIZE):
        total += len(chunk)
        delay = total / BYTES_PER_SECOND - (time.monotonic() - started)
        if delay > 0:
            time.sleep(delay)
        destination.write(chunk)
    return total


def copy_file(source: Path, destination: Path):
    with source.open("rb") as src, destination.open("wb") as dst:
        copy_stream(src, dst)
    shutil.copystat(source, destination)


def upload_release_asset(tag: str, archive: Path):
    """Upload with scoped gh credentials, without exposing them in arguments."""
    repo = "mcgarrah/nutrition_api"
    release = json.loads(subprocess.check_output(
        ["gh", "api", f"repos/{repo}/releases/tags/{tag}"], text=True,
    ))
    url = urllib.parse.urlsplit(release["upload_url"].split("{", 1)[0])
    if (url.scheme != "https" or url.hostname != "uploads.github.com"
            or url.username or url.password or url.port not in (None, 443)):
        raise ValueError("Unexpected GitHub release upload destination")
    for asset in release.get("assets", []):
        if asset["name"] == archive.name:
            subprocess.run(
                ["gh", "api", "--method", "DELETE",
                 f"repos/{repo}/releases/assets/{int(asset['id'])}"], check=True,
            )
    token = subprocess.check_output(["gh", "auth", "token"], text=True).strip()
    connection = http.client.HTTPSConnection(url.hostname, timeout=120)
    try:
        path = url.path + "?" + urllib.parse.urlencode({"name": archive.name})
        connection.putrequest("POST", path)
        connection.putheader("Authorization", "Bearer " + token)
        connection.putheader("User-Agent", "nutrition-api-mirror-refresh")
        connection.putheader("Content-Type", "application/octet-stream")
        connection.putheader("Content-Length", str(archive.stat().st_size))
        connection.endheaders()

        class Upload:
            def write(self, chunk):
                connection.send(chunk)

        with archive.open("rb") as source:
            copy_stream(source, Upload())
        response = connection.getresponse()
        if response.status != 201:
            raise RuntimeError(f"GitHub asset upload returned HTTP {response.status}")
        asset = json.loads(response.read())
        if asset.get("size") != archive.stat().st_size:
            raise RuntimeError("GitHub asset size does not match the local archive")
    finally:
        connection.close()
