# 10. GPU scheduling and utilization

<!-- nav -->
← [9. GPUs on Kubernetes](09-gpus-on-kubernetes.md) | [Contents](README.md) | [11. Model serving and autoscaling](11-serving-and-autoscaling.md) →
<!-- /nav -->

> **In one sentence:** GPUs are few and expensive, so a good platform decides fairly who gets them, starts jobs only when all their GPUs are free, and leaves as few idle as possible.

**You will learn**

- What the normal Kubernetes scheduler misses.
- Queues, quotas, gang scheduling, and topology.
- How to find and reduce wasted GPU time.

## What the normal scheduler misses

The Kubernetes scheduler places **one Pod at a time**, as soon as possible. For web services this is perfect. For GPU jobs, four things are missing:

| Missing | Problem |
| --- | --- |
| Queue | If no GPU is free, 500 Pods stay `Pending` with no fair order |
| Fair sharing | The team that is fastest gets everything |
| Gang scheduling | A job with 8 Pods may start with only 5 |
| Topology | Pods that talk a lot may land far from each other |

## Gang scheduling

A distributed training job needs all its workers at the same time. If some are missing, the others wait, and they hold their GPUs while they wait.

![Gang scheduling](images/gang.svg)

**Gang scheduling** means "all or nothing": start the job only if there is place for all its Pods.

## Queues and quotas with Kueue

**Kueue** is a Kubernetes project that decides *when* a job may start. The normal scheduler still decides *where*. Its main objects:

| Object | Meaning |
| --- | --- |
| **ResourceFlavor** | A type of resource, for example "H100 on-demand" or "H100 spot" |
| **ClusterQueue** | A budget: how much of each flavor a group may use |
| **LocalQueue** | The entrance for one namespace. Users send jobs here |
| **Cohort** | A group of ClusterQueues that can lend free quota to each other |

```yaml
apiVersion: kueue.x-k8s.io/v1beta2
kind: ClusterQueue
metadata:
  name: team-research
spec:
  cohortName: company-gpus
  namespaceSelector: {}
  resourceGroups:
    - coveredResources: ["nvidia.com/gpu"]
      flavors:
        - name: h100
          resources:
            - name: nvidia.com/gpu
              nominalQuota: 16     # guaranteed
              borrowingLimit: 8    # may borrow if others do not use it
```

**Borrowing** is the key to good utilization. Research has 16 guaranteed GPUs. At night, the product team does not use its GPUs, so research can borrow 8 more. When the product team comes back, Kueue can stop borrowed jobs (*preemption*) and return the GPUs.

Other options are **Volcano** (a full batch scheduler) and **KAI Scheduler** (from NVIDIA, with gang scheduling and fractional GPUs). They replace or extend the scheduler itself. Kueue works together with the normal one, so it is often the easiest start. Kubernetes itself is also adding support for groups of Pods, so check what your version offers.

## Priorities

Not all work is equal. A simple model with three classes works well:

1. **Production serving:** never stopped by others.
2. **Interactive development:** short, limited time.
3. **Batch and training:** can be stopped, because it saves checkpoints ([chapter 22](22-distributed-training.md)).

The third group is very useful: it fills the holes that the first group leaves. If nothing can be stopped, you can never fill the cluster completely.

## Topology

GPUs in the same server talk over NVLink with hundreds of GB/s. GPUs in different servers use the network, which is more than 10 times slower. In a big data center, two racks can have even less bandwidth between them.

**Topology-aware scheduling** puts Pods that talk a lot close together: first the same server, then the same rack. For a training job, bad placement can cost a large part of the speed, and no error message will tell you.

## Bin packing or spreading?

- **Spreading** puts Pods on many nodes. It is good for availability.
- **Bin packing** fills one node before using the next. It is good for GPUs, for two reasons: empty nodes can be switched off, and large jobs find complete free servers.

If 4 servers with 8 GPUs each have 2 free GPUs, you have 8 free GPUs, but you cannot start an 8-GPU job. This is **fragmentation**. Bin packing reduces it.

## Finding waste

Utilization has four levels. Check them in this order:

| Level | Question | Typical problem |
| --- | --- | --- |
| 1. Allocated | How many GPUs are given to a Pod? | Quotas too strict, no borrowing |
| 2. Active | How many allocated GPUs do anything? | Forgotten notebooks |
| 3. Saturated | Do active GPUs have enough work? | Small batches, slow data loading |
| 4. Useful | Is the work needed? | Duplicate experiments, wrong model size |

```python
total = 100
allocated, active, saturated = 0.90, 0.60, 0.50  # each value is a share of the level before
useful = total * allocated * active * saturated
print(f"{total} GPUs paid, {useful:.0f} GPUs of real work")
# 100 GPUs paid, 27 GPUs of real work
```

A dashboard that shows only "90% allocated" hides the real story.

The quickest wins are usually simple:

- Stop notebooks that were idle for one hour.
- Give each dev GPU a time limit.
- Show each team its own usage and cost every week.
- Use smaller GPUs or MIG for embeddings and tests.

## Common mistakes

- Buying more GPUs before measuring the waste.
- Quotas without borrowing. Half of the cluster sleeps while the other half waits.
- Training jobs without checkpoints. Then nobody accepts preemption.
- Mixing serving and training on the same nodes without priorities.

## Practice

1. Install Kueue in your local cluster (this is a new component, so first think about what an ADR for it would say).
2. Create two teams, each with a quota of 2 for the fake resource `example.com/gpu` from [chapter 9](09-gpus-on-kubernetes.md), in one cohort.
3. Send jobs from team A until it borrows from team B. Then send a job from team B. Observe what happens with and without preemption.

## Check yourself

1. Explain gang scheduling to a colleague with one example.
2. Eight GPUs are free, but a job with 8 GPUs does not start. Give two possible reasons.
3. Your dashboard shows 95% GPUs allocated. Your manager wants to buy more. What do you answer?

<details>
<summary>Answers</summary>

1. "A job needs 3 GPUs and only 2 are free. Without gang scheduling it takes both and waits, and nobody else can use them. With gang scheduling it waits in a queue and holds nothing."
2. Fragmentation (the free GPUs are on different servers), or the quota of the team is used. Other options: wrong GPU type, no free CPU or memory on the node.
3. "Allocated is not used. First let us check how many are active and how full they are." Then show levels 2 and 3.

</details>

## Go deeper

- [Kueue concepts](https://kueue.sigs.k8s.io/docs/concepts/) and [topology-aware scheduling](https://kueue.sigs.k8s.io/docs/concepts/topology_aware_scheduling/).
- [Volcano](https://volcano.sh/) and [KAI Scheduler](https://github.com/kai-scheduler/KAI-Scheduler).

<!-- nav -->
← [9. GPUs on Kubernetes](09-gpus-on-kubernetes.md) | [Contents](README.md) | [11. Model serving and autoscaling](11-serving-and-autoscaling.md) →
<!-- /nav -->
