# CNI and eBPF — Concept Notes

Plain-English notes on two Kubernetes networking concepts that appear in this
repository's local cluster setup and platform docs.

---

## CNI (Container Network Interface)

CNI is a **specification** that defines how pods get network connectivity in
Kubernetes. Kubernetes itself does not decide how pods talk to each other; it
delegates that job to a **CNI plugin**.

Lifecycle:

1. When a pod is created, Kubernetes calls the CNI plugin. The plugin gives
   the pod an IP address and wires it into the cluster network.
2. When a pod is deleted, Kubernetes calls the plugin again to remove the
   network configuration.

The plugin contract has two operations:

- **ADD** — attach a network interface to the pod and assign an IP.
- **DEL** — detach it and clean up.

### Common CNI plugins

| Plugin | Notes |
| --- | --- |
| Cilium | eBPF-based; network policy, observability, high performance |
| Calico | Popular; strong network-policy support |
| Flannel | Simple overlay network; k3s/k3d default |
| kindnet | Default for kind clusters |

### Relevance to this repo

`k3d`/K3s ships with Flannel plus an embedded network-policy controller
(kube-router), and production EKS uses AWS VPC CNI with Kubernetes
`NetworkPolicy` support enabled. As recorded in
[ADR-0001](../adr/ADR-0001-network-default-cni.md), both environments enforce
standard default-deny `NetworkPolicy` boundaries without adding a second CNI.
Cilium (and eBPF-based L7 policy or Hubble flow telemetry) is deferred until
one of the revisit triggers in ADR-0001 fires.

---

## eBPF (extended Berkeley Packet Filter)

eBPF is a **Linux kernel technology** that lets you run small programs inside
the kernel itself, safely, without changing kernel source code or loading
kernel modules.

How it works:

1. Write a small program (C, or generated from Go/Rust via a library such as
   Cilium's ebpf-go).
2. A kernel **verifier** checks it before execution: it must always terminate
   and never crash the kernel.
3. If it passes, the program is attached to a **hook** — an event point in the
   kernel, such as a network packet arriving or a system call.
4. From then on, the program runs in-kernel on every matching event.

Typical uses:

| Use | Example |
| --- | --- |
| Observability | Per-pod network requests, latency, errors — without touching app code |
| Networking / security | Filter, route, or block traffic at kernel speed; enforce network policy |
| Performance | Decisions made in-kernel instead of round-tripping through userspace |

Why it matters for Kubernetes: traditional components (e.g. kube-proxy) work
in userspace, and every packet crossing between kernel and userspace costs
latency. eBPF-based tools move this work into the kernel, so routing, network
policy, and monitoring run faster and see more detail.
