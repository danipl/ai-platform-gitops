# Internal AI Platform Reference Architecture

A production-grade reference architecture for operating internal AI capabilities on **Kubernetes** through declarative **GitOps** workflows and end-to-end **Observability (o11y)**.

---

## Vision & Problem Statement

Engineering organizations adopting AI rapidly encounter a recurring operational gap: ad-hoc API keys, ungoverned model deployments, opaque token spend, and fragile local prototypes that do not survive production constraints.

A concrete target use case is an **internal company AI platform** where developers use coding and AI agents (such as **OpenCode**, **Pi**, and similar tools) backed by **company-provided AI models**—both self-hosted and external foundation model providers.

This repository defines a repeatable, vendor-neutral blueprint for building that platform as first-class production infrastructure:

- **Hybrid Inference & Model Serving:** Unified routing and lifecycle management across self-hosted models and external foundation model providers.
- **Agentic Workloads:** Secure, auditable access and execution environments for developer agents (e.g., OpenCode, Pi) and autonomous tool-using agents.
- **Access & Cost Control:** Centralized authentication, quota enforcement, rate limiting, and chargeback visibility across teams and applications.
- **Declarative Operations:** Every platform capability expressed as version-controlled state and reconciled continuously on Kubernetes.

---

## Core Architectural Pillars

### 1. Kubernetes-Native Foundation
Built on standard Kubernetes primitives to ensure portability and operational consistency. The architecture enforces multi-tenant isolation, workload resilience, predictable resource boundaries, and strict parity between local development environments and production clusters.

### 2. Declarative GitOps
Git is the single source of truth for all cluster and platform state. Changes are reproducible, peer-reviewed, auditable, and rolled out through progressive delivery patterns—eliminating configuration drift and manual, imperative interventions.

### 3. End-to-End Observability (o11y)
Unified telemetry spans the entire stack: cluster and accelerator utilization, inference latency and throughput (e.g., time-to-first-token, inter-token latency, saturation), request traces across agentic flows, and granular token and cost economics.

### 4. Governance & FinOps by Design
Security boundaries, identity-aware access policies, rate limiting, budget guardrails, and compute efficiency are architectural primitives—not afterthoughts. Every workload operates under least-privilege defaults and measurable cost attribution.

---

## Project Status & Evolution

This repository is in **active, incremental development**.

To avoid premature tool lock-in, no specific GitOps controllers, templating engines, gateways, inference servers, or observability vendors are assumed upfront. Capabilities are defined first at the architectural level; concrete technology selections are evaluated, justified, and recorded incrementally as **Architecture Decision Records (ADRs)** under `docs/adr/` as the platform evolves.

### Guiding Workflow
1. Define the architectural capability and non-functional requirements.
2. Evaluate candidate technologies and document trade-offs in `docs/adr/`.
3. Implement the declarative configuration with full observability and production-parity defaults.
4. Validate locally and promote through GitOps workflows.

### Repository Separation
- **Platform Implementation:** Declarative Helm charts, ArgoCD definitions, Kubernetes manifests, and overlays representing production-ready solutions (local environments exist only as disposable testbeds and do not drive architectural ADRs).
- **[docs/adr/](docs/adr/README.md):** Production Architecture Decision Records (index, rationale, trade-offs, and consequences).
- **[docs/guide/](docs/guide/README.md):** Step-by-step learning guide for AI platform engineering, from GPUs to agents. Also available as a [PDF](docs/guide/ai-platform-engineering-guide.pdf).
- **[docs/sessions/](docs/sessions/README.md):** Post-session recaps of delivered configurations and decisions for ongoing reference and learning.
