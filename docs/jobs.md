# Jobs & schedules

**What** each job does (migrations, quality judge, retention, EV data …) is explained in the agency-backend docs →
[Jobs & schedules](/catalog/default/component/agency-backend/docs/jobs/). This page is **how the cluster runs them**.

| Name | Kind | When (UTC) | Image | Manifest |
|---|---|---|---|---|
| `agency-migrate` | Job (Sync hook) | every Sync, wave −2 | edge-gateway | `jobs.yaml` |
| `agency-eval-user` | Job (Sync hook) | every Sync, wave −1 | edge-gateway | `jobs.yaml` |
| `agency-admins` | Job (Sync hook) | every Sync, wave −1 | edge-gateway | `jobs.yaml` |
| `quality-online-judge` | CronJob | `5 * * * *` — hourly :05 | quality-worker | `cronjobs.yaml` |
| `quality-drift` | CronJob | `20 * * * *` — hourly :20 | quality-worker | `cronjobs.yaml` |
| `quality-retention` | CronJob | `30 3 * * *` — daily 03:30 | quality-worker | `cronjobs.yaml` |
| `agency-experiments` | CronJob | `*/2 * * * *` — every 2 min | quality-worker | `cronjobs.yaml` |
| `ev-kb-refresh` | CronJob | `15 4 * * 1` — Mondays 04:15 | topic-ev-research | `cronjobs.yaml` |
| `ev-enrichment` | CronJob | `40 2 * * *` — daily 02:40 | topic-ev-research | `cronjobs.yaml` |

In Backstage: **agency-backend-gitops → CD tab → Scheduled jobs** (schedule in words, last runs, duration, logs).

## Sync hooks: what happens when you click Sync

```mermaid
sequenceDiagram
  participant A as Argo CD (Sync)
  participant ES as ExternalSecret (wave −3)
  participant M as agency-migrate (wave −2)
  participant J as agency-eval-user + agency-admins (wave −1)
  participant S as Deployments + CronJobs (wave 0)
  A->>ES: Secret agency-backend filled from Infisical
  A->>M: apply new migrations (as agency-admn)
  M-->>A: done — else the Sync stops here
  A->>J: create / check built-in accounts
  J-->>A: done
  A->>S: roll out the new images
```

| Setting | Value | Effect |
|---|---|---|
| `argocd.argoproj.io/hook` | `Sync` | runs on **every** Sync, before the apps |
| `hook-delete-policy` | `BeforeHookCreation` | the previous run is removed when the next Sync starts |
| `backoffLimit` | 2 | 3 attempts; then the Sync **fails before the rollout** — the old version keeps serving |
| `ttlSecondsAfterFinished` | 86400 | finished pods (and logs) kept 24 h |

All three are idempotent, which is why they can run on every Sync. A failing migration never lets new code start
against a database it doesn't match.

## CronJobs

| Setting | Value | Why |
|---|---|---|
| `concurrencyPolicy` | `Forbid` | a slow run is never overlapped by the next |
| `backoffLimit` | 1 | one retry, then wait for the next schedule |
| history | 1 successful, 2 failed | enough logs, little clutter |
| resources | 64 Mi request, 256 Mi limit | fits next to the services in 3 GiB |
| label | `everesto.live/app: agency-backend` | how Backstage's CD tab finds them |

They reach the services by in-cluster name (`http://edge-gateway:8000`, `http://model-gateway:8000`), never through
the internet. The quality jobs log in as the evaluation account (`EVAL_USER_EMAIL` / `EVAL_USER_PASSWORD`).

## Operating

Read-only, on the control plane (`ssho control-plane`):

```bash
sudo kubectl -n dev-agency get cronjobs                           # schedules, last run
sudo kubectl -n dev-agency get jobs --sort-by=.status.startTime | tail
sudo kubectl -n dev-agency logs job/agency-migrate                # a Sync hook's log (kept 24 h)
sudo kubectl -n dev-agency logs -l app=quality-worker --tail=50   # quality CronJobs
```

| I want to… | Do |
|---|---|
| run a CronJob now | `sudo kubectl -n dev-agency create job --from=cronjob/ev-kb-refresh ev-kb-refresh-manual` — a one-off copy, Argo CD stays in sync |
| re-run the setup Jobs | Sync `dev-agency-backend` in Argo CD (never `kubectl apply` them) |
| pause a CronJob | `suspend: true` in `cronjobs.yaml` → PR → Sync (pausing in the cluster is undone by the next Sync) |
| add a job | logic + tests in agency-backend first (CLI command, idempotent); then copy an existing CronJob here (same labels, security context, node selector, resources, `Forbid`) → Sync |

| Symptom | Look at |
|---|---|
| Sync fails before the rollout | `agency-migrate` log (a migration), then `kubectl -n dev-agency get externalsecret` (`SecretSynced`?) |
| no new quality scores | `quality-online-judge` log: eval account login? model gateway up? |
| old question text still visible after 30 days | `quality-retention` log |
| advisor shows old fuel prices | `ev-kb-refresh` log (a failed source keeps its last good data) |
| Admin → Data has nothing to review | `ev-enrichment` log |
