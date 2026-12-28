# Architecture Decision Records (ADRs)

This directory records **production architecture and technology decisions** for the Internal AI Platform (see [AGENTS.md](../../AGENTS.md)).

## Scope Rule

- **Record here:** Decisions that shape the production platform—GitOps tooling, ingress/AI gateways, authentication, quotas/FinOps, model serving, observability, security boundaries, and cloud/cluster design.
- **Do NOT record here:** Local laptop tooling, emulator choices, or workstation-only workarounds. Local environments are disposable testbeds used to validate production-shaped configurations.

## Lifecycle

- **Proposed:** Under evaluation; not yet committed.
- **Accepted:** Approved and active standard for this repository.
- **Superseded:** Replaced by a newer ADR (link to the replacement).
- **Deprecated:** No longer recommended for new work.

## Index

| ID | Title | Status | Date |
| --- | --- | --- | --- |
| [ADR-0001](./ADR-0001-network-default-cni.md) | Network — adopt platform-default CNI, defer eBPF policy engine | Accepted | 2026-12-21 |
| [ADR-0002](./ADR-0002-gitops-argocd.md) | GitOps — adopt ArgoCD with App-of-Apps pattern | Accepted | 2026-12-22 |
| [ADR-0003](./ADR-0003-ai-gateway-litellm.md) | AI Gateway — adopt LiteLLM Proxy | Accepted | 2026-12-28 |
| [ADR-0004](./ADR-0004-ingress-gateway-envoy.md) | North-South Traffic — adopt Envoy Gateway (Gateway API) | Accepted | 2026-12-28 |
