# Multi-stage build for the Nutrition API.
#
# Stage 1 installs dependencies and bakes the GS1 GPC SQLite database from
# the bundled XML so the runtime image needs no network access at startup.
# Stage 2 is a slim runtime image with just the app, deps, and the database.

FROM python:3.14-slim AS builder

WORKDIR /build

COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# Build the GPC SQLite database from the bundled XML (deterministic build —
# no network fetch; the app can auto-update from GS1 at runtime if needed).
# import_gpc_xml.py imports app.core.gpc_match (PLAN.md item 9's curated-code
# staleness check) -- copied in individually, not the whole app/ tree, since
# gpc_match.py's own imports are just re/sqlite3 and this keeps the builder
# stage from rebuilding on every unrelated app/ change.
ENV PYTHONPATH=/install/lib/python3.14/site-packages
COPY app/__init__.py app/__init__.py
COPY app/core/__init__.py app/core/__init__.py
COPY app/core/gpc_match.py app/core/gpc_match.py
COPY scripts/import_gpc_xml.py scripts/prepare_cloud_datasets.py scripts/
COPY deploy/app-platform/datasets.json deploy/app-platform/datasets.json
COPY data/imports/en-v20251127.xml data/imports/en-v20251127.xml
RUN python scripts/import_gpc_xml.py \
        --xml data/imports/en-v20251127.xml \
        --db data/gpc.sqlite3


# App Platform opts in; ordinary builds remain small and offline for food data.
ARG INCLUDE_DATASETS=0
RUN case "$INCLUDE_DATASETS" in \
      1) python scripts/prepare_cloud_datasets.py --manifest deploy/app-platform/datasets.json --output data ;; \
      0) : ;; \
      *) echo "INCLUDE_DATASETS must be 0 or 1" >&2; exit 1 ;; \
    esac

FROM python:3.14-slim

# Surface the git commit in /api/v1/version (pass with --build-arg)
ARG GIT_HASH=dev
ENV GIT_HASH=${GIT_HASH}

WORKDIR /srv/nutrition_api

COPY --from=builder /install /usr/local
# Keep the large data layer cached when only application/UI code changes.
COPY --from=builder /build/data/*.sqlite3 data/
COPY app/ app/
COPY scripts/ scripts/
COPY deploy/site/ deploy/site/
COPY deploy/app-platform/datasets.json deploy/app-platform/datasets.json

EXPOSE 8080

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
