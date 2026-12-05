# Workloads

`apps/dev/services.yaml` — five Deployments, each with a Service of the same name on port **8000** (ClusterIP,
in-cluster only). The sixth image, `agency-quality-worker`, has no Deployment: it only runs as CronJobs
([Jobs](jobs.md)).

| Deployment | Image `ghcr.io/everesto-inc/…` | Memory request / limit | Gets these secrets (besides DB, Redis, JWT) |
|---|---|---|---|
| `edge-gateway` | `agency-edge-gateway` | 192 Mi / 384 Mi | `CORS_ALLOWED_ORIGINS`, `EDGE_GATEWAY_SECRET` (as `MODEL_GATEWAY_CLIENT_SECRET`), bucket keys |
| `model-gateway` | `agency-model-gateway` | 256 Mi / 512 Mi | `GEMINI_API_KEY` (**only here**), all five `*_GATEWAY_SECRET` → `MODEL_GATEWAY_CLIENTS` |
| `topic-ev-research` | `agency-topic-ev-research` | 320 Mi / 640 Mi | `TAVILY_API_KEY`, `EV_RESEARCH_GATEWAY_SECRET`, bucket keys |
| `topic-product-finder` | `agency-topic-product-finder` | 256 Mi / 512 Mi | `TAVILY_API_KEY`, `PRODUCT_FINDER_GATEWAY_SECRET` |
| `topic-finance` | `agency-topic-finance` | 256 Mi / 512 Mi | `FINANCE_GATEWAY_SECRET` |

Sum of limits: **2.5 GiB** of the namespace's 3 GiB; the rest is for Jobs (256 Mi each, one at a time).

## Common to every container

| Setting | Value | Why |
|---|---|---|
| replicas | 1, strategy `Recreate` | small cluster; never two versions against one database |
| node | `nodeSelector: node-role.kubernetes.io/control-plane: "true"` | agency is too big for the tenant worker (platform exception) |
| CPU | request 50m, no limit | bursts use free CPU; memory is the hard budget |
| probes | startup + liveness `GET /health/live`, readiness `GET /health/ready` | ready = database + Redis reachable |
| security | non-root (uid 10001), read-only root filesystem, all capabilities dropped, seccomp RuntimeDefault, no service-account token | Pod Security `baseline` is enforced on the namespace |
| `/tmp` | `emptyDir` 256 Mi | the only writable path |
| metrics | annotations `prometheus.io/scrape: "true"`, port 8000, path `/metrics` | Alloy scrapes them → Grafana ([Monitoring](monitoring.md)) |

## Plain settings (not secret)

Set inline in `services.yaml` — change them there, then Sync:

| Variable | Value | Meaning |
|---|---|---|
| `ENVIRONMENT` | `dev` | `prod` turns on the production safety checks (Ed25519 JWT, strict CORS, TLS-only DB) |
| `LOG_LEVEL` / `LOG_JSON` | `INFO` / `true` | JSON logs |
| `CONFIG_DIR` / `PROMPTS_DIR` | `/app/config` / `/app/prompts` | baked into the image (change them in agency-backend, not here) |
| `MODEL_GATEWAY_URL` | `http://model-gateway:8000` | in-cluster |
| `CLIENT_IP_HEADER` | `CF-Connecting-IP` (edge only) | real client IP behind Cloudflare, for rate limits |
| `S3_REGION` / `S3_BUCKET` / `S3_PREFIX` | `eu-paris-1` / `dev-agency-media` / `agency/` | pictures, datasets, reports |

## Talking to each other

Only by Service name inside the namespace: `edge-gateway` → `topic-*` → `model-gateway`. Every call to the model
gateway carries a **call token** signed with the caller's own `*_GATEWAY_SECRET`; the model gateway knows all five
(`MODEL_GATEWAY_CLIENTS`). A topic service can't impersonate another one.

## Changing a workload

1. Edit `apps/dev/services.yaml` (pull request). Keep the security context, node selector and resources pattern.
2. Stay inside the quota (3 GiB memory, 12 pods, 5 Services) — a bigger budget is a platform decision
   (tenant file in gitops-backstage).
3. Merge → Argo CD → **Sync** `dev-agency-backend`.
