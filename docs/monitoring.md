# Monitoring

## Dashboards: `grafana/` (as code)

Every `grafana/*.json` of this repo is imported by Backstage into Grafana org **orchid** (folder `orchid`) — only
members of the orchid space see it, and its data is limited to orchid's namespaces. Shown in Backstage:
agency-backend-gitops → **Monitoring** tab.

| File | Dashboard | Data |
|---|---|---|
| `grafana/agency.json` | **Agency — questions / models / cost / guardrails / quality** (31 panels) | the services' own `/metrics` (`agency_*`) |
| `grafana/dashboard.json` | **agency-backend** — health: replicas, restarts, OOM kills, memory vs quota, CPU, network | Kubernetes (`kube_*`, `container_*`) |
| `grafana/gen_agency.py` | generator of `agency.json` — **edit this, not the JSON** | — |

```bash
python3 grafana/gen_agency.py grafana/agency.json   # regenerate, then commit both files
```

Import: the Backstage access sync (every 30 min, or Backstage → orchid → Members → **Sync now**). A dashboard changed
only in Grafana is overwritten by the next sync — git is the source of truth. How to add one: `grafana/README.md`.

## Metrics

| Source | How it is collected | Examples |
|---|---|---|
| the services' `/metrics` (prometheus_client) | Alloy on the control-plane scrapes pods annotated `prometheus.io/scrape: "true"` | `agency_llm_cost_usd_total`, `agency_llm_tokens_total`, `agency_agent_runs_total`, `agency_guardrail_events_total`, `agency_quality_judge_score` |
| kubelet / cAdvisor | Alloy, per pod | `container_memory_working_set_bytes`, `container_cpu_usage_seconds_total`, `container_oom_events_total` |
| kube-state-metrics | Alloy | `kube_deployment_status_replicas_available`, `kube_pod_container_status_restarts_total`, `kube_resourcequota` |

Every series carries `namespace="dev-agency"`. Counters are per process — use `rate()` / `increase()` (they handle
restarts). Pod logs are **not** in Loki yet; use the CD tab (logs) or `kubectl logs`.

## Alerts

Platform-owned (Prometheus rules in the ansible repo, `files/prometheus/rules/alerts.yml`), emailed to the dev
group:

| Alert | Severity | Fires when |
|---|---|---|
| `AgencyManyFailedAnswers` | page (now, every 4 h) | a high share of questions failed over 30 min (for 10 min) |
| `AgencyLLMCostHigh` | ticket (daily digest) | LLM cost > 2 USD in 24 h |
| `AgencyInjectionSpike` | ticket | > 10 prompt-injection attempts in 1 h |
| `AgencyMetricsMissing` | ticket | no agency metrics scraped for 30 min |

App-level signals the quality jobs raise themselves: `quality-drift` → `ALERT_WEBHOOK_URL` (if set), and
Admin → Quality in the app.
