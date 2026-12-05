# Platform guardrails

The namespace and its limits are **not** in this repo: they come from the platform tenant file
`gitops-backstage/platform/tenants/orchid/agency-backend.yaml` (applied by the root Argo CD app `platform-tenants`).
Tenants can't change them — the Argo CD project only lets this repo create app objects.

| Guardrail | Value for dev-agency | Note |
|---|---|---|
| Namespace labels | `everesto.live/tenant=true`, project `orchid`, env `dev` | other tenants' NetworkPolicies key on the tenant label |
| Pod Security | `enforce: baseline`, `warn: restricted` | no privileged / hostPath / hostNetwork pods |
| ResourceQuota | memory 3072 Mi (requests and limits), CPU requests 1, 12 pods, 5 Services, 0 NodePorts / LoadBalancers / PVCs | **exception** — the standard tenant budget is 1536 Mi on the tenant worker |
| LimitRange | default 256 Mi limit / 64 Mi request, max 1024 Mi per container | for containers that set nothing |
| NetworkPolicy | ingress only from this namespace + platform namespaces | see [Live URLs](networking.md) |
| Placement | control-plane node (`nodeSelector` in every manifest) | decided 2026-11-25: apps too big for the tenant worker go here, capped so they can't starve K3s / AWX / Argo CD |
| RoleBinding `backstage-read-agency-backend` | Backstage may **read** this namespace | the CD tab (pods, jobs, logs) |
| Namespace deletion | `Delete=false` | never removed by Argo CD; by hand after a deliberate delete |

## Argo CD project `orchid`

| Allowed | Value |
|---|---|
| source repos | `https://github.com/Everesto-Inc/*-gitops.git` |
| destinations | exactly `dev-agency`, `prod-agency` |
| cluster-wide objects | none |
| namespaced kinds | Deployment, Service, ConfigMap, Ingress, ExternalSecret, CronJob, Job, HorizontalPodAutoscaler, PodDisruptionBudget |

No Secret, SecretStore, RBAC, NetworkPolicy or quota can be created from this repo.

## Who may do what

| Role in orchid | Here |
|---|---|
| developers | read; Grafana Viewer |
| maintainers | review + merge (CODEOWNERS); sync dev; Grafana Editor |
| managers | + `apps/prod/`, `argocd/argocd-prod.yaml`, prod secrets, sync prod |
| platform-team | everything; tenant file and quota |

!!! note "The 3 GiB exception"
    A Backstage **Promote** or **Delete** rewrites the tenant file to the standard limits. Until Backstage has
    "Import deployment", platform-team keeps this file by hand.
