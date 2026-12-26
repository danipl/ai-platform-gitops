# 13. AI gateways

<!-- nav -->
← [12. Load testing and capacity planning](12-load-testing-and-capacity.md) | [Contents](README.md) | [14. Cost: caching, GPU usage, and FinOps](14-cost-optimization.md) →
<!-- /nav -->

> **In one sentence:** an AI gateway is one front door for all models, where you control access, limits, routing, and failures in a single place.

**You will learn**

- What an AI gateway does that a normal API gateway does not.
- How to route requests between models.
- How to use rate limits, retries, and fallbacks correctly.

## Why a special gateway

![AI gateway](images/gateway.svg)

A normal API gateway knows URLs, headers, and requests per second. An AI gateway also understands the *content* of the traffic:

| Function | Normal gateway | AI gateway |
| --- | --- | --- |
| Limits | Requests | **Tokens and money** |
| Routing | By path | By **model**, cost, or difficulty |
| Response | Short | Long **streams** |
| Failure | Retry the same service | Fall back to **another model** |
| Format | Does not change it | **Translates** between provider APIs |
| Records | Status and time | Tokens, cost, model, cache hits |

Some options, as examples and not as a recommendation:

- **LiteLLM:** an open source proxy in Python. It supports more than 100 providers, virtual keys, budgets, and fallbacks. Quick to start.
- **Agent Router:** the new name of *Envoy AI Gateway*. It is built on Envoy and uses Kubernetes resources. Good for GitOps and high traffic.
- **Kong, Cloudflare, Portkey, cloud provider gateways:** commercial or managed options.

> [!NOTE]
> Envoy AI Gateway was renamed to Agent Router in 2026. The Kubernetes resources, such as `AIGatewayRoute`, and the API group kept their names. Older articles describe the same project.

## Two levels of routing

In a larger platform, routing happens two times:

1. **Level 1, global:** *which model or provider?* Here you also check identity and quota.
2. **Level 2, inside the cluster:** *which replica?* Here the cache-aware router from [chapter 7](07-prefix-caching-and-disaggregation.md) decides.

Keep these two jobs separate. They change for different reasons and need different information.

## Routing between models

| Strategy | Example | Watch out |
| --- | --- | --- |
| **Fixed alias** | `chat-default` points to model X today | Tell users before you change the model behind it |
| **By data class** | Private data only to self-hosted models | Must be enforced, not only suggested |
| **By cost** | Simple tasks to a small model | You need an eval that proves the small model is good enough |
| **Weighted** | 95% old, 5% new (canary) | Keep one conversation on one model |
| **By difficulty** | A small classifier decides | The classifier makes mistakes too. Measure it |

> [!TIP]
> Give your users **aliases** (`code-large`, `chat-small`) and not real model names. Then you can change the model without changing 50 applications. But write the real model name in the response and the logs. If not, nobody can explain why the answers changed.

## Rate limits

Use three limits together:

1. **Requests per minute** protect against loops and simple errors.
2. **Tokens per minute** protect the GPUs and your provider quota.
3. **Budget per day or month** protects the money.

Set them per user, per team, and per application. One broken agent must not stop the whole company.

A detail: before a request runs, you do not know the number of output tokens. Good gateways *reserve* an estimate (input tokens + `max_tokens`) and correct it at the end.

A common algorithm is the **token bucket**. (Here "token" means a permission, not a piece of text.) The bucket fills slowly, and each request takes some out:

```python
class TokenBucket:
    def __init__(self, capacity, refill_per_second):
        self.capacity, self.refill = capacity, refill_per_second
        self.level, self.last = capacity, 0.0

    def allow(self, cost, now):
        self.level = min(self.capacity, self.level + (now - self.last) * self.refill)
        self.last = now
        if cost > self.level:
            return False, round((cost - self.level) / self.refill, 1)  # seconds to wait
        self.level -= cost
        return True, 0

team = TokenBucket(capacity=10_000, refill_per_second=1_000)  # 60,000 tokens/min
print(team.allow(8_000, now=0))  # (True, 0)    -> 10k - 8k = 2k left
print(team.allow(5_000, now=1))  # (False, 2.0) -> +1k refill = 3k; short 2k -> wait 2 s
print(team.allow(5_000, now=3))  # (True, 0)    -> +2k refill = 5k; allowed (0 left)
```

With several gateway replicas, the counters must be shared (for example in Redis). If not, a limit of 100 with 3 replicas becomes 300.

## Retries

Providers fail often: overload, limits, short network problems. Retries help, but wrong retries make an outage worse.

![What to do for each error](images/fallback.svg)

Rules for retries:

1. **Only retry errors that can go away:** 408, 429, 500, 502, 503, 504, and connection errors. Never 400, 401, or 403.
2. **Wait longer each time** (*exponential backoff*) and add a random part (*jitter*). Without jitter, all clients come back at the same moment.
3. **Obey `Retry-After`** if the server sends it.
4. **Set a total time limit,** not only a number of tries.
5. **Retry in one place only.** If the client, the gateway, and the SDK each try 3 times, one request becomes 27.

```python
import random

def backoff(attempt, retry_after=None, base=0.5, cap=20):
    """Wait between 0 and min(cap, base * 2**attempt) seconds ('full jitter')."""
    if retry_after is not None:
        return retry_after + random.uniform(0, 1)
    # Ceiling doubles each try: 0.5, 1.0, 2.0, 4.0, 8.0 s (capped at 20 s).
    return random.uniform(0, min(cap, base * 2 ** attempt))

RETRYABLE = {408, 429, 500, 502, 503, 504}
print([round(backoff(a), 2) for a in range(5)])  # different on every run
print(400 in RETRYABLE, 503 in RETRYABLE)        # False True
```

## Fallbacks

A **fallback** uses another model when the first one is not available. It sounds easy, but models are not the same:

- Is the context window big enough?
- Does it support tools, images, or structured output?
- Is it allowed to see this data? A fallback from a self-hosted model to an external provider can be a **data protection incident**.
- Does the prompt also work well there? Run your evals on the fallback model too.

After the first token was sent, a fallback in secret is not possible. The user already saw part of the answer. Send a clear error and let the client start again.

A **circuit breaker** completes the picture. If a provider fails many times, the gateway stops calling it for, say, 30 seconds and goes directly to the fallback. Users do not wait for a timeout each time.

> [!WARNING]
> Test your fallback every month by switching off the main model on purpose. A fallback that was never tested usually does not work. Common reasons are an expired key or a quota that is too small.

## The gateway is critical

Everything goes through it, so if it fails, all AI fails. Run at least 3 replicas on different nodes. Keep it stateless. If the usage database is down, decide what happens: *allow* requests (users are happy, limits are not checked) or *block* them (safe, but an outage). Write this decision down.

## In this repository

ADR-0002 puts the gateway in its own namespace, `ai-gateway`, and only this namespace may reach `inference`. The product itself is not chosen yet. A good ADR would compare two or three options with the table at the start of this chapter.

## Practice

1. Run a gateway on your laptop, for example LiteLLM or Agent Router (`aigw run`), in front of your local model.
2. Configure a second small model as a fallback. Stop the first one. What does the client see? How long does it take?
3. Set a very low token limit. Check that the client receives `429` and a useful message.

## Check yourself

1. Why is a limit on tokens better than a limit on requests?
2. The SDK tries 3 times, the gateway tries 3 times. How many calls can reach the provider?
3. When is a fallback dangerous?

<details>
<summary>Answers</summary>

1. Cost and GPU load depend on tokens. One request can be as heavy as 1,000 small ones.
2. 3 × 3 = 9.
3. When the second model may not see the data, does not support the same functions, or gives clearly worse answers without anybody noticing.

</details>

## Go deeper

- [LiteLLM proxy](https://docs.litellm.ai/docs/simple_proxy) and [Agent Router](https://theagentrouter.ai/docs).
- [Exponential backoff and jitter](https://aws.amazon.com/blogs/architecture/exponential-backoff-and-jitter/): a classic article from AWS.

<!-- nav -->
← [12. Load testing and capacity planning](12-load-testing-and-capacity.md) | [Contents](README.md) | [14. Cost: caching, GPU usage, and FinOps](14-cost-optimization.md) →
<!-- /nav -->
