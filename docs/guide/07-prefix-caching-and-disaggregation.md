# 7. Prefix caching and disaggregation

<!-- nav -->
← [6. Smaller and faster models](06-quantization-and-formats.md) | [Contents](README.md) | [8. Inference engines](08-inference-engines.md) →
<!-- /nav -->

> **In one sentence:** do not compute the same prompt twice, and do not let long prompts disturb the users who are already reading.

**You will learn**

- How prefix caching works, and the rule that makes it effective.
- Why round-robin load balancing is wrong for LLMs.
- What it means to split prefill and decode on different GPUs, and when it is worth it.

## Prefix caching

Look at the requests of a typical coding agent. Each one starts with the same system prompt and the same list of tools, maybe 10,000 tokens. Only the end is different.

The KV cache of this common beginning (the **prefix**) is always identical. So the engine can keep it and use it for the next request. This is **prefix caching**.

![Prefix caching](images/prefix-cache.svg)

The effect is large. If 9,000 of 10,000 tokens are in the cache, the prefill has only 1,000 tokens to process. TTFT falls strongly, and the GPU has more time for other users.

In vLLM the function is called *Automatic Prefix Caching*, and it is on by default for normal text models. SGLang has the same idea with the name *RadixAttention*.

### How it finds a match

1. The prompt is cut into blocks of tokens.
2. Each block gets a hash. The hash includes the block **and everything before it**.
3. The engine looks for the longest chain of known hashes, starting at the beginning.
4. The first difference stops the search. Everything after it is computed again.

This gives you the most important rule for prompt design:

> [!IMPORTANT]
> **Stable content first, changing content last.** Order: system prompt, tool definitions, documents, chat history, new question.

Typical mistakes that destroy the cache:

- A date or time at the start of the system prompt.
- A user name or request ID at the start.
- Tool definitions in random order. (JSON made from an unordered map is a common reason.)
- An application that rewrites old chat messages in every turn.

```python
import hashlib

def blocks(tokens, size=4):
    """Hash of each full block. Each hash also covers all blocks before it."""
    hashes, parent = [], ""
    for i in range(0, len(tokens) - size + 1, size):
        parent = hashlib.sha256((parent + "|".join(tokens[i:i + size])).encode()).hexdigest()
        hashes.append(parent)
    return hashes

def cached_blocks(cache, tokens):
    hits = 0
    for h in blocks(tokens):
        if h not in cache:
            break
        hits += 1
    return hits

system = "you are a helpful platform assistant with many tools".split()[:8]
cache = set(blocks(system + "why is my pod down".split()))
print(cached_blocks(cache, system + "list all the nodes please".split()))  # 2: prefix reused
print(cached_blocks(cache, ["10:42"] + system))                          # 0: time at the start
```

### Security note

If two customers share a cache, one could measure response times and learn that somebody else already sent the same text. For strict separation between tenants, use different cache salts (vLLM supports a `cache_salt` per request) or different deployments.

## Cache-aware routing

The cache lives in the VRAM of **one** replica. Now think about a normal load balancer that sends requests in turns:

![Cache-aware routing](images/cache-routing.svg)

With 10 replicas and round robin, a chat has only a 1 in 10 chance to find its cache. This is the most famous case where a normal Kubernetes pattern breaks with LLMs.

A better router considers:

1. **Prefix match:** which replica probably has this prefix?
2. **Load:** how long is its queue, and how full is its KV cache?
3. **Session or adapter:** has it already loaded what the request needs?

Both sides are important. If you only follow the cache, one popular system prompt sends all traffic to one replica.

On Kubernetes, the standard building block is the **Gateway API Inference Extension**. It adds the resource **InferencePool**, a group of model Pods. Instead of a simple Service, the gateway asks an **Endpoint Picker** (EPP): "which Pod is best for this request?"

```yaml
apiVersion: inference.networking.k8s.io/v1
kind: InferencePool
metadata:
  name: chat-model
spec:
  selector:
    matchLabels:
      app: vllm-chat
  targetPorts:
    - number: 8000
  endpointPickerRef:      # the service that chooses the Pod
    name: chat-model-epp
    port:
      number: 9002
```

> [!NOTE]
> The InferencePool API is stable (v1). In 2026 the Endpoint Picker itself moved to the **llm-d** project, a CNCF sandbox project that builds a complete distributed inference stack around vLLM and SGLang. Older tutorials still show the old location.

## Bigger caches: offloading

VRAM is small. When it is full, old cache blocks are deleted. **KV cache offloading** moves them to CPU memory, local disk, or a shared store instead. Reading a block back is often faster than computing it again. This is helpful for long chats and agents with pauses between turns. Known tools are LMCache, Mooncake, and the offloading functions of llm-d and vLLM.

## Splitting prefill and decode

In [chapter 4](04-prefill-decode-kv-cache.md) you saw that prefill needs compute and decode needs memory bandwidth. In [chapter 5](05-batching-and-throughput.md) you saw that a long prefill can disturb active users. **Disaggregation** gives each phase its own GPUs.

![Disaggregated prefill and decode](images/disaggregation.svg)

1. A prefill GPU reads the prompt and creates the KV cache.
2. The cache is sent over a fast network to a decode GPU.
3. The decode GPU writes the answer.

**Advantages**

- TTFT and ITL can be tuned separately.
- Text stays smooth, even when others send long prompts.
- You can scale each pool alone, and even use different GPU types.

**Costs**

- You must move a lot of data. A prompt with 10,000 tokens on the 70B model (`320 KiB/token` from [chapter 3](03-gpu-and-vram.md)) is about `3.3 GB` of KV cache. At `50 GB/s` (400 Gb/s InfiniBand) that takes `3.3 / 50 = 66 ms`. On a normal `10 Gb/s` network (10 gigabits = `10 / 8 = 1.25 GB/s`) it takes `3.3 / 1.25 ≈ 2.6 seconds`, which destroys the benefit.
- More parts can fail, and there are two pools to size and upgrade together.

> [!NOTE]
> Sources seem to disagree about throughput. The vLLM documentation says that disaggregation "does not improve throughput" and that its purpose is latency control. The llm-d project shows higher throughput in some tests. Both can be true: with a fixed latency target, better control lets you accept more traffic (higher *goodput*), and results depend on the model, hardware, and traffic. So measure with your own workload.

### When is it worth it?

| Situation | Recommendation |
| --- | --- |
| Small model, 1 to 4 GPUs | No. Use chunked prefill |
| Short prompts | No |
| Long prompts, strict ITL, many GPUs, fast network | Test it |
| Very large MoE models on many servers | Usually yes |

The correct order for most teams: (1) good prompt order, (2) prefix caching, (3) cache-aware routing, (4) offloading, (5) disaggregation. Each step is more complex than the one before.

## In this repository

ADR-0002 plans one shared vLLM pool behind the gateway. When it grows to more than one replica, the routing decision (simple Service or InferencePool) becomes a good topic for a new ADR.

## Practice

1. Run the Python example. Move `"10:42"` to the end of the prompt. How many blocks hit now?
2. On your laptop server, send the same 3,000-token prompt two times and compare TTFT. Then change the first word and send it again.
3. Look at the prompts of an application you know. Is there changing content near the start?

## Check yourself

1. You add a second replica, and the average TTFT gets *worse*. Why could this happen?
2. Why does a timestamp at the start of a prompt cost money?
3. Name one good reason and one bad reason to split prefill and decode.

<details>
<summary>Answers</summary>

1. Round robin sends the turns of one chat to different replicas, so the prefix cache hit rate falls. Use cache-aware or session-aware routing.
2. It changes with every request, so no block after it can be reused. The full prompt is computed again.
3. Good: long prompts disturb active users, and you have many GPUs and a fast network. Bad: "a big company does it", with two GPUs and short prompts.

</details>

## Go deeper

- [vLLM automatic prefix caching](https://docs.vllm.ai/en/latest/features/automatic_prefix_caching.html) and [disaggregated prefill](https://docs.vllm.ai/en/latest/features/disagg_prefill.html).
- [Gateway API Inference Extension](https://gateway-api-inference-extension.sigs.k8s.io/) and [llm-d](https://llm-d.ai/docs/architecture).
- [DistServe](https://arxiv.org/abs/2401.09670): the paper about disaggregation and goodput.

<!-- nav -->
← [6. Smaller and faster models](06-quantization-and-formats.md) | [Contents](README.md) | [8. Inference engines](08-inference-engines.md) →
<!-- /nav -->
