# Session 004 — GitOps Controller Decision (ArgoCD & App-of-Apps)

- **Date:** 2026-12-22
- **Focus:** Evaluate and decide the platform GitOps controller, bootstrap pattern, and nodepool placement (ADR-0002), aligning with the shared inference pool architecture and ADR-0001.
- **ADRs Created:** [ADR-0002](../adr/ADR-0002-gitops-argocd.md) — GitOps: adopt ArgoCD with App-of-Apps pattern.

## Decision Process

1. **Controller selection (ArgoCD vs. Flux):**
   - Evaluated footprint, multi-tenancy (`AppProject` vs. Kubernetes RBAC impersonation), Helm lifecycle (`helm template` vs. `helm-controller`), ordering (sync waves vs. `dependsOn`), and built-in UI visibility.
   - Selected **ArgoCD**, driven by enterprise adoption, onboarding/hiring familiarity, and built-in UI for rollout inspection.
   - Recorded accepted trade-offs: higher memory/CPU footprint, no native `helm ls` release secrets, and centralized `Application` CRD blast radius.
2. **Bootstrap & scaling pattern (App-of-Apps vs. ApplicationSets):**
   - Clarified the shared-inference topology: one auto-scalable vLLM deployment serves all teams behind a common AI gateway that owns auth, permissions, rate limits, and token quotas.
   - Selected **App-of-Apps** for singleton platform components (`argocd`, `ai-gateway`, `inference`, `observability`) to keep PR diffs explicit without template indirection.
   - Deferred **ApplicationSets** until multi-cluster matrix fan-out or per-team namespace/inference duplication triggers a revisit.
3. **Alignment with ADR-0001:**
   - Because teams call the shared gateway rather than running separate vLLM namespaces, default-deny `NetworkPolicy` scaffolds focus on **platform namespaces**—especially ensuring only `ai-gateway` can reach `inference` on the serving port (preventing gateway bypass).
4. **Nodepool placement (`platform.ai/nodepool: system`):**
   - Confirmed `local/k3d-config.yaml` already labels `agent:0` as `platform.ai/nodepool=system` and `agent:1` as `platform.ai/nodepool=workload`.
   - Documented `nodeSelector: { platform.ai/nodepool: system }` for ArgoCD, plus the production EKS requirement to pair labels with **taints/tolerations** so workloads cannot land on `system` nodes.

## Files Delivered

- [docs/adr/ADR-0002-gitops-argocd.md](../adr/ADR-0002-gitops-argocd.md) — decision, alternatives, guardrails, consequences, and revisit triggers.
- [docs/adr/README.md](../adr/README.md) — ADR-0002 index row.
- [docs/sessions/README.md](README.md) — Session 004 index row.
- This recap.

## Verification State

- Documentation-only session; no cluster manifests or cluster state modified.
- `local/k3d-config.yaml` verified read-only to confirm `platform.ai/nodepool` labels exist without taints.

## Open Follow-Ups

- Delete leftover proof namespaces from Session 003 if still present: `kubectl delete ns team-a team-b`.
- Bootstrap ArgoCD on the local `k3d` cluster pinned to `platform.ai/nodepool: system`, with explicit resource requests/limits and scoped `AppProject`s.
- Define the base `App-of-Apps` repository layout (root `Application`, platform apps, and default-deny platform namespace scaffolds).
- Production EKS reminder: configure taints on `system` nodes alongside `platform.ai/nodepool=system` labels (and enable VPC CNI NetworkPolicy support per ADR-0001).

## Next Session Starting Point

Design the GitOps directory layout and bootstrap ArgoCD on `k3d` (`system` nodepool) using the App-of-Apps pattern defined in ADR-0002.
