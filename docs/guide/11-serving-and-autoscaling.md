# 11. Model serving and autoscaling

<!-- nav -->
← [10. GPU scheduling and utilization](10-gpu-scheduling.md) | [Contents](README.md) | [12. Load testing and capacity planning](12-load-testing-and-capacity.md) →
<!-- /nav -->

> **In one sentence:** serve models like normal services, but scale on queue length instead of CPU, and prepare for replicas that need minutes to start.

**You will learn**

- The options to deploy a model on Kubernetes.
- Why cold starts are slow, and how to make them faster.
- Which metric to use for autoscaling.
- How to release a new model safely.

## Ways to deploy a model

| Option | What it is | Choose it when |
| --- | --- | --- |
| **Deployment + vLLM** | Normal Kubernetes objects | You have a few models. Start here, because you learn the most |
| **KServe** | A CNCF project with its own resources for models | Many models and teams need a self-service way |
| **llm-d** | A distributed serving stack with cache-aware routing, KV offloading, and disaggregation | Large scale, many replicas of big models |
| **Ray Serve** | Serving on top of Ray, written in Python | You already use Ray, or you combine several models in code |
| **NVIDIA Dynamo** | A distributed serving framework from NVIDIA | Very large NVIDIA installations |

If one model needs several servers, a Deployment is not enough, because the Pods must start and stop as a group. Kubernetes has **LeaderWorkerSet** for this: one leader Pod and some workers, handled as one unit.

## Cold starts

A **cold start** is the time from "we need one more replica" to "it answers requests". For a web service this is seconds. For a big model it can be many minutes.

![Cold start](images/cold-start.svg)

The weights are often the biggest part. Take a 70B model in FP16 (`70.6B × 2 bytes ≈ 141 GB`):

| Source | Speed (example) | Time for 141 GB |
| --- | --- | --- |
| Internet download | 0.1 GB/s | 23 minutes |
| Object storage, one stream | 0.5 GB/s | 4.7 minutes |
| Object storage, parallel streams | 3 GB/s | 47 seconds |
| Local NVMe disk | 5 GB/s | 28 seconds |

How to improve each part:

1. **Node:** keep one spare node warm. A known trick is a low-priority "pause" Pod that reserves a GPU node and is removed when real work arrives.
2. **Image:** inference images are very big (often more than 10 GB). Pre-pull them on the nodes.
3. **Weights:** save them on local disk, or stream them directly from object storage into GPU memory with tools such as Run:ai Model Streamer. Kubernetes can also mount an OCI image as a volume, so weights can live in your container registry.
4. **Warm-up:** save the compile cache between starts. Send a few test requests before the Pod becomes ready.

## Autoscaling

### The wrong metric

The normal Kubernetes autoscaler (HPA) uses CPU. An LLM server uses little CPU, so it would never scale. GPU utilization is also bad: one user can produce 100%.

### The right metrics

![Autoscaling loop](images/autoscaling.svg)

| Metric in vLLM | Meaning | Use |
| --- | --- | --- |
| `vllm:num_requests_waiting` | Requests in the queue | Best first signal: work is waiting *now* |
| `vllm:num_requests_running` | Requests in progress | Good for a target per replica |
| `vllm:kv_cache_usage_perc` | KV cache fill level (0 to 1) | Early warning before the queue grows |
| TTFT percentile | What users feel | Better for alerts than for scaling |

**KEDA** is a tool that connects many metric sources to the Kubernetes autoscaler. A short example:

```yaml
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: vllm-chat
spec:
  scaleTargetRef: { name: vllm-chat }
  minReplicaCount: 2
  maxReplicaCount: 8
  cooldownPeriod: 600           # used only when scaling to zero
  triggers:
    - type: prometheus
      metadata:
        serverAddress: http://prometheus.observability:9090
        query: >-
          sum(vllm:num_requests_running{model_name="chat-default"})
          + sum(vllm:num_requests_waiting{model_name="chat-default"})
        threshold: "20"         # wanted requests per replica
```

Find the value `20` with a load test ([chapter 12](12-load-testing-and-capacity.md)). Do not guess it.

### Scale up early, scale down slowly

Because cold starts are slow, the behaviour must not be symmetric:

- **Up:** react fast, and scale *before* the limit. If a cold start takes 5 minutes, you need enough free capacity for 5 minutes of growth.
- **Down:** wait 10 to 15 minutes. A replica that is removed and needed again costs another cold start, and you lose its prefix cache.

For daily patterns, such as "everyone starts work at 9:00", use a schedule. It is simple and works better than a reaction.

### Scale to zero?

It saves money for rare models. But the first user waits for the full cold start. Use it for development and internal tools, not for chat. For many small fine-tuned variants, load many LoRA adapters on *one* base model instead ([chapter 21](21-fine-tuning.md)).

> [!TIP]
> With GitOps there is a conflict: Git says `replicas: 2`, but the autoscaler set 5. Argo CD would change it back. Remove `replicas` from the manifest, or configure `ignoreDifferences` for this field. ADR-0002 already mentions this.

## Protect the server when scaling is too slow

Scaling needs minutes. A traffic peak needs seconds. In between, you need protection:

1. **Limit the queue.** A request that waits 60 seconds is useless, because the user is gone. It is better to answer `429` or `503` quickly.
2. **Use priorities.** Chat first, batch jobs later.
3. **Send overflow** to an external provider through the gateway ([chapter 13](13-ai-gateways.md)).

## Shut down gently

When a Pod must stop:

1. It becomes "not ready", so no new requests arrive.
2. It finishes the active streams.
3. Then it stops.

Set `terminationGracePeriodSeconds` longer than your longest normal answer, for example 300 seconds. The default of 30 seconds cuts answers in the middle.

## Release a new model version

A new model is a new *behaviour*, even when the API is the same.

1. Run the evaluations ([chapter 24](24-evals-and-cicd.md)).
2. **Shadow:** send a copy of real traffic to the new model. Users do not see the answers. Compare speed and quality.
3. **Canary:** give it 5% of the real traffic, then 25%, then 100%.
4. Keep the old version ready for a fast return.

> [!NOTE]
> During a canary, two versions need GPUs at the same time. Plan this capacity. This is one more reason for spare GPUs.

## Common mistakes

- A liveness probe that kills Pods during model loading or long prefills.
- `minReplicaCount: 1` for an important service. One node failure means full downtime for minutes.
- Scaling on GPU utilization.
- Autoscaling Pods, but forgetting that the *node* pool also needs time and has limits.

## Practice

1. Deploy a small fake server that has a `/metrics` page with `vllm:num_requests_waiting`. (Any web server with one text file is enough.)
2. Connect Prometheus and KEDA. Change the number in the file and watch the replicas.
3. Calculate: your traffic grows by 2 requests per second each minute. One replica handles 4 requests per second. A cold start takes 6 minutes. How many replicas must be free in advance?

## Check yourself

1. Why is CPU usage useless as a scaling metric here?
2. Name three ways to make a cold start faster.
3. A canary has the same latency as the old model and zero errors. Is it safe to release?

<details>
<summary>Answers</summary>

1. The work happens on the GPU. The CPU can be at 10% while users wait in the queue.
2. Warm nodes, images already on the node, weights on local disk or streamed in parallel, saved compile cache.
3. Not yet. Speed and errors say nothing about the *quality* of the answers. You also need evaluation results or user feedback.

</details>

Practice 3: in 6 minutes the traffic grows by 12 requests per second. 12 / 4 = 3 free replicas.

## Go deeper

- [KServe](https://kserve.github.io/website/), [llm-d](https://llm-d.ai/), [LeaderWorkerSet](https://lws.sigs.k8s.io/).
- [KEDA Prometheus scaler](https://keda.sh/docs/latest/scalers/prometheus/).

<!-- nav -->
← [10. GPU scheduling and utilization](10-gpu-scheduling.md) | [Contents](README.md) | [12. Load testing and capacity planning](12-load-testing-and-capacity.md) →
<!-- /nav -->
