# Session 002 — Local `k3d` Cluster Bootstrap & Cloud Parity Strategy

- **Date:** 2026-12-20
- **Focus:** Stand up a reproducible local Kubernetes testbed with fast start/stop, document macOS-vs-cloud limitations, and align on a dual-track POC + production architecture strategy.
- **ADRs Created:** None (per [docs/adr/README.md](../adr/README.md), local laptop tooling is not recorded as an ADR).

## Local Cluster Stack & Strategy

### Decision: `k3d` (Persistent) on Docker Desktop
- **Host baseline:** Apple Silicon (`arm64`), 18 CPU cores, 64 GB host RAM, Docker Desktop VM allocated ~20 GB RAM.
- **Tooling chosen:** `k3d` (`v5.9.0`) with pinned `rancher/k3s:v1.36.4-k3s1` — already installed, fast start/stop (`k3d cluster stop` / `start`).
- **Lifecycle:** Persistent cluster during active work. To reclaim 100% of VM RAM on macOS, run `make cluster-down` and **quit Docker Desktop**.
- **Why not `aws/aws-emulator` for EKS + Karpenter:** It only mocks AWS control-plane APIs in memory; it does not boot EC2 VMs, execute `UserData`, or run kubelets, so Karpenter cannot provision real schedulable worker nodes against it.

### Dual-Track Strategy (Local POC vs. Production Cloud)
1. **Achievable local POC:** Run a realistic, lightweight workload locally (for example CPU-based SLM behind an OpenAI-compatible interface, KEDA, observability) to learn hands-on. *(Watch out for `arm64` CPU `vLLM` image availability when reaching the inference step.)*
2. **Production cloud blueprint:** Record the full production-ready architecture (EKS + Karpenter / GKE / AKS, GPUs, IRSA/Pod Identity, VPC CNI, ALB/NLB, CSI storage) in `docs/adr/` as components are decided.

### Key Local vs. Production Gaps Identified
- **Node provisioning:** Fixed Docker containers (or fake KWOK nodes if added later) instead of real EC2/VM boot times and spot interruptions.
- **Accelerators:** No NVIDIA CUDA inside the macOS Linux VM; CPU-only locally vs. NVIDIA GPUs in production.
- **Identity:** Static tokens/local secrets vs. IRSA / EKS Pod Identity (Workload Identity on GKE/AKS).
- **Networking:** Default K3s Flannel/kube-router unless replaced with Cilium eBPF.
- **Load balancers & storage:** Mapped high host ports (`18080:80`, `18443:443`) and `local-path-provisioner` vs. ALB/NLB and multi-AZ CSI drivers.
- **Architecture:** `arm64` only locally vs. mixed `amd64` + `arm64` node pools in production.

## Files Delivered in This Session

- [local/k3d-config.yaml](../../local/k3d-config.yaml) — Declarative 3-node cluster (`ai-platform`, 1 server + 2 agents), pinned `rancher/k3s:v1.36.4-k3s1`, host ports `18080:80` / `18443:443`, Traefik and ServiceLB disabled, and nodepool labels (`platform.ai/nodepool=system` on `agent:0`, `platform.ai/nodepool=workload` on `agent:1`).
- [Makefile](../../Makefile) — Cluster lifecycle targets (`cluster-up`, `cluster-down`, `cluster-status`, `cluster-delete`) reading `metadata.name` from `local/k3d-config.yaml` via `yq`.
- [AGENTS.md](../../AGENTS.md) — Registered `Makefile` (with `local/k3d-config.yaml`) in the Dynamic Context Routing table.
- [.gitignore](../../.gitignore) — Ignore local `.openidea/` directory.
- [docs/sessions/README.md](README.md) — Added Session 002 to the recap index.
- [docs/sessions/002-local-k3d-cluster-bootstrap.md](002-local-k3d-cluster-bootstrap.md) — This recap.

## Verification State

- **Cluster up & verified:** `k3d-ai-platform-server-0` (`control-plane`), `k3d-ai-platform-agent-0` (`platform.ai/nodepool=system`), and `k3d-ai-platform-agent-1` (`platform.ai/nodepool=workload`) all `Ready` on `v1.36.4+k3s1` (`arm64`).
- **System pods:** Only `coredns`, `local-path-provisioner`, and `metrics-server` running in `kube-system` (no Traefik, no ServiceLB).

## Open Follow-Ups

- Fix [Makefile](../../Makefile):
  - Remove the stray `@` before `kubectl` on line 17 inside the shell `&&` continuation (`make cluster-status` fails with `/bin/sh: @kubectl: command not found`).
  - Add `cluster-status` and `cluster-delete` to `.PHONY`.
  - Add an empty `CLUSTER_NAME` guard in case `yq` fails.
- Re-run `make cluster-status && make cluster-down && make cluster-up && make cluster-status` to verify the stop/start loop end-to-end.

## Next Session Starting Point

Open `docs/adr/ADR-001` by choosing either:
1. **Networking first:** Stay on default K3s Flannel/kube-router or swap in **Cilium** (eBPF, L4/L7 `NetworkPolicy`, Hubble).
2. **GitOps controller first:** Evaluate **ArgoCD vs. Flux** (and App-of-Apps vs. ApplicationSets) and bootstrap it onto the `system` nodepool.
