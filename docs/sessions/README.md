# Session Recaps

Post-session records documenting what was actually **configured, delivered, and decided** in each working session—built for future reference and learning.

Each recap captures:
1. Production capabilities and configurations delivered (paths, charts, manifests).
2. Key architectural decisions and trade-offs made during the session (linked to ADRs in `docs/adr/` when applicable).
3. Verification steps and open follow-ups for the next session.

| Session | Focus | Status |
| --- | --- | --- |
| [001](./001-platform-vision-and-foundations.md) | Platform vision (OpenCode/Pi → company models), external provider routing, and repo boundaries | Complete |
| [002](./002-local-k3d-cluster-bootstrap.md) | Local `k3d` cluster bootstrap (`ai-platform`), lifecycle `Makefile`, and cloud parity strategy | Complete |
| [003](./003-network-cni-decision.md) | Network CNI decision (ADR-0001) and NetworkPolicy enforcement proof | Complete |
| [004](./004-gitops-argocd-decision.md) | GitOps controller decision (ADR-0002: ArgoCD + App-of-Apps) | Complete |
| [005](./005-argocd-bootstrap.md) | ArgoCD local bootstrap (`10.20.13` / `v3.6.7`), base/local values, and idempotent `Makefile` | Complete |
| [006](./006-argocd-app-of-apps.md) | ArgoCD `platform-core` `AppProject`, root App-of-Apps, self-management, and namespace scaffolds | Complete |
| [007](./007-ai-gateway-litellm.md) | AI Gateway decision (ADR-0003: LiteLLM Proxy), idempotent `Makefile`, local PreSync fix, and live verification | Complete |
| [008](./008-envoy-gateway-ingress.md) | North-south ingress (ADR-0004: Envoy Gateway / Gateway API), `*.localhost:18080` routing, and live verification | Complete |
