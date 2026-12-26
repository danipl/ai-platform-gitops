# 6. Smaller and faster models

<!-- nav -->
← [5. Batching and throughput](05-batching-and-throughput.md) | [Contents](README.md) | [7. Prefix caching and disaggregation](07-prefix-caching-and-disaggregation.md) →
<!-- /nav -->

> **In one sentence:** quantization makes a model smaller, speculative decoding makes it write faster, and the file format decides where you can run it.

**You will learn**

- What quantization is, and what it can break.
- The difference between safetensors, GGUF, and ONNX.
- How speculative decoding gives speed without losing quality.

## Quantization

Each weight is a number. Normally it uses 16 bits. **Quantization** stores it with fewer bits, for example 8 or 4.

![Quantization sizes](images/quantization.svg)

Compare it with a photo. A JPEG file is much smaller than the original, and usually you see no difference. But if you compress too much, details disappear.

Smaller weights help in three ways:

1. The model fits on fewer or cheaper GPUs.
2. More VRAM is free for the KV cache, so more users fit.
3. The GPU reads fewer bytes per token, so decode is faster.

### Which precision?

| Precision | Size | Quality risk | When to use it |
| --- | --- | --- | --- |
| BF16 / FP16 | 100% | None (reference) | You have enough VRAM, or you need a baseline |
| FP8 / INT8 | 50% | Usually very small | Good default for production on modern GPUs |
| INT4 (AWQ, GPTQ) | 25% | Small to medium | Memory is the problem, and your evals pass |
| Below 4 bits | <25% | High | Experiments and small devices |

You will see many method names. This is enough to follow a discussion:

- **GPTQ, AWQ:** two popular methods to make 4-bit weights. They use example texts to find which weights are sensitive.
- **SmoothQuant:** a method for INT8 weights *and* activations. Activations are the numbers that flow through the model.
- **KV cache quantization:** stores the cache with 8 bits instead of 16. The same VRAM then holds two times more tokens.

> [!WARNING]
> A general benchmark can stay the same while *your* task gets worse. Long contexts, tool calls, maths, and less common languages often suffer first. Always run your own evaluation ([chapter 24](24-evals-and-cicd.md)) before and after quantization.

## Model file formats

A model file contains weights and some description. Three formats cover most of the work:

| Format | Used by | Strong points | Limits |
| --- | --- | --- | --- |
| **safetensors** | vLLM, SGLang, TensorRT-LLM, Hugging Face | Safe, fast to load, the standard for GPU servers | Only weights. The code that runs the model comes from the engine |
| **GGUF** | llama.cpp, Ollama, LM Studio | One file with everything, many quantization levels, works on CPU and Mac | Not the first choice for big GPU servers |
| **ONNX** | ONNX Runtime | Contains the calculation graph, runs on many types of hardware, good for small models | Large LLMs are usually faster in special engines |

**Rule:** GPU server → safetensors. Laptop or edge → GGUF. Small models (embeddings, rerankers, classifiers) in many environments → ONNX.

> [!CAUTION]
> Avoid old `.bin`, `.pt`, or `.pkl` files from unknown sources. They use Python *pickle*, and loading a pickle file can run any code on your server. Safetensors was created to remove this risk: it can only contain data. Also be careful with the option `--trust-remote-code`, because it runs Python code from the model repository.

### Treat a model like a container image

You already know good habits for images. Use the same for models:

1. Pin an exact version (the commit hash, not `main`).
2. Copy the model to your own storage. Do not download from the internet when a Pod starts.
3. Check the hash and scan the files.
4. Record the license and where the model came from.
5. Give each version a name that never changes, such as `llama-3.1-8b-fp8@3f2a91c`.

## Speculative decoding

Decode is slow because each token needs one full read of the weights. **Speculative decoding** tries to get several tokens from one read.

![Speculative decoding](images/speculative.svg)

1. A small, fast **draft model** guesses the next tokens, for example four.
2. The big **target model** checks all four in *one* step. Checking many tokens together is cheap, because it works like a small prefill.
3. All tokens before the first wrong guess are accepted. The big model also gives one correct token itself.

The mathematical rule for accepting tokens guarantees that the result follows the same probabilities as the big model alone. **You gain speed, not lower quality.**

How much speed? It depends on how often each guessed token is accepted (`acceptance`). You always get **1** token (the big model's own token). You get a 2nd token if the 1st guess is right (chance `a`), a 3rd if the first two guesses are right (`a²`), and so on up to `draft_tokens` guesses (`a^k`). Adding `1 + a + a² + ... + a^k` simplifies to `(1 − a^(k+1)) / (1 − a)`:

```python
def tokens_per_step(acceptance, draft_tokens):
    """Average number of tokens produced by one step of the big model."""
    if acceptance == 1.0:
        return draft_tokens + 1
    return (1 - acceptance ** (draft_tokens + 1)) / (1 - acceptance)

for acceptance in (0.3, 0.5, 0.7, 0.9):
    print(f"{acceptance:.0%} accepted -> {tokens_per_step(acceptance, 4):.2f} tokens per step")
# 30% accepted -> 1.43 tokens per step
# 50% accepted -> 1.94 tokens per step
# 70% accepted -> 2.77 tokens per step
# 90% accepted -> 4.10 tokens per step
```

The real gain is lower, because the draft model also needs time.

There are several ways to make the guesses:

| Method | Idea | Note |
| --- | --- | --- |
| Draft model | A small model of the same family | Easy to understand, needs extra VRAM |
| EAGLE | A small trained part that uses the internal state of the big model | Strong general method |
| MTP (multi-token prediction) | The model itself was trained to predict several tokens | Best if your model supports it |
| N-gram | Copies text that already appeared in the prompt | No extra model. Good for code edits and summaries |

> [!IMPORTANT]
> Speculative decoding helps most when the server is **not** full. At high load, the GPU has no free compute for guesses, and wrong guesses waste time. Measure it at your real traffic level.

## Which trick for which problem?

| Problem | First thing to try |
| --- | --- |
| Model does not fit | FP8, then INT4, then more GPUs |
| Fits, but few users | FP8, shorter `--max-model-len`, KV cache quantization |
| Text is slow for one user, low traffic | Speculative decoding |
| First token is slow | Prefix caching ([chapter 7](07-prefix-caching-and-disaggregation.md)), not quantization |

## Common mistakes

- Choosing INT4 only because it is cheap, without an evaluation.
- Comparing speed between engines with different precision.
- Loading models with a moving version such as `main`.
- Turning on speculative decoding for a busy server and expecting a miracle.

## Practice

1. Use the calculator from [chapter 3](03-gpu-and-vram.md). How many users (4k tokens) can one 80 GB GPU serve with the 70B model in INT4?
2. Download the same small model as GGUF in 8-bit and 4-bit. Ask both the same 10 questions from your work. Can you see a difference?

## Check yourself

1. Why does quantization often make decode faster, not only smaller?
2. Why is safetensors safer than a pickle file?
3. Does speculative decoding change the quality of the answers?

<details>
<summary>Answers</summary>

1. Decode is limited by memory bandwidth. With half of the bytes, each step reads the weights in about half of the time.
2. Safetensors holds only data. A pickle file can run code while it is loading.
3. No, not in the standard method. The big model checks every token. (Some special "lossy" variants exist. Read the documentation.)

</details>

Practice 1: `80 GB` VRAM minus `35.3 GB` INT4 weights (`70.6B × 0.5 bytes`) minus `4 GB` overhead = `40.7 GB` free. Divided by `320 KiB` KV cache per token (Llama 3.1 70B from [chapter 3](03-gpu-and-vram.md)) ≈ `124,200` tokens, or about `30` users with `4,096` tokens each (instead of 4 in FP8).

## Go deeper

- [vLLM quantization](https://docs.vllm.ai/en/latest/features/quantization/) and [vLLM speculative decoding](https://docs.vllm.ai/en/latest/features/speculative_decoding/).
- [Safetensors](https://huggingface.co/docs/safetensors/index) and [GGUF](https://github.com/ggml-org/ggml/blob/master/docs/gguf.md).
- [Speculative decoding paper](https://arxiv.org/abs/2302.01318).

<!-- nav -->
← [5. Batching and throughput](05-batching-and-throughput.md) | [Contents](README.md) | [7. Prefix caching and disaggregation](07-prefix-caching-and-disaggregation.md) →
<!-- /nav -->
