# ADR-0003: AI Gateway — Adopt LiteLLM Proxy

- **Status:** Accepted
- **Date:** 2026-12-28

## Context

The internal AI platform needs a single front door for developer tools and
AI agents (such as **OpenCode** and **Pi**) to call both external
foundation model providers and future self-hosted models (see
[README.md](../../README.md)).

To satisfy platform governance, FinOps, and security requirements, the
gateway must support:

- **Unified API & model aliases:** Expose one OpenAI-compatible endpoint
  and map friendly aliases (for example, `chat-default`, `code-large`)
  to real backend models without reconfiguring every client.
- **Access control & credential hiding:** Keep real provider API keys
  inside the platform and issue scoped **virtual keys** to users, teams,
  and applications.
- **Rate limits & budgets:** Enforce requests per minute (RPM), tokens
  per minute (TPM), and dollar budgets across teams and keys, backed by
  shared state when multiple gateway replicas run.
- **Resiliency:** Handle retries, backoff, and fallbacks between models
  and providers.
- **Observability:** Expose metrics, structured logs, and per-request
  token/cost attribution for the future `observability` stack.
- **GitOps & production parity:** Deploy declaratively via ArgoCD into
  the `ai-gateway` namespace (see [ADR-0002](./ADR-0002-gitops-argocd.md))
  with non-root security defaults, resource requests/limits, health
  probes, and default-deny `NetworkPolicy` (see
  [ADR-0001](./ADR-0001-network-default-cni.md)).

## Decision

**Adopt LiteLLM Proxy as the internal AI gateway:**

- **Deployment:** Deploy LiteLLM via its pinned Helm chart in the
  `ai-gateway` namespace, reconciled by ArgoCD under the `platform-core`
  `AppProject`, using base production values in `platform/ai-gateway/`
  and local sizing overrides in `local/`.
- **State separation (production vs. local):**
  - **PostgreSQL** stores virtual keys, teams, budgets, and spend logs.
    Production must use a managed PostgreSQL service (e.g., RDS/Aurora,
    Cloud SQL, or CNPG) with backups and retention/pruning for request
    logs.
  - **Redis** synchronizes distributed rate-limit counters (RPM/TPM)
    across gateway replicas. Production must use a highly available
    managed Redis/Valkey service.
  - Local `k3d` may use lightweight in-cluster instances strictly as a
    disposable testbed; these are not production recommendations.
- **GitOps hygiene:**
  - Keep model definitions, aliases, routing rules, and fallback policies
    in Git (mounted configuration file), **not** only in the database UI.
  - Treat dynamic virtual keys, team assignments, and spend history as
    runtime database state.
- **Secrets contract:**
  - Never commit provider API keys, database passwords, the master key,
    or `LITELLM_SALT_KEY` to Git.
  - Production injects these via an external secret manager; local
    `k3d` injects them directly into a Kubernetes `Secret` in
    `ai-gateway`.
  - Treat `LITELLM_SALT_KEY` as immutable and backed up—losing it makes
    database-encrypted credentials unrecoverable.
- **Network boundaries:**
  - Add narrow ingress allow rules on top of the existing
    `default-deny-ingress` `NetworkPolicy` in `ai-gateway`.
  - When `inference` is deployed, allow ingress to `inference` only from
    `ai-gateway` pods on the serving port.

**Agent Router (formerly Envoy AI Gateway) is deferred** until a
revisit trigger below fires.

## Alternatives considered

### 1. Agent Router (formerly Envoy AI Gateway)

Open-source, Kubernetes-native AI gateway built on top of Envoy Gateway
and Envoy Proxy, configured via Gateway API and `aigateway.envoyproxy.io`
CRDs (including `AIGatewayRoute` and `BackendSecurityPolicy`).

**Strengths:** Pure declarative GitOps configuration, lower proxy
overhead at very high throughput (C++ Envoy data plane), token-aware
rate limiting, and native MCP header-based routing.

**Deferred because:**

- Lacks an open-source Admin UI, SSO portal, and built-in dollar budget
  / chargeback hierarchy (virtual keys across orgs, teams, and users),
  which are day-one needs for this platform.
- Adds multiple stacked Kubernetes control-plane layers (Gateway API
  CRDs, Envoy Gateway, Agent Router, Envoy Proxy, external rate-limit
  backend) and higher upgrade churn during rapid iteration.
- Smaller ecosystem adoption for internal company AI gateways compared
  to LiteLLM.

### 2. Commercial / managed AI gateways (Kong, Cloudflare, Portkey, cloud-native)

Managed or enterprise gateways offering turnkey dashboards, SLAs, and
compliance features.

**Rejected because:** Introduces vendor lock-in and licensing costs
before internal requirements stabilize. This repository targets a
portable, open-source, Kubernetes-native reference blueprint.

## Consequences

**Positive:**

- Widest open-source adoption for internal company AI gateways, with
  strong community documentation and broad provider coverage (100+
  providers plus OpenAI-compatible self-hosted servers such as vLLM).
- Built-in virtual keys, team/org/user budget hierarchy, cost tracking,
  retries, fallbacks, and Admin UI out of the box.
- Works cleanly with coding agents (OpenCode, Pi) via a standard
  OpenAI-compatible endpoint.
- Clear separation between stateless proxy pods (scaled horizontally,
  one worker per pod) and stateful persistence (PostgreSQL + Redis).

**Negative / accepted trade-offs:**

- Introduces two stateful dependencies (PostgreSQL and Redis) with
  connection pooling, backup, and availability requirements (including
  deciding fail-open vs. fail-closed behavior if Redis is unreachable).
- Python proxy runtime has higher per-request overhead than C++/Envoy;
  mitigate via horizontal pod autoscaling rather than vertical sizing.
- Admin UI edits can drift from Git unless model routing configuration
  stays pinned to Git-managed config files.
- Request/spend logging can bloat PostgreSQL at high volume; requires a
  log export and pruning strategy before high-scale production use.
- `LITELLM_SALT_KEY` loss breaks decryption of DB-stored credentials.

## Revisit triggers

Reopen this decision and evaluate **Agent Router (Envoy AI Gateway)**—
either as a replacement or as an edge data plane in front of LiteLLM /
vLLM—when any of the following becomes true:

1. Proxy latency or CPU overhead from the Python data plane becomes a
   measured bottleneck at high request volume or large streaming fan-out.
2. The organization standardizes on Kubernetes Gateway API + Envoy for
   all north-south and east-west traffic and requires every AI route and
   policy to be a pure Kubernetes CRD.
3. Strict, zero-body-parsing MCP tool routing or Envoy-level mTLS /
   traffic policies become mandatory platform requirements.
4. LiteLLM licensing, security posture, or database-coupled upgrade
   operations create unacceptable production risk.
