# ADR-0004: North-South Traffic — Adopt Envoy Gateway (Kubernetes Gateway API)

- **Status:** Accepted
- **Date:** 2026-12-28

## Context

The internal AI platform exposes HTTP/HTTPS services that developers,
operators, and AI agents (such as **OpenCode** and **Pi**) need to reach
from outside the cluster—including the **ArgoCD** UI and the **LiteLLM**
AI gateway (see [ADR-0002](./ADR-0002-gitops-argocd.md) and
[ADR-0003](./ADR-0003-ai-gateway-litellm.md)).

Today, every platform service is `ClusterIP`-only, requiring manual
`kubectl port-forward` sessions to access them. Production also requires
a single, declarative, observable entrypoint for north-south traffic
that respects the platform's existing decisions:

- **Default CNI retained:** [ADR-0001](./ADR-0001-network-default-cni.md)
  keeps Flannel (local K3s) and AWS VPC CNI (production EKS) with
  standard Kubernetes `NetworkPolicy` enforcement—no Cilium CNI.
- **GitOps & scoping:** [ADR-0002](./ADR-0002-gitops-argocd.md) deploys
  singleton platform components through ArgoCD App-of-Apps under the
  scoped `platform-core` `AppProject`, pinned to the `system` nodepool.
- **Future AI data-plane path:**
  [ADR-0003](./ADR-0003-ai-gateway-litellm.md) adopts LiteLLM Proxy
  and names Agent Router (formerly Envoy AI Gateway, built on Envoy
  Gateway) as the revisit option if pure Kubernetes CRDs or a C++ data
  plane become necessary.

Decision under evaluation: which north-south ingress / Gateway API
controller the platform adopts to expose HTTP/HTTPS services in both
local `k3d` and production EKS.

## Decision

**Adopt Envoy Gateway implementing the standard Kubernetes Gateway API
as the platform's north-south ingress layer:**

- **Standard API:** Route traffic using standard Kubernetes Gateway API
  resources (`GatewayClass`, `Gateway`, `HTTPRoute`) rather than the
  legacy `Ingress` API or vendor-specific route CRDs.
- **Deployment & isolation:**
  - Deploy Envoy Gateway via its pinned Helm chart (OCI registry) in a
    dedicated `envoy-gateway-system` namespace, reconciled by ArgoCD
    under the `platform-core` `AppProject`.
  - Pin control-plane pods (and, where appropriate, shared gateway proxy
    pods) to the `system` nodepool via `nodeSelector: platform.ai/nodepool: system`.
  - Use explicit resource requests/limits, non-root security contexts,
    and readiness/liveness probes aligned with production parity.
- **Routing convention:** Use hostname-based routing (not path prefixes)
  so web UIs and APIs operate at `/` without fragile base-path
  rewrites:
  - Production: dedicated internal DNS hostnames with TLS termination at
    the `Gateway`.
  - Local `k3d` testbed: `*.localhost` hostnames (which resolve to
    `127.0.0.1` automatically on modern OSes/browsers) served through
    the existing `18080:80` / `18443:443` mappings in
    [local/k3d-config.yaml](../../local/k3d-config.yaml).
- **Exposing the data plane:**
  - **Production (EKS):** Expose the Envoy data-plane `Service` as
    `type: LoadBalancer`, provisioned as an AWS Network Load Balancer
    (NLB) via the AWS Load Balancer Controller.
  - **Local (`k3d`):** Keep `platform/` manifests environment-agnostic
    and override the local proxy `Service` in `local/` so traffic from
    the existing k3d load balancer container (`18080:80`, `18443:443`)
    reaches Envoy without manual `port-forward` commands.
- **NetworkPolicy contract (ADR-0001):**
  - `envoy-gateway-system` carries a `default-deny-ingress`
    `NetworkPolicy` with narrow allow rules for north-south traffic to
    the Envoy proxy listener ports.
  - Backend namespaces (`argocd`, `ai-gateway`, and future
    `observability`) add explicit ingress allow rules permitting traffic
    only from `envoy-gateway-system` pods on the specific backend
    service ports.
  - The `inference` namespace **must not** receive an `HTTPRoute` or
    allow rule from `envoy-gateway-system`; all model traffic continues
    to flow through `ai-gateway` (preserving gateway bypass prevention
    from ADR-0002).
- **Observability:** Enable Envoy proxy Prometheus metrics and
  structured JSON access logs for integration with the future
  `observability` stack.

## Alternatives considered

### 1. Traefik (K3s default)

Lightweight reverse proxy bundled with K3s (currently disabled via
`--disable=traefik` in `local/k3d-config.yaml`).

**Rejected because:** while simpler for quick local demos, it carries
legacy `IngressRoute` conventions alongside Gateway API and does not
share a data plane with the Envoy-based AI gateway revisit path
documented in [ADR-0003](./ADR-0003-ai-gateway-litellm.md).

### 2. Cilium Gateway

Gateway API implementation embedded inside Cilium's eBPF data plane.

**Rejected because:** it requires adopting Cilium as the CNI, directly
conflicting with [ADR-0001](./ADR-0001-network-default-cni.md), which
retains Flannel locally and AWS VPC CNI on EKS.

### 3. NGINX Gateway Fabric

Gateway API controller backed by NGINX.

**Rejected because:** solid general-purpose HTTP proxy, but lacks the
same AI/LLM ecosystem momentum (for example, Agent Router / Envoy AI
Gateway) and native Envoy extensibility (streaming, gRPC, WASM/ext_proc
filters).

### 4. Legacy Kubernetes `Ingress` (e.g., ingress-nginx)

Classic Ingress API with vendor-specific annotations for timeouts,
streaming, and auth.

**Rejected because:** the Kubernetes community is standardizing on
Gateway API (and `ingress-nginx` is entering retirement), making new
adoption of `Ingress` poor long-term investment for a reference
architecture.

## Consequences

**Positive:**

- Eliminates manual `kubectl port-forward` sessions for everyday local
  access via a single declarative entrypoint (`*.localhost:18080`).
- Uses the portable, role-oriented Kubernetes Gateway API (`GatewayClass`
  owned by platform ops, `HTTPRoute` co-located with applications).
- Keeps full alignment with [ADR-0001](./ADR-0001-network-default-cni.md)
  (no CNI change) and [ADR-0003](./ADR-0003-ai-gateway-litellm.md)
  (shares Envoy Gateway foundation with Agent Router).
- Strong native support for long-lived streaming connections (SSE and
  WebSockets), required for LLM token streaming and coding agents.

**Negative / accepted trade-offs:**

- Slightly steeper learning curve and more resource types
  (`GatewayClass`, `Gateway`, `EnvoyProxy`, `HTTPRoute`) than a single
  `Ingress` object.
- Requires updating `platform-core` `AppProject` allowlists to permit
  `envoy-gateway-system`, the Envoy Gateway OCI chart repo, and
  `GatewayClass` cluster-scoped resources.
- Envoy Gateway's control plane and proxy pods add modest CPU/memory
  overhead on the `system` nodepool.
- TLS certificate lifecycle (e.g., cert-manager) and external DNS
  automation (e.g., external-dns) remain separate future decisions for
  production EKS.

## Revisit triggers

Reopen this ADR when any of the following becomes true:

1. The organization standardizes on a different Gateway API controller
   (for example, Cilium Gateway after reopening ADR-0001).
2. Cloud-managed ingress (such as AWS Gateway API Controller / VPC
   Lattice) meets all streaming, observability, and portability goals
   with lower operational cost on EKS.
3. Envoy Gateway's resource footprint or CRD upgrade cadence becomes an
   operational burden relative to platform needs.
