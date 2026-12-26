# Topic map

<!-- nav -->
← [Interview questions](interview-questions.md) | [Contents](README.md)
<!-- /nav -->

Use this page to find a topic quickly, or as a checklist of the skills for an AI platform role.

## Skills for an AI infrastructure role

| Topic | Chapter |
| --- | --- |
| GPU and VRAM fundamentals | [3](03-gpu-and-vram.md) |
| Quantization | [6](06-quantization-and-formats.md) |
| Batching, continuous batching, token throughput | [5](05-batching-and-throughput.md) |
| vLLM, SGLang, and TensorRT-LLM | [8](08-inference-engines.md) |
| KV caching | [4](04-prefill-decode-kv-cache.md) |
| Prefix caching | [7](07-prefix-caching-and-disaggregation.md) |
| Speculative decoding | [6](06-quantization-and-formats.md) |
| Splitting prefill and decode across GPUs | [7](07-prefix-caching-and-disaggregation.md) |
| Streaming responses and time to first token | [4](04-prefill-decode-kv-cache.md) |
| Model formats: safetensors, ONNX, GGUF | [6](06-quantization-and-formats.md) |
| Model serving and autoscaling | [11](11-serving-and-autoscaling.md) |
| Kubernetes for GPU workloads | [9](09-gpus-on-kubernetes.md) |
| GPU scheduling and cluster utilization | [10](10-gpu-scheduling.md) |
| Load testing inference endpoints | [12](12-load-testing-and-capacity.md) |
| AI gateways and routing between models | [13](13-ai-gateways.md) |
| Retries, rate limits, and fallbacks | [13](13-ai-gateways.md) |
| Prompt caching and inference cost | [14](14-cost-optimization.md) |
| Tracking GPU usage, memory, and cost | [14](14-cost-optimization.md), [23](23-observability.md) |
| Access control and secrets | [15](15-access-and-secrets.md) |
| Vector databases | [16](16-embeddings-and-vector-search.md) |
| Retrieval pipelines | [17](17-rag-pipelines.md) |
| RAG evaluation and reranking | [17](17-rag-pipelines.md) |
| Data pipelines for retrieval and for training | [17](17-rag-pipelines.md), [21](21-fine-tuning.md) |
| MCP servers and tool-calling infrastructure | [18](18-tools-and-mcp.md) |
| Agent workflows and long-running tasks | [19](19-agents-and-workflows.md) |
| Context management and memory for agents | [19](19-agents-and-workflows.md) |
| Guardrails and prompt injection | [20](20-ai-security.md) |
| Fine-tuning with LoRA and QLoRA | [21](21-fine-tuning.md) |
| Distributed training: DDP, FSDP, DeepSpeed | [22](22-distributed-training.md) |
| Multi-node training and GPU networking: NCCL, InfiniBand | [22](22-distributed-training.md) |
| Checkpoints and recovery | [22](22-distributed-training.md) |
| Observability for LLM applications | [23](23-observability.md) |
| LLM evals and regression testing | [24](24-evals-and-cicd.md) |
| CI/CD for models and prompts | [24](24-evals-and-cicd.md) |

## Concepts for an AI engineer interview

| Topic | Chapter |
| --- | --- |
| Tokens, context windows, embeddings, self-attention, temperature, top-p | [2](02-how-llms-work.md) |
| RAG, chunking, hybrid search, reranking, RAG evaluation | [17](17-rag-pipelines.md) |
| Vector indexes | [16](16-embeddings-and-vector-search.md) |
| Prompting, RAG, or fine-tuning; LoRA and QLoRA | [21](21-fine-tuning.md) |
| KV cache | [4](04-prefill-decode-kv-cache.md) |
| Quantization | [6](06-quantization-and-formats.md) |
| ReAct loop, tool calling, MCP | [18](18-tools-and-mcp.md) |
| Multi-agent systems | [19](19-agents-and-workflows.md) |
| Prompt injection | [20](20-ai-security.md) |
| LLM tracing | [23](23-observability.md) |
| Cost and latency | [14](14-cost-optimization.md), [4](04-prefill-decode-kv-cache.md) |

## Important topics that lists often forget

| Topic | Chapter | Why it matters |
| --- | --- | --- |
| Cache-aware routing | [7](07-prefix-caching-and-disaggregation.md) | More replicas can make latency worse without it |
| Cold starts | [11](11-serving-and-autoscaling.md) | Autoscaling is useless if a replica needs 10 minutes |
| Structured output | [8](08-inference-engines.md) | Programs need valid JSON every time |
| Sandboxes for agents | [19](19-agents-and-workflows.md) | Agents run code that nobody has reviewed |
| Permissions in search | [15](15-access-and-secrets.md) | The most common data leak in company chatbots |
| Statistics for evals | [24](24-evals-and-cicd.md) | Small test sets give random "improvements" |
| Fragmentation of GPUs | [10](10-gpu-scheduling.md) | Free GPUs that no job can use |
| Model supply chain | [6](06-quantization-and-formats.md) | A model file can contain code |
| Reasoning models and thinking budgets | [4](04-prefill-decode-kv-cache.md), [14](14-cost-optimization.md) | Hidden thinking tokens stretch latency, KV cache, and output bills |

<!-- nav -->
← [Interview questions](interview-questions.md) | [Contents](README.md)
<!-- /nav -->
