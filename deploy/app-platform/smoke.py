"""Run inside an isolated test container after the API starts on port 8080.

Uses only localhost. With docker --network=none this also verifies that local
barcode reads, search, data browsing and the web shell work without upstreams.
"""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sqlite3
import time
from urllib.request import urlopen

BASE = "http://127.0.0.1:8080"


def get(path):
    started = time.monotonic()
    with urlopen(BASE + path, timeout=90) as response:
        data = response.read()
        assert response.status == 200, path
    return data, round((time.monotonic() - started) * 1000, 2)


for _ in range(60):
    try:
        get("/readyz")
        break
    except OSError:
        time.sleep(1)
else:
    raise RuntimeError("Service did not become ready")

results = {}
for path in ("/", "/lookup", "/data", "/search", "/status", "/docs", "/nav.js",
             "/app/", "/app/manifest.json", "/app/sw.js", "/app/app.js",
             "/app/vendor/zxing.min.js", "/app/icons/icon-192.png", "/openapi.json"):
    data, ms = get(path)
    results[path] = {"bytes": len(data), "ms": ms}

for name, table in (("fdc", "foods"), ("off", "products")):
    path = Path(os.environ.get(f"{name.upper()}_DB_PATH", f"data/{name}.sqlite3"))
    with sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True) as db:
        barcodes = [row[0] for row in db.execute(f"SELECT gtin14 FROM {table} WHERE gtin14 >= '00010000000000' LIMIT 3")]
    for barcode in barcodes:
        route = f"/api/v1/lookup/{barcode}?sources={name}"
        data, ms = get(route)
        product = json.loads(data)
        assert product["data_sources"], product
        results[route] = {"ms": ms, "sources": product["data_sources"]}

# Search scans and concurrent requests can pressure memory more than barcodes.
paths = ["/api/v1/search?q=milk&limit=5",
         "/api/v1/data/stores", "/api/v1/data/fdc/schema", "/healthz"]
with ThreadPoolExecutor(max_workers=4) as pool:
    for path, (data, ms) in zip(paths, pool.map(get, paths)):
        results[path] = {"ms": ms, "bytes": len(data)}

payload, ms = get("/api/v1/health")
health = json.loads(payload)
for source in ("usda_fdc_local", "open_food_facts_local", "gpc"):
    assert health[source]["status"] == "ok", health[source]
assert health["response_store"]["enabled"] is False
results["/api/v1/health"] = {"ms": ms, "status": health["status"],
                             "fdc": health["usda_fdc_local"],
                             "off": health["open_food_facts_local"], "gpc": health["gpc"]}
assert json.loads(get("/caddy-health")[0])["component"] == "App Platform service"

memory = Path("/sys/fs/cgroup/memory.peak")
peak = int(memory.read_text()) if memory.exists() else None
results["cgroup_memory_peak_bytes"] = peak
print(json.dumps(results, indent=2))
