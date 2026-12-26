# 14. Cost: caching, GPU usage, and FinOps

<!-- nav -->
← [13. AI gateways](13-ai-gateways.md) | [Contents](README.md) | [15. Access control and secrets](15-access-and-secrets.md) →
<!-- /nav -->

> **In one sentence:** first measure who spends what, then send fewer tokens, reuse what was already computed, and keep the GPUs busy.

**You will learn**

- How to calculate the cost of an API call and of your own GPU.
- What prompt caching and semantic caching are, and the risk of each.
- How to follow GPU usage, memory, and cost per team.

## Two cost models

**External provider:** you pay per token. Input, cached input, and output have different prices.

**Own GPU:** you pay per hour, busy or not.

![Cost and utilization](images/utilization-cost.svg)

The formula for your own GPU:

**cost per million tokens = GPU price per hour / (tokens per second × 3,600 × load / 1,000,000)**

Here `3,600` is the number of seconds in one hour, so `tokens per second × 3,600 × load` is how many tokens the GPU actually produces per hour. Dividing by `1,000,000` (`1e6`) converts that into millions of tokens.

In the API function below, `cached_factor=0.1` means cached input tokens cost 10% of the normal input price (`$0.30` per million instead of `$3`).

```python
def own_gpu(price_per_hour, tokens_per_second, load):
    return price_per_hour / (tokens_per_second * 3600 * load / 1e6)

def api_call(inp, out, price_in, price_out, cached=0, cached_factor=0.1):
    """Prices are per million tokens. 'cached' input tokens cost only a part."""
    input_cost = (inp - cached) * price_in + cached * price_in * cached_factor
    return (input_cost + out * price_out) / 1e6

# Example numbers, not real offers.
print(f"${own_gpu(3.0, 2000, 1.00):.2f} at 100% load")  # $3 / 7.2M tokens = $0.42
print(f"${own_gpu(3.0, 2000, 0.10):.2f} at 10% load")   # $3 / 0.72M tokens = $4.17

# Agent step: 20,000 tokens in ($3/1M), 400 out ($15/1M).
print(f"${api_call(20_000, 400, 3, 15):.4f} without cache")        # $0.0660
print(f"${api_call(20_000, 400, 3, 15, cached=18_000):.4f} with cache")  # $0.0174
```

Two lessons:

- Self-hosting is cheap only with high, stable load. Add the salary cost of the people who operate it.
- For agents, almost all the cost is *input*. Caching changes everything.

## Prompt caching at providers

This is the same idea as prefix caching in [chapter 7](07-prefix-caching-and-disaggregation.md), but sold as a feature. The provider keeps the processed start of your prompt and gives you a lower price when you send it again.

The rules differ by provider. As an example, for the Claude API (December 2026):

| | Price compared with normal input |
| --- | --- |
| Write to the cache, kept 5 minutes | 1.25 × |
| Write to the cache, kept 1 hour | 2 × |
| Read from the cache | 0.1 × for most models |

The first write costs more. With the 5-minute option, you already save money when the same prefix is used **one more time**: `1.25` (first call, write) + `0.1` (second call, read) = `1.35`, against `1.0 + 1.0 = 2.0` for two uncached calls.

Some providers do this automatically, others need a marker in the request. Prefixes must also have a minimum length. Always check the current documentation.

The design rule does not change: **stable content first, changing content last**. Also keep the tool list in a fixed order.

> [!TIP]
> Put the **cache hit rate** on a dashboard: *cached input tokens / all input tokens*. A small change in a prompt template can drop it from 90% to 0% and multiply the bill. No test will fail, only this number shows it.

## Response caching and semantic caching

| Type | Idea | Risk |
| --- | --- | --- |
| **Prompt / prefix cache** | Reuses *work*, the answer is still new | None for quality |
| **Exact response cache** | The same request gives the same stored answer | Old answers |
| **Semantic cache** | A *similar* question gives the stored answer | **Wrong answers** |

Semantic caching looks attractive, but be careful. "How do I *enable* the feature?" and "How do I *disable* the feature?" are very similar as vectors, and have opposite answers. Also, an answer for one user may contain private data for another.

Use it only for public, repeated questions, with a strict similarity limit, and with separate caches per tenant.

## The order of cost reduction

Start at the top. The first steps are cheap and safe:

1. **Measure.** Cost per team, application, and model.
2. **Stop waste.** Endless agent loops, unlimited `max_tokens`, forgotten GPU notebooks.
3. **Cache.** Correct prompt order, high cache hit rate.
4. **Send less.** Shorter tool descriptions, fewer and better RAG chunks, summaries of old messages.
5. **Use a smaller model** for simple tasks. Prove it with evals.
6. **Use batch APIs** for work that can wait. Many providers give about 50% discount.
7. **Improve your GPUs.** Quantization, batching, better packing, spot machines for training.
8. **Fine-tune a small model** to replace a large one for one narrow task ([chapter 21](21-fine-tuning.md)).

## Following GPU usage and memory

You need three sources and you must join them:

| Source | Gives you | Examples |
| --- | --- | --- |
| DCGM exporter | What the GPU does | utilization, used memory, power, errors |
| Kubernetes | Who has the GPU | namespace, Pod, team label |
| Inference engine | Useful work | tokens, queue, KV cache usage |

> [!NOTE]
> Metric names in the DCGM exporter depend on the version. Many dashboards use `DCGM_FI_DEV_GPU_UTIL` and `DCGM_FI_DEV_FB_USED`. Newer configurations add units to the names, for example `DCGM_FI_DEV_FB_USED_BYTES`. Look at the `/metrics` page of your version before you copy a dashboard.

## Showback and chargeback

- **Showback:** each team sees its cost. Start here. Seeing the number already changes behaviour.
- **Chargeback:** each team pays from its budget. It needs correct data and trust.

How to share the cost of a common GPU pool? A simple and fair way:

1. Each team pays for its tokens, with a weight: output tokens count more than input, and cached input counts little.
2. The idle cost goes to the platform team. This gives the platform team a good reason to improve utilization.

The most useful number for the business is not cost per token. It is **cost per result**: per solved ticket, per merged pull request, per document. A model with a price two times higher can be cheaper, if it needs only one try instead of three.

## Protect yourself from surprises

- A hard budget limit per key, not only an alert.
- An alert on *speed of spending*: "this hour costs 5 times more than the same hour yesterday".
- A maximum number of steps for each agent run.
- A reasoning budget (or low reasoning effort) for simple tasks. Hidden reasoning tokens are billed as output tokens, so they can multiply your bill even when the visible answer is short.
- Separate keys for each application, so you can stop one without stopping all.

OWASP lists this problem as **Unbounded Consumption**: an attacker, or a bug, uses your AI until the money is gone.

## Common mistakes

- Comparing the API price with your own GPU at 100% load. Nobody has 100% load.
- Looking only at price per token, not at the number of tries.
- Semantic caching for personal or changing data.
- One API key for the whole company.

## Practice

1. Use the Python functions. At which load is your own GPU (3 dollars per hour, 2,000 tokens per second) cheaper than an API that costs 1.50 dollars per million output tokens?
2. Take one agent prompt. Mark each part as "stable" or "changing". Is the order correct?

## Check yourself

1. Your bill tripled, but traffic is the same. What do you check first?
2. Why is a semantic cache more dangerous than a prefix cache?
3. Why should the platform team pay for idle GPUs?

<details>
<summary>Answers</summary>

1. The cache hit rate, then tokens per request, then the model mix (did a fallback or an alias move traffic to an expensive model?).
2. The prefix cache reuses internal work, and the model still answers the real question. The semantic cache returns an old answer to a question that is only similar.
3. They are the only ones who can reduce it with better scaling and packing.

</details>

Practice 1: at 100% load, `$3 / (2,000 × 3,600 / 1,000,000) = $0.42` per million tokens. At lower `load`, the cost is `$0.42 / load`. Setting `$0.42 / load = $1.50` gives `load = 0.42 / 1.50 = 28%`. Above about 28% average load, your own GPU is cheaper (without operation costs).

## Go deeper

- [Claude prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching) and [OpenAI prompt caching](https://platform.openai.com/docs/guides/prompt-caching).
- [FinOps for AI](https://www.finops.org/wg/finops-for-ai-overview/) and [OpenCost](https://www.opencost.io/).

<!-- nav -->
← [13. AI gateways](13-ai-gateways.md) | [Contents](README.md) | [15. Access control and secrets](15-access-and-secrets.md) →
<!-- /nav -->
