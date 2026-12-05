# agency-backend-gitops

CD of [agency-backend](https://github.com/Everesto-Inc/agency-backend) — DevOps Space **orchid**, Argo CD app
`dev-agency-backend` (manual sync), namespace `dev-agency` on the control-plane.

**Docs:** `docs/` — Backstage → agency-backend-gitops → Tech Docs (workloads, jobs, secrets, URLs, data, monitoring,
operations, platform guardrails).

| Path | What |
|---|---|
| `apps/dev/` | the deployment (Kustomize): 5 services, 3 Sync-hook Jobs, 6 CronJobs, ExternalSecret, Ingress — **hand-edited** |
| `grafana/` | dashboards as code → Grafana org orchid (`agency.json` LLMOps, `dashboard.json` health) |
| `argocd/` | copies of the Argo CD objects (live ones come from the platform tenant file) |
| `deployment.json` | facts Backstage reads |

Deploy: set all six image tags in `apps/dev/kustomization.yaml` → PR → Sync. Don't use Backstage's Deploy / Promote /
Delete on this app (hand-edited, 6 images) — see docs → *Deploy, rollback & troubleshooting*.
Secrets: Infisical `orchid-agency-backend-gitops` → ESO. Never in this repo.
