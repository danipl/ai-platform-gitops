# ADR-0001: Network — Adopt Platform-Default CNI, Defer eBPF Policy Engine

- **Status:** Accepted
- **Date:** 2026-12-21

## Context

The internal AI platform requires tenant isolation between teams and
end-to-end observability as core pillars (see [README.md](../../README.md)).
Network isolation is the first enforcement boundary: workloads of one team
must not reach another team's services by default.

Two environments must stay in parity:

- **Local testbed:** `k3d` + K3s (see [local/k3d-config.yaml](../../local/k3d-config.yaml)).
- **Production:** EKS (planned).

Per [docs/adr/README.md](README.md), this record covers the production
platform; the local cluster is a disposable testbed used to validate
production-shaped behavior.

Decision under evaluation: which Container Network Interface (CNI) and
network-policy enforcement mechanism the platform adopts.

## Decision

**Adopt the platform-default CNI in both environments and enforce tenant
isolation with standard Kubernetes `NetworkPolicy`:**

- **Local (K3s):** keep Flannel plus K3s's embedded network-policy
  controller (kube-router policy engine, `pkg/agent/netpol` in the k3s
  binary — not a DaemonSet; disabled only via `--disable-network-policy`).
- **Production (EKS):** use AWS VPC CNI with Kubernetes NetworkPolicy
  support enabled (VPC CNI v1.21.1+, opt-in through add-on configuration).
  Security Groups for Pods remain available for stronger boundaries.
- **Isolation pattern:** every team namespace is created from a GitOps
  scaffold that ships with a default-deny ingress `NetworkPolicy`;
  selective allows are added per namespace as needed. The delivery
  mechanism for namespace scaffolds is deferred to the GitOps controller
  ADR.
- **Layering:** L7 enforcement (authentication, token/quota policy) stays
  at the AI gateway layer, not the network layer.

No eBPF datapath replacement, no secondary policy engine, and no CNI
chaining are adopted at this time.

## Alternatives considered

### 1. Cilium as full CNI replacement

eBPF datapath, kube-proxy replacement, identity-based L3–L7 policy, and
Hubble flow observability.

**Rejected because:** no current capability requires it. It replaces the
native EKS CNI (a real operational bet) and adds a second networking stack
to operate. The platform's stated needs are each covered more simply:
namespace default-deny → standard NetworkPolicy; flow visibility → VPC
Flow Logs plus the o11y stack; L7 enforcement → the gateway layer.

### 2. Cilium chained with the primary CNI

`cni.chainingMode=flannel` locally and `cni.chainingMode=aws-cni` on EKS:
Cilium adds policy and Hubble on top of Flannel / VPC CNI without owning
routing or IPAM. A first-class, supported mode.

**Rejected for now because:** it operates a hybrid CNI stack permanently
(two upgrade surfaces, a feature subset, and Cilium migration tooling does
not support migrating away from chained mode). Recorded as the **preferred
intermediate step** when a revisit trigger below fires.

### 3. Kyverno auto-injecting default-deny policies

A cluster admission policy could inject default-deny into every current
and future namespace automatically.

**Rejected because:** it solves stray hand-made namespaces — a problem the
GitOps namespace scaffold prevents by construction — while adding an
admission dependency and no new enforcement capability.

## Validation evidence

Tested 2026-12-21 on the local `k3d` cluster (`ai-platform`, K3s
v1.36.4+k3s1) to prove K3s's embedded policy controller enforces the
standard NetworkPolicy API:

| Probe | Direction | Result |
| --- | --- | --- |
| Outsider | `default` ns → `team-b` service :80 | refused (selective allow enforced) |
| Reverse | `team-b` → `team-a` service :80 | refused (default-deny enforced) |
| Allowed path | `team-a` → `team-b` service :80 | HTTP served (explicit allow works) |

Setup: two tenant namespaces (`team-a`, `team-b`), one nginx pod and
service each. `team-a` carried a default-deny ingress policy; `team-b`
allowed ingress only from namespace `team-a` on TCP 80.

Production premise: EKS VPC CNI enforces the same Kubernetes
NetworkPolicy API (VPC CNI v1.21.1+, enabled through add-on configuration)
— see AWS EKS documentation, "Limit Pod traffic with Kubernetes network
policies".

## Consequences

**Positive:**

- Tenant isolation uses the standard, portable NetworkPolicy API in both
  environments — no vendor-specific policy language.
- No additional platform component to operate, upgrade, or secure.
- L3/L4 isolation is available from day one, before the gateway layer.

**Negative / accepted trade-offs:**

- No L7 or identity-based network policy; L7 enforcement stays at the
  gateway.
- No Hubble-style flow telemetry; flow visibility comes from VPC Flow Logs
  and the platform o11y stack (future ADR).
- No eBPF / kube-proxy-replacement performance gains — acceptable for an
  internal platform's expected scale.
- K3s's embedded controller has known edge-case gaps (e.g. enforcement
  delays right after pod startup); noted, but irrelevant to the production
  parity claim, which rests on EKS VPC CNI.

## Revisit triggers

Reopen this ADR when any of the following becomes true:

1. L7 policy is required at the network layer that the gateway layer
   cannot own.
2. Policy must follow workload identity beyond label selectors.
3. Flow-level telemetry is required that VPC Flow Logs plus the o11y stack
   cannot provide.
4. Inference traffic throughput makes kube-proxy overhead measurable.

When a trigger fires, evaluate **chained Cilium** (alternative 2) first:
it delivers the policy/observability gains without replacing the datapath.