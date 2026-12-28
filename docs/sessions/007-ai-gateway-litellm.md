# Session 007 — AI Gateway (LiteLLM Proxy) Decision, Deployment, and PreSync Fix

- **Date:** 2026-12-28
- **Focus:** Make `make cluster-up` idempotent after ArgoCD self-management, select and deploy the internal AI Gateway (**LiteLLM Proxy**) with lightweight local PostgreSQL + Redis, resolve the local ArgoCD `PreSync` migration deadlock, and verify everything live on `k3d-ai-platform`.
- **ADRs Created:** [ADR-0003](../adr/ADR-0003-ai-gateway-litellm.md) (Accepted).
- **Pull Requests:**
  - PR #4 (`deedc46`): `fix(makefile): skip helm upgrade when argocd is self-managed`
  - PR #5 (`188609c`): `feat(ai-gateway): adopt LiteLLM Proxy with ADR-0003`
  - PR #6 (`22852dc`): `fix(ai-gateway): disable local PreSync migration job deadlock`

## Decisions & Trade-offs

1. **Idempotent `make cluster-up` after self-management (PR #4):**
   - Guarded `argocd-install` with a check for `application.argoproj.io/argocd`. Once ArgoCD manages itself, `make cluster-up` skips `helm upgrade --install` instead of failing on field ownership conflicts with `argocd-controller`.
2. **LiteLLM Proxy over Agent Router / Envoy AI Gateway ([ADR-0003](../adr/ADR-0003-ai-gateway-litellm.md)):**
   - Adopted **LiteLLM Proxy** (`ghcr.io/berriai/litellm-helm` `1.110.4`) because it provides virtual keys, dollar budgets, spend tracking, an Admin UI, and 100+ provider adapters out of the box—the most common choice for internal company AI gateways.
   - Deferred Agent Router (Envoy AI Gateway) as a revisit option if pure CRD routing, Envoy performance, or Gateway API standards become primary drivers.
3. **Production-parity base + lightweight local stack (PR #5):**
   - Base values (`platform/ai-gateway/values.yaml`) assume external managed PostgreSQL and Redis, `replicaCount: 2`, `system` nodepool pinning, PDB, separate metrics port `4001`, and `migrationJob.hooks.argocd.enabled: true`.
   - Local overlay (`local/ai-gateway-values.yaml`) enables lightweight in-cluster PostgreSQL and Redis (`replicaCount: 1`, small resource sizing, `pdb.enabled: false`) so virtual keys, budgets, spend logs, Admin UI, and distributed rate limits can be tested locally.
   - Kept `litellm-secrets` (`PROXY_MASTER_KEY`, `LITELLM_SALT_KEY`, `REDIS_PASSWORD`) out of Git and added idempotent `make ai-gateway-secrets` (wired into `cluster-up` and `argocd-bootstrap`), `make ai-gateway-credentials`, and `make help`.
4. **Local `PreSync` migration deadlock fix (PR #6):**
   - In local `k3d`, `db.deployStandalone: true` deploys PostgreSQL inside the main ArgoCD `Sync` phase, while `migrationJob.hooks.argocd.enabled: true` ran `Job/litellm-migrations` in `PreSync`—blocking all other resources until `litellm-postgresql:5432` was reachable (deadlock).
   - Fixed by setting `migrationJob.enabled: false` in `local/ai-gateway-values.yaml` (keeping `PreSync` enabled in production base `platform/ai-gateway/values.yaml`). Without the job, the chart omits `DISABLE_SCHEMA_UPDATE="true"`, so the LiteLLM proxy runs Prisma migrations itself on startup once PostgreSQL is reachable. Also avoids `ttlSecondsAfterFinished: 120` causing `OutOfSync` drift.

## Files Delivered

- [docs/adr/ADR-0003-ai-gateway-litellm.md](../adr/ADR-0003-ai-gateway-litellm.md) — accepted ADR adopting LiteLLM Proxy.
- [docs/adr/README.md](../adr/README.md) — added `ADR-0003` to the index.
- [platform/ai-gateway/values.yaml](../../platform/ai-gateway/values.yaml) — production-parity base Helm values.
- [local/ai-gateway-values.yaml](../../local/ai-gateway-values.yaml) — lightweight local `k3d` overlay (including `migrationJob.enabled: false`).
- [platform/ai-gateway/README.md](../../platform/ai-gateway/README.md) — secret setup and local access documentation.
- [platform/argocd/apps/ai-gateway.yaml](../../platform/argocd/apps/ai-gateway.yaml) — multi-source ArgoCD `Application` pinned to `litellm-helm` `1.110.4`.
- [platform/argocd/projects/platform-core.yaml](../../platform/argocd/projects/platform-core.yaml) — added `ghcr.io/berriai` to `sourceRepos`.
- [platform/namespaces/ai-gateway.yaml](../../platform/namespaces/ai-gateway.yaml) — retained `default-deny-ingress` and added narrow allow rules for proxy `4000`, metrics `4001` (from `observability`), and same-namespace `5432`/`6379`.
- [Makefile](../../Makefile) — idempotent `argocd-install`, `ai-gateway-secrets`, `ai-gateway-credentials`, and `help` (`.DEFAULT_GOAL`).
- [docs/sessions/README.md](README.md) — Session 007 index row.
- This recap.

## Verification State (Live on `k3d-ai-platform`)

- Confirmed Session 006 live: `ai-gateway`, `inference`, and `observability` namespaces `Active`; leftover `team-a`/`team-b` deleted; `platform-root`, `argocd`, and `platform-namespaces` `Synced` and `Healthy`.
- Verified `make cluster-up`, `make ai-gateway-secrets` (skips overwrite), `make ai-gateway-credentials`, and `make help`.
- After PR #6 merged and ArgoCD synced `ai-gateway`:
  - **ArgoCD apps:** `ai-gateway`, `argocd`, `platform-namespaces`, and `platform-root` are all `Synced` and `Healthy`.
  - **Pods (`ai-gateway`):** `litellm-5f49857cdf-n8wgr`, `litellm-postgresql-0`, and `litellm-redis-master-0` are all `1/1 Running` (`litellm` restarted twice while waiting for Postgres, then ran migrations and came up healthy).
  - **Storage & network:** `pvc/data-litellm-postgresql-0` is `Bound` (`1Gi`); all 5 `NetworkPolicy` objects exist (`default-deny-ingress`, `allow-litellm-ingress`, `allow-litellm-datastores-ingress`, `litellm-postgresql`, `litellm-redis`).
  - **Endpoints:**
    - `GET /health/readiness` (port `4000`) → `{"status":"healthy","db":"connected"}`
    - `GET /metrics` (port `4001`) → `307 Temporary Redirect` to `/metrics/` (metrics server responding)

## Open Follow-Ups (Next Sessions)

- Wire a model provider API key (in `litellm-secrets`) and model alias in `proxy_config`, then test a chat completion and virtual key in LiteLLM.
- Author next singleton component ADRs: `observability` and `inference`.
