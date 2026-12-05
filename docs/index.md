# agency-backend — deployment (CD)

<!-- HAND-WRITTEN. agency is a hand-edited deployment (6 images, control-plane): Backstage does not regenerate
     these docs. What the app does and how it is built: agency-backend's own Tech Docs (CI). -->

How **agency-backend** runs on the everesto.live K3s cluster: what is deployed, where, how secrets, data, URLs and
dashboards are wired, and how to operate it. **What the app does** (assistants, APIs, architecture of the code) is in
the [agency-backend docs](/catalog/default/component/agency-backend/docs) (CI side).

| | |
|---|---|
| DevOps Space | **orchid** (entity owner: platform-team) |
| Environment | **dev** only — namespace `dev-agency` (prod: not promoted yet) |
| Argo CD | Application `dev-agency-backend` (project `orchid`) — **manual sync** |
| Source | `apps/dev/` of this repo (Kustomize) |
| Images | 6 × `ghcr.io/everesto-inc/agency-*:sha-<commit>`, one tag for all (same agency-backend commit) |
| Node | **control-plane** — platform exception, namespace quota 3 GiB |
| Public URLs | `https://agency-backend-dev.everesto.live` (API + docs) · `https://agency-dev.everesto.live/api` (same API for the web app) |
| Secrets | Infisical project `orchid-agency-backend-gitops`, env `dev` → ESO → Secret `agency-backend` |
| Data | MySQL HeatWave (database `agency`) · shared Redis (own ACL user + key prefix) · bucket `dev-agency-media` |
| Dashboards | `grafana/` → Grafana org **orchid** (Backstage → Monitoring tab) |

## The picture

```mermaid
flowchart LR
  subgraph net[Internet]
    U([users · web app])
  end
  CF[Cloudflare] --> ALB["alb · Traefik<br/>*.everesto.live TLS"]
  U --> CF
  ALB --> KT["K3s Traefik<br/>Ingress agency-backend / agency-api"]
  subgraph ns["namespace dev-agency · control-plane node · quota 3 GiB"]
    EG[edge-gateway]
    MG[model-gateway]
    T1[topic-ev-research]
    T2[topic-product-finder]
    T3[topic-finance]
    J["Jobs (every Sync)<br/>CronJobs (schedules)"]
    S[[Secret agency-backend]]
  end
  KT --> EG
  EG --> T1 & T2 & T3
  EG & T1 & T2 & T3 --> MG
  J --> EG & MG
  MG --> GEM[(Gemini)]
  INF[(Infisical<br/>orchid-agency-backend-gitops / dev)] -->|ESO every 5 min| S
  S -.env.-> EG & MG & T1 & T2 & T3 & J
  EG & MG & T1 & T2 & T3 & J --> DB[(MySQL HeatWave)]
  EG & MG & T1 & T2 & T3 --> R[(Redis · shared)]
  EG & T1 & J --> B[(bucket dev-agency-media)]
  P[Prometheus · Alloy] -.scrapes /metrics.-> EG & MG & T1 & T2 & T3
```

## Repository layout

| Path | What | Who changes it |
|---|---|---|
| `apps/dev/kustomization.yaml` | namespace + the 6 image tags (move together) | deploy = change the tags → Sync |
| `apps/dev/services.yaml` | the 5 Deployments + Services | hand-edited (see [Workloads](workloads.md)) |
| `apps/dev/jobs.yaml` | 3 Sync-hook Jobs (migrations, accounts) | hand-edited (see [Jobs](jobs.md)) |
| `apps/dev/cronjobs.yaml` | 6 CronJobs (quality, EV data) | hand-edited |
| `apps/dev/externalsecret.yaml` | Infisical → Secret `agency-backend` | rarely |
| `apps/dev/ingress.yaml` | the two public hosts | rarely (see [Live URLs](networking.md)) |
| `argocd/` | AppProject `orchid`, Application, secret store — **copies**; the live ones come from the platform tenant file | Backstage / platform |
| `grafana/` | dashboards as code → Grafana org orchid | anyone, via PR (see [Monitoring](monitoring.md)) |
| `deployment.json` | facts Backstage reads (namespace key `agency`, secrets list) | Backstage |
| `.github/CODEOWNERS` | reviewers per path | Backstage access sync — don't edit |

`main` is protected: pull request + 1 approval from `orchid-maintainers` / `orchid-managers` (`apps/prod/` and
`argocd/argocd-prod.yaml`: managers only).

## Pages

1. [Workloads](workloads.md) — the 5 services: image, memory, probes, which secrets each one gets.
2. [Jobs & schedules](jobs.md) — Sync-hook Jobs and CronJobs: how Kubernetes runs them, how to operate them.
3. [Secrets](secrets.md) — Infisical → External Secrets → pods; admins as data; rotating.
4. [Live URLs & networking](networking.md) — Cloudflare → alb → Traefik → Ingress; what is (not) public; isolation.
5. [Data services](data.md) — MySQL HeatWave, Redis, object storage: users, prefixes, TLS.
6. [Monitoring](monitoring.md) — metrics, Grafana dashboards from `grafana/`, alerts.
7. [Deploy, rollback & troubleshooting](operations.md) — day-to-day and when things break.
8. [Platform guardrails](platform.md) — what the platform enforces around this namespace.
