# Session 006 — ArgoCD App-of-Apps, Self-Management, and Namespace Scaffolds

- **Date:** 2026-12-26
- **Focus:** Wire the scoped `platform-core` `AppProject`, the root App-of-Apps `Application`, ArgoCD self-management, and platform namespace scaffolds with default-deny ingress `NetworkPolicy`.
- **ADRs Created:** None (implements [ADR-0001](../adr/ADR-0001-network-default-cni.md) and [ADR-0002](../adr/ADR-0002-gitops-argocd.md)).

## Decisions & Trade-offs

1. **Scoped `platform-core` `AppProject`:**
   - Replaced wildcard `default` project permissions with explicit `sourceRepos` (`danipl/ai-platform-gitops` and `argo-helm`), explicit destination namespaces (`argocd`, `ai-gateway`, `inference`, `observability`), and an explicit `clusterResourceWhitelist`.
2. **Multi-source ArgoCD self-management:**
   - `platform/argocd/apps/argocd.yaml` pairs the pinned upstream `argo/argo-cd` `10.20.13` chart with `$values/platform/argocd/values.yaml` and `$values/local/argocd-values.yaml` from Git (matching `make argocd-install`).
   - Marked `$values/local/argocd-values.yaml` with a comment to remove or replace it with an environment overlay for real production clusters.
   - `prune: false` and omitted `resources-finalizer.argocd.argoproj.io` protect ArgoCD, `platform-root`, and platform namespaces from accidental cascade deletion.
3. **Explicit `make argocd-bootstrap` target:**
   - Because `danipl/ai-platform-gitops` is currently private (unauthenticated HTTPS returns 404), `argocd-bootstrap` is kept as an explicit target rather than invoked automatically by `make cluster-up`.
   - On a fresh cluster, register a read-only Git repo credential Secret in the `argocd` namespace (never committed to Git) before running `make argocd-bootstrap`.
4. **Platform namespace scaffolds with baseline security defaults:**
   - Created `ai-gateway`, `inference`, and `observability` namespaces with `default-deny-ingress` `NetworkPolicy` and Pod Security Admission labels (`enforce: baseline`, `warn/audit: restricted`).
   - Kept `inference` ingress locked down until the `ai-gateway` and `inference` ADRs define exact serving ports and pod labels for the allow rule.

## Files Delivered

- [platform/argocd/projects/platform-core.yaml](../../platform/argocd/projects/platform-core.yaml) — scoped `AppProject` for singleton platform components.
- [platform/argocd/apps/argocd.yaml](../../platform/argocd/apps/argocd.yaml) — multi-source ArgoCD self-management `Application`.
- [platform/argocd/apps/namespaces.yaml](../../platform/argocd/apps/namespaces.yaml) — `Application` reconciling `platform/namespaces/` at sync-wave `-1`.
- [platform/bootstrap/root-app.yaml](../../platform/bootstrap/root-app.yaml) — root App-of-Apps `Application` (`platform-root`).
- [platform/namespaces/ai-gateway.yaml](../../platform/namespaces/ai-gateway.yaml) — `ai-gateway` namespace + default-deny ingress `NetworkPolicy`.
- [platform/namespaces/inference.yaml](../../platform/namespaces/inference.yaml) — `inference` namespace + default-deny ingress `NetworkPolicy`.
- [platform/namespaces/observability.yaml](../../platform/namespaces/observability.yaml) — `observability` namespace + default-deny ingress `NetworkPolicy`.
- [Makefile](../../Makefile) — added `argocd-bootstrap` target.
- [docs/sessions/README.md](README.md) — Session 006 index row.
- This recap.

## Verification State

- Validated all 7 new YAML manifests with `yq eval`.
- Verified `make -n argocd-bootstrap` expands cleanly to `kubectl apply` calls for `platform-core.yaml` and `root-app.yaml`.
- Cluster `k3d-ai-platform` was stopped, so `kubectl apply --dry-run=client` could not reach API discovery; live apply/sync verification remains pending.

## Open Follow-Ups

- Start the cluster (`make cluster-up`), add read-only repo credentials to `argocd`, run `make argocd-bootstrap`, and verify `platform-root`, `argocd`, and `platform-namespaces` sync cleanly.
- Delete leftover Session 003 proof namespaces if still present: `kubectl delete ns team-a team-b`.
- Author next ADRs for singleton platform components: `ai-gateway`, `inference`, and `observability`.
