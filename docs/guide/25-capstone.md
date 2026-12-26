# 25. Capstone: put it all together

<!-- nav -->
← [24. Evals and CI/CD for models and prompts](24-evals-and-cicd.md) | [Contents](README.md) | [Glossary](glossary.md) →
<!-- /nav -->

> **In one sentence:** design, build, break, and explain a small version of the whole platform, because that is what the job is.

**You will learn**

- How all chapters connect in one architecture.
- A build plan in eight milestones, possible on a laptop.
- Failure drills, and how to talk about them in an interview.

## The reference architecture

![Reference architecture](images/reference-architecture.svg)

Follow one request with the knowledge that you have now:

1. A developer agent sends a request with a short-lived token ([15](15-access-and-secrets.md)).
2. The gateway checks identity, quota, and guardrails, and chooses a model ([13](13-ai-gateways.md), [20](20-ai-security.md)).
3. If the model is internal, the endpoint picker selects the replica with the best cache ([7](07-prefix-caching-and-disaggregation.md)).
4. vLLM adds the request to the running batch ([5](05-batching-and-throughput.md)).
5. The model may ask for a tool. The agent calls an MCP server through the gateway ([18](18-tools-and-mcp.md)).
6. The answer is streamed ([4](04-prefill-decode-kv-cache.md)).
7. Tokens, cost, and trace are saved ([14](14-cost-optimization.md), [23](23-observability.md)).
8. A sample of the answers is evaluated ([24](24-evals-and-cicd.md)).

Behind this, Argo CD brings every change from Git, and the autoscaler and Kueue manage the GPUs ([10](10-gpu-scheduling.md), [11](11-serving-and-autoscaling.md)).

## Build plan

Each milestone has a proof. Without the proof it is not finished. You need no GPU: use a small model on your laptop, or a fake server.

| # | Build | Proof that it works | Chapters |
| --- | --- | --- | --- |
| 1 | GitOps root application, namespaces, default-deny network policies | A manual change in the cluster is reverted. A Pod in another namespace cannot reach `inference` | [15](15-access-and-secrets.md) |
| 2 | One model server with OpenAI-compatible API | Streaming works, and you know TTFT and ITL | [4](04-prefill-decode-kv-cache.md), [8](08-inference-engines.md) |
| 3 | AI gateway with keys, token limits, and one fallback | Stop the model: the fallback answers. Go over the limit: `429` | [13](13-ai-gateways.md) |
| 4 | Metrics and traces | A dashboard with 8 panels, and one complete trace from client to model | [23](23-observability.md) |
| 5 | Load test and autoscaling | A graph with load, queue, and replicas | [11](11-serving-and-autoscaling.md), [12](12-load-testing-and-capacity.md) |
| 6 | RAG over the documents of this repository | Recall@5 on 20 questions, with permissions | [16](16-embeddings-and-vector-search.md), [17](17-rag-pipelines.md) |
| 7 | One MCP server with a read-only tool | The agent can read Pods and cannot delete them | [18](18-tools-and-mcp.md), [20](20-ai-security.md) |
| 8 | Evals in the pull request | A bad prompt change is blocked automatically | [24](24-evals-and-cicd.md) |

For each milestone that adds a new component, write an **ADR** first. This is a rule of this repository, and it is also the best interview preparation: you practise saying *why*.

> [!TIP]
> Do you want to try a real GPU? Rent one for two or three hours after milestone 5, with everything prepared. Set a spending limit and a reminder to delete it. This costs less than a book.

## Failure drills

Break things on purpose. For each drill, write: what did I see first, how did I find the reason, how do I prevent it?

| Drill | What you learn |
| --- | --- |
| Stop the main model during traffic | Fallback, circuit breaker, streaming errors |
| Put a timestamp at the start of the system prompt | Cache hit rate, TTFT |
| Set a liveness probe that is too short | Restart loops during model loading |
| Send one 50,000-token prompt during normal chat | Prefill disturbs other users |
| Delete the provider key in the secret store | Rotation, alerts, error messages |
| Let an agent call the same tool forever | Limits, budget alerts |
| Put a hidden instruction in a RAG document | Prompt injection, network limits |
| Deploy a worse prompt | Evals, canary, revert |

## Design exercise

A typical interview task:

> *"Design an internal AI platform for 500 developers. They use coding agents. Some repositories are confidential. The budget is limited."*

A good answer has this order:

1. **Ask questions.** How many active at the same time? Which latency? Which data may leave the company? Who operates it?
2. **Make numbers.** 500 developers → 30% active → 150 agents → one request every 15 seconds = 10 requests per second. About 20,000 tokens of input, mostly cached.
3. **Draw the simple version.** Gateway, one self-hosted model for confidential code, one external provider for the rest.
4. **Explain the main decision.** Self-hosted or external for each data class, with cost.
5. **Say what breaks first.** Probably the KV cache of the self-hosted pool, because of the long prompts. Then explain cache-aware routing.
6. **Speak about failures, security, and quality.** Fallback rules for confidential data, sandbox for agents, evals before a model change.
7. **Say what you would *not* build now.** No disaggregation, no training, no multi-cluster. And say which number would change your mind.

Point 7 separates senior candidates from others.

## After this guide

- Read one engineering blog post per week, and ask: which chapter does this belong to?
- Follow the release notes of vLLM, llm-d, Kueue, and the MCP specification. This field changes every month.
- Contribute something small to one of these projects. Documentation counts.
- Explain one chapter to a colleague. If they understand it, you do too.

## Check yourself

1. Which component is the biggest single point of failure in the picture, and what do you do about it?
2. Your company has two weeks and one engineer. Which milestones do you choose?
3. Which three numbers would you show your manager every month?

<details>
<summary>Answers</summary>

1. The gateway. Run several replicas on different nodes, keep it stateless, and decide what happens when its database is down.
2. A reasonable answer: 1, 3, and 4, with an external provider only. You get control, cost data, and safety before you operate any GPU.
3. For example: active users, cost per result (or per team), and quality score or user satisfaction. Speed targets are more interesting for the engineering team.

</details>

<!-- nav -->
← [24. Evals and CI/CD for models and prompts](24-evals-and-cicd.md) | [Contents](README.md) | [Glossary](glossary.md) →
<!-- /nav -->
