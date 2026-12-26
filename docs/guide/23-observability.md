# 23. Observability for AI

<!-- nav -->
← [22. Distributed training](22-distributed-training.md) | [Contents](README.md) | [24. Evals and CI/CD for models and prompts](24-evals-and-cicd.md) →
<!-- /nav -->

> **In one sentence:** normal monitoring tells you if the system is alive, but AI also needs to know how fast, how expensive, and how *good* the answers are.

**You will learn**

- The four questions that your monitoring must answer.
- Which metrics matter for inference servers and GPUs.
- How to trace an LLM application.

## Four questions

An LLM application can return HTTP 200 in 400 ms and still be completely wrong. So you need four views:

| Question | Signal | Chapter |
| --- | --- | --- |
| Is it **healthy**? | Errors, restarts, GPU faults | This one |
| Is it **fast**? | TTFT, ITL, queue | [4](04-prefill-decode-kv-cache.md), [5](05-batching-and-throughput.md) |
| Is it **expensive**? | Tokens, cache hits, cost per team | [14](14-cost-optimization.md) |
| Is it **good**? | Evals, user feedback | [24](24-evals-and-cicd.md) |

## Metrics for the inference server

vLLM offers Prometheus metrics at `/metrics`. Start with these:

| Metric | What it tells you |
| --- | --- |
| `vllm:time_to_first_token_seconds` | TTFT (histogram) |
| `vllm:inter_token_latency_seconds` | ITL (histogram) |
| `vllm:num_requests_waiting` / `_running` | Queue and load |
| `vllm:kv_cache_usage_perc` | KV cache fill level, 0 to 1 |
| `vllm:prefix_cache_hits` / `_queries` | Cache hit rate |
| `vllm:prompt_tokens_total`, `vllm:generation_tokens_total` | Work done |
| `vllm:request_queue_time_seconds`, `vllm:request_prefill_time_seconds` | *Where* the time goes |

Two useful Prometheus queries:

```promql
# p95 time to first token in the last 5 minutes
histogram_quantile(0.95, sum by (le) (rate(vllm:time_to_first_token_seconds_bucket[5m])))

# prefix cache hit rate
sum(rate(vllm:prefix_cache_hits_total[5m])) / sum(rate(vllm:prefix_cache_queries_total[5m]))
```

(Prometheus counters normally end with `_total` on the metrics page, even when the documentation leaves it out. Check your own `/metrics`.)

### A small diagnosis table

| You see | Probable reason | Do this |
| --- | --- | --- |
| TTFT high, queue high | Too few replicas | Scale up, limit the queue |
| TTFT high, queue empty | Long prompts, low cache hit rate | Check prompt order and routing |
| ITL high | Batch too big, or long prefills | Lower the token budget per step |
| KV cache near 100%, preemptions | Not enough memory | Fewer requests per batch, more replicas |
| GPU 100%, few tokens per second | Small batches, or a hang | Look at running requests |
| Everything normal, users complain | Quality problem | Look at traces and evals |

## Metrics for the GPU

From the DCGM exporter ([names depend on the version](14-cost-optimization.md)):

- **Used memory.** With vLLM it is always high, so use the KV cache metric to see real load.
- **Power use.** Often a better sign of real work than utilization.
- **Temperature and clock speed.** A hot GPU becomes slower without an error.
- **XID errors and memory errors.** Signs of bad hardware.

## Traces

A **trace** follows one request through all systems. Each step is a **span** with a start, an end, and attributes. For agents, traces are essential, because one question can cause 20 model calls and 15 tool calls.

![Trace of one request](images/trace.svg)

**OpenTelemetry** is the open standard for this. It has special names for AI, the *GenAI semantic conventions*:

| Attribute | Example |
| --- | --- |
| `gen_ai.operation.name` | `chat`, `execute_tool`, `invoke_agent` |
| `gen_ai.provider.name` | `anthropic`, `openai` |
| `gen_ai.request.model`, `gen_ai.response.model` | The model you asked for, and the one that answered |
| `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens` | For cost |
| `gen_ai.usage.cache_read.input_tokens` | For the cache hit rate |
| `gen_ai.response.finish_reasons` | `stop`, `length`, `tool_calls` |
| `gen_ai.prompt.name`, `gen_ai.prompt.version` | Which prompt created this answer |

> [!NOTE]
> These conventions are still marked *Development* in December 2026, and they moved to their own repository. Names can change. Put them in one shared library of your platform, so you change them in one place.

Add your own attributes too: team, application, user group, and the IDs of the RAG chunks.

The trace ID must travel through *everything*: gateway, inference server, tools, and MCP servers. MCP defines fields for this (`traceparent` in `_meta`). If one part does not pass it on, the trace is cut there.

### Prompts and answers in traces

For debugging, you want to see the text. For privacy, you do not want to store it. A practical way:

- Production: metadata always, text only for a small sample, masked, and with short storage time.
- Test environments: full text.
- Never store secrets. Mask before the data leaves the application.

Tools made for LLM traces are, for example, **Langfuse**, **Arize Phoenix**, and **LangSmith**. Many general tools (Grafana, Datadog...) understand the same OpenTelemetry data. If you send everything through an **OpenTelemetry Collector**, you can change the tool later.

## Quality signals from production

- **Direct feedback:** thumbs up or down. Honest, but only few users click.
- **Indirect feedback:** did the user ask again? Copy the answer? Did the developer keep the generated code?
- **Automatic checks** on a sample: an LLM judge gives a score ([chapter 24](24-evals-and-cicd.md)).
- **Simple counters:** share of "I did not find this", share of answers cut by the token limit, average steps per agent run.

The last group costs almost nothing and finds many problems early.

## Alerts

Wake somebody up only for things that users feel:

1. p95 TTFT over the target for 10 minutes.
2. Error rate over 2%.
3. Spending 5 times faster than normal.
4. All replicas of a model not ready.

Everything else goes to a dashboard or a ticket. Do **not** send an alert for "GPU at 100%". That is what you want.

> [!TIP]
> Use *burn rate* alerts: "at this speed, the error budget of the month will be empty in 2 days". An error budget is the number of failures that your target allows. This method reacts fast to big problems and stays quiet for small ones.

Be careful with **cardinality** in Prometheus. A label with the user ID or the prompt ID creates millions of time series and can stop your monitoring. Put such details in traces, not in metrics.

## Common mistakes

- Only averages, no percentiles.
- Metrics from the server, but not from the client. The network and the gateway also need time.
- Saving all prompts forever "for later".
- A beautiful dashboard with 60 panels that nobody understands. Start with 8.

## Practice

1. Start Prometheus and Grafana locally, and collect the metrics of your laptop server. Build 8 panels: TTFT p95, ITL p95, running, waiting, KV cache, cache hit rate, tokens per second, errors.
2. Create a load with GuideLLM and take a screenshot when the queue starts to grow. Which metric moved first?
3. Add OpenTelemetry spans to the Python agent from [chapter 18](18-tools-and-mcp.md).

## Check yourself

1. All dashboards are green, but users say the answers are bad. What is missing?
2. TTFT is high, but the queue is empty. What are two possible reasons?
3. Why is a user ID a bad Prometheus label?

<details>
<summary>Answers</summary>

1. Quality signals: evals on production samples, user feedback, and traces to see the real cases.
2. Very long prompts, or a low prefix cache hit rate (for example after a change of the prompt or the routing). Guardrails before the model can also add time.
3. Each different value creates a new time series. Thousands of users multiply memory use and cost.

</details>

## Go deeper

- [OpenTelemetry GenAI conventions](https://github.com/open-telemetry/semantic-conventions-genai).
- [vLLM production metrics](https://docs.vllm.ai/en/latest/usage/metrics.html).
- [Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/) from the Google SRE book.

<!-- nav -->
← [22. Distributed training](22-distributed-training.md) | [Contents](README.md) | [24. Evals and CI/CD for models and prompts](24-evals-and-cicd.md) →
<!-- /nav -->
