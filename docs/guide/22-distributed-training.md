# 22. Distributed training

<!-- nav -->
← [21. Fine-tuning with LoRA and QLoRA](21-fine-tuning.md) | [Contents](README.md) | [23. Observability for AI](23-observability.md) →
<!-- /nav -->

> **In one sentence:** when one GPU is too slow or too small, many GPUs work together, and then the network and the recovery from failures become your main problems.

**You will learn**

- DDP, FSDP, and DeepSpeed, and when to use each one.
- What NCCL, InfiniBand, and RDMA do.
- How checkpoints work and how often to save.

Most AI platform engineers never train a large model from zero. But you will probably operate a cluster where others train or fine-tune. This chapter gives you what you need for that.

## Two reasons to use more GPUs

1. **Too slow:** the model fits, but training needs weeks. → Split the **data**.
2. **Too big:** the model does not fit in one GPU. → Split the **model**.

![DDP and FSDP](images/ddp-fsdp.svg)

### DDP: split the data

**DDP** (Distributed Data Parallel) is part of PyTorch. Every GPU has a complete copy of the model and works on a different part of the data. After each step, all GPUs calculate the average of their gradients, so all copies stay the same.

It is simple and fast. The limit: the model, gradients, and optimizer must fit in **one** GPU.

### FSDP: split the model too

**FSDP** (Fully Sharded Data Parallel) cuts weights, gradients, and optimizer values into *shards*. Each GPU stores only its part. When a layer is needed, the GPUs exchange the missing pieces and delete them after use.

You need less memory per GPU, but you pay with network traffic.

> [!NOTE]
> PyTorch has two versions. The new one is the function `fully_shard`, often called **FSDP2**. The PyTorch tutorial says that the old class `FullyShardedDataParallel` (FSDP1) will be deprecated. Use the new one for new projects.

### DeepSpeed

**DeepSpeed** is a library from Microsoft. Its idea **ZeRO** came before FSDP and is very similar:

| ZeRO level | What is split |
| --- | --- |
| Stage 1 | Optimizer values |
| Stage 2 | + gradients |
| Stage 3 | + weights (similar to FSDP) |

It can also move data to CPU memory or disk (*offload*). This saves VRAM but is slower.

### Which one?

| Situation | Choice |
| --- | --- |
| Model fits in one GPU | DDP |
| LoRA or QLoRA of a medium model | One GPU, or DDP |
| Does not fit, PyTorch project | FSDP2 |
| Needs CPU offload, or the team already uses it | DeepSpeed |
| Very large models, thousands of GPUs | FSDP or ZeRO **plus** tensor and pipeline parallelism (Megatron-LM, TorchTitan) |

Two tricks work with all of them. **Mixed precision** calculates in BF16 to save memory and time. **Activation checkpointing** does not store some intermediate results and calculates them again later: less memory, more compute. (It has nothing to do with saving the model to disk.)

## The network

After every step, all GPUs must exchange data. If the network is slow, expensive GPUs wait.

| Word | Meaning |
| --- | --- |
| **NCCL** | The NVIDIA library that moves data between GPUs. You say it "nickel" |
| **All-reduce** | Every GPU gives its values, and every GPU receives the sum. DDP uses it for gradients |
| **All-gather** | Every GPU receives the pieces of all others. FSDP uses it for weights |
| **NVLink** | Very fast link between GPUs in one server |
| **InfiniBand** | A fast network between servers, with very low delay |
| **RoCE** | RDMA over normal Ethernet. Cheaper, but needs careful network settings |
| **RDMA** | A network card reads the memory of another machine directly, without the CPU |
| **GPUDirect RDMA** | The same, directly to GPU memory |

A calculation shows why this matters. With DDP, an 8B model in BF16 has `8 billion × 2 bytes = 16 GB` of gradients. In a common ring all-reduce over `N` GPUs, each GPU sends `N − 1` of its `N` chunks around the ring **twice** (once to sum them, once to share the final sums) — almost `2×` the gradient size per GPU. Also remember network speed is in **gigabits** (`Gb/s`), so divide by 8 (`8 bits = 1 byte`) to get gigabytes (`GB/s`): `10 Gb/s = 1.25 GB/s`, `100 Gb/s = 12.5 GB/s`, `400 Gb/s = 50 GB/s`.

```python
def allreduce_seconds(gradient_gb, network_gb_per_s, gpus):
    return 2 * gradient_gb * (gpus - 1) / gpus / network_gb_per_s

networks = {"10 Gb/s Ethernet": 1.25, "100 Gb/s Ethernet": 12.5, "400 Gb/s InfiniBand": 50}
for name, speed in networks.items():
    print(f"{name}: {allreduce_seconds(16, speed, gpus=8):.1f} s per step")
# 10 Gb/s Ethernet: 22.4 s per step
# 100 Gb/s Ethernet: 2.2 s per step
# 400 Gb/s InfiniBand: 0.6 s per step
```

If the calculation itself needs one second per step, the first network makes the GPUs wait more than 95% of the time.

### On Kubernetes

- Pods need access to the fast network card: an RDMA device plugin or DRA, often with a second network interface (Multus).
- Use topology-aware scheduling and gang scheduling ([chapter 10](10-gpu-scheduling.md)).
- **Kubeflow Trainer** and **JobSet** start and connect the workers. KubeRay is another option.
- `/dev/shm` must be large enough.

### When training hangs

A job that stops without an error is the classic problem. All GPUs show 100% (they are *waiting actively*), but no step is finished. Usually **one** worker is slow or dead, and the others wait in an all-reduce.

1. Set `NCCL_DEBUG=INFO` and check which network NCCL uses. If you see `NET/Socket` instead of `NET/IB`, it uses slow TCP.
2. Run the test `all_reduce_perf` from `nccl-tests` *before* the job, to measure the network alone.
3. Look for XID errors on all nodes.
4. Compare the step time per worker to find the slow one (*straggler*).

## Checkpoints and recovery

A big cluster always has a failure somewhere. If one machine fails once every 5 years on average (`5 × 365 × 24 = 43,800 hours`), then in a cluster of 1,000 machines something fails about every `43,800 / 1,000 ≈` **44 hours**.

Normally, one failed worker stops the complete job. A **checkpoint** saves the state, so you can continue.

![Checkpoints](images/checkpoint.svg)

A complete checkpoint contains:

- Weights **and** optimizer values. Without the optimizer, training continues badly.
- Step number and learning rate state.
- The position in the dataset. If not, you train two times on the same data.
- Random number state.

How often should you save? Young's formula balances time spent saving against average lost work (half an interval) when a crash hits. Below, `× 60` converts `mtbf_hours` to minutes so both values use the same unit:

```python
import math

def interval_minutes(save_minutes, mtbf_hours):
    """MTBF: mean time between failures of the whole job."""
    return math.sqrt(2 * save_minutes * mtbf_hours * 60)

print(f"{interval_minutes(2, 44):.0f} min")    # 103 min
print(f"{interval_minutes(0.2, 44):.0f} min")  # 32 min: fast saves allow more frequent saves
```

Make saving fast:

- **Sharded:** every GPU writes its own part at the same time. PyTorch has *Distributed Checkpoint* (DCP) for this. It can also load the state with a different number of GPUs.
- **Asynchronous:** copy to CPU memory quickly, continue training, and write to storage in the background. In PyTorch this is `async_save`. It needs extra CPU memory.
- **Two levels:** often to local disk, sometimes to object storage.

> [!CAUTION]
> A checkpoint that you never loaded is only a hope. Test the recovery: stop a worker on purpose in every new setup. Also write to a temporary name and rename at the end, so that a crash during saving does not destroy your last good copy. Keep the last three.

**Elastic training** (`torchrun` with a flexible number of workers) can restart automatically and continue with fewer machines. Together with checkpoints it makes cheap *spot* machines possible. When a spot machine is taken away, you get a short warning: use it to save.

## What to watch

| Metric | Problem it shows |
| --- | --- |
| Steps per second, tokens per second | General speed |
| Time waiting for data | Slow data pipeline |
| Difference between workers | Straggler |
| Loss becomes `NaN` | Numerical problem: stop and go back to a checkpoint |
| **Goodput**: useful training time / total time | How much is lost by failures, restarts, and saving |

## Common mistakes

- Using FSDP when the model fits in one GPU.
- Training over normal Ethernet and buying more GPUs because it is slow.
- Saving only the weights.
- All workers writing to the same file.

## Practice

1. Run a small DDP example from the PyTorch tutorial with 2 processes on your CPU (`gloo` backend, no GPU needed).
2. Add a checkpoint every 50 steps. Stop one process. Restart. Does it continue at the right step?
3. Calculate the save interval for a job on 64 machines, each failing once in 3 years, with a save time of 4 minutes.

## Check yourself

1. Explain the difference between DDP and FSDP in one sentence.
2. A training job is 5 times slower after moving to a new cluster with the same GPUs. What do you check first?
3. What is missing if you save only the weights?

<details>
<summary>Answers</summary>

1. DDP copies the full model to each GPU and splits only the data. FSDP also splits the model.
2. The network: does NCCL use InfiniBand or fall back to TCP? Then the placement of the workers and the speed of data loading.
3. Optimizer values, step number, learning rate state, dataset position, and random state.

</details>

Practice 3: 3 years = 26,280 hours. 26,280 / 64 = 411 hours between failures. √(2 × 4 × 411 × 60) ≈ 444 minutes, so about 7 hours. In practice, save more often, because software fails more than hardware.

## Go deeper

- [PyTorch FSDP tutorial](https://docs.pytorch.org/tutorials/intermediate/FSDP_tutorial.html) and [asynchronous checkpoints](https://docs.pytorch.org/tutorials/recipes/distributed_async_checkpoint_recipe.html).
- [DeepSpeed](https://www.deepspeed.ai/) and the [ZeRO paper](https://arxiv.org/abs/1910.02054).
- [NCCL documentation](https://docs.nvidia.com/deeplearning/nccl/) and [Kubeflow Trainer](https://www.kubeflow.org/docs/components/trainer/).
- [The Ultra-Scale Playbook](https://huggingface.co/spaces/nanotron/ultrascale-playbook): excellent and very visual.

<!-- nav -->
← [21. Fine-tuning with LoRA and QLoRA](21-fine-tuning.md) | [Contents](README.md) | [23. Observability for AI](23-observability.md) →
<!-- /nav -->
