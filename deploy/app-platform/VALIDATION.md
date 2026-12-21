# First-pass validation — 2026-12-21

The prepared profile is one `apps-s-1vcpu-0.5gb` service ($5/month base),
512 MiB RAM, and one worker. No DigitalOcean resources or DNS records have
been created by this work. DigitalOcean credentials were not configured in
the checked local environment or the infrastructure secret store.

## Completed code checks

- Python 3.14: **955 tests passed** in 29.83 seconds; flake8 passed.
- Browser JavaScript: **20 tests passed**, including App Platform dashboard labeling.
- The app spec contains exactly one $5 service and no databases, jobs, or workers.
- Official DigitalOcean CLI **doctl 2.20.0** accepted the app spec with
  `apps spec validate --schema-only`. Account-specific server validation still
  requires DigitalOcean access.
- Both public archives passed their pinned size and SHA-256 checks, SQLite
  `quick_check`, metadata-date verification, and expanded-size limits.
- FDC expanded size: **391,684,096 bytes** (2026-10-29 snapshot).
- OFF expanded size: **1,359,826,944 bytes** (2026-10-18 snapshot).
- GPC expanded size: **1,847,296 bytes** (bundled 20251127 taxonomy).
- Combined SQLite size: **1,753,358,336 bytes**, approximately **1.63 GiB**.

Backend tests used temporary memory storage for fixture databases because
shared-disk sync latency made the initial test run unnecessarily slow. The
repository was mounted read-only; Hypothesis used its in-memory database.

## Container and cloud checks

The `App Platform $5 profile` workflow builds the complete pinned-data image,
checks its uncompressed image size against 3.5 GiB, and runs the browser shell,
local barcode lookups, search, data browser, and health checks with networking
disabled, 512 MiB memory, no swap, and one CPU. It repeats the checks after a
restart and fails if the process stops or is OOM-killed.

Local offline runtime checks passed on first start and after restart. Docker
enforced 512 MiB memory, no swap, and one CPU. The first run peaked at
**82.17 MiB**; the restart run peaked at **69.23 MiB**. Both ran with networking
disabled and the process remained running without an OOM kill. Web/PWA assets,
six scoped local barcode reads, concurrent search/data-browser requests, and
all local dataset health checks passed. The representative milk search took
about **1.12 seconds** in each run.

The local test used the Python 3.14 base image with the current checkout and
verified databases mounted read-only. Dataset pages were already cached in the
host's temporary filesystem, so these memory numbers are not a prediction for
cold App Platform storage. Detailed evidence is in
[`app-platform-20261221.json`](../evidence/app-platform-20261221.json).

The full local image's dataset preparation passed. Its export was canceled to
avoid retaining several large image/cache copies on the shared LXC disk. Only
this task's canceled build cache and test containers were removed. The exact
full-image test runs in [GitHub CI](https://github.com/mcgarrah/nutrition_api/actions/runs/50888482639);
it **passed in 5m36s** on commit `0144e8d`. The full image stayed below the
3.5 GiB guard. With its embedded databases and no external network, the first
run peaked at **83.8 MiB** and the restart run at **69.73 MiB**. Both
runs passed every smoke check with 512 MiB, no swap, one CPU, and no OOM kill.
Regular CI, including dependency audits and the default Docker build, also
passed on that deployment commit. These are container tests on GitHub runners;
DigitalOcean-specific startup, routing, billing, and mobile HTTPS checks remain.

Still required before sharing the interview URL: create the $5 App Platform
service, verify the generated host, add the public CNAME, wait for managed TLS,
and test camera access and barcode scanning on a phone over cellular data.
Cloud startup time and platform memory/restart events must also be checked.
