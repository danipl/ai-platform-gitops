# 5. Batching and throughput

<!-- nav -->
← [4. Prefill, decode, and the KV cache](04-prefill-decode-kv-cache.md) | [Contents](README.md) | [6. Smaller and faster models](06-quantization-and-formats.md) →
<!-- /nav -->

> **In one sentence:** batching lets one GPU work for many users at the same time, and it is the biggest reason why serving can be cheap.

**You will learn**

- Why continuous batching replaced static batching.
- How the engine manages memory for many users.
- The trade-off between throughput and latency, and which settings control it.

## Why batching works

In the decode phase, the GPU spends most of its time reading the weights from memory. After reading them once, it can use them for 1 user or for 50 users. The extra maths is small.

So with 50 users, each user gets a little less speed, but the GPU produces many times more tokens. The cost per token falls by the same factor.

## Static and continuous batching

![Static and continuous batching](images/batching.svg)

**Static batching** collects some requests, runs them together, and waits until *all* are finished. This is bad for LLMs, because answers have very different lengths. Short requests finish early, and their places stay empty.

**Continuous batching** makes a new decision after every decode step. When request D finishes, its place goes to F immediately. All modern LLM servers work this way.

This simulation shows the difference:

```python
import random

random.seed(7)
answers = [random.choice([20, 50, 100, 400]) for _ in range(200)]  # tokens per answer
SLOTS = 16

# Static: each group of 16 takes as long as its longest answer.
static = sum(max(answers[i:i + SLOTS]) for i in range(0, len(answers), SLOTS))

# Continuous: a free slot takes the next request immediately.
queue, active, continuous = answers[:], [], 0
while queue or active:
    while queue and len(active) < SLOTS:
        active.append(queue.pop(0))
    active = [t - 1 for t in active if t > 1]
    continuous += 1

total = sum(answers)
print(f"static:     {static} steps, {total / (static * SLOTS):.0%} of slots used")
print(f"continuous: {continuous} steps, {total / (continuous * SLOTS):.0%} of slots used")
```

Run it. Continuous batching needs less than half of the steps for the same work.

## Managing the memory: paged KV cache

The engine does not know how long an answer will be. Old systems reserved memory for the longest possible answer, and most of it stayed empty.

vLLM introduced **PagedAttention**. It works like the virtual memory of an operating system: the KV cache is cut into small blocks, and a request gets a new block only when it needs one. Almost no memory is wasted, so more users fit.

## When the memory is full: preemption

Sometimes many answers grow at the same time and no block is free. Then the engine must **preempt** a request: it removes its KV cache and starts it again later. In vLLM the default is to recompute the lost cache.

For the user, the text stops for a moment. For you, it is wasted work. If you see many preemptions:

- Lower `--max-num-seqs` (maximum number of requests in a batch).
- Give more memory to the KV cache, or add replicas.
- Limit the maximum output length.

## Chunked prefill

There is one more conflict. A new request with 30,000 tokens arrives. Its prefill would use the GPU for a long time, and all other users would see their text freeze.

**Chunked prefill** cuts the long prefill into pieces. Each step contains all running decodes plus one piece of a prefill. In vLLM this is active by default when it is possible.

The main control is `--max-num-batched-tokens`, the token budget per step:

| Value | Effect |
| --- | --- |
| Small (for example 2,048) | Smooth text for active users (low ITL), slower start for new users |
| Large (for example 16,384) | Faster start (low TTFT) and more throughput, but less smooth text |

## Throughput against latency

| Term | Meaning |
| --- | --- |
| **Throughput** | Total tokens per second for all users |
| **Latency** | Time for one user |
| **Goodput** | Throughput of requests that meet your latency target |

A bigger batch gives more throughput and worse latency. There is no perfect value, only a decision.

**Goodput** is the best number for a platform. A server with 10,000 tokens per second is useless for a chat if every user waits 20 seconds.

> [!TIP]
> Separate the traffic types. Give interactive chat a deployment with small batches. Send nightly jobs to a deployment with big batches, or give them low priority. Mixing them makes both unhappy.

## The four settings to know in vLLM

| Setting | Meaning | Change it when |
| --- | --- | --- |
| `--max-model-len` | Longest context you allow | Users do not need the full window of the model |
| `--max-num-seqs` | Maximum requests per batch | You see preemptions, or ITL is too high |
| `--max-num-batched-tokens` | Token budget per step | You want to balance TTFT and ITL |
| `--gpu-memory-utilization` | Share of VRAM that vLLM may use | Other processes share the GPU |

> [!NOTE]
> Default values change between versions. For example, older vLLM versions used 0.9 or 0.92 for `--gpu-memory-utilization`. New versions with the *extensible KV cache* use 1.0 on NVIDIA GPUs, and the documentation says to leave it unset. Read the docs of the version you run, and do not copy flags from old blog posts.

## Common mistakes

- Testing with one user and multiplying the result.
- Tuning for maximum tokens per second and forgetting TTFT.
- Mixing batch jobs and chat in one deployment.
- Allowing the maximum context of the model "to be safe".

## Practice

1. Run the simulation. Change the answers so that all have 100 tokens. Why is static batching suddenly fine?
2. With your laptop server from chapter 4, send 1, 4, and 16 requests at the same time. Write down total tokens per second and ITL. Draw both lines.

## Check yourself

1. Why does batching help decode more than prefill?
2. Text freezes for a second for all users when somebody uploads a big document. What is the reason, and which setting do you check?
3. What is goodput?

<details>
<summary>Answers</summary>

1. Decode is limited by reading weights from memory. One read can serve many users. Prefill already uses the compute fully, so there is less free capacity.
2. A long prefill blocks the decode steps. Check that chunked prefill is active and lower `--max-num-batched-tokens`. For large systems, separate prefill and decode ([chapter 7](07-prefix-caching-and-disaggregation.md)).
3. The throughput of requests that meet the latency target.

</details>

## Go deeper

- [vLLM optimization and tuning](https://docs.vllm.ai/en/latest/configuration/optimization.html): preemption and chunked prefill.
- [PagedAttention paper](https://arxiv.org/abs/2309.06180) and [Orca](https://www.usenix.org/conference/osdi22/presentation/yu), the paper that introduced continuous batching.

<!-- nav -->
← [4. Prefill, decode, and the KV cache](04-prefill-decode-kv-cache.md) | [Contents](README.md) | [6. Smaller and faster models](06-quantization-and-formats.md) →
<!-- /nav -->
