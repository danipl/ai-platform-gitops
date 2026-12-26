# 9. GPUs on Kubernetes

<!-- nav -->
← [8. Inference engines](08-inference-engines.md) | [Contents](README.md) | [10. GPU scheduling and utilization](10-gpu-scheduling.md) →
<!-- /nav -->

> **In one sentence:** Kubernetes does not know what a GPU is, so extra components must show the GPUs to the cluster, share them, and keep other workloads away from them.

**You will learn**

- The software layers between a Pod and a GPU.
- The old way (device plugin) and the new way (DRA) to ask for a GPU.
- Four ways to share a GPU.
- How to protect expensive nodes.

## The layers

![Software layers on a GPU node](images/gpu-stack.svg)

From bottom to top:

1. **Driver:** the kernel module that talks to the hardware.
2. **Device plugin or DRA driver:** tells Kubernetes which GPUs the node has.
3. **Container toolkit:** makes the GPU visible inside the container.
4. **Pod:** asks for a GPU.

Installing this by hand on each node is slow and breaks with updates. The **NVIDIA GPU Operator** installs and updates these parts for you. It also adds **Node Feature Discovery** (labels such as the GPU model) and the **DCGM exporter** (GPU metrics for Prometheus).

> [!TIP]
> Many cloud images already contain the driver. Then disable the driver part of the operator. Two components that both try to manage the driver are a common source of broken nodes.

## Asking for a GPU: the device plugin

This is the classic way:

```yaml
resources:
  limits:
    nvidia.com/gpu: 1     # whole numbers only
    memory: 32Gi
  requests:
    cpu: "4"
    memory: 32Gi
```

The device plugin only *counts*. The scheduler knows "this node has 8 GPUs, 3 are free". It does not know the GPU memory, the model, or which GPUs have a fast link. To choose a GPU type, you add node labels and a `nodeSelector`.

## The new way: Dynamic Resource Allocation (DRA)

**DRA** lets a Pod describe *what kind* of device it needs. The core of DRA became stable in Kubernetes 1.34. It works like storage: there is a class, and a claim.

```yaml
apiVersion: resource.k8s.io/v1
kind: ResourceClaimTemplate
metadata:
  name: big-gpu
spec:
  spec:
    devices:
      requests:
        - name: gpu
          exactly:
            deviceClassName: gpu.nvidia.com
            selectors:
              - cel:
                  expression: >-
                    device.capacity["gpu.nvidia.com"].memory
                    .compareTo(quantity("70Gi")) >= 0
```

| | Device plugin | DRA |
| --- | --- | --- |
| Request | "1 GPU" | "1 GPU with at least 70 GB" |
| Sharing and slices | Special setup for each node | Part of the model |
| Links between GPUs | Not known | Drivers can describe them |
| Maturity | Many years, works everywhere | Core API is stable. Check the driver and the features you need |

**Advice:** learn the device plugin first, because most clusters still use it. Plan DRA for new clusters. The GPU driver from NVIDIA supports DRA, but it needs recent Kubernetes and driver versions, so read the [current requirements](https://docs.nvidia.com/datacenter/cloud-native/gpu-operator/latest/dra-intro-install.html).

## Sharing a GPU

An embedding model may need 2 GB. Giving it a whole 80 GB GPU is a waste.

![Ways to share a GPU](images/gpu-sharing.svg)

- **Whole GPU:** the normal choice for LLM serving. The engine already shares the GPU between users with batching.
- **MIG** (Multi-Instance GPU): the hardware cuts the GPU into up to 7 separate parts, each with its own memory. Safe between teams. Only on data center GPUs such as A100, H100, and newer.
- **Time-slicing:** Pods take turns. There is no memory protection, so one Pod can use all VRAM and crash the others. Good for development.
- **MPS** (Multi-Process Service): Pods run at the same time. Better usage than time-slicing, weaker isolation than MIG.

> [!WARNING]
> With time-slicing, `nvidia.com/gpu: 1` no longer means "one GPU". It means "one turn on a GPU". Tell your users, or they will be surprised by the performance.

## Protecting GPU nodes

A GPU node can cost more than ten normal nodes together. Use two tools together:

1. A **taint** on GPU nodes keeps normal Pods *away*.
2. A **node selector** or affinity pulls GPU Pods *to* the correct nodes.

```yaml
# In the GPU workload
nodeSelector:
  platform.ai/nodepool: gpu
tolerations:
  - key: nvidia.com/gpu
    operator: Exists
    effect: NoSchedule
```

With only a toleration, a GPU Pod could still land on a CPU node. With only a selector, log collectors and small services could fill the GPU node.

## Other details that hurt in production

- **CPU and memory still matter.** Loading and tokenizing need CPU. A node with free GPUs but no free CPU cannot take a new Pod.
- **Deployment updates need a free GPU.** A rolling update starts the new Pod before it stops the old one. If all GPUs are used, the update waits forever. Set `maxSurge: 0` with `maxUnavailable: 1`, or keep a spare GPU.
- **GPUs fail.** The driver reports **XID errors** in the kernel log. Some mean a program bug, others mean broken hardware. Collect them, and drain nodes with hardware errors automatically.
- **Node updates are slow.** Driver updates need an empty node. Plan them, and use PodDisruptionBudgets.

## In this repository

The k3d cluster uses the label `platform.ai/nodepool` with the values `system` and `workload`. A GPU pool is the same pattern with one more value. ADR-0002 notes that production nodes also need taints.

## Practice

No GPU is needed. You can teach Kubernetes about a fake one:

1. Start the cluster with `make cluster-up`.
2. Add a fake resource to one node. This changes only the status of a node in your local test cluster:

   ```bash
   kubectl --context k3d-ai-platform patch node k3d-ai-platform-agent-1 \
     --subresource=status --type=json \
     -p '[{"op":"add","path":"/status/capacity/example.com~1gpu","value":"2"}]'
   ```

3. Create a Deployment with 3 replicas. Each Pod asks for `example.com/gpu: 1`. What happens to the third Pod? Read its events.
4. Now change the image to trigger a rolling update with 2 replicas. Why does it get stuck? Fix it with `maxSurge` and `maxUnavailable`.

## Check yourself

1. What can DRA express that the device plugin cannot?
2. Why do you need both a taint and a node selector?
3. Two teams that do not trust each other must share one H100. Which method do you choose?

<details>
<summary>Answers</summary>

1. Properties of the device, for example a minimum memory size or a specific model, and also sharing and links between devices.
2. The taint keeps other Pods away from GPU nodes. The selector brings GPU Pods to them. One without the other leaves a hole.
3. MIG. It is the only one of the sharing methods with real memory and fault isolation in hardware.

</details>

## Go deeper

- [DRA in the Kubernetes docs](https://kubernetes.io/docs/concepts/resource-management/dynamic-resource-allocation/) and the [announcement of the stable version](https://kubernetes.io/blog/2025/09/01/kubernetes-v1-34-dra-updates/).
- [NVIDIA GPU Operator](https://docs.nvidia.com/datacenter/cloud-native/gpu-operator/latest/index.html).

<!-- nav -->
← [8. Inference engines](08-inference-engines.md) | [Contents](README.md) | [10. GPU scheduling and utilization](10-gpu-scheduling.md) →
<!-- /nav -->
