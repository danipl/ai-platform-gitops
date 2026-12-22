# ADR-0002: GitOps — Adopt ArgoCD with App-of-Apps Pattern

- **Status:** Accepted
- **Date:** 2026-12-22

## Context

The internal AI platform requires declarative, reproducible GitOps
reconciliation as a core pillar (see [README.md](../../README.md)).
All cluster state must live in Git, be peer-reviewed, and reconcile
continuously without manual cluster mutations.

In the initial platform topology, teams do not run separate model-serving
stacks in dedicated namespaces. Instead:

- Developers and AI agents (for example, OpenCode and Pi) call a **common
  AI gateway** for authentication, permissions, rate limiting, and token
  quotas.
- The gateway routes inference requests to a **shared, auto-scalable vLLM
  deployment** (plus external foundation model providers).
- Singleton platform components (`argocd`, `ai-gateway`, `inference`,
  `observability`) each have distinct Helm charts, values, CRDs, and
  upgrade lifecycles.

[ADR-0001](./ADR-0001-network-default-cni.md) also deferred the delivery
mechanism for GitOps-managed namespace scaffolds with default-deny
`NetworkPolicy` to this record.

## Decision

**Adopt ArgoCD as the cluster GitOps controller, managed via the
App-of-Apps pattern:**

- **Controller:** ArgoCD, deployed in a dedicated `argocd` namespace and
  pinned to the `system` nodepool via `nodeSelector`:

  ```yaml
  nodeSelector:
    platform.ai/nodepool: system
  ```

  In production EKS, `system` nodes must also carry a matching taint (with
  corresponding tolerations on ArgoCD pods) so heavy workloads cannot land
  on control-plane support nodes.
- **Bootstrap & structure:** Use **App-of-Apps**—one root `Application`
  pointing to a Git directory of explicit `Application` manifests for
  singleton platform components (`argocd` self-management, `ai-gateway`,
  `inference`, `observability`) and their namespace scaffolds.
- **ADR-0001 interaction (gateway bypass prevention):** Platform
  namespaces delivered through App-of-Apps must ship with default-deny
  ingress `NetworkPolicy`. In particular, `inference` must only allow
  ingress from `ai-gateway` on the serving port so callers cannot bypass
  gateway auth, quotas, or token accounting.
- **Guardrails:**
  - Replace wildcard `default` `AppProject` permissions with scoped
    `AppProject` definitions (e.g., `platform-core` vs. `workloads`) to
    limit blast radius.
  - Apply `resources-finalizer.argocd.argoproj.io` deliberately: avoid
    unconditional cascade deletion on stateful or model namespaces.
  - Account for autoscaling drift: HPA/KEDA-managed replica counts on
    inference deployments will require `ignoreDifferences` configuration
    when deployed.

**ApplicationSets are deferred** until a revisit trigger below fires.

## Alternatives considered

### 1. Flux

Lightweight set of Kubernetes-native controllers (`source`, `kustomize`,
`helm`, `notification`) with explicit `dependsOn` DAG ordering, real Helm
release history, and native Kubernetes RBAC impersonation per
`Kustomization` / `HelmRelease`.

**Rejected because:** ArgoCD has broader enterprise adoption, a built-in
web UI for diff inspection and rollout visibility, and lower onboarding
cost for engineering teams—making it a stronger fit for a company-wide
internal platform.

### 2. ApplicationSets (now)

Dynamic generation of `Application` CRDs from templates and generators
(Git directories, Git files, clusters, or matrices).

**Deferred because:** the initial platform deploys singleton core
components and one shared auto-scalable vLLM pool, with access and quotas
centralized at the gateway. Introducing template indirection before there
is real fan-out adds debugging complexity and mass-deletion risk (unless
guarded with `preserveResourcesOnDeletion: true`) without current payoff.

## Consequences

**Positive:**

- Strong enterprise ecosystem, familiar operational model, and built-in
  UI for debugging syncs, diffs, and resource trees.
- Explicit App-of-Apps YAML files keep every platform component easy to
  review in pull requests with no template indirection.
- Nodepool pinning keeps ArgoCD off expensive GPU/workload nodes and
  reuses the exact same `platform.ai/nodepool` label contract across
  local `k3d` and production EKS.
- Platform namespace scaffolds enforce default-deny `NetworkPolicy` from
  day one, protecting the shared inference pool from gateway bypass.

**Negative / accepted trade-offs:**

- Higher memory and CPU footprint than Flux (server, repo-server,
  application-controller, Redis), requiring explicit requests/limits on
  the `system` nodepool.
- `repo-server` renders Helm charts locally via `helm template`; native
  `helm ls` in the cluster does not show ArgoCD-managed releases.
- `Application` CRDs live in the `argocd` namespace by default, creating
  a centralized blast radius that must be controlled through strict
  `AppProject` policies.
- Adding a second cluster/environment or multiple identical team
  namespaces will introduce YAML duplication under pure App-of-Apps.
- Current local `local/k3d-config.yaml` defines `platform.ai/nodepool`
  labels without taints; taints/tolerations remain required for hard
  isolation in production EKS.

## Revisit triggers

Reopen the App-of-Apps decision and evaluate **ApplicationSets** (or a
thin root-app + `ApplicationSet` hybrid) when any of the following
becomes true:

1. A second cluster or environment (e.g., staging + production EKS
   alongside local `k3d`) requires matrix fan-out instead of duplicated
   per-cluster app directories.
2. The platform shifts from a single shared vLLM pool to per-team
   inference deployments or dedicated tenant namespaces requiring
   identical repeated scaffolds.
3. Copy-paste drift across `Application` manifests causes a security or
   policy omission (such as a missing default-deny `NetworkPolicy`).
