# 12. Load testing and capacity planning

<!-- nav -->
← [11. Model serving and autoscaling](11-serving-and-autoscaling.md) | [Contents](README.md) | [13. AI gateways](13-ai-gateways.md) →
<!-- /nav -->

> **In one sentence:** send realistic traffic to your server, find the point where users become unhappy, and buy GPUs for that point.

**You will learn**

- Why normal load test tools give wrong results for LLMs.
- How to run a useful test.
- How to calculate the number of GPUs you need.

## What is different with LLMs

In a normal load test, all requests are similar. For LLMs, three things change everything:

1. **Prompt length.** A prompt with 10,000 tokens costs much more prefill than one with 100.
2. **Answer length.** It decides how long the request stays in the batch.
3. **Shared prefixes.** If your test sends the same prompt 1,000 times, the prefix cache makes the result far too good.

"Our server handles 50 requests per second" means nothing without these three facts.

Also, requests stream. A tool that only measures the total time misses TTFT and ITL. Use a tool made for LLMs:

| Tool | Note |
| --- | --- |
| **GuideLLM** | Part of the vLLM project. Can increase the load step by step automatically |
| **AIPerf** | From NVIDIA. Detailed reports, the successor of GenAI-Perf |
| `vllm bench serve` | Comes with vLLM. Good for quick tests |

## Two ways to create load

| | Closed loop | Open loop |
| --- | --- | --- |
| Rule | "Keep 20 users active" | "Send 5 new requests every second" |
| When the server is slow | It sends less, so the problem is hidden | Requests continue to arrive, so the queue grows |
| Good for | Finding the maximum throughput | Simulating real users |

Real users do not wait for each other. So use an **open loop** to find your real capacity, with random (Poisson) arrival times.

## A good test in seven steps

1. **Define the target (SLO).** An SLO is a promise with a number. For example: *p95 TTFT under 1 s, and p95 ITL under 50 ms*.
2. **Describe the traffic.** Take prompt and answer lengths from real logs. Use the distribution, not the average.
3. **Copy the cache behaviour.** Use a common system prompt and different questions, like in reality.
4. **Warm up.** Do not count the first minute.
5. **Increase the load** in steps: 1, 2, 4, 8... requests per second. Hold each step for several minutes.
6. **Find the point** where the SLO breaks.
7. **Save everything:** engine version, flags, GPU, model, dataset, and results. If not, you cannot compare it next month.

![Latency curve](images/latency-curve.svg)

At low load, latency is flat. Then a queue starts, and latency grows very fast. **Your capacity is the last point before the SLO line,** not the maximum of the server.

> [!TIP]
> Watch the server metrics during the test. If `num_requests_waiting` grows without stopping, you are over the limit, even if the latency still looks acceptable after two minutes.

## Little's law

This simple rule connects three numbers:

**active requests = arrival rate × time per request**

With 5 requests per second and 8 seconds per answer, 40 requests are active at the same time. So each replica must have enough KV cache for its part of these 40.

## From test to number of GPUs

```python
import math

def replicas(peak_rps, rps_per_replica, headroom=0.30, spare=1):
    """headroom: free capacity for peaks. spare: replicas that may fail or be updated."""
    return math.ceil(peak_rps * (1 + headroom) / rps_per_replica) + spare

def kv_tokens_needed(rps, seconds_per_request, tokens_per_request):
    return int(rps * seconds_per_request * tokens_per_request)

peak_rps = 12            # from your logs: the busiest minute, not the daily average
rps_per_replica = 4      # from your load test, at the SLO
# ceil(12 * 1.30 / 4) + 1 spare = ceil(3.9) + 1 = 5 replicas
print("replicas:", replicas(peak_rps, rps_per_replica))
# Little's law: 4 rps * 8 s = 32 active requests * 3,000 tokens = 96,000 tokens
print("KV tokens per replica:", kv_tokens_needed(rps_per_replica, 8, 3000))
# replicas: 5
# KV tokens per replica: 96000
```

Then compare the KV tokens with the room that you calculated in [chapter 3](03-gpu-and-vram.md). In this example an 8B model on an 80 GB GPU has room for 457,000 tokens, so memory is not the limit. A 70B model in FP8 has room for 16,000 tokens, so it could never do this.

## Estimate traffic for a new platform

You often have no logs yet. Make an estimate and write down every assumption:

- 200 developers use a coding agent.
- 30% are active at the same time in the busiest hour: 60 people.
- An active agent sends one request every 15 seconds: 60 / 15 = **4 requests per second**.
- Each request has about 20,000 input tokens (90% cached) and 400 output tokens.

> [!IMPORTANT]
> Coding agents are very different from chat. They have long prompts, short answers, and many requests in a row. Prefix caching decides if this is affordable. Test with this shape, not with a chat dataset.

Update the estimate with real data after two weeks.

## Regression tests for performance

A new engine version, a new driver, or one changed flag can make the server 20% slower. Run a short version of the test (10 minutes, fixed settings) before every change in production, and compare with the last result. Small differences of a few percent are normal noise.

## Common mistakes

- Sending the same prompt again and again.
- Testing through a laptop connection. The network becomes the limit.
- Reporting maximum throughput as capacity.
- Planning for the average traffic. Users arrive in peaks.
- Load testing an external provider without permission and without a spending limit. This can be expensive and can block your account.

## Practice

1. Install [GuideLLM](https://github.com/vllm-project/guidellm) and test your laptop server with short synthetic prompts (256 in, 128 out).
2. Repeat with 2,000 input tokens. Draw both curves.
3. Repeat with the same system prompt for all requests. How much better is TTFT?

## Check yourself

1. Why does a closed-loop test hide overload?
2. A vendor says "10,000 tokens per second". Which four questions do you ask?
3. 3 requests per second arrive, and each takes 10 seconds. How many are active?

<details>
<summary>Answers</summary>

1. It waits for answers before it sends new requests. When the server gets slow, the load falls too, so the queue never grows.
2. With which model and precision? Prompt and answer lengths? How many users at the same time, and which TTFT and ITL? Was the prefix cache used?
3. 3 × 10 = 30.

</details>

## Go deeper

- [GuideLLM](https://github.com/vllm-project/guidellm) and [AIPerf](https://github.com/ai-dynamo/aiperf).
- [vLLM benchmark tool](https://docs.vllm.ai/en/latest/benchmarking/cli.html).

<!-- nav -->
← [11. Model serving and autoscaling](11-serving-and-autoscaling.md) | [Contents](README.md) | [13. AI gateways](13-ai-gateways.md) →
<!-- /nav -->
