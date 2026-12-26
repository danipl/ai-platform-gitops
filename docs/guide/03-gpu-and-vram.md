# 3. GPUs and VRAM

<!-- nav -->
← [2. How an LLM works](02-how-llms-work.md) | [Contents](README.md) | [4. Prefill, decode, and the KV cache](04-prefill-decode-kv-cache.md) →
<!-- /nav -->

> **In one sentence:** the memory of the GPU (VRAM) decides which model you can run, how many users you can serve, and often how fast the answers are.

**You will learn**

- Why LLMs need GPUs.
- The three numbers of a GPU that matter.
- How to calculate if a model fits.

## Why GPUs

A CPU has a few strong cores. A GPU has thousands of small cores that do the same simple maths at the same time. An LLM is mostly one operation, **matrix multiplication**, repeated billions of times. This fits a GPU perfectly.

A model is a very large list of numbers, called **parameters** or **weights**. "8B" means 8 billion numbers. To produce *one* token, the GPU must read *all* of them.

## The three numbers that matter

| Number | Meaning | It decides |
| --- | --- | --- |
| **VRAM size** (GB) | How much data fits in the GPU | Which model fits, and how many users at the same time |
| **Memory bandwidth** (GB/s) | How fast the GPU reads its own memory | How fast tokens are written |
| **Compute** (FLOPS) | How many calculations per second | How fast the prompt is read, and training speed |

Some common GPUs:

| GPU | VRAM | Bandwidth | Typical use |
| --- | --- | --- | --- |
| L4 | 24 GB | 0.3 TB/s | Small models, embeddings |
| A100 80GB | 80 GB | 2.0 TB/s | Older, still common |
| H100 SXM | 80 GB | 3.35 TB/s | Serving and training |
| H200 | 141 GB | 4.8 TB/s | Same compute as H100, more memory |
| B200 | up to 192 GB | 8.0 TB/s | Large models |

Look at H100 and H200. The compute is the same, but the H200 has more and faster memory. For LLM serving it is clearly better. This shows how important memory is.

## Will it fit? The VRAM calculation

Three things live in VRAM:

1. **Weights:** fixed size.
2. **KV cache:** grows with every token of every active user (details in [chapter 4](04-prefill-decode-kv-cache.md)).
3. **Overhead:** memory for the engine itself, usually a few GB.

**Weights = number of parameters × bytes per parameter**

The table below uses real parameter counts from Llama 3.1: the "8B" model has 8.03 billion parameters, and the "70B" model has 70.6 billion (which is why 70.6 × 2 = 141 GB).

| Precision | Bytes per number | 8B model | 70B model |
| --- | --- | --- | --- |
| FP32 | 4 | 32 GB | 282 GB |
| FP16 / BF16 (normal) | 2 | 16 GB | 141 GB |
| FP8 / INT8 | 1 | 8 GB | 71 GB |
| INT4 | 0.5 | 4 GB | 35 GB |

*Precision* means how many bits we use for each number. Fewer bits need less memory, but the numbers are less exact. [Chapter 6](06-quantization-and-formats.md) explains when this is safe.

![VRAM budget](images/vram-budget.svg)

The second row is a classic trap. The 70B model "fits" in 80 GB, but almost no memory remains for users. **A model that fits is not a model you can serve.**

To see how many tokens fit in the remaining VRAM, we also need the **KV cache size per token**. Each token stores two vectors (one Key and one Value) in every layer of the model:

**KV bytes per token = 2 × layers × KV heads × head size × bytes per number**

- **2:** one Key vector and one Value vector (from [chapter 2](02-how-llms-work.md)).
- **layers, KV heads, head size:** architecture numbers from the model's `config.json` file (Llama 3.1 8B has `32` layers, `8` KV heads, and head size `128`; Llama 3.1 70B has `80` layers, `8` KV heads, and head size `128`). [Chapter 4](04-prefill-decode-kv-cache.md) explains KV heads in more detail.
- **bytes per number = 2:** by default the KV cache uses 16-bit numbers (`2` bytes), even when the weights use FP8 (`1` byte), unless you turn on KV cache quantization ([chapter 6](06-quantization-and-formats.md)).

For Llama 3.1 8B that is `2 × 32 × 8 × 128 × 2 = 131,072 bytes = 128 KiB` per token (`1 KiB = 1,024 bytes`). For Llama 3.1 70B it is `2 × 80 × 8 × 128 × 2 = 327,680 bytes = 320 KiB` per token.

This small calculator does the full maths (assuming `4 GB` of engine overhead and `4,096` tokens, or "4k", per user). Keep it, because you will use it often:

```python
def weights_gb(params_billion, bits):
    return params_billion * bits / 8

def kv_bytes_per_token(layers, kv_heads, head_dim, bytes_per_number=2):
    return 2 * layers * kv_heads * head_dim * bytes_per_number  # 2 = one K and one V

def max_context_tokens(vram_gb, weights, overhead_gb, kv_per_token):
    return int((vram_gb - weights - overhead_gb) * 1e9 / kv_per_token)

# Values come from the config.json file of each model.
models = {
    "Llama 3.1 8B, FP16": (weights_gb(8.03, 16), kv_bytes_per_token(32, 8, 128)),
    "Llama 3.1 70B, FP8": (weights_gb(70.6, 8), kv_bytes_per_token(80, 8, 128)),
}
for name, (w, kv) in models.items():
    tokens = max_context_tokens(80, w, overhead_gb=4, kv_per_token=kv)
    print(f"{name}: weights {w:.1f} GB, KV {kv // 1024} KiB/token, "
          f"room for {tokens:,} tokens = {tokens // 4096} users with 4k tokens each")
# Llama 3.1 8B, FP16: weights 16.1 GB, KV 128 KiB/token,
#   room for 457,305 tokens = 111 users with 4k tokens each
# Llama 3.1 70B, FP8: weights 70.6 GB, KV 320 KiB/token,
#   room for 16,479 tokens = 4 users with 4k tokens each
```

The result is clear: 111 users against 4 users, on the same GPU.

## How fast can one user go?

For each new token, the GPU reads all weights once. This gives a simple upper limit:

**max tokens per second for one user = memory bandwidth / size of the weights**

Remember `1 TB/s = 1,000 GB/s`, so an H100's `3.35 TB/s` is `3,350 GB/s`:

| Model on one H100 (3,350 GB/s) | Calculation | Limit |
| --- | --- | --- |
| 8B FP16 (16 GB) | 3,350 / 16 | about 209 tokens/s |
| 70B FP8 (70.6 GB) | 3,350 / 70.6 | about 47 tokens/s |

The real speed is lower, but the rule is very useful in discussions. If somebody promises 200 tokens per second for a 70B model on one H100 without special tricks, you know that something is missing.

For many users, the GPU reads the weights once and uses them for all users in the batch. That is why [batching](05-batching-and-throughput.md) is so powerful.

## When one GPU is not enough

![The memory hierarchy](images/memory-hierarchy.svg)

There are two main ways to split a model over several GPUs:

- **Tensor parallelism:** every layer is cut into parts. All GPUs work on the same layer at the same time. They must talk after every layer, so they need a very fast link. Use it **inside one server** with NVLink.
- **Pipeline parallelism:** GPU 1 has the first layers, GPU 2 the next ones. They talk less. Use it **between servers** when the model does not fit in one server.

> [!TIP]
> A simple rule: *tensor parallel inside the node, pipeline parallel between nodes*. In vLLM the options are `--tensor-parallel-size` and `--pipeline-parallel-size`.

Many new models are **mixture of experts** (MoE). They have many weights in total, but each token uses only a small active part of them. All weights must still fit in VRAM, so total parameters decide how many GPUs you need. Single-user decode speed, however, depends only on the *active* weights, so an MoE model can write much faster than a dense model of the same total size. Very large MoE models also use **expert parallelism**, placing different experts on different GPUs.

## Reading `nvidia-smi` correctly

`nvidia-smi` shows the state of each GPU. Two values confuse many people:

- **GPU utilization 100%** only means that *something* was running all the time. It does not mean the GPU was used well. One user can cause 100%.
- **Memory used 95%** is normal with vLLM. It takes almost all VRAM at the start and manages it internally.

You need the metrics of the inference server to see the truth. [Chapter 23](23-observability.md) shows which ones.

## Common mistakes

- Calculating only the weights and forgetting the KV cache.
- Buying GPUs for compute when the limit is memory.
- Splitting a model over GPUs without a fast link between them.
- Using GPU utilization as a sign of efficiency.

## In this repository

The local cluster has no GPU. That is fine: scheduling, routing, and autoscaling can be practised with small or simulated models. ADR-0002 already separates `system` and `workload` node pools, so that small services never use expensive GPU nodes.

## Practice

1. Find the `config.json` of a model you like on Hugging Face. Put `num_hidden_layers`, `num_key_value_heads`, and the head size in the calculator. (Head size = `hidden_size / num_attention_heads`, if it is not in the file.)
2. How many users with 8k tokens fit on an H200 (141 GB) with the 70B model in FP8?

## Check yourself

1. A 13B model in FP16: how much VRAM do the weights need?
2. Why can an H200 be much better than an H100 for serving, when the compute is the same?
3. GPU utilization is 100%. Is your platform efficient?

<details>
<summary>Answers</summary>

1. 13 × 2 = 26 GB, plus KV cache and overhead.
2. It has more memory (more users at the same time) and more bandwidth (faster decode). Serving is usually limited by memory.
3. You cannot know. Utilization says the GPU was busy, not that it did much useful work. Look at tokens per second, batch size, and KV cache usage.

</details>

Practice 2: `141 GB` (H200 VRAM) minus `70.6 GB` (70B FP8 weights) minus `4 GB` (engine overhead) = `66.4 GB` free for KV cache. Divided by `320 KiB` per token (from the calculator above: `2 × 80 × 8 × 128 × 2 bytes`) ≈ `202,600` tokens, or about `24` users with `8,192` tokens (`8k`) each.

## Go deeper

- [NVIDIA H200 page](https://www.nvidia.com/en-us/data-center/h200/): official numbers.
- [Transformer inference arithmetic](https://kipp.ly/transformer-inference-arithmetic/): the same maths, in more depth.

<!-- nav -->
← [2. How an LLM works](02-how-llms-work.md) | [Contents](README.md) | [4. Prefill, decode, and the KV cache](04-prefill-decode-kv-cache.md) →
<!-- /nav -->
