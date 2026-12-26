# 21. Fine-tuning with LoRA and QLoRA

<!-- nav -->
← [20. Guardrails and prompt injection](20-ai-security.md) | [Contents](README.md) | [22. Distributed training](22-distributed-training.md) →
<!-- /nav -->

> **In one sentence:** fine-tuning teaches a model a behaviour, not facts, and LoRA makes it cheap by training only a very small part of the numbers.

**You will learn**

- When to use prompting, RAG, or fine-tuning.
- How LoRA and QLoRA work.
- What a good training data pipeline needs.
- How to serve many fine-tuned models on one GPU.

## Prompting, RAG, or fine-tuning?

![Which method to choose](images/customize-choice.svg)

| | Prompting | RAG | Fine-tuning |
| --- | --- | --- | --- |
| Good for | Instructions, a few examples | Facts, private and fresh knowledge | Format, style, a narrow skill |
| Time to start | Minutes | Days | Weeks |
| Update | Edit text | Update documents | Train again |
| Shows sources | No | **Yes** | No |
| Main cost | Tokens in every request | Search system | Data, training, operations |

The most common mistake: *"We want the model to know our documentation, so we fine-tune it."* This works badly. The model learns the *style* of the documents, but mixes the facts, and every change needs a new training. **Use RAG for knowledge.**

Good reasons to fine-tune:

- A small, cheap model must do one narrow task as well as a large one.
- The output must always follow a special format or tone, and long prompts are too expensive.
- You have hundreds of good examples, and prompting is not enough. An eval proves it.

## How training works, in short

1. The model makes a prediction for an example.
2. The **loss** measures how wrong it is.
3. For each weight, we calculate in which direction it should change. This value is the **gradient**.
4. The **optimizer** changes the weights a little.
5. Repeat many times.

Training needs much more memory than inference. In standard mixed-precision training with the *Adam* optimizer, each parameter needs **16 bytes**: the 16-bit weight (`2` bytes), its 16-bit gradient (`2` bytes), a 32-bit master copy of the weight (`4` bytes), and two 32-bit tracking numbers for Adam (`4 + 4 = 8` bytes). So an 8B model needs `8 billion × 16 bytes ≈` **128 GB** just for this, before counting activations.

## LoRA

**LoRA** (Low-Rank Adaptation) does not change the original weights. They are *frozen*. Next to a big matrix `W`, it adds two small matrices, `A` and `B`, and trains only those.

![LoRA](images/lora.svg)

Why can this work? The *change* that a model needs for one task is much simpler than the model itself. Two small matrices are enough to describe it.

The result is an **adapter**: a file with some megabytes instead of many gigabytes. For a typical `4,096 × 4,096` layer matrix (`16,777,216` numbers), LoRA trains two thin matrices of shape `4,096 × rank` and `rank × 4,096`, whose product matches the original shape with far fewer numbers:

```python
def lora_parameters(rows, columns, rank):
    return rows * rank + rank * columns

full = 4096 * 4096
for rank in (8, 16, 64):
    small = lora_parameters(4096, 4096, rank)
    print(f"rank {rank}: {small:,} of {full:,} = {small / full:.1%}")
# rank 8: 65,536 of 16,777,216 = 0.4%
# rank 16: 131,072 of 16,777,216 = 0.8%
# rank 64: 524,288 of 16,777,216 = 3.1%
```

| Setting | Meaning | Start with |
| --- | --- | --- |
| **rank** (`r`) | Size of the small matrices | 8 to 32 |
| **alpha** | How strong the adapter is | Equal to rank, or two times rank |
| **target modules** | Which parts get an adapter | The default of your tool |
| **learning rate** | Size of each step | About 0.0001 to 0.0002 |
| **epochs** | How often it sees all data | 1 to 3 |

## QLoRA

**QLoRA** is LoRA plus one trick: the frozen weights are stored in **4 bits**. The adapter still uses normal precision.

| Method for an 8B model | VRAM (rough) | Possible on |
| --- | --- | --- |
| Full fine-tuning | 130 GB or more | Several large GPUs |
| LoRA | 20 to 30 GB | One 40 GB GPU |
| QLoRA | 8 to 12 GB | One 16 GB GPU |

QLoRA is a little slower and sometimes a little worse. It is perfect for learning and for small budgets.

## The data is the work

Quality is more important than quantity. 500 excellent examples often beat 50,000 bad ones. A training data pipeline has these steps:

1. **Collect** real examples. Check that you are *allowed* to use them (license, privacy, contract).
2. **Clean:** remove private data, errors, and secrets.
3. **Remove duplicates,** also near duplicates.
4. **Format** them with the exact chat template of the model. A wrong template is the number one technical mistake.
5. **Split** into training, validation, and test data. Split by *source* (customer, document), not randomly. Similar examples in both parts give a false good result. This is called **leakage**.
6. **Version** the dataset like code. You must be able to say which data created which model.

Tools for large data are Spark, Ray Data, and DuckDB. Large training jobs read the data in *shards* (many medium-size files) from object storage. If the GPUs wait for data, you lose money, so check that data loading is not the slow part.

Some models are trained with *preferences*: "answer A is better than answer B". **DPO** is a common method. **RLHF** and other reinforcement learning methods are more complex. As a platform engineer you should know the words. The infrastructure needs are similar, plus many inference servers during training.

> [!WARNING]
> Training data can be attacked. A few hundred bad examples can be enough to put a hidden behaviour in a model. Control who can add data, and keep the origin of each example.

## Evaluate before and after

Compare three candidates on the same test set:

1. The original model with your best prompt.
2. The original model with RAG or examples.
3. The fine-tuned model.

Also test *general* abilities. A model can become better at your task and worse at everything else. This is **catastrophic forgetting**.

Watch two curves during training: training loss and validation loss. If the first falls and the second rises, the model memorizes the examples. This is **overfitting**. Stop earlier or use more data.

## Serving adapters

Here LoRA is a gift for the platform. The engine loads **one** base model and many adapters, and chooses one for each request:

```bash
vllm serve meta-llama/Llama-3.1-8B-Instruct --enable-lora \
  --lora-modules support=/adapters/support legal=/adapters/legal \
  --max-lora-rank 16
```

A client uses `"model": "legal"`, and the request gets this adapter. Twenty teams share one GPU instead of using twenty GPUs. If you have only one adapter with much traffic, you can also *merge* it into the base weights.

> [!NOTE]
> An adapter works only with the exact base model that it was trained on. If you update the base model, you must train all adapters again. Save the base model version with each adapter.

## Common mistakes

- Fine-tuning to add knowledge.
- No baseline. "The new model is good" means nothing without a comparison.
- Test data that also appears in the training data.
- Forgetting the operations: who trains again in six months, when the base model is replaced?

## Practice

1. Fine-tune a small model (under 2B parameters) with QLoRA in a free notebook, or with MLX on a Mac. Use 200 examples, for example: log line → JSON.
2. Measure "valid JSON and right fields" before and after, on 50 other examples.
3. Compare with the original model plus 5 examples in the prompt. Was the training worth it?

## Check yourself

1. The product team wants a bot that knows the prices of today. Fine-tuning or RAG?
2. Why is LoRA cheap?
3. Training loss falls, validation loss rises. What happens, and what do you do?

<details>
<summary>Answers</summary>

1. RAG, or a tool that reads the price. Prices change, and the user needs the exact value.
2. Only about 1% of the numbers are trained, so gradients and optimizer values need little memory. The adapter file is also small.
3. Overfitting. Stop earlier, use more or more different data, or a smaller rank.

</details>

## Go deeper

- [LoRA](https://arxiv.org/abs/2106.09685) and [QLoRA](https://arxiv.org/abs/2305.14314) papers.
- [Hugging Face PEFT](https://huggingface.co/docs/peft/index) and [TRL](https://huggingface.co/docs/trl/index).
- [vLLM LoRA adapters](https://docs.vllm.ai/en/latest/features/lora.html).

<!-- nav -->
← [20. Guardrails and prompt injection](20-ai-security.md) | [Contents](README.md) | [22. Distributed training](22-distributed-training.md) →
<!-- /nav -->
