# Deploy, rollback & troubleshooting

!!! warning "Hand-edited deployment — don't use Backstage's Deploy / Promote / Delete here"
    Those buttons assume one image and would rewrite the platform tenant file back to the standard 1536 Mi on the
    tenant worker. Until Backstage has "Import deployment", agency is deployed by editing this repo.

## Deploy a new build to dev

CI in agency-backend pushes all six images with the same tag `sha-<commit>` (main only).

1. In `apps/dev/kustomization.yaml` set **all six** `newTag:` lines to the new `sha-<commit>` (they move together —
   the services share one schema and one API contract).
2. Commit with what changed (e.g. `dev: sha-a30874c (schema baseline)`) → pull request → merge.
3. Argo CD → `dev-agency-backend` → **Sync**. Order: secret → migrations → accounts → rollout ([Jobs](jobs.md)).
4. Check:

```bash
sudo kubectl -n argocd get application dev-agency-backend        # Synced / Healthy
sudo kubectl -n dev-agency get pods                             # 5 Running (+ finished Jobs)
curl -s https://agency-backend-dev.everesto.live/api/v1/topics | head -c 300
```

## Roll back

Set the six tags back to an older `sha-…` (CI keeps the last 5 images in ghcr.io) → merge → Sync. **Migrations don't
roll back** (MySQL commits DDL at once): an older image must still work with the newer schema — migrations are written
additive for that reason.

## Prod

Not promoted yet. It will be `apps/prod/` + `argocd/argocd-prod.yaml` (managers only, CODEOWNERS), namespace
`prod-agency`, Infisical env `prod`, its own Redis user (`…-prod`). Prod requires `ENVIRONMENT=prod` → Ed25519 JWT
keys, strict CORS and TLS-verified MySQL.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Application `OutOfSync` | expected — sync is manual | Sync |
| Sync fails, rollout never starts | a Sync hook failed (usually `agency-migrate`) | its log → fix forward in agency-backend → new tag → Sync |
| ExternalSecret `SecretSyncedError` | ESO login missing/rotated, or store missing | Backstage → Secrets → **New ESO login**; `kubectl get clustersecretstore infisical-agency-backend-dev` |
| pod `CreateContainerConfigError` | a key the pod maps is missing in Infisical | add it (see [Secrets](secrets.md)) → force-sync → restart |
| pod `CrashLoopBackOff` | app refuses to start (DB/Redis unreachable, bad secret) | `kubectl -n dev-agency logs deploy/<name> --previous` |
| pod `Pending` | quota full (3 GiB / 12 pods) or node | `kubectl -n dev-agency describe pod <name>`; `kubectl -n dev-agency describe quota` |
| `OOMKilled` | container over its memory limit | raise it in `services.yaml` within the quota |
| `ImagePullBackOff` | tag doesn't exist (typo, not pushed from main) | check the tag in ghcr.io |
| 404 on the public URL | wrong path (only `/api`, `/docs`, `/openapi.json` are public) | [Live URLs](networking.md) |
| Grafana dashboard missing / old | not imported yet, or edited only in Grafana | Backstage → orchid → Members → Sync now |
