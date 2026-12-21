# Nutrition API on the $5 App Platform plan

This runbook prepares the public interview demo at
`https://nutrition-api.mcgarrah.org`. It assumes access to the GitHub repository,
the DigitalOcean account, and DNS for `mcgarrah.org`. The development LXC and its
Funnel stay separate; the existing Droplet can front development later.

## Cost and deployment model

`.do/app.yaml` declares exactly one `apps-s-1vcpu-0.5gb` service: 512 MiB RAM,
one shared CPU, and $5/month base price. There are no database, worker, Spaces,
or development-proxy components. Bandwidth over the included allowance and taxes
can add charges. Do not select a larger plan for this first pass.

The container uses one Uvicorn worker. FDC, OFF, and GPC are read-only snapshots
prepared during the image build. Runtime startup neither downloads snapshots nor
checks GS1 for updates. Missing required datasets fail startup rather than
silently presenting an empty demo. `/readyz` checks local dataset presence;
`/healthz` checks process liveness. Neither contacts upstream services.
`/api/v1/health` remains the detailed dashboard and includes upstream probes.

The filesystem is disposable. Response history is disabled in this cloud profile;
the existing bounded memory caches and upstream rate limits remain active.
The LXC continues to collect history and build new datasets. Redeploying replaces
the cloud datasets. App Platform has a 4 GiB ephemeral filesystem and no persistent
volumes; this image must fit without a database service.

## Pinned datasets

`datasets.json` pins public release URLs, compressed sizes, SHA-256 hashes,
expected dates, and maximum expanded sizes. The builder verifies each download,
checks SQLite integrity and metadata dates, and deletes compressed archives.
Downloads are limited to 1 MiB/s. All SQLite databases together must stay below
3 GiB, leaving space below the platform limit. Measure the complete image too.

| Dataset | First-pass snapshot | Reason |
| --- | --- | --- |
| USDA FDC | 2026-10-29 | Updated and verified release archive |
| Open Food Facts | 2026-10-18 | Latest published archive with assets at preparation time |
| GS1 GPC | Bundled `en-v20251127.xml` | Existing deterministic Docker build |

The OFF snapshot is older than the development LXC's installed copy. This is a
full published snapshot, not a curated set of demo products. The UI reports the
actual dataset metadata. Publishing a newer OFF archive is a separate task.
Keep OFF attribution and ODbL distribution links available in the demo.

## Build and test locally

1. Build the cloud image from this repository checkout:

   ```bash
   docker build --build-arg INCLUDE_DATASETS=1 --build-arg GIT_HASH="$(git rev-parse HEAD)" -t nutrition-api:app-platform .
   ```

2. Run the same profile with the plan's memory and CPU limits:

   ```bash
   docker run -d --name nutrition-platform-smoke --memory=512m --memory-swap=512m --cpus=1 -p 127.0.0.1:18080:8080 -e UPSTREAM_WORKERS=1 -e GPC_AUTO_UPDATE=0 -e REQUIRE_LOCAL_DATASETS=1 -e SERVE_DEPLOY_SITE=1 -e RESPONSE_STORE_ENABLED=0 nutrition-api:app-platform uvicorn app.main:app --host 0.0.0.0 --port 8080 --workers 1
   ```

3. Check `/readyz`, `/`, `/lookup`, `/data`, `/search`, `/status`, `/docs`, and
   `/app/` through `http://127.0.0.1:18080`. Check the PWA manifest, service worker,
   camera library, and icon URLs. Camera access on phones requires the public
   HTTPS deployment; local HTTP checks cannot prove it.
4. Exercise local barcode lookups from each dataset, name search, and data-browser
   requests while watching `docker stats nutrition-platform-smoke`. A database's
   disk size does not imply that the full database is resident in memory.
5. Restart the container. `/readyz` must return 200 without a dataset download.
   Stop and remove this named test container when finished.

See `VALIDATION.md` for measured first-pass results and remaining cloud checks.

## Create the App Platform service

1. Merge the reviewed changes before using the spec's `main` branch. The Docker
   changes and `datasets.json` must be present in the selected source revision.
2. Authenticate the official `doctl` CLI to the intended DigitalOcean account
   and grant App Platform access to `mcgarrah/nutrition_api`. Validate the spec
   with `doctl apps spec validate --schema-only .do/app.yaml`. Create the app
   with `doctl apps create --spec .do/app.yaml`; this starts the paid service.
   Confirm one service, the $5 plan, and no automatically added paid components.
   `INCLUDE_DATASETS=1` is a build-time variable passed to Docker as an argument.
3. Set `FDC_API_KEY` as an encrypted runtime secret in DigitalOcean. Do not put a
   key in this file, the YAML, image build arguments, or build logs. Local FDC
   hits work without it; live fallback needs the configured key.
4. Deploy manually and inspect the build logs. Both snapshots must report
   successful verification. Wait for `/readyz` and the deployment to become healthy.
5. Verify the generated `ondigitalocean.app` address before changing DNS. If a
   pending custom domain prevents initial deployment, temporarily omit the
   `domains` block, verify the generated address, then add the domain.
6. Add `nutrition-api.mcgarrah.org` in App Platform's Networking settings using
   **You manage your domain**. At the existing DNS provider, create the CNAME
   DigitalOcean specifies. Leave `nutrition.mcgarrah.org` and development DNS
   unchanged. Wait for the domain and managed HTTPS certificate to become active.
7. Test over a phone's cellular connection: landing page, camera permission,
   barcode lookup, search, attribution, API docs, status, and an app restart.
   Inspect actual memory, disk usage, and any OOM/restart events before sharing
   the link for an interview. Keep a list of real, verified product barcodes.

Automatic deployment on push is disabled. Freeze the tested release before the
interview. A live deployment and DNS/certificate validation are still required;
a successful local test does not prove App Platform's build or routing works.

## Refresh or roll back

Build and publish replacement snapshots in the LXC. Update the pinned URL, hash,
compressed size, dataset date, and expanded-size limit in `datasets.json` together.
Rebuild and repeat the 512 MiB test before manually deploying. Do not rebuild the
full OFF export inside the $5 service.

For a bad deployment, use App Platform's previous successful deployment rollback.
Because code and snapshots travel together, this restores their tested versions.
The cloud cache can be discarded. The development database and its scheduled
updates are independent of this deployment.

## References

- [Current plans and charges](https://docs.digitalocean.com/products/app-platform/details/pricing/)
- [Ephemeral storage and its limits](https://docs.digitalocean.com/products/app-platform/how-to/store-data/)
- [Docker build arguments](https://docs.digitalocean.com/products/app-platform/reference/dockerfile/)
- [Custom domains and managed HTTPS](https://docs.digitalocean.com/products/app-platform/how-to/manage-domains/)
