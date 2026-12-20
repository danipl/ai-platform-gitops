# Session 001 — Platform Vision, Scope & Repository Structure

- **Date:** 2026-12-20
- **Focus:** Define the target production use case, separate production architecture from local dev testbeds, and establish repository documentation boundaries.
- **ADRs Created:** None (no production component selected yet).

## Target Use Case (North Star)

Build a production-grade **internal company AI platform** on Kubernetes where developers use coding and AI agents (such as **OpenCode**, **Pi**, and similar tools) backed by **company-provided AI models** through a single internal endpoint.

### Core Pattern: Unified Gateway + Hybrid Model Access
- Developers point OpenCode, Pi, or other agents to one internal URL (e.g., `https://ai.internal.company/v1`) using a company-issued credential.
- **Self-hosted models:** Requests for internal models route to Kubernetes inference workloads (e.g., `vLLM`).
- **External provider routing:** Requests for external models (OpenAI, Anthropic, Gemini, etc.) route through the same AI Gateway using centrally managed company API keys—never distributed to developer laptops.
- **Why this matters:** Centralized key custody, per-team/developer rate limits and token budgets, fallback/resilience across providers and internal GPUs, and a single audit/observability trail.

## Key Repository Decisions

1. **Production-only ADRs (`docs/adr/`):** ADRs record only production architecture and technology decisions. Local workstation tooling and limitations are disposable testbeds and do **not** get ADRs.
2. **Clear repository separation:**
   - **Platform implementation:** Declarative Helm charts, ArgoCD configs, Kubernetes manifests, and overlays.
   - **[docs/adr/](../adr/README.md):** Production architecture decision records.
   - **[docs/sessions/](README.md):** Post-session recaps capturing what was actually delivered and decided.
3. **Working agreement:** During sessions, focus on designing and validating real production configurations; at session close, consolidate the delivered work, write the recap, commit, and push.

## Files Updated in This Session

- [README.md](../../README.md) — Added the internal AI agent use case (OpenCode, Pi) and repository separation map.
- [docs/adr/README.md](../adr/README.md) — Reset to a clean production-only ADR index.
- [docs/sessions/README.md](README.md) — Established session recap index.
- [docs/sessions/001-platform-vision-and-foundations.md](001-platform-vision-and-foundations.md) — This recap.

## Next Session Starting Point

Choose and build the first real production slice:
1. **GitOps foundation:** Repository directory structure, ArgoCD bootstrap, and base/overlay convention.
2. **AI Gateway & Access:** Unified OpenAI-compatible endpoint, authentication, rate limiting, budgets, and external provider routing.
3. **Model Serving:** Self-hosted inference contract and GPU-ready overlays.
4. **Observability & FinOps:** Latency (TTFT/ITL), token accounting, and per-team/agent tracing.
