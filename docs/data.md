# Data services

The agency keeps **no data in the cluster** (no volumes — the platform forbids them for tenants). It uses three
platform services, all private to the VCN. Tables, keys and retention rules are described in the agency-backend
docs → [Data](/catalog/default/component/agency-backend/docs/data/); this page is how the deployment connects.

| Service | What the agency stores | Connection |
|---|---|---|
| **MySQL HeatWave** (`MySQL.Free`), database `agency` | users, runs, LLM ledger, usage, evals, caches of facts — the source of truth | `DATABASE_URL` / `MIGRATE_DATABASE_URL`, **TLS required** |
| **Redis** (shared, tools VM) | quotas, rate limits, chat memory, caches — everything rebuildable or expiring | `REDIS_URL` + `REDIS_KEY_PREFIX` |
| **OCI Object Storage**, bucket `dev-agency-media` | pictures users send, experiment datasets and reports | `S3_*` (S3-compatible API, region `eu-paris-1`) |

## MySQL: two users

| User | Rights | Used by |
|---|---|---|
| `agency-admn` | ALL on database `agency` (DDL) | `agency-migrate` only (`MIGRATE_DATABASE_URL`) |
| `agency-alim` | SELECT / INSERT / UPDATE / DELETE | everything else (`DATABASE_URL`) |

The running app **can't change tables** — only the migration Job can, and only on Sync. Schema changes are new
numbered files in agency-backend `migrations/` (never edit one that has run).

## Redis: own user, own prefix

Created by Backstage's **Redis switch** (Create deployment): ACL user `orchid-agency-backend`, allowed only keys
`orchid-agency-backend:*` and no admin commands (`FLUSHALL`, `KEYS`, `CONFIG` …). The app prefixes every key with
`REDIS_KEY_PREFIX`. Browse the data (platform-team): [redis.everesto.live](https://redis.everesto.live).

## Object storage

Optional: without `S3_*` keys the services skip pictures and the experiments job prints "nothing to do".
`quality-retention` deletes pictures after 30 days.
