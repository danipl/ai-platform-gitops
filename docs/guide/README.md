# The AI Platform Engineering Guide

A step-by-step path from platform engineer or software developer to **AI platform engineer**. It explains how AI models run on GPUs, how to serve them to many users, and how to keep them fast, safe, and affordable.

**Prefer a book?** Read the same content as a PDF with an index and page numbers: [ai-platform-engineering-guide.pdf](ai-platform-engineering-guide.pdf).

![Learning path](images/roadmap.svg)

## Who this is for

You know the basics of Linux, containers, Kubernetes, and one programming language. You do **not** need knowledge of machine learning or advanced maths. Every new term is explained the first time, and again in the [glossary](glossary.md).

The text uses simple English on purpose, so it is easy to read for everybody.

## How to use it

Each chapter has the same structure:

1. **One sentence** with the main idea. If you remember only this, it was already worth it.
2. The **problem**, then the **solution**, with a picture and an example.
3. **Common mistakes** from real projects.
4. **Practice:** small tasks. Almost all of them work on a laptop without a GPU.
5. **Check yourself:** questions with hidden answers. Answer aloud before you open them.

The Python examples use only the standard library. Copy, run, and change them.

**A good rhythm:** two chapters per week, with one hour to read and two hours to practise each one. The full path then takes about three months. Do not skip the practice. Reading gives you words, practice gives you understanding.

## The path

### Part 1: Foundations

1. [The big picture](01-big-picture.md): what the job is, and the journey of one request
2. [How an LLM works](02-how-llms-work.md): tokens, embeddings, attention, temperature
3. [GPUs and VRAM](03-gpu-and-vram.md): will this model fit, and how fast can it be?

### Part 2: Inference

4. [Prefill, decode, and the KV cache](04-prefill-decode-kv-cache.md): TTFT, ITL, and streaming
5. [Batching and throughput](05-batching-and-throughput.md): one GPU for many users
6. [Smaller and faster models](06-quantization-and-formats.md): quantization, file formats, speculative decoding
7. [Prefix caching and disaggregation](07-prefix-caching-and-disaggregation.md): never compute the same thing twice
8. [Inference engines](08-inference-engines.md): vLLM, SGLang, TensorRT-LLM

### Part 3: The GPU platform

9. [GPUs on Kubernetes](09-gpus-on-kubernetes.md): device plugin, DRA, sharing
10. [GPU scheduling and utilization](10-gpu-scheduling.md): queues, quotas, gang scheduling
11. [Model serving and autoscaling](11-serving-and-autoscaling.md): cold starts and the right metrics
12. [Load testing and capacity planning](12-load-testing-and-capacity.md): how many GPUs do we need?

### Part 4: The gateway

13. [AI gateways](13-ai-gateways.md): routing, rate limits, retries, fallbacks
14. [Cost](14-cost-optimization.md): prompt caching, GPU usage, FinOps
15. [Access control and secrets](15-access-and-secrets.md): identity for people, services, and agents

### Part 5: Knowledge

16. [Embeddings and vector search](16-embeddings-and-vector-search.md): search by meaning
17. [RAG pipelines](17-rag-pipelines.md): chunking, hybrid search, reranking, evaluation

### Part 6: Agents

18. [Tool calling and MCP](18-tools-and-mcp.md): how models use tools
19. [Agents, long tasks, and memory](19-agents-and-workflows.md): workflows that survive a crash
20. [Guardrails and prompt injection](20-ai-security.md): stay safe when the model is fooled

### Part 7: Training

21. [Fine-tuning with LoRA and QLoRA](21-fine-tuning.md): and when not to do it
22. [Distributed training](22-distributed-training.md): DDP, FSDP, NCCL, checkpoints

### Part 8: Operations

23. [Observability for AI](23-observability.md): metrics, traces, quality
24. [Evals and CI/CD](24-evals-and-cicd.md): tests for prompts and models
25. [Capstone](25-capstone.md): build, break, and explain the complete platform

### Reference

- [Glossary](glossary.md): short definitions
- [Interview questions](interview-questions.md): 20 core concepts plus system design
- [Topic map](topic-map.md): find any topic quickly

## Shortcuts

You do not have time for everything? Choose a path:

| Your goal | Read |
| --- | --- |
| Operate self-hosted models | 1 to 5, 7 to 12, 23 |
| Build the AI gateway of a company | 1, 2, 13 to 15, 18, 20, 23 |
| Build RAG and agents | 1, 2, 13, 16 to 20, 23, 24 |
| Interview next week | The first sentence of each chapter, then the [interview questions](interview-questions.md) |

## About the facts in this guide

- **Checked in December 2026.** AI tools change quickly. Notes marked *Note* tell you where things changed recently. For version numbers and flags, always trust the official documentation.
- **Numbers are for learning.** Prices and speeds are examples unless a source is named. Measure your own system.
- **Tool names are not decisions.** This repository chooses its tools only with [Architecture Decision Records](../adr/README.md).

Did you find an error? Please open an issue or a pull request.

## Build the PDF

The PDF is made from these Markdown files. You need [uv](https://docs.astral.sh/uv/) and Google Chrome:

```bash
uv run scripts/guide/diagrams.py
```

```bash
uv run scripts/guide/build.py
```

The first command draws the images. The second one updates the navigation links, checks all internal links, and creates the PDF. Add `--check` to only check.
