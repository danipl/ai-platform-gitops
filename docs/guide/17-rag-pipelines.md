# 17. RAG pipelines and how to evaluate them

<!-- nav -->
← [16. Embeddings and vector search](16-embeddings-and-vector-search.md) | [Contents](README.md) | [18. Tool calling and MCP](18-tools-and-mcp.md) →
<!-- /nav -->

> **In one sentence:** RAG finds the right pieces of your documents and gives them to the model with the question, so the answer is based on facts and not on memory.

**You will learn**

- The two pipelines of a RAG system.
- Chunking, hybrid search, and reranking.
- How to find out *which part* of a bad RAG system is bad.

## The idea

**RAG** means *Retrieval-Augmented Generation*. Compare it with an exam: without RAG, the model answers from memory. With RAG, it may open the book on the right page.

RAG gives you three things that the model alone cannot: private knowledge, fresh knowledge, and sources that people can check.

![RAG pipeline](images/rag-pipeline.svg)

## The offline part: prepare the data

This part is a normal **data pipeline**, and most quality problems start here.

1. **Collect.** Read from the wiki, Git, tickets, PDFs. Read only what changed since last time.
2. **Clean.** Remove menus, footers, and copies. Tables and scanned PDFs are difficult, so look at the result with your own eyes.
3. **Chunk.** Cut the documents into pieces.
4. **Add metadata.** Title, link, date, owner, and **who may read it**.
5. **Embed.** Create a vector for each chunk.
6. **Store.** Save chunk, vector, and metadata.

Good habits for this pipeline:

- Give each chunk a stable ID, for example a hash of document and position. Then you can run the job twice without making copies.
- When a document changes, replace all its chunks. When it is deleted, delete them.
- Monitor **freshness**: how old is the oldest change that is not yet in the index?
- Permission changes must arrive fast. This is a security function, not only a data function.

### Chunking

Why not use complete documents? Because one vector for 50 pages mixes too many topics, and long texts fill the context window.

| Method | Idea | Use |
| --- | --- | --- |
| Fixed size | For example 400 tokens, with 50 tokens overlap | Simple start |
| By structure | Cut at headings, paragraphs, functions | **Best default** for Markdown, HTML, and code |
| Small to big | Search in small chunks, but give the model the larger section around them | When answers need more context |

Too small: the chunk loses its context ("it must be restarted" - *what* must be restarted?). Too big: the important sentence is hidden in noise. Start with 300 to 500 tokens, and add the document title and heading at the start of each chunk. This small trick helps a lot.

```python
def chunk_markdown(text, max_words=60):
    """Cut at headings, then by size. Every chunk keeps its heading."""
    chunks, heading, words = [], "", []
    def flush():
        if words:
            chunks.append(f"{heading}\n{' '.join(words)}".strip())
            words.clear()
    for line in text.splitlines():
        if line.startswith("#"):
            flush()
            heading = line.lstrip("# ").strip()
        else:
            for word in line.split():
                words.append(word)
                if len(words) == max_words:
                    flush()
    flush()
    return chunks

doc = """# Restart a Pod
Use kubectl rollout restart.
# Read logs
Use kubectl logs with the previous flag."""
for c in chunk_markdown(doc):
    print(repr(c))
# 'Restart a Pod\nUse kubectl rollout restart.'
# 'Read logs\nUse kubectl logs with the previous flag.'
```

## The online part: answer a question

### Step 1: understand the question

In a chat, the user writes: *"and how do I delete it?"* Alone, this is useless for a search. A small model can first rewrite it: *"How do I delete a Kubernetes namespace?"*

### Step 2: hybrid search

- **Vector search** finds similar *meaning*.
- **Keyword search** (usually the **BM25** method) finds exact *words*: error codes, names, versions.

Each one misses things that the other finds. **Hybrid search** runs both and joins the lists. A simple and strong way to join them is **Reciprocal Rank Fusion** (RRF). It uses only the position in each list, not the scores, because the scores of the two systems cannot be compared. Each document earns `1 / (k + position)` points from every list where it appears, and the points are added up. The constant `k = 60` (a standard value from the original RRF paper) softens the gap between rank 1 and rank 2, so a document near the top of *both* lists (`exit-codes`: rank 2 + rank 1) beats one that is #1 in only one list:

```python
def rrf(*rankings, k=60):
    scores = {}
    for ranking in rankings:
        for position, doc in enumerate(ranking, start=1):
            scores[doc] = scores.get(doc, 0) + 1 / (k + position)
    return sorted(scores, key=scores.get, reverse=True)

vector_result = ["pod-restarts", "exit-codes", "logging"]
keyword_result = ["exit-codes", "error-E1042", "pod-restarts"]
print(rrf(vector_result, keyword_result))
# ['exit-codes', 'pod-restarts', 'error-E1042', 'logging']
```

### Step 3: reranking

Search is fast but not very exact. A **reranker** is a small model that reads the question and *one* chunk together and gives a score. It is much more exact, but too slow for a million chunks. So we combine them: search finds the best 50, and the reranker chooses the best 5.

If you can add only one thing to a simple RAG system, add hybrid search with a reranker. The improvement is often larger than with a new LLM.

### Step 4: write the prompt

```text
Answer the question using only the sources below.
If the sources do not contain the answer, say "I did not find this".
Name the source number after each fact, like [2].

<source id="1" title="Exit codes" updated="2026-11-02"> ... </source>
<source id="2" title="Pod restarts" updated="2026-08-14"> ... </source>

Question: Why does my Pod stop with code 137?
```

The permission to say *"I did not find this"* is important. Without it, the model invents something.

More chunks are not always better. They cost money, and the model may miss the important one. Start with 5.

## RAG evaluation

"The answer is bad" is not a diagnosis. There are two very different reasons:

| | Search found the right text | Search did not find it |
| --- | --- | --- |
| **Answer is good** | Perfect | Luck. The model knew it. Dangerous |
| **Answer is bad** | Fix the prompt or the model | Fix chunking, search, or data |

So measure both parts separately.

**Search quality** (cheap, no LLM needed):

| Metric | Question |
| --- | --- |
| **Recall@k** | Is the right chunk in the first *k* results? The most important one |
| **Precision@k** | How many of the *k* results are useful? |
| **MRR** | How high is the first right result? |

**Answer quality** (needs an LLM as a judge, or people):

| Metric | Question |
| --- | --- |
| **Faithfulness** (groundedness) | Is every statement supported by the sources? |
| **Answer relevance** | Does it answer the question? |
| **Correctness** | Is it the same as the known right answer? |

```python
def recall_at_k(results, relevant, k):
    return len(set(results[:k]) & relevant) / len(relevant)

def mrr(results, relevant):
    return next((1 / i for i, d in enumerate(results, 1) if d in relevant), 0.0)

tests = [  # (search result, chunks that a person marked as right)
    (["a", "b", "c", "d"], {"b"}),       # recall@3 = 1/1 = 1.0,  RR = 1/2 = 0.5
    (["x", "y", "z", "q"], {"q", "x"}),  # recall@3 = 1/2 = 0.5,  RR = 1/1 = 1.0 ("q" is 4th)
    (["m", "n", "o", "p"], {"k"}),       # recall@3 = 0/1 = 0.0,  RR = 0.0
]
print("recall@3:", round(sum(recall_at_k(r, rel, 3) for r, rel in tests) / 3, 2))
# recall@3: 0.5  (average of 1.0, 0.5, 0.0)
print("MRR:", round(sum(mrr(r, rel) for r, rel in tests) / 3, 2))
# MRR: 0.5       (average of 0.5, 1.0, 0.0)
```

### How to start

1. Collect 50 real questions. Ask support, or read chat logs.
2. For each one, mark the chunks that contain the answer.
3. Include 10 questions that have **no** answer in the documents. The right reaction is "I did not find this".
4. Measure recall@5. If it is under 80%, do not touch the prompt. Improve the search first.

Tools such as **Ragas** and **DeepEval** offer these metrics. An LLM can also create test questions from your documents. This is useful for volume, but real questions are messier and more honest.

## More than simple RAG

- **Agentic RAG:** the model gets search as a *tool* and can search several times ([chapter 18](18-tools-and-mcp.md)). Better for difficult questions, but slower and more expensive.
- **GraphRAG:** builds a graph of people, systems, and relations. Useful for questions like "which services depend on X?", but costly to build.
- **No RAG:** if all your knowledge is 50 pages, put it completely in the prompt and use prompt caching. It is simpler and often better.

> [!WARNING]
> A document can contain hidden instructions for the model. If anybody can edit your wiki, anybody can try to control your assistant. This is *indirect prompt injection*, explained in [chapter 20](20-ai-security.md).

## Common mistakes

- Changing the LLM when the search is the problem.
- No permission filter in the search.
- An index that nobody updates. Old answers with a nice source look very convincing.
- No test questions. Then every change is only a feeling.

## Practice

1. Build a small RAG system over the documents of this repository, with the chunks from the Python example.
2. Write 15 questions with their right chunk. Measure recall@5 with vector search, with keyword search, and with both.
3. Add three questions without an answer. Does your system admit it?

## Check yourself

1. Search finds the right chunk, but the answer is wrong. Where do you look?
2. Why do we not use the reranker directly on all documents?
3. Why does RRF use positions and not scores?

<details>
<summary>Answers</summary>

1. In the prompt, the number and order of chunks, or the model. The search did its job.
2. It reads each question-chunk pair with a model. This is too slow and expensive for large collections.
3. The scores of vector and keyword search have different scales. Positions can always be compared.

</details>

## Go deeper

- [RAG paper](https://arxiv.org/abs/2005.11401), [Lost in the Middle](https://arxiv.org/abs/2307.03172), [Contextual Retrieval](https://www.anthropic.com/engineering/contextual-retrieval).
- [Ragas](https://docs.ragas.io/) and [DeepEval](https://deepeval.com/docs/getting-started).

<!-- nav -->
← [16. Embeddings and vector search](16-embeddings-and-vector-search.md) | [Contents](README.md) | [18. Tool calling and MCP](18-tools-and-mcp.md) →
<!-- /nav -->
