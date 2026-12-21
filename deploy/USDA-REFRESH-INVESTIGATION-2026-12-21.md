# USDA refresh investigation — 2026-12-21

**Resolved:** the live API serves the October 29 dataset, and independent weekly
refreshes are enabled. The original investigation and repair evidence follow.

The weekly refresh was enabled on the actual API host, `ct:602`
(`nutrition-api-dev`), currently on Proxmox node `poe`. The stale USDA copy was
caused by the combined refresh job timing out during Open Food Facts, before
it reaches USDA. Release discovery itself works.

## Verified state

- `nutrition-api.service` is active and running.
- `nutrition-api-refresh.timer` is enabled, active and waiting. It last fired
  on December 21 at 00:49:03 UTC. Its next scheduled run is December 28 at
  00:02:16 UTC; the timer adds up to an hour of randomized delay.
- `nutrition-api-refresh.service` failed with `Result=timeout`, exit status
  15, at 01:19:03 UTC, exactly 30 minutes after starting.
- The installed database contains `FoodData_Central_branded_food_csv_2026-04-30`,
  imported `2026-07-18T02:38:17+00:00`, with 442,095 barcodes. The running API's
  `/api/v1/health` reports the same dataset and import time.
- Running `scripts/build_fdc_db.py --check` as `mcgarrah` on the host detects
  `FoodData_Central_branded_food_csv_2026-10-29` and reports that an update is
  available. This check does not download the dataset or rebuild the database.
- The live `refresh_mirrors.py` and `build_fdc_db.py` hashes match the local
  `/opt/nutrition_api` checkout inspected for this investigation.

## Why USDA is blocked

`refresh_mirrors.py` processes Open Food Facts first, then USDA, in one service
invocation. The installed service has `TimeoutStartSec=1800s` for both mirrors
combined. Systemd kills the entire job when that limit expires.

The December 21 journal shows the OFF stage downloading its 1,575 MB export,
then timing out during processing. There is no USDA stage in that run. The
November 9, 16 and 23 and December 1, 7 and 14 runs also timed out during OFF.
The December 14 run finished the OFF database build at 01:21:11 but was killed
at 01:28:40 before the refresh moved on. The journal contains ten start-timeout
entries since October 1. The last USDA-stage entries in that period are
October 12 and October 19, before the newly detected October 29 release.

The existing health endpoint labels the installed USDA copy `ok`, despite its
age and the failed refresh service. That reports availability of the local
copy, rather than successful scheduled freshness checks.

## Recommended repair

1. Give FDC and OFF separate refresh services/timers using the existing
   `--fdc-only` and `--off-only` options. One source must not prevent the other
   from being checked or updated.
2. Set separate time allowances based on complete builds, including backup,
   compression, release upload and restart. The current 30-minute combined
   allowance has repeatedly proved insufficient.
3. Run a controlled USDA-only refresh and verify the database, published
   archive and API-reported dataset afterward. Keep a rollback copy and
   throttle all downloads/uploads before starting. The current download code
   has no explicit transfer-rate limit; do not run it unchanged on the shared
   cluster network.
4. Add visibility for last successful refresh and failed refresh services so
   an available but old database does not appear fully current.

No dataset download, rebuild, service restart, timer change or live configuration
change was performed during this investigation. Existing shared-checkout work
was preserved. Live evidence came from systemd, its journal, read-only SQLite
metadata, the local health endpoint and the importer's `--check` mode.

## Repair in progress — 2026-12-21

The owner authorized the repair and USDA update. Before changing services,
cluster preflight confirmed quorum across eight members, 32/32 OSDs up/in and
healthy HA. Existing Ceph warnings and minor backfill were left unchanged;
no corosync link-down events were found on poe in the preceding ten minutes.

The live source and old unit files were backed up to
`poe → ct:602:/root/nutrition-refresh-backup-20261221/source-and-units.tar`.
Hardlinks under `/opt/nutrition_api/data/rollback-20261221/` retain the old FDC
database and archive in the API container. The importer replaces files
atomically, so these links retain the pre-update inodes without a bulk copy.

The independent units passed `systemd-analyze verify`. All 57 focused transfer,
refresh-orchestration and importer tests passed on the API host before
activation. The combined timer was disabled; the FDC and OFF timers were
enabled. FDC runs Monday and OFF Tuesday, at 02:00 UTC plus up to an hour of
randomized delay. A shared lock prevents overlap. Time allowances are two
hours for FDC and six hours for OFF. The refresh units permit only the already
configured sudo restart path; the API unit itself was not edited.

Downloads, archive uploads and backup copies now use a 1 MiB/s transfer cap.
The USDA-only service was started at 18:22:54 UTC. OFF was confirmed inactive;
its next scheduled run was December 22 at 02:30:23 UTC. Final dataset and
publication verification will be recorded after the USDA run finishes.

The full offline backend suite also passed: 943 tests, with four existing
deprecation warnings. Lint passed for every changed Python file.

## Completed and verified

The USDA-only run finished successfully at **18:45:14 UTC** on December 21.
It downloaded the 452 MB source archive, built the database, compressed it,
published the release asset and successfully restarted the API using the
existing exact-command sudo rule. The independent service finished inactive
with `Result=success`; both new timers remain enabled and waiting.

The running API now serves **FoodData_Central_branded_food_csv_2026-10-29**,
imported `2026-12-21T18:40:29+00:00`, with **443,283 barcodes** (1,188 more than
the April copy). Four local health checks and the user-facing HTTPS endpoint
reported the new dataset. HTTPS verification used the host's public CA obtained
over trusted SSH; certificate checks were not bypassed.

SQLite `quick_check` passed, the actual food-row count matched the metadata,
and the complete xz stream passed decompression/CRC validation. The published
[fdc-2026-10-29 release](https://github.com/mcgarrah/nutrition_api/releases/tag/fdc-2026-10-29)
contains a 40,329,872-byte archive. GitHub's asset SHA-256 digest matches the
local archive. The [verification receipt](evidence/fdc-refresh-20261221.json)
records the digest, timer states and checks. The April database and archive
remain available under the rollback directory documented above.

Repair source commit `6983aab` was pushed to GitHub and its full CI passed,
including dependency audits, backend and JavaScript tests, vendored-artifact
verification and Docker build. The API host's Python environment was not
upgraded, and no OFF bulk refresh was started manually.

The retired combined service's failed state was cleared only after the new
USDA job succeeded; its journal and configuration backup remain intact.

## Dependency pull requests merged and tested

At the owner's request, all eleven pending dependency updates (#63–71, #75
and #76) were integrated with their original commit ancestry and merged
through [PR #77](https://github.com/mcgarrah/nutrition_api/pull/77). GitHub
verified all eleven original PRs as `MERGED` on December 21 at 18:50:33 UTC.
The [merge receipt](evidence/dependency-merges-20261221.json) records each PR.

The integration synchronizes the shipped ZXing 0.23.0 browser bundle with its
audited npm artifact, includes the Apache-2.0 license, advances the offline
shell cache and tests a real EAN-13 decode. CI uses Node 24 and Python 3.14
to match the updated package engine and Docker image. The import-lock test now
uses picklable workers and events under spawn and forkserver; the Node test
command passes explicit test files. Both retain the original tests' intent.

[Combined CI](https://github.com/mcgarrah/nutrition_api/actions/runs/50873287210)
passed before merging: 944 backend tests, 19 JavaScript tests, Python/npm
vulnerability audits, lint, exact vendored-bundle verification and Docker
build. The live API host's Python environment and its currently served scanner
assets were not upgraded as part of this source-repository merge.
