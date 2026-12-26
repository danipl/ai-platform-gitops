# 4. Prefill, decode, and the KV cache

<!-- nav -->
← [3. GPUs and VRAM](03-gpu-and-vram.md) | [Contents](README.md) | [5. Batching and throughput](05-batching-and-throughput.md) →
<!-- /nav -->

> **In one sentence:** the GPU first reads your prompt (prefill), then writes the answer token by token (decode), and the KV cache keeps it from repeating work.

**You will learn**

- The two phases of inference and why they behave differently.
- What the KV cache is and how much it costs.
- The latency metrics every platform team must know: TTFT and ITL.
- How streaming works, and what can break it.

## Two phases

![Prefill and decode](images/prefill-decode.svg)

**Phase 1: prefill.** The model reads the whole prompt. All prompt tokens are processed in parallel, so the GPU has a lot of maths to do at once. Compute is the limit. At the end you get the first output token.

**Phase 2: decode.** The model writes one token per step. Each step has little maths, but the GPU must read all the weights again. Memory bandwidth is the limit.

| | Prefill | Decode |
| --- | --- | --- |
| Input | The whole prompt | One new token |
| Limited by | Compute | Memory bandwidth |
| Gets slow with | Long prompts | Long answers |
| User feels | Waiting before anything appears | Speed of the text |

This difference is the reason for many designs in the next chapters.

## The KV cache

In [chapter 2](02-how-llms-work.md) you saw that each new token needs the Key and Value vectors of all earlier tokens. We could calculate them again in every step. That would be a terrible waste.

![KV cache](images/kv-cache.svg)

So the engine saves them in VRAM. This is the **KV cache**. Each step then calculates only the new token and reads the rest.

The size is easy to calculate:

**KV bytes per token = 2 × layers × KV heads × head size × bytes per number**

For Llama 3.1 8B: `2 × 32 × 8 × 128 × 2 bytes = 131,072 bytes =` **128 KiB per token** (`1 KiB = 1,024 bytes`). A conversation with 8,192 tokens uses `8,192 × 128 KiB =` **1 GiB**. For Llama 3.1 70B (80 layers instead of 32): `2 × 80 × 8 × 128 × 2 bytes =` **320 KiB per token**, so 8,192 tokens use **2.5 GiB**.

> [!IMPORTANT]
> The KV cache, not the weights, usually limits how many users you can serve. When people say "we are out of GPU memory in production", they usually mean the KV cache is full.

Model designers know this problem. Tricks such as **grouped-query attention** (several heads share the same K and V) make the cache smaller. Llama 3.1 8B has 32 query heads but only 8 KV heads, so its cache is 4 times smaller than it would be without the trick.

## The latency metrics

| Metric | Meaning | Mostly depends on |
| --- | --- | --- |
| **TTFT** (time to first token) | From sending the request to the first token | Queue + prompt length |
| **ITL** (inter-token latency) | Time between two tokens | Load and memory bandwidth |
| **TPOT** (time per output token) | Average time per token after the first one | Same as ITL |
| **E2E** (end-to-end latency) | Until the last token | Everything |

ITL and TPOT are almost the same. The difference: ITL measures each gap, TPOT is the average for one request.

**Example.** TTFT is 0.4 s, ITL is 25 ms (`0.025 s`), and the answer has 300 tokens. Because the first token is already included in TTFT, there are `300 − 1 = 299` gaps after it:

`E2E = 0.4 + 299 × 0.025 = 7.9 seconds`

The decode phase uses 95% of the time. For this user, a faster prefill changes almost nothing in the total, but it changes the *feeling*, because the text starts sooner.

What is fast enough? People read about 4 to 5 words per second, which is roughly 6 tokens per second. So for a human reader, an ITL under 100 ms is already comfortable. A coding agent does not read. It waits for the complete answer, so E2E matters more.

> [!TIP]
> Choose the metric by the user. **Chat:** TTFT. **Agents and batch jobs:** E2E and throughput. **Voice:** very low TTFT.

Always look at **percentiles**, not averages. *p95 = 2 s* means that 95% of requests are faster than 2 seconds. Averages hide the unhappy users.

### Reasoning models

Some models generate hidden **reasoning tokens** (also called *thinking tokens*) before they write the visible answer. From a platform view, they change three things:

- **Longer wait before visible text.** Prefill may finish in 0.3 seconds, yet the user waits 10 seconds while the model thinks. Track both TTFT and time to the first *visible* answer token.
- **Much longer decode.** A short answer can hide 2,000 thinking tokens, so each request holds KV cache and GPU slots for much longer.
- **Output limits.** Thinking tokens count toward `max_tokens`. If the limit is too low, the model stops mid-thought and returns an empty answer.

Many reasoning models also ignore settings like `temperature`, and instead offer a *reasoning effort* or thinking budget control.

## Streaming

With **streaming**, the server sends each token as soon as it exists. The total time does not change, but the user waits 0.4 seconds instead of 7.9 seconds to see something.

Most APIs use **SSE** (Server-Sent Events). It is a normal HTTP response that stays open and sends small `data:` lines:

```text
data: {"choices":[{"delta":{"content":"The"}}]}

data: {"choices":[{"delta":{"content":" pod"}}]}

data: [DONE]
```

Streaming often breaks in the infrastructure between the model and the user. Check these points:

1. **Proxy buffering.** Some proxies collect the whole response before they send it. Then streaming does nothing. Turn buffering off for these routes.
2. **Idle timeouts.** A load balancer may close a connection after 60 seconds without data. A long prefill can reach that limit.
3. **Client disconnects.** If the user closes the page, the server must stop. If not, the GPU writes an answer that nobody reads.
4. **Errors in the middle.** The HTTP status 200 was already sent. The error must come inside the stream, and the client must handle it.
5. **Rolling updates.** An old Pod must finish its open streams before it stops. Set a long enough `terminationGracePeriodSeconds`.

Here is a small client that measures TTFT and ITL for any OpenAI-compatible server. It has a fake stream, so you can run it now:

```python
import statistics
import time

def fake_stream(prefill=0.3, gap=0.02, tokens=40):
    time.sleep(prefill)
    for i in range(tokens):
        yield f"tok{i} "
        time.sleep(gap)

def measure(stream):
    start = last = time.perf_counter()
    ttft, gaps = None, []
    for _ in stream:
        now = time.perf_counter()
        if ttft is None:
            ttft = now - start
        else:
            gaps.append(now - last)
        last = now
    return ttft, statistics.median(gaps), last - start

ttft, itl, e2e = measure(fake_stream())
print(f"TTFT {ttft * 1000:.0f} ms, ITL {itl * 1000:.0f} ms, E2E {e2e:.2f} s")
```

## Common mistakes

- Reporting only the average latency.
- Measuring latency without saying the prompt and answer length. The number has no meaning alone.
- Testing streaming on the laptop but not through the real load balancer.
- Allowing unlimited output. Always set a maximum number of output tokens.

## Practice

**Run a real model on your laptop.** On a Mac with Apple Silicon you can install [vllm-metal](https://docs.vllm.ai/projects/vllm-metal/en/stable/installation/), the official vLLM plugin for Apple GPUs. On other machines, [Ollama](https://ollama.com/) also works. Both offer an OpenAI-compatible API.

1. Start a small model (under 2B parameters).
2. Replace `fake_stream` with a real streaming call.
3. Measure with a prompt of 50 tokens and then 5,000 tokens. Which metric changes?

## Check yourself

1. A user pastes a 50-page document and waits a long time before the first word. Which phase is slow?
2. Why does the KV cache make decode faster, and what is the price?
3. Streaming works on your laptop, but in production the whole answer arrives at once. What do you check first?

<details>
<summary>Answers</summary>

1. Prefill (or the queue). Compare queue time and prefill time in the metrics.
2. The model calculates only the new token and reads the K and V of the earlier tokens. The price is VRAM: it grows with each token of each user.
3. Response buffering in a proxy, ingress, or gateway.

</details>

## Go deeper

- [vLLM metrics design](https://docs.vllm.ai/en/latest/design/metrics.html): exact definitions of TTFT, ITL, and TPOT.
- [Efficiently Scaling Transformer Inference](https://arxiv.org/abs/2211.05102): the paper about these trade-offs.

<!-- nav -->
← [3. GPUs and VRAM](03-gpu-and-vram.md) | [Contents](README.md) | [5. Batching and throughput](05-batching-and-throughput.md) →
<!-- /nav -->
