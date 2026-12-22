# Kiri container host — composed bundles, infrastructure breakdown and risk review

Date: 2026-12-23. Method: live `docker --context kiri` inspection (containers,
networks, volumes, images, daemon info) plus a full read of every compose file
that backs a running container. Nothing was changed on the host.

## 1. Host

| Fact | Value |
|---|---|
| Docker context | `kiri` (server 27.5.1) |
| OS / arch | Kiri, aarch64 (Apple-silicon-class VM) |
| CPU / RAM | 19 CPUs / 144 GiB RAM |
| Storage driver / root | overlayfs, `/var/lib/kiri` |
| Data on the Mac | `~/Kiri/<container-name>/` directories mirror the container data |
| Live containers | 27 running, 13 bridge networks, 22 named volumes |

The host is one shared Docker engine for many unrelated projects. Each project
gets its own compose `name:` (network namespace) and its own volumes.

## 2. Live bundles (project → compose → services)

### 2.1 `ultron` — OpenUltron voice stack
Compose: `TOOLS/openultron/deploy/kiri/docker-compose.yml`

| Service | Role | Ports |
|---|---|---|
| `ultron-init` | one-shot chown of `/data` to uid 10001 | – |
| `ultron` (`ultron-ultron-1`) | voice/API/HUD server, image `ultron-voice:local` | none (internal 8000) |
| `ultron-gate` (`ultron-ultron-gate-1`) | StarGuard SSO gate, `oven/bun:1-alpine` | `127.0.0.1:9978` |
| `ultron-data` | shared volume | – |

Design: bridge networking only; the gate owns the only published port and
fronts everything; the brain is the hosted Ollama (`qwen3:8b`), embeddings
`bge-m3` via `host.docker.internal:11434`, the notes mount is the Obsidian
vault (read-only), and origins are an explicit 23-entry allowlist.

### 2.2 `sunpool` — SUN&POOL web/portal
Compose: `~/sunpooltech/compose.kiri.yml` (released by `bun run kiri:release:sunpool`)

| Service | Image | Ports |
|---|---|---|
| `sunpool-web` | `sunpool-web:<tag>` | `127.0.0.1:9996` |
| `sunpool-portal` | `sunpool-portal:<tag>` | `127.0.0.1:9995` |
| `sunpool-yandex-cloud` | `sunpool-yandex-cloud:<tag>` | none (compose network `:9993`) |
| `sunpool-pool-cad` | `sunpool-pool-cad:<tag>` | none (compose network `:9994`) |
| `sunpool-db` | `pgvector/pgvector:pg17` | `127.0.0.1:5436` |
| `sunpool-minio` | `minio/minio:latest` | `127.0.0.1:9106` (S3), `:9107` (console) |

Design: every port loopback-bound; `pull_policy: never` (only images already on
the host); startup order is contractual (`depends_on: service_healthy` for db,
minio, pool-cad, yandex-cloud); secrets interpolate from `.env.kiri`; the
browser never talks to MinIO or yandex.cloud directly (server-side only); the
Yandex sidecar follows decision **D22** and lanes **D23**; Yandex OAuth and the
Market Partner API are wired server-side.

### 2.3 `regenova`
Compose: `~/tokenizin/regenova/compose.kiri.yml`

- `regenova-db` (`postgres:17-alpine`) `127.0.0.1:5439`
- `regenova-minio` `127.0.0.1:9108` / `:9109`
- `web` is profile `app` and is **not running** (infra-only mode; app runs on the Mac).

Design: same loopback + `pull_policy: never` pattern; app profile-gated so the
infra can run without the app.

### 2.4 `matriza-local`
Compose: `~/matriza/docker-compose.yml`

- `matriza-local-db` (`pgvector/pgvector:pg17`) `127.0.0.1:5437`
- `matriza-blob-db` (`local/minio:RELEASE.2025-09-07`) `127.0.0.1:9102` / `:9103`
- `matriza-app` (`matriza-local:latest`) `127.0.0.1:9934`
- `matriza-photon` (profile `geocoder`) `127.0.0.1:9333 → 2322`

Design: dedicated loopback ports chosen to avoid the existing fleet; Photon is
optional and the app deliberately does **not** depend on it (falls back to
Open-Meteo); Yandex OAuth is wired for login; the support drawer calls host
VoxCPM TTS (`:9972`) and whisper.cpp (`:8080`) via `host.docker.internal`.

### 2.5 `openwa` — OpenWA data plane
Compose: `starworld/docker/openwa-stack/docker-compose.yml`

- `openwa-postgres` (`postgres:16`) `127.0.0.1:5435`
- `openwa-redis` (`redis:7-alpine`, AOF, `noeviction`) `127.0.0.1:6379`

Design: containers are only the data plane; the engine (`:2785`), sidecar
(`:9963`) and inbox (`:9989`) stay native launchd agents reaching the published
loopback ports. The Postgres data volume is `external: true` on purpose: a
silent empty volume is how data goes missing.

### 2.6 `humanyx-sidecar` — isolated local sidecar
Compose: `~/tokenizin/HumanyxAI/sidecar/docker-compose.yml`

- `humanyx-sidecar-postgres` (digest-pinned pgvector) `127.0.0.1:5440`
- `humanyx-sidecar-minio` (digest-pinned) `127.0.0.1:9100` / `:9101`
- `humanyx-sidecar-redis` (password + AOF) `127.0.0.1:6380`

Design: the most rigorously isolated stack on the host — explicit compose
`name:`, own bridge network, loopback-only, `HUMANYX_*`-prefixed credentials so
ambient `DATABASE_URL`/`PGPASSWORD` cannot shadow them, and **digest-pinned**
images so a shared `:latest`/`:pg17` tag can never move under it.

### 2.7 `tattooapp-kiri` + `tattooapp-standalone`
Composes: `~/tokenizin/tattooapp/docker-compose.kiri.yml` and the standalone file

- `tattooapp-portal` `0.0.0.0:9944 → 9985`
- `tattooapp-worker` (no port)
- `tattooapp-db` (`pgvector/pgvector:pg17`, no host port)
- `tattooapp-minio` (`local/minio:…`) `0.0.0.0:9104` / `:9105`

Design: the portal joins the **external** `starworld_default` network, so it is
coupled to that network's lifecycle.

### 2.8 Smaller bundles
| Project | Containers | Compose |
|---|---|---|
| `starpages-offline` | `starpages-offline-db` `127.0.0.1:5433` | `starworld/docker-compose.offline.yml` |
| `tokenizin` | `tokenizin-web-1` `127.0.0.1:9986`, `tokenizin-db-1` (no port), `tokenizin-local-db` `127.0.0.1:5434` | `starworld/docker-compose.local-db.yml` + related release scripts |
| local ecosystem | `neondb-local` `0.0.0.0:5432`, `blob-db-local` `0.0.0.0:9000/9001` | `~/docker-compose.yml` (`local-ecosystem` network) |
| builder | `buildx_buildkit_default` | `docker buildx` |

## 3. Port allocation (host side)

| Port | Owner | Bind |
|---|---|---|
| 5432 | neondb-local | **0.0.0.0** |
| 5433 | starpages-offline-db | 127.0.0.1 |
| 5434 | tokenizin-local-db | 127.0.0.1 |
| 5435 | openwa-postgres | 127.0.0.1 |
| 5436 | sunpool-db | 127.0.0.1 |
| 5437 | matriza-local-db | 127.0.0.1 |
| 5439 | regenova-db | 127.0.0.1 |
| 5440 | humanyx-sidecar-postgres | 127.0.0.1 |
| 6379 | openwa-redis | 127.0.0.1 |
| 6380 | humanyx-sidecar-redis | 127.0.0.1 |
| 9000/9001 | blob-db-local | **0.0.0.0** |
| 9100/9101 | humanyx-sidecar-minio | 127.0.0.1 |
| 9102/9103 | matriza-blob-db | 127.0.0.1 |
| 9104/9105 | tattooapp-minio | **0.0.0.0** |
| 9106/9107 | sunpool-minio | 127.0.0.1 |
| 9108/9109 | regenova-minio | 127.0.0.1 |
| 9333 | matriza-photon | 127.0.0.1 |
| 9934 | matriza-app | 127.0.0.1 |
| 9944 | tattooapp-portal | **0.0.0.0** |
| 9978 | ultron-gate | 127.0.0.1 |
| 9986 | tokenizin-web | 127.0.0.1 |
| 9995/9996 | sunpool portal/web | 127.0.0.1 |

`neondb-local` at `0.0.0.0:5432` is also the classic Postgres port: a future
stack that forgets to remap will collide with it.

## 4. Findings and risks

**R1 (high) — four stacks bypass the loopback-only convention.** `neondb-local`
(5432), `blob-db-local` (9000/9001), `tattooapp-minio` (9104/9105) and
`tattooapp-portal` (9944) publish on `0.0.0.0`, so they listen on every interface
of the Kiri host, not just loopback. Everything else on the host is
`127.0.0.1`-bound. It is one-line fix per service (`127.0.0.1:` prefix) and it
removes the host's largest exposure surface.

**R2 (high) — weak credentials on those same services.** `neondb-local` uses
`neondb_owner/npg_local_dev_only`, `blob-db-local` uses
`minioadmin/minioadmin123`, `matriza` uses `matriza/matriza_local`. Combined with
R1 these are reachable off-loopback with default passwords. Fix: bind loopback
(R1) and move credentials to env files.

**R3 (medium) — shared mutable tags defeat reproducibility.** `pgvector/pgvector:pg17`
is used by 10 database containers. Pulling that tag moves it under every
container (the humanyx compose documents this exact hazard and pins by digest).
Same class of problem for `minio/minio:latest`, `postgres:16`, `redis:7-alpine`.
Fix: digest-pin consistently or never pull on this host.

**R4 (medium) — image availability is a single point of failure.** MinIO's
public repo was removed; several stacks run `pull_policy: never` on
`minio/minio:latest` and a manually retagged `local/minio:RELEASE.2025-09-07`.
A fresh host rebuild cannot pull them. The documented mitigation is the image
backup tarball (`~/kiri-image-backups/…`); verify the backups exist and are
current.

**R5 (medium) — data sprawl: 10 Postgres-family instances and 6 MinIO
instances, each with its own volume.** Intentional project isolation, but
backups must cover 22 volumes. A written backup list (volume → project) is
worth keeping next to this report.

**R6 (medium) — `tattooapp` depends on the external `starworld_default`
network.** If the StarWORLD stack is recreated (`down` then `up`), the network
is removed while tattooapp containers reference it; tattooapp must be
recreated afterwards. Document it in tattooapp's runbook.

**R7 (low–medium) — no resource limits anywhere.** No `mem_limit`/`cpus` on
any service. 144 GiB is generous, but one runaway build or indexer can starve
every other project. Set limits at least on the heavy ones (Ultron, MinIO).

**R8 (low–medium) — `matriza-app` has no healthcheck** (only its db, blob and
photon do), so a crashed app shows `Up` and restart-loops silently. Add one
like the other apps have.

**R9 (low) — the Ultron data volume depends on `ultron-init`.** If the init
one-shot fails, the server cannot write `/data`. It is `service_completed_successfully`-
gated, so the failure mode is a blocked start rather than corruption. Fine,
but worth knowing during incident triage.

**R10 (low) — `openwa`'s Postgres volume is `external: true`.** Intentional
(never create an empty volume silently), but `up` fails on a fresh host until
the volume exists. Documented in the compose.

**R11 (low) — app profiles not running by default.** `regenova` `web` and
`starworld-portal` are profile-gated and absent; that is by design
(infra-only on Kiri), but the `docker ps` list can mislead someone into
thinking regenova has no app.

**R12 (low) — `buildx_buildkit_default` runs permanently**, holding a builder
container and state volume for build speed. Acceptable trade-off; stop it if
resources matter.

## 5. Recommended order of work

1. R1 + R2: bind the four `0.0.0.0` services to loopback and rotate the default
   credentials.
2. R3 + R4: confirm the image backup tarball exists and matches the running
   images; adopt digest pins where a tag is shared.
3. R5: write the volume→project backup inventory.
4. R6, R7, R8: runbook note for tattooapp, resource limits for the heavy
   services, healthcheck for matriza-app.

## 6. Verification commands

```bash
docker --context kiri ps --format 'table {{.Names}}\t{{.Ports}}'
docker --context kiri volume ls
docker --context kiri compose -f <compose-file> config   # per project
```
