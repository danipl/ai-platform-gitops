# AGENTS.md

Operating rules for AI coding agents working in this repository. Keep this file minimal; load deeper context on demand using the routing table below.

## Dynamic Context Routing

Read only the context relevant to the active task before proposing or making changes:

| Task Scope | Load First |
| --- | --- |
| Repository vision, pillars, and current status | `README.md` |
| Creating branches, commits, or pull requests | `GIT.md` |
| Local cluster lifecycle and repo tasks | `Makefile` (with `local/k3d-config.yaml`) |
| Introducing, evaluating, or changing a tool/component | `docs/adr/` (existing ADRs and index, once created) |
| Learning a platform concept (plain-English notes) | `docs/concepts/` (e.g., `cni-and-ebpf.md`) |
| Learning or explaining AI platform topics, or editing the guide | `docs/guide/README.md` (rebuild the PDF with `scripts/guide/build.py`) |
| Modifying a specific platform domain or manifest | Nearest domain `README.md` or local `AGENTS.md` (if present) |
| Architectural or structural changes | All affected ADRs and root/domain documentation |

> Do not duplicate detailed specifications into this file. Add scoped documentation close to the relevant directory and register it here only when it becomes a cross-cutting entry point.

---

## Non-Negotiable Rules

### 1. ADR-First Evolution
- Never introduce a new infrastructure component, tool, vendor, or architectural pattern without a corresponding Architecture Decision Record in `docs/adr/`.
- Every ADR must document the problem statement, options considered, trade-offs, and consequences.
- Do not assume or hardcode unapproved technologies. Until an ADR locks in a tool, work at the capability and interface level.

### 2. Declarative & GitOps-First
- All platform state must be declarative, reproducible, and version-controlled.
- Keep configurations environment-agnostic; separate base definitions from environment overlays.
- Reject imperative hacks, one-off manual cluster mutations, and hardcoded environment specifics (cluster names, IPs, secrets, or tenant identifiers).

### 3. Production Parity
- All manifests and configurations must meet production standards—even when targeting local development environments.
- Enforce by default: namespace/tenant isolation, explicit resource requests and limits, non-root security contexts, least-privilege RBAC, network boundaries, and graceful degradation/shutdown behavior.

### 4. Observability as a Requirement
- No platform component is complete without an explicit telemetry and health-check strategy.
- Every workload and service must define readiness/liveness probes and expose structured signals (metrics, logs, and traces as applicable) aligned with platform o11y standards.

### 5. Keep Documentation Synced
- Any structural, operational, or architectural change must update the corresponding documentation (`README.md`, `docs/adr/`, or domain docs) in the same change set.
- Do not leave stale references, undocumented components, or unrecorded design shifts.
