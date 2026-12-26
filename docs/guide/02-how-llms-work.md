# 2. How an LLM works

<!-- nav -->
← [1. The big picture](01-big-picture.md) | [Contents](README.md) | [3. GPUs and VRAM](03-gpu-and-vram.md) →
<!-- /nav -->

> **In one sentence:** a large language model (LLM) is a program that reads tokens and predicts the next token, again and again.

**You will learn**

- What tokens and the context window are.
- What embeddings and self-attention do.
- How temperature and top-p change the answer.

## The main loop

![The LLM loop](images/llm-loop.svg)

An LLM does one thing: it looks at some text and gives a probability to every possible next token. Then the program picks one token, adds it to the text, and asks again. A 300-token answer needs about 300 rounds.

This simple fact explains a lot of platform work. Long answers are slow because every token needs one more round.

## Tokens

A **token** is a piece of text. It can be a word, a part of a word, or a symbol. The model never sees letters. It sees numbers.

The program that cuts text into tokens is the **tokenizer**. Here is a real result from one tokenizer (`cl100k_base`):

| Text | Tokens | Count |
| --- | --- | --- |
| `The sky is` | `The` · ` sky` · ` is` | 3 |
| `Kubernetes` | `K` · `ubernetes` | 2 |
| `CrashLoopBackOff` | `Cr` · `ash` · `Loop` · `Back` · `Off` | 5 |

A useful estimate for English is **1 token ≈ 4 characters ≈ 0.75 words**. Other languages, code, and logs usually need more tokens for the same length.

Modern models can also read **images, PDFs, and audio**. These are turned into tokens too. One high-resolution screenshot can cost 1,000 tokens or more, and it counts toward your price, context window, and GPU memory just like text.

Tokens matter because they are the unit of everything:

- **Price:** providers charge per token. Output tokens cost more than input tokens.
- **Speed:** we measure tokens per second.
- **Memory:** every token in a conversation uses GPU memory.

> [!WARNING]
> Each model family has its own tokenizer. The same text can be 1,000 tokens in one model and 1,300 in another. Always count with the tokenizer of the model you use.

## Context window

The **context window** is the maximum number of tokens the model can handle in one request. It includes everything: system prompt, chat history, documents, tool results, *and* the answer.

A model has no memory between requests. When a chat "remembers" your name, it is because the application sent the whole conversation again. This has two effects:

- Every turn of a chat is more expensive than the previous one.
- When the window is full, something must be removed. [Chapter 19](19-agents-and-workflows.md) explains how.

A bigger window is not free. More tokens cost more money, more time, and more GPU memory. Models can also miss facts in the middle of a very long context.

## Embeddings

A computer cannot calculate with the word "server". So the model changes each token into a **vector**: a list of numbers, for example 4,096 numbers. This vector is called an **embedding**.

Where do those numbers come from? Inside the model there is a big lookup table (the **embedding table**) with one row for every token in the vocabulary. When training starts, the numbers are random. During training on billions of texts, the model adjusts them step by step so that tokens used in similar situations end up with similar numbers.

When you send a request, the model does not invent the vector from scratch. It simply looks up the token's ID in that table and reads its row. The important result: **similar meaning gives similar vectors**. "Pod" is close to "container" and far from "holiday".

At this first step, a token always gets the same starting vector, no matter the sentence. The word "bank" starts with the same numbers in *"river bank"* and *"bank account"*. The next step, self-attention, uses the surrounding words to give it the right meaning for *this* sentence.

You will meet embeddings in two places:

1. **Inside the LLM**, for each token.
2. **In search systems**, where a special *embedding model* makes one vector for a whole paragraph. [Chapter 16](16-embeddings-and-vector-search.md) uses this for search by meaning.

## Self-attention

Words depend on other words. In *"The server crashed because it was full"*, what does "it" mean?

![Self-attention](images/attention.svg)

**Self-attention** lets each token look back at the earlier tokens and decide which ones matter. For every token, the model creates three vectors from its embedding:

| Vector | Question it answers | In *"The server crashed because **it** was full"* |
| --- | --- | --- |
| **Query** (Q) | "What am I looking for?" | **"it"** asks: *"Which earlier thing do I refer to?"* |
| **Key** (K) | "What do I contain?" | **"server"** advertises: *"I am a noun and a machine."* **"crashed"** advertises: *"I am an action."* |
| **Value** (V) | "What information do I give?" | **"server"** offers its meaning (a machine that can be full) to mix into **"it"**. |

How does the matching work? Take the tiny example in the code below:

- `query` is the Query vector of **one** token (`"it"`). Real vectors have hundreds of numbers; here we shrink each vector to just **2 numbers** (imagine `[thing?, action?]`) so you can read it by hand.
- `keys` has **3 entries**, one for each earlier token (`"The"`, `"server"`, `"crashed"`). Each entry also has **2 numbers**, the same length as `query`, so they can be compared position by position.
- **Step 1 (score each match):** multiply the matching positions of `query` and each `key` and add them up (the *dot product*). For `"server"`, `1.0 × 2.0 + 0.0 × 0.2 = 2.0` (strong match). For `"The"`, `1.0 × 0.1 + 0.0 × 0.9 = 0.1` (weak match). Dividing by `√2` (the square root of the vector length) keeps the scores from growing too large.
- **Step 2 (turn scores into weights):** *softmax* turns the scores into percentages that add up to 1. Here `"server"` gets `0.59` (59% of `"it"`'s attention).
- **Step 3 (mix the Values):** the model then mixes 59% of `"server"`'s Value vector, 25% of `"crashed"`'s, and 15% of `"The"`'s into `"it"`. Now `"it"` carries the meaning of `"server"`.

```python
import math

# Query of "it" (shrunk to 2 numbers) and Keys of 3 earlier tokens (2 numbers each).
query = [1.0, 0.0]
keys = {"The": [0.1, 0.9], "server": [2.0, 0.2], "crashed": [0.8, 0.5]}

# 1. Multiply matching positions and sum (dot product), then divide by sqrt(length).
scores = {
    word: sum(q * k for q, k in zip(query, key)) / math.sqrt(len(query))
    for word, key in keys.items()
}

# 2. Softmax: turn scores into weights that add up to 1.
total = sum(math.exp(s) for s in scores.values())
weights = {word: math.exp(s) / total for word, s in scores.items()}
print({word: round(w, 2) for word, w in weights.items()})
# {'The': 0.15, 'server': 0.59, 'crashed': 0.25}
```

One attention check is not enough to understand a whole sentence, so a model scales it in two ways:

- **Attention heads (many in parallel, per token):** one word can have several relationships at the same time. For `"it"`, one head can track *"which noun am I?"* (`server`), another can track *"what happened to me?"* (`crashed`), and another can track grammar. The model runs many small attention checks side by side (for example 32 heads) and combines the results.
- **Layers (repeated in sequence, over all tokens):** every token runs this step, gets an updated vector, and passes into the next layer. Llama 3.1 8B has **32 layers** stacked one after another. Early layers learn simple patterns like grammar and nearby words; deeper layers build higher-level meaning like cause, intent, and logic — until the last layer predicts the next token.

> [!IMPORTANT]
> Remember the K and V vectors. Because attention happens in every layer, the model needs the K and V of all earlier tokens **at every layer** in every round. Saving them is called the **KV cache**. It is the most important idea in LLM serving, and [chapter 4](04-prefill-decode-kv-cache.md) is about it.

## Temperature and top-p

The model gives probabilities. **Sampling** is the way we choose one token from them.

![Effect of temperature](images/temperature.svg)

- **Temperature** changes how brave the choice is. A low value almost always takes the top token. A high value gives other tokens a chance.
- **Top-p** cuts the list. With `top_p = 0.9`, the model keeps the most likely tokens until their probabilities add up to 90%, and ignores the rest.

In the example below, `scores` are the raw numbers (called *logits*) the model gives each candidate next word before converting them to percentages. Dividing by a small temperature makes the gap between the top word and the rest much larger; dividing by a large temperature shrinks the gaps. When `top_p` drops the low-chance words (`"falling"` and `"cheese"`), it divides the remaining probabilities by their new sum (`total`) so they add up to 100% again (so `"blue"` rises from `0.68` to `0.71`):

```python
import math

def probabilities(scores, temperature):
    exp = {t: math.exp(s / temperature) for t, s in scores.items()}
    return {t: v / sum(exp.values()) for t, v in exp.items()}

def top_p(probs, p):
    kept, total = {}, 0.0
    for token, prob in sorted(probs.items(), key=lambda kv: -kv[1]):
        kept[token] = prob
        total += prob
        if total >= p:
            break
    return {t: round(v / total, 2) for t, v in kept.items()}

scores = {"blue": 4.0, "clear": 2.6, "grey": 2.2, "falling": 1.0, "cheese": -1.0}
probs = probabilities(scores, temperature=1.0)
print({t: round(p, 2) for t, p in probs.items()})
print(top_p(probs, 0.9))  # "falling" and "cheese" are gone
```

| Task | Good start |
| --- | --- |
| Extract data, write JSON, call tools, write code | temperature 0 to 0.3 |
| Normal chat | temperature 0.7 to 1.0 |
| Ideas, creative text | temperature 1.0 or a little more |

Change temperature *or* top-p, not both, so you can understand the effect. Some new models ignore or refuse these settings, so read the documentation of your model.

> [!WARNING]
> Temperature 0 does **not** guarantee the same answer every time. GPU calculations run in parallel, and requests are mixed in batches. Very small number differences can change a token. Do not build tests that need identical text.

## Why models invent things

An LLM is trained to write *probable* text, not *true* text. When it does not know a fact, a wrong but natural sentence can still be the most probable one. This is called a **hallucination**.

You cannot remove hallucinations completely. You can reduce them: give the model the right documents ([RAG, chapter 17](17-rag-pipelines.md)), let it use tools ([chapter 18](18-tools-and-mcp.md)), and measure quality ([chapter 24](24-evals-and-cicd.md)).

## Common mistakes

- Estimating cost with words instead of tokens.
- Forgetting that the answer also needs space in the context window.
- Using a high temperature for JSON or tool calls.
- Believing that the model remembers earlier requests.

## Practice

1. Run the two Python examples. Set the temperature to 0.1 and then 3.0. What happens to "cheese"?
2. Take a log file from your work (without private data). Estimate its tokens with *characters / 4*. Then count with a real tokenizer. How wrong was the estimate?

## Check yourself

1. Explain self-attention in two sentences, without formulas.
2. A chat becomes slower and more expensive with every message. Why?
3. You need valid JSON from a model. Which temperature do you choose, and why?

<details>
<summary>Answers</summary>

1. For each token, the model decides how important every earlier token is. Then it mixes the information of those tokens, so that each word gets its meaning from the context.
2. The application sends the whole history every time. More input tokens mean more cost and more work before the first new token.
3. A low one (0 to 0.3). You want the most probable, regular output, not surprise. For a real guarantee, also use *structured output*, which allows only tokens that keep the JSON valid.

</details>

## Go deeper

- [Attention Is All You Need](https://arxiv.org/abs/1706.03762): the paper that started it.
- [The Illustrated Transformer](https://jalammar.github.io/illustrated-transformer/): the best visual explanation.

<!-- nav -->
← [1. The big picture](01-big-picture.md) | [Contents](README.md) | [3. GPUs and VRAM](03-gpu-and-vram.md) →
<!-- /nav -->
