# Secrets: Infisical → External Secrets → pods

Nothing secret is in this repo (it is public). Secrets live in **Infisical** and reach the pods through the
**External Secrets Operator (ESO)**.

```mermaid
flowchart LR
  I[("Infisical project<br/>orchid-agency-backend-gitops<br/>env dev, path /")]
  L["Secret infisical-agency-backend-auth<br/>ns external-secrets (platform only)"]
  CS{{"ClusterSecretStore<br/>infisical-agency-backend-dev<br/>only ns dev-agency may use it"}}
  ES["ExternalSecret agency-backend<br/>every key · refresh 5 min"]
  K[["Secret agency-backend<br/>ns dev-agency"]]
  P[pods: env via secretKeyRef]
  L -->|login of identity eso-agency-backend| CS
  I --> CS --> ES --> K --> P
```

| Object | Where | Comes from |
|---|---|---|
| Infisical project `orchid-agency-backend-gitops` (env `dev`) | Infisical | Create deployment (Backstage) |
| identity `eso-agency-backend` (read-only on that project) | Infisical | Create deployment |
| Secret `infisical-agency-backend-auth` | ns `external-secrets` | platform tenant file (ESO copies it from Infisical `platform-eso`) |
| ClusterSecretStore `infisical-agency-backend-dev` | cluster | platform tenant file — its `conditions` allow **only** `dev-agency` |
| ExternalSecret `agency-backend` | `apps/dev/externalsecret.yaml` | this repo — `dataFrom: find .*` (all keys), sync-wave −3 |
| Secret `agency-backend` | ns `dev-agency` | ESO |

Tenants can't read `external-secrets` and can't create SecretStores (Argo CD project whitelist) — a namespace can only
ever get its own app's secrets.

## The keys

All keys of the Infisical env land in Secret `agency-backend`, but each container maps **only what it needs**
(`secretKeyRef`, see [Workloads](workloads.md)). The provider key `GEMINI_API_KEY` reaches the model gateway only.

| Key | Used by |
|---|---|
| `DATABASE_URL` | all services + jobs — MySQL user `agency-alim` (rows only) |
| `MIGRATE_DATABASE_URL` | `agency-migrate` only — MySQL user `agency-admn` (DDL) |
| `REDIS_URL`, `REDIS_KEY_PREFIX` | all services — written by Backstage's Redis switch |
| `JWT_SECRET_KEY` | all (dev only — prod uses Ed25519 keys) |
| `EDGE_` / `EV_RESEARCH_` / `PRODUCT_FINDER_` / `FINANCE_` / `QUALITY_GATEWAY_SECRET` | the service of that name + the model gateway |
| `GEMINI_API_KEY` | model gateway |
| `TAVILY_API_KEY` | EV Helper, Product Finder, `ev-enrichment` |
| `CORS_ALLOWED_ORIGINS` | edge gateway |
| `EVAL_USER_EMAIL`, `EVAL_USER_PASSWORD` | `agency-eval-user` + quality CronJobs |
| `ADMIN<n>_EMAIL`, `ADMIN<n>_PASSWORD` (n = 1…9, optional) | `agency-admins` |
| `S3_ENDPOINT`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY` (optional) | edge, EV Helper, quality jobs |
| `ALERT_WEBHOOK_URL` (optional) | `quality-drift` |
| `LANGSMITH_*` (optional) | tracing |

## Admins are data

`agency-admins` creates one admin per `ADMIN<n>_EMAIL` + `ADMIN<n>_PASSWORD` pair. **Add an admin:** add the two
keys in Infisical → Sync. No change here, and emails never enter this public repo. An existing admin keeps their
password; removing the keys doesn't remove the admin (disable it in the app).

## Changing a secret

1. Backstage → agency-backend-gitops → **Secrets** tab (or Infisical directly), env `dev`.
2. ESO picks it up within 5 minutes. Pods read env only at start, so restart them:

```bash
sudo kubectl -n dev-agency annotate externalsecret agency-backend force-sync=$(date +%s) --overwrite
sudo kubectl -n dev-agency rollout restart deployment
```

**Rotate the ESO login** (identity `eso-agency-backend`): Backstage → Secrets tab → **New ESO login**.
