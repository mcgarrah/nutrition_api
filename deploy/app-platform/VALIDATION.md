# First-pass validation — 2026-12-21

The prepared profile is one `apps-s-1vcpu-0.5gb` service ($5/month base),
512 MiB RAM, and one worker. No DigitalOcean resources or DNS records have
been created by this work. DigitalOcean credentials were not configured in
the checked local environment or the infrastructure secret store.

## Completed code checks

- Python 3.14: **955 tests passed** in 29.83 seconds; flake8 passed.
- Browser JavaScript: **20 tests passed**, including App Platform dashboard labeling.
- The app spec contains exactly one $5 service and no databases, jobs, or workers.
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

Local constrained-runtime and CI results will be recorded after completion.
The default small Docker image built successfully with Python 3.14.
The full image's dataset preparation passed; local image export is in progress.

Still required before sharing the interview URL: create the $5 App Platform
service, verify the generated host, add the public CNAME, wait for managed TLS,
and test camera access and barcode scanning on a phone over cellular data.
Cloud startup time and platform memory/restart events must also be checked.
