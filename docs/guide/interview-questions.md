# Interview questions

<!-- nav -->
← [Glossary](glossary.md) | [Contents](README.md) | [Topic map](topic-map.md) →
<!-- /nav -->

A definition is not enough in a good interview. For each concept, prepare four things: **how it works, when to use it, where it fails, and how to improve it**.

## How to practise

1. Cover the text. Explain the concept aloud in 60 seconds.
2. Compare. Did you say a *trade-off* and a *number*?
3. Add one sentence about something that **you built or measured**. This is what people remember.

A strong answer has this form: *"It solves problem X by doing Y. The price is Z. I would use it when A, and not when B. I would check it with metric C."*

## 20 core concepts

### LLM fundamentals

**1. Tokens and context window.** Text is cut into tokens, the unit of price, speed, and memory. The window limits prompt plus answer.

- *Where it fails:* long contexts cost more and important facts get lost.
- *Improve:* send less, summarize, search.
- *Read:* [Chapter 2](02-how-llms-work.md)

**2. Embeddings.** A list of numbers that describes meaning. Near vectors mean similar texts.

- *Where it fails:* exact codes and names, and new model versions that are not compatible.
- *Improve:* hybrid search, save the model version.
- *Read:* [Chapter 16](16-embeddings-and-vector-search.md)

**3. Self-attention.** Each token compares its Query with the Keys of earlier tokens and mixes their Values.

- *Where it fails:* the work grows quickly with long prompts, and the K and V vectors fill the VRAM.
- *Improve:* KV cache, grouped-query attention.
- *Read:* [Chapter 2](02-how-llms-work.md)

**4. Temperature and top-p.** They control how the next token is chosen from the probabilities.

- *Where it fails:* temperature 0 is not a guarantee for identical answers.
- *Improve:* low values for data and tools, structured output for formats.
- *Read:* [Chapter 2](02-how-llms-work.md)

### Retrieval and knowledge

**5. RAG.** Search for the right text and give it to the model with the question. Best for private and changing facts.

- *Where it fails:* wrong chunks, old data, missing permissions.
- *Improve:* measure search and answer separately.
- *Read:* [Chapter 17](17-rag-pipelines.md)

**6. Chunking.** Cut documents into pieces that can be found.

- *Where it fails:* too small loses context, too big hides the answer.
- *Improve:* cut at headings, add the title to each chunk.
- *Read:* [Chapter 17](17-rag-pipelines.md)

**7. Vector indexes.** They avoid comparing with every vector. HNSW is fast and needs RAM. IVF needs less RAM and more tuning.

- *Where it fails:* recall is below 100%, and strict filters are difficult.
- *Improve:* compare with exact search, tune `ef_search` or `probes`.
- *Read:* [Chapter 16](16-embeddings-and-vector-search.md)

**8. Hybrid search and reranking.** Keywords find exact words, vectors find meaning. A reranker sorts the best 50 results again.

- *Where it fails:* reranking adds time.
- *Improve:* rerank fewer candidates, use a small model.
- *Read:* [Chapter 17](17-rag-pipelines.md)

### Fine-tuning and inference

**9. Prompting, RAG, or fine-tuning.** Prompting for instructions, RAG for facts, fine-tuning for behaviour.

- *Typical trap:* "fine-tune the model with our documents".
- *Read:* [Chapter 21](21-fine-tuning.md)

**10. LoRA and QLoRA.** Train two small matrices, about 1% of the numbers. QLoRA stores the base model in 4 bits.

- *Where it fails:* bad data, and adapters work only with one base model.
- *Platform advantage:* many adapters on one GPU.
- *Read:* [Chapter 21](21-fine-tuning.md)

**11. KV cache.** Saves K and V of earlier tokens, so each step computes only one new token.

- *Where it fails:* it fills the VRAM. For Llama 3.1 8B: 128 KiB per token.
- *Improve:* shorter context, 8-bit cache, prefix caching, offloading.
- *Read:* [Chapter 4](04-prefill-decode-kv-cache.md)

**12. Quantization.** Fewer bits per number: less memory and faster decode.

- *Where it fails:* quality of long or difficult tasks, mostly at 4 bits.
- *Improve:* start with FP8 and run your own evals.
- *Read:* [Chapter 6](06-quantization-and-formats.md)

### Agents and tools

**13. ReAct loop.** Think, act, observe, repeat.

- *Where it fails:* endless loops, and errors that add up: 95% per step is only 60% after 10 steps.
- *Improve:* limits, better tools, fewer steps.
- *Read:* [Chapter 18](18-tools-and-mcp.md)

**14. Tool calling.** The model writes a structured request. Your code checks it and runs it.

- *Where it fails:* too many or unclear tools, unchecked arguments.
- *Improve:* few clear tools and helpful errors.
- *Read:* [Chapter 18](18-tools-and-mcp.md)

**15. MCP.** One standard between AI applications and tools. Since version 2026-07-28 it has no sessions, so scaling is simple.

- *Where it fails:* unknown servers are a supply chain risk.
- *Improve:* catalog, gateway, pinned versions.
- *Read:* [Chapter 18](18-tools-and-mcp.md)

**16. Multi-agent systems.** Several agents share the work. Good for independent parts and clean contexts.

- *Where it fails:* cost, conflicts, difficult debugging.
- *Improve:* first try one agent with better tools.
- *Read:* [Chapter 19](19-agents-and-workflows.md)

### Evaluation, safety, and operations

**17. RAG evaluation.** Recall@k for the search, faithfulness and correctness for the answer.

- *Typical trap:* only one total score, so nobody knows which part is bad.
- *Read:* [Chapter 17](17-rag-pipelines.md)

**18. Prompt injection.** The model cannot separate instructions from data. There is no complete fix.

- *Improve:* never combine untrusted text, private data, and a way out. Few permissions, sandbox, approval.
- *Read:* [Chapter 20](20-ai-security.md)

**19. LLM tracing.** One trace for each request, with a span for each model call, search, and tool.

- *Where it fails:* a lost trace ID, and private text in the storage.
- *Improve:* OpenTelemetry, masking.
- *Read:* [Chapter 23](23-observability.md)

**20. Cost and latency.** First measure. Then cache, send less, use a smaller model, and keep the GPUs busy.

- *Typical trap:* comparing API prices with a GPU at 100% load.
- *Read:* [Chapter 14](14-cost-optimization.md)

## Questions for platform engineers

Try to answer before you follow the link.

1. Round robin works for every other service. Why not here? → [7](07-prefix-caching-and-disaggregation.md)
2. Which metric do you use to autoscale vLLM, and why not GPU utilization? → [11](11-serving-and-autoscaling.md)
3. Can we run a 70B model on one 80 GB GPU? → [3](03-gpu-and-vram.md)
4. TTFT doubled after yesterday's release. Traffic is the same. What do you check? → [23](23-observability.md)
5. When would you separate prefill and decode? → [7](07-prefix-caching-and-disaggregation.md)
6. A provider is down. Describe what your gateway does in the first 60 seconds. → [13](13-ai-gateways.md)
7. Two teams fight for 32 GPUs. What do you propose? → [10](10-gpu-scheduling.md)
8. How do you roll out a new model without risk? → [11](11-serving-and-autoscaling.md), [24](24-evals-and-cicd.md)
9. A training job on 64 GPUs hangs, without an error. What now? → [22](22-distributed-training.md)
10. An agent needs access to production logs. How do you make this safe? → [15](15-access-and-secrets.md), [20](20-ai-security.md)
11. Self-host or API? Convince me with numbers. → [14](14-cost-optimization.md)
12. How many GPUs do we need for 200 developers? → [12](12-load-testing-and-capacity.md)

<details>
<summary>Short answers</summary>

1. Each replica has its own prefix cache. Round robin sends a chat to a replica without its cache.
2. Waiting and running requests, plus KV cache usage. GPU utilization is 100% even with one user.
3. In FP8 the weights fit (71 GB), but only about 16,000 tokens of KV cache remain. That is about 4 users. In INT4 it is realistic, if the evals are good.
4. Cache hit rate first (did the prompt start change?), then prompt length, queue, engine version, and new guardrails.
5. Long prompts, strict ITL, many GPUs, fast network. Before that: chunked prefill and cache-aware routing.
6. Retry with backoff, open the circuit breaker, use a fallback that may see the data, inform clients, send an alert.
7. Guaranteed quota for each team, borrowing of free GPUs, and preemption for jobs with checkpoints.
8. Offline evals, shadow traffic, canary with quality signals, fast revert.
9. Find the slow or dead worker: XID errors, NCCL debug output, step time per worker. Restart from the checkpoint.
10. A read-only tool with masking, the identity of the user, no way to the internet, and an audit log.
11. Tokens per month × API price, against GPU hours / real load + operation cost. Below about 25 to 30% load the API usually wins.
12. State your assumptions: 30% active, one request every 15 seconds, so 4 requests per second. Divide by the measured capacity per replica, add 30% and one spare.

</details>

## Questions to ask the company

Good questions also show knowledge:

- "Who pays for idle GPUs here?"
- "How do you know that a model change made things better?"
- "What happened in your last AI incident?"
- "Which data may not leave the company, and who enforces it?"

<!-- nav -->
← [Glossary](glossary.md) | [Contents](README.md) | [Topic map](topic-map.md) →
<!-- /nav -->
