# Glossary

<!-- nav -->
← [25. Capstone: put it all together](25-capstone.md) | [Contents](README.md) | [Interview questions](interview-questions.md) →
<!-- /nav -->

Short definitions in simple words. The number shows the chapter with the full explanation.

| Term | Meaning | Ch. |
| --- | --- | --- |
| **A2A** | Open protocol for communication between agents | [18](18-tools-and-mcp.md) |
| **Adapter** | Small file with the trained numbers of LoRA. Works together with a base model | [21](21-fine-tuning.md) |
| **Agent** | A model that uses tools in a loop until a goal is reached | [18](18-tools-and-mcp.md) |
| **All-reduce** | Every GPU gives its values and receives the sum of all | [22](22-distributed-training.md) |
| **ANN** | Approximate nearest neighbour: fast search that finds *almost* the best results | [16](16-embeddings-and-vector-search.md) |
| **Attention** | The part of a model that decides which earlier tokens matter for the current one | [2](02-how-llms-work.md) |
| **BM25** | A classic method to rank documents by keywords | [17](17-rag-pipelines.md) |
| **Canary** | Give a new version a small part of the traffic first | [11](11-serving-and-autoscaling.md) |
| **Checkpoint** | Saved state of a training job | [22](22-distributed-training.md) |
| **Chunk** | A piece of a document, used for search | [17](17-rag-pipelines.md) |
| **Circuit breaker** | Stops calling a broken service for some time | [13](13-ai-gateways.md) |
| **Cold start** | Time until a new replica can answer | [11](11-serving-and-autoscaling.md) |
| **Context window** | Maximum number of tokens in one request, including the answer | [2](02-how-llms-work.md) |
| **Continuous batching** | New requests enter the batch as soon as others finish | [5](05-batching-and-throughput.md) |
| **DDP** | Training with a full model copy on each GPU | [22](22-distributed-training.md) |
| **Decode** | The phase that writes the answer, token by token | [4](04-prefill-decode-kv-cache.md) |
| **Device plugin** | Shows GPUs to Kubernetes as a number | [9](09-gpus-on-kubernetes.md) |
| **Disaggregation** | Prefill and decode on different GPUs | [7](07-prefix-caching-and-disaggregation.md) |
| **DRA** | Dynamic Resource Allocation: the newer way in Kubernetes to ask for devices by properties | [9](09-gpus-on-kubernetes.md) |
| **Durable execution** | Every step is saved, so work continues after a crash | [19](19-agents-and-workflows.md) |
| **Embedding** | A list of numbers that describes meaning | [2](02-how-llms-work.md), [16](16-embeddings-and-vector-search.md) |
| **Eval** | A test with many examples that gives a score | [24](24-evals-and-cicd.md) |
| **Faithfulness** | Is every statement of an answer supported by the sources? | [17](17-rag-pipelines.md) |
| **Fine-tuning** | More training of an existing model for a special behaviour | [21](21-fine-tuning.md) |
| **FSDP** | Training with the model split over the GPUs | [22](22-distributed-training.md) |
| **Gang scheduling** | Start all Pods of a job together, or none | [10](10-gpu-scheduling.md) |
| **GGUF** | Model file format for llama.cpp and Ollama | [6](06-quantization-and-formats.md) |
| **Goodput** | Work that meets the target (serving), or useful time (training) | [5](05-batching-and-throughput.md), [22](22-distributed-training.md) |
| **Gradient** | Says how each weight should change during training | [21](21-fine-tuning.md) |
| **Guardrail** | A check before or after the model | [20](20-ai-security.md) |
| **Hallucination** | A wrong statement that sounds right | [2](02-how-llms-work.md) |
| **HNSW** | Vector index that works like a graph of neighbours | [16](16-embeddings-and-vector-search.md) |
| **Hybrid search** | Vector search and keyword search together | [17](17-rag-pipelines.md) |
| **Idempotency key** | Unique ID that prevents doing an action twice | [19](19-agents-and-workflows.md) |
| **Inference** | Using a trained model to get an answer | [1](01-big-picture.md) |
| **InferencePool** | Kubernetes resource for a group of model Pods | [7](07-prefix-caching-and-disaggregation.md) |
| **InfiniBand** | Very fast network between servers | [22](22-distributed-training.md) |
| **ITL / TPOT** | Time between tokens / average time per output token | [4](04-prefill-decode-kv-cache.md) |
| **IVF** | Vector index that sorts vectors into groups | [16](16-embeddings-and-vector-search.md) |
| **Jailbreak** | Tricking a model into breaking its safety rules | [20](20-ai-security.md) |
| **KV cache** | Saved Key and Value vectors of earlier tokens | [4](04-prefill-decode-kv-cache.md) |
| **LLM** | Large language model | [2](02-how-llms-work.md) |
| **LoRA** | Trains two small matrices instead of the full model | [21](21-fine-tuning.md) |
| **MCP** | Model Context Protocol: standard to connect tools and data to AI applications | [18](18-tools-and-mcp.md) |
| **MIG** | Cuts one NVIDIA GPU into separate hardware parts | [9](09-gpus-on-kubernetes.md) |
| **MoE** | Mixture of experts: each token uses only a part of the weights | [3](03-gpu-and-vram.md) |
| **NCCL** | NVIDIA library for communication between GPUs | [22](22-distributed-training.md) |
| **NVLink** | Fast link between GPUs in one server | [3](03-gpu-and-vram.md) |
| **ONNX** | Model format that includes the calculation graph | [6](06-quantization-and-formats.md) |
| **PagedAttention** | Stores the KV cache in small blocks to waste less memory | [5](05-batching-and-throughput.md) |
| **Parameters / weights** | The numbers inside a model | [3](03-gpu-and-vram.md) |
| **Preemption** | A running request or job is stopped to make space | [5](05-batching-and-throughput.md), [10](10-gpu-scheduling.md) |
| **Prefill** | The phase that reads the prompt | [4](04-prefill-decode-kv-cache.md) |
| **Prefix caching / prompt caching** | Reuses the work for an identical start of a prompt | [7](07-prefix-caching-and-disaggregation.md), [14](14-cost-optimization.md) |
| **Prompt injection** | Text that makes the model follow an attacker | [20](20-ai-security.md) |
| **QLoRA** | LoRA with the base model stored in 4 bits | [21](21-fine-tuning.md) |
| **Quantization** | Stores numbers with fewer bits | [6](06-quantization-and-formats.md) |
| **RAG** | Finds documents and gives them to the model with the question | [17](17-rag-pipelines.md) |
| **RDMA** | Network card reads the memory of another machine directly | [22](22-distributed-training.md) |
| **ReAct** | Think, act, observe, repeat | [18](18-tools-and-mcp.md) |
| **Reasoning tokens** | Hidden thinking tokens a model generates before the visible answer; billed as output | [4](04-prefill-decode-kv-cache.md), [14](14-cost-optimization.md) |
| **Recall@k** | How many of the right results are in the first *k* | [17](17-rag-pipelines.md) |
| **Reranker** | Small model that sorts search results more exactly | [17](17-rag-pipelines.md) |
| **safetensors** | Safe standard format for model weights | [6](06-quantization-and-formats.md) |
| **Sandbox** | Closed environment for code that you do not trust | [19](19-agents-and-workflows.md) |
| **SLO** | Service level objective: a promise with a number | [12](12-load-testing-and-capacity.md) |
| **Speculative decoding** | A small model guesses tokens, the big one checks them | [6](06-quantization-and-formats.md) |
| **SSE** | Server-Sent Events: HTTP method for streaming | [4](04-prefill-decode-kv-cache.md) |
| **Structured output** | The engine allows only tokens that fit the format | [8](08-inference-engines.md) |
| **Temperature / top-p** | Settings that control how the next token is chosen | [2](02-how-llms-work.md) |
| **Token** | A small piece of text; the unit of price, speed, and memory | [2](02-how-llms-work.md) |
| **Trace / span** | The path of one request / one step in it | [23](23-observability.md) |
| **TTFT** | Time to first token | [4](04-prefill-decode-kv-cache.md) |
| **Vector database** | Database that finds similar vectors | [16](16-embeddings-and-vector-search.md) |
| **VRAM** | Memory of the GPU | [3](03-gpu-and-vram.md) |
| **Workload identity** | Identity of a program without a password | [15](15-access-and-secrets.md) |
| **ZeRO** | DeepSpeed method that splits training data over GPUs | [22](22-distributed-training.md) |

<!-- nav -->
← [25. Capstone: put it all together](25-capstone.md) | [Contents](README.md) | [Interview questions](interview-questions.md) →
<!-- /nav -->
