# 8. Inference engines

<!-- nav -->
← [7. Prefix caching and disaggregation](07-prefix-caching-and-disaggregation.md) | [Contents](README.md) | [9. GPUs on Kubernetes](09-gpus-on-kubernetes.md) →
<!-- /nav -->

> **In one sentence:** an inference engine is the server that loads a model and runs all the tricks from the last chapters for you; vLLM is the usual first choice.

**You will learn**

- What an engine does.
- How vLLM, SGLang, and TensorRT-LLM differ.
- How to choose one, and how to start it well.

## What the engine does

You *could* run a model with a few lines of Python. It would work for one user. An engine adds what production needs:

- Continuous batching and paged KV cache ([chapter 5](05-batching-and-throughput.md)).
- Prefix caching ([chapter 7](07-prefix-caching-and-disaggregation.md)).
- Quantization and speculative decoding ([chapter 6](06-quantization-and-formats.md)).
- Work over several GPUs ([chapter 3](03-gpu-and-vram.md)).
- An HTTP API, streaming, metrics, and health checks.

Most engines offer an **OpenAI-compatible API**. This means the same paths and JSON format as the OpenAI API, for example `POST /v1/chat/completions`. It became a common standard, so you can change the engine without changing the clients.

## The main engines

| Engine | Strong points | Weak points | Choose it when |
| --- | --- | --- | --- |
| **vLLM** | Largest community, supports many models and types of hardware, new models arrive fast | Not always the fastest for every case | You need a safe default |
| **SGLang** | Very good with shared prefixes, structured output, and complex agent traffic. Strong at large scale | Smaller community than vLLM | Agents, much JSON, many shared prefixes |
| **TensorRT-LLM** | Very high speed on NVIDIA GPUs | Only NVIDIA, more work to tune | You run a few models at large scale on NVIDIA |
| **llama.cpp / Ollama** | Simple, runs on CPU and Mac, GGUF files | Not made for many users | Laptop, edge, demos |

![How to choose an engine](images/engine-choice.svg)

> [!NOTE]
> Two changes that make many older articles wrong:
>
> - **TensorRT-LLM** no longer needs the slow "compile the model first" step. PyTorch became its default backend in version 1.0, and version 1.3 removed the old TensorRT backend completely.
> - **Hugging Face TGI** (Text Generation Inference) is in maintenance mode. Its own documentation recommends vLLM or SGLang for new projects.

Speed comparisons between engines get old in a few weeks. Do not choose with a benchmark from a blog. Choose two candidates and test them with **your** model, prompts, and latency target ([chapter 12](12-load-testing-and-capacity.md)).

Often, other questions matter more than 10% speed: Does it support our model today? Are the metrics good? Can we get help? Do we know how to operate it?

## Starting vLLM

One command starts a server:

```bash
vllm serve Qwen/Qwen3-0.6B --port 8000 --max-model-len 4096
```

Then call it like any OpenAI-compatible API:

```bash
curl -s http://localhost:8000/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model": "Qwen/Qwen3-0.6B",
       "messages": [{"role": "user", "content": "What is a Pod?"}],
       "max_tokens": 100}'
```

Useful addresses for a platform engineer:

| Path | Use |
| --- | --- |
| `/health` | Health probe |
| `/metrics` | Prometheus metrics with the prefix `vllm:` |
| `/v1/models` | Which models and LoRA adapters are loaded |

### A production checklist

1. **Pin versions:** the container image and the model commit.
2. **Load the model from your own storage,** not from the internet.
3. **Set `--max-model-len`** to what your users need.
4. **Use a startup probe** with a long limit. Loading can take minutes, and a normal liveness probe would kill the Pod in a loop.
5. **Give enough shared memory.** With several GPUs, the processes talk over `/dev/shm`. The default of 64 MB is too small. Mount an `emptyDir` with `medium: Memory`.
6. **Do not expose it directly.** The engine has no real user management. Put the gateway in front, and block other traffic with a NetworkPolicy.
7. **Collect the metrics** from the first day.

Example for points 4 and 5 (only the important fields):

```yaml
startupProbe:
  httpGet: { path: /health, port: 8000 }
  periodSeconds: 10
  failureThreshold: 90      # up to 15 minutes to load
volumeMounts:
  - { name: shm, mountPath: /dev/shm }
volumes:
  - name: shm
    emptyDir: { medium: Memory, sizeLimit: 8Gi }
```

## Structured output

Programs need exact formats, for example JSON with certain fields. Asking politely in the prompt works most of the time, but not always.

**Structured output** (also *guided decoding*) solves this in the engine. Before each token is chosen, the engine removes all tokens that would break the format. The result always has the correct *form*. The *content* can still be wrong, so you must still check the values.

One detail: if the answer reaches the token limit, the JSON is cut in the middle. Check the `finish_reason` field.

## Self-host or use a provider?

| | Self-hosted model | External provider |
| --- | --- | --- |
| Cost model | Pay for GPU hours, also when idle | Pay per token |
| Best with | Stable, high traffic | Low or irregular traffic |
| Data | Stays inside | Leaves the company (contracts matter) |
| Quality | Open models, very good for many tasks | Often the strongest models |
| Work | You operate everything | Almost none |

Most companies use both. That is why the gateway in [chapter 13](13-ai-gateways.md) is so important.

## In this repository

ADR-0002 names vLLM as the planned shared serving pool. The inference namespace must accept traffic **only** from the gateway. If not, users could go around authentication and quotas.

## Practice

1. Start a small model with `vllm-metal` (Mac) or vLLM (Linux with a GPU).
2. Open `/metrics`. Find the number of running requests and the KV cache usage. Send some requests and look again.
3. Ask for JSON two times: once only with a prompt, once with structured output. Try 20 times each. How often is the JSON valid?

## Check yourself

1. Why is an OpenAI-compatible API useful, even if you never use OpenAI?
2. Your vLLM Pod restarts every 60 seconds and never becomes ready. What do you suspect?
3. Which two reasons speak for an external provider, and which two for self-hosting?

<details>
<summary>Answers</summary>

1. It is a common format. Clients, gateways, and tools work with every engine, so you can change the engine easily.
2. The liveness probe kills the Pod while the model is still loading. Add a startup probe with a long limit. Also check for out-of-memory errors.
3. Provider: strongest models, no operations, good for irregular traffic. Self-hosting: data stays inside, lower cost with stable high traffic, full control.

</details>

## Go deeper

- [vLLM documentation](https://docs.vllm.ai/), [SGLang documentation](https://docs.sglang.io/), [TensorRT-LLM documentation](https://nvidia.github.io/TensorRT-LLM/).
- [TGI documentation](https://huggingface.co/docs/text-generation-inference/index) with the maintenance note.

<!-- nav -->
← [7. Prefix caching and disaggregation](07-prefix-caching-and-disaggregation.md) | [Contents](README.md) | [9. GPUs on Kubernetes](09-gpus-on-kubernetes.md) →
<!-- /nav -->
