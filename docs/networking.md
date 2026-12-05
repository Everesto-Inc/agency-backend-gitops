# Live URLs & networking

| URL | Ingress | Goes to | For |
|---|---|---|---|
| `https://agency-backend-dev.everesto.live/api/…` | `agency-backend` | `edge-gateway:8000` | the public API |
| `https://agency-backend-dev.everesto.live/docs`, `/openapi.json` | `agency-backend` | `edge-gateway:8000` | interactive API docs |
| `https://agency-dev.everesto.live/api/…` | `agency-api` | `edge-gateway:8000` | the same API on the **web app's own host** — the browser calls its own origin, so no CORS |
| `https://agency-dev.everesto.live/` | (agency-frontend-gitops) | the web app | users |

Everything else stays inside the cluster: `/metrics`, `/health/*`, the model gateway and the topic services have
**no** public path.

## The path of a request

```mermaid
flowchart LR
  B([browser]) -->|HTTPS| CF["Cloudflare<br/>DNS + proxy"]
  CF -->|"HTTPS (Origin CA cert)"| ALB["alb VM · Traefik<br/>rule *-dev.everesto.live"]
  ALB -->|"HTTP, inside the VCN"| KT["K3s Traefik<br/>(in-cluster)"]
  KT -->|"Ingress host + path"| EG["Service edge-gateway:8000"]
```

- **TLS** ends at alb (`*.everesto.live`, Cloudflare Origin certificate). alb is the platform's only public entry
  point.
- alb already forwards every `*-dev.everesto.live` host to the in-cluster Traefik — a new dev host needs **no alb
  change**, only an Ingress here.
- `CLIENT_IP_HEADER=CF-Connecting-IP`: the edge gateway reads the real client IP from Cloudflare's header (rate
  limits, logs).

## Isolation (set by the platform, not here)

| What | Effect |
|---|---|
| NetworkPolicy `tenant-isolation` | pods here accept traffic only from this namespace and from platform namespaces (Traefik, monitoring) — never from another tenant |
| no NodePort / LoadBalancer | quota `services.nodeports: 0` — the only way in is an Ingress |
| egress | open: Gemini, Tavily, shops and open-data sites, MySQL, Redis, the bucket |

## Adding a URL

Add a rule to `apps/dev/ingress.yaml` (host `<something>-dev.everesto.live`, `ingressClassName: traefik`) → PR →
Sync. Expose only what users need — keep `/metrics` and health endpoints internal.
