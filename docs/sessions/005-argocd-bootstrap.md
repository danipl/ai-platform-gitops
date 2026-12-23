# Session 005 — ArgoCD Local Bootstrap

- **Date:** 2026-12-23
- **Focus:** Bootstrap ArgoCD (`argo/argo-cd` `10.20.13` / `v3.6.7`) declaratively on the `system` nodepool and wire idempotent installation into `make cluster-up`.
- **ADRs Created:** None (implements [ADR-0002](../adr/ADR-0002-gitops-argocd.md)).

## Decisions & Trade-offs

1. **Incremental bootstrap before App-of-Apps:**
   - Scoped this session to installing ArgoCD cleanly with base + local overlay values and UI access, deferring `platform-core` `AppProject`, root App-of-Apps, and self-management to the next session.
2. **Base vs. local values split:**
   - Base (`platform/argocd/values.yaml`) holds production-parity defaults: `global.nodeSelector` keeping `kubernetes.io/os: linux` alongside `platform.ai/nodepool: system`, explicit CPU/memory requests and memory-only limits (avoiding CPU throttling during syncs), TLS left enabled, `exec.enabled: false`, and unused controllers disabled.
   - Local overlay (`local/argocd-values.yaml`) overrides only laptop-friendly resource sizing.
   - Built-in `admin` account remains enabled for bootstrap only; must be disabled in production once SSO/OIDC is configured.
3. **Chart `10.20.13` & Helm 4 findings:**
   - `argo/argo-cd` `10.20.13` has no `applicationSet.enabled` flag; scaling `applicationSet.replicas: 0` is required to stop the ApplicationSet controller pod while keeping ApplicationSets deferred per ADR-0002.
   - Replaced deprecated `--atomic` flag with `--rollback-on-failure` in `helm upgrade --install`.
4. **Idempotent `make cluster-up`:**
   - Instead of checking namespace existence (which misses partial/failed installs), `cluster-up` invokes `make argocd-install`, which ensures the `argo` repo and pinned chart version exist and runs `helm upgrade --install --wait --rollback-on-failure`.
   - Kept the `docker update --restart=no` safeguard on `k3d` containers and added `argocd-password` and `argocd-portForward` helper targets.

## Files Delivered

- [platform/argocd/values.yaml](../../platform/argocd/values.yaml) — production-parity base Helm values for `argo/argo-cd` `10.20.13`.
- [local/argocd-values.yaml](../../local/argocd-values.yaml) — local `k3d` resource-sizing overlay.
- [Makefile](../../Makefile) — pinned `ARGOCD_CHART_VERSION := 10.20.13`, `argocd-install` wired into `cluster-up`, `argocd-password`, and `argocd-portForward` targets.
- [docs/sessions/README.md](README.md) — Session 005 index row.
- This recap.

## Verification State

- Validated base and combined values with `helm template argocd argo/argo-cd --version 10.20.13 -n argocd` (`TEMPLATE_OK` / `COMBINED_TEMPLATE_OK`, 6 workload templates carrying `platform.ai/nodepool: system`).
- Verified `make -n argocd-install` syntax after switching to `--rollback-on-failure`.
- Verified live deployment on `k3d-ai-platform`: all ArgoCD pods scheduled on `k3d-ai-platform-agent-0` (`platform.ai/nodepool=system`).
- Confirmed `argocd-applicationset-controller` scaled to 0 replicas after switching to `applicationSet.replicas: 0` (leaving 4 running pods: `application-controller`, `redis`, `repo-server`, `server`).
- Verified `make argocd-password` and UI login via `port-forward` at `https://localhost:8080`.

## Open Follow-Ups

- Wire **ArgoCD self-management**, scoped **`platform-core` `AppProject`**, and **root App-of-Apps `Application`** (per ADR-0002).
- Add platform namespace scaffolds (`ai-gateway`, `inference`, `observability`) with default-deny ingress `NetworkPolicy` (per ADR-0001 and ADR-0002).
- Enable/verify `global.networkPolicy` options in `argo/argo-cd` during hardening.
- Delete leftover Session 003 proof namespaces if still present: `kubectl delete ns team-a team-b`.
- Remember to stop the local cluster when finished: `make cluster-down`.

## Next Session Starting Point

Create the `platform-core` `AppProject`, the root App-of-Apps `Application`, and the ArgoCD self-management `Application` so ArgoCD reconciles its own configuration and platform components directly from Git.
