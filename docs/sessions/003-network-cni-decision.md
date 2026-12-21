# Session 003 — Network CNI Decision & NetworkPolicy Enforcement Proof

- **Date:** 2026-12-21
- **Focus:** Decide the platform CNI / network-policy strategy (ADR-0001), close session 002 housekeeping, and validate NetworkPolicy enforcement on the local testbed before committing to the decision.
- **ADRs Created:** [ADR-0001](../adr/ADR-0001-network-default-cni.md) — Network: adopt platform-default CNI, defer eBPF policy engine.

## Housekeeping (carried from session 002)

- [Makefile](../../Makefile): added the missing empty `CLUSTER_NAME` guard (`ifeq` + `$(error)` at top level, column 0 — a tab-indented `$(error)` breaks the guard's own error path with `commands commence before first target`).
- Verified: guard fires with the custom message and exit 2 on the empty-name case; normal parse path unaffected.
- Verified the full lifecycle loop: `cluster-up` → `cluster-status` → `cluster-down` → `cluster-up` → `cluster-status`; all three nodes `Ready` with correct `platform.ai/nodepool` labels.

## Decision Process

1. Evaluated ADR-001 candidates (GitOps controller vs. networking); session focused on networking/CNI.
2. Stress-tested Cilium as full CNI replacement: its unique gains (L7 policy, identity-based policy, Hubble) are each covered by simpler components for this platform — standard NetworkPolicy, VPC Flow Logs + o11y stack, and the gateway layer.
3. Key production fact established: **EKS VPC CNI natively enforces standard Kubernetes NetworkPolicy** (VPC CNI v1.21.1+, opt-in via add-on config), so "default CNI" is not a local-only compromise.
4. Evaluated Cilium chained mode (`cni.chainingMode=flannel` locally, `aws-cni` on EKS) as a legitimate middle path — recorded in the ADR as the preferred intermediate step if a revisit trigger fires.
5. Evaluated and rejected Kyverno auto-injection of default-deny (the GitOps namespace scaffold prevents stray namespaces by construction).
6. K3s detail discovered during validation: the network-policy controller is **embedded in the k3s binary** (`pkg/agent/netpol`), not a DaemonSet — invisible to `kubectl get ds`, disabled only via `--disable-network-policy`.

## Validation: NetworkPolicy Enforcement Proof

Goal: prove the ADR premise (standard NetworkPolicy is enforced) instead of assuming it.

- Two throwaway tenant namespaces (`team-a`, `team-b`), one nginx pod + service each.
- `team-a`: default-deny ingress (`ingress: []`). `team-b`: allow ingress only from namespace `team-a`, TCP 80.
- Three probes, all matching expectations:
  1. `default` → `team-b`: **refused** (allow is selective, not open).
  2. `team-b` → `team-a`: **refused** (default-deny blocks ingress from everyone).
  3. `team-a` → `team-b`: **HTTP served** (explicitly allowed path works).
- Conclusion: K3s's embedded controller enforces the standard NetworkPolicy API; ADR-0001 premise validated on the testbed.

## Files Delivered

- [Makefile](../../Makefile) — empty `CLUSTER_NAME` guard.
- [docs/adr/ADR-0001-network-default-cni.md](../adr/ADR-0001-network-default-cni.md) — the decision, alternatives, evidence, consequences, revisit triggers.
- [docs/adr/README.md](../adr/README.md) — ADR index row.
- [docs/sessions/README.md](README.md) — Session 003 index row.
- [docs/concepts/cni-and-ebpf.md](../concepts/cni-and-ebpf.md) — plain-English concept notes on CNI and eBPF, written during this session's CNI evaluation.
- This recap.

## Verification State

- Makefile guard + lifecycle loop verified (see Housekeeping).
- Cluster `ai-platform` running: 3 nodes `Ready`, `v1.36.4+k3s1`.
- NetworkPolicy proof: 3/3 probes matched expected outcomes.
- Proof resources: `probe` pod deleted; namespaces `team-a`/`team-b` pending deletion (see follow-ups).

## Open Follow-Ups

- Delete proof namespaces: `kubectl delete ns team-a team-b`.
- **ADR-0002: GitOps controller** (ArgoCD vs. Flux; App-of-Apps vs. ApplicationSets). First concrete use case identified this session: GitOps-scaffolded tenant namespaces that ship with default-deny NetworkPolicy.
- Production note for the EKS ADRs: enable NetworkPolicy support in the VPC CNI add-on configuration when the cluster exists.
- o11y stack ADR later — its flow-telemetry scope interacts with ADR-0001 revisit trigger 3.
- Teardown when pausing: `make cluster-down` and quit Docker Desktop to reclaim VM RAM.

## Next Session Starting Point

Open ADR-0002 (GitOps controller): tool choice (ArgoCD vs. Flux), install pattern (App-of-Apps vs. ApplicationSets), placement on the `system` nodepool, and the namespace-scaffold delivery mechanism that ADR-0001 deferred to it.