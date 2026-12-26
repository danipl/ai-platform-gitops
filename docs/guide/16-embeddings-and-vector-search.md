# 16. Embeddings and vector search

<!-- nav -->
← [15. Access control and secrets](15-access-and-secrets.md) | [Contents](README.md) | [17. RAG pipelines and how to evaluate them](17-rag-pipelines.md) →
<!-- /nav -->

> **In one sentence:** an embedding turns text into a position in space, so a computer can find texts with a similar meaning by looking for the nearest positions.

**You will learn**

- How search by meaning works.
- What a vector index is, and how HNSW and IVF differ.
- How to choose and operate a vector database.

## Search by meaning

A user writes: *"my container dies again and again"*. The documentation says: *"CrashLoopBackOff"*. They have no word in common, so a keyword search finds nothing.

In [chapter 2](02-how-llms-work.md) you learned that similar meaning gives similar vectors. An **embedding model** creates one vector for a complete text. Then "find similar texts" becomes "find near vectors".

![Embedding space](images/embedding-space.svg)

The usual way to compare two vectors is **cosine similarity**. It multiplies matching positions (`dot`) and divides by the lengths of both vectors (`math.hypot`), so only the direction (angle) matters: `1` means the same direction, `0` means no relation.

```python
import math

def cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.hypot(*a) * math.hypot(*b))

# Invented vectors with 3 numbers. A real model gives 384 to 4,096 numbers.
documents = {
    "CrashLoopBackOff explained": [0.9, 0.1, 0.0],
    "How to read Pod logs":       [0.7, 0.3, 0.1],
    "Holiday policy 2026":        [0.0, 0.1, 0.9],
}
query = [0.8, 0.2, 0.0]  # "my container dies again and again"
for text, vector in sorted(documents.items(), key=lambda d: -cosine(query, d[1])):
    print(f"{cosine(query, vector):.2f}  {text}")
# 0.99  CrashLoopBackOff explained
# 0.98  How to read Pod logs
# 0.03  Holiday policy 2026
```

## Choosing an embedding model

| Question | Why it matters |
| --- | --- |
| Does it know your languages and your topic? | A model for English web text may fail with Spanish legal text |
| How many tokens can it read? | Longer text is cut without a warning |
| How many dimensions? | More numbers = more memory and slower search |
| Can you host it? | All your documents go through this model |

Public rankings such as **MTEB** help to find candidates. But only a test with your own questions tells you which one is best for you.

> [!IMPORTANT]
> Vectors from two different models **cannot be compared**. If you change the model, or its version, you must create all vectors again. Save the model name and version with every vector, and plan this migration: build a new index next to the old one, test it, then switch.

## Vector indexes

The simple way compares the query with *every* vector. This is **exact search**. It is perfect and fast enough for up to about 100,000 vectors. With millions, it gets slow.

A **vector index** finds *almost* the best results much faster. This is called **ANN** (approximate nearest neighbour).

| Index | Idea | Good | Bad |
| --- | --- | --- | --- |
| **None (exact)** | Compare with all | Perfect result, no setup | Slow with many vectors |
| **HNSW** | A graph: each vector knows its neighbours. The search walks from neighbour to neighbour | Very fast, very good results | Needs much RAM, slow to build |
| **IVF** | Vectors are sorted into groups. The search opens only the nearest groups | Less RAM, faster to build | Needs tuning, gets worse when data changes much |

The quality of an ANN index is measured with **recall**: how many of the *true* best results did it find? A recall of 95% means that 5% of the good results are missed. You choose the balance with parameters: for HNSW `ef_search`, for IVF the number of groups to open (`probes`). Higher values give better recall and slower search.

> [!WARNING]
> A vector index never says "I found nothing". It always returns the nearest vectors, even if they are far away and useless. Use a minimum score, a reranker, or both ([chapter 17](17-rag-pipelines.md)).

### How much memory?

**memory ≈ number of vectors × dimensions × 4 bytes × about 1.5**

Each dimension is normally a 32-bit number (`4 bytes`), and the `1.5` factor leaves room for the HNSW graph and metadata. Example: 5 million vectors with 1,024 dimensions need `5,000,000 × 1,024 × 4 ≈ 20 GB` for the raw vectors, so about `30 GB` in total (`20 × 1.5`). Quantization works here too: storing each number in 8 bits (`1 byte` instead of `4 bytes`) saves 75% of memory with a small loss in recall.

## Filters

Real questions have conditions: "only documents of my team", "only from this year". Two problems appear:

- **Filter after the search:** you take the 10 best and then remove forbidden ones. Perhaps nothing is left.
- **Filter before the search:** correct, but a graph index can become slow or lose results if the filter is very strict.

Good databases do the filter *during* the search. Test this with your real permission filters, because this is where products differ most.

## Choosing a vector database

| Option | Choose it when |
| --- | --- |
| **PostgreSQL + pgvector** | You already run PostgreSQL and have up to some millions of vectors. Often the best start |
| **Qdrant, Weaviate, Milvus** | Vector search is central, you have many vectors or strict filters |
| **OpenSearch, Elasticsearch** | You already use it, and you need strong keyword search too |
| **Managed service** | You do not want to operate it |

> [!TIP]
> Start with what you already operate. A second database means backups, updates, monitoring, and knowledge. You can move later, because vectors can always be created again from the documents.

## Operating it

- The vector database is a **copy**. The original documents are the truth. You must be able to rebuild the full index with one job.
- Measure recall regularly: take 100 questions, compare the index result with exact search.
- Watch RAM. HNSW gets very slow when it does not fit in memory.
- Deleting a document must also delete its vectors. This is a legal question (GDPR), not only a technical one.
- Vectors are not anonymous. Parts of the original text can be recovered from them. Protect them like the documents.

## Common mistakes

- Choosing the database first and the embedding model last. The model has more influence on quality.
- Forgetting the special prefix. Some models need `query:` before questions and `passage:` before documents.
- Mixing vectors of two model versions in one index.
- Using vector search for exact things such as error codes or product numbers. Use keyword search for them.

## Practice

1. Start PostgreSQL with pgvector in your local cluster or in Docker. Store 100 paragraphs from this guide.
2. Ask 10 questions. For how many is the correct paragraph in the first 5 results?
3. Compare exact search with an HNSW index. With only 100 rows, can you see any difference in speed? What does this tell you?

## Check yourself

1. Why can keyword search miss a good document, and why can vector search miss an error code?
2. What does "recall 90%" mean?
3. You update the embedding model. What must you do?

<details>
<summary>Answers</summary>

1. Keyword search needs the same words. Vector search looks at general meaning, and a code like `E1042` has almost no meaning for it.
2. The index finds 9 of the 10 results that an exact search would find.
3. Create all vectors again in a new index, test it, and switch. Never mix old and new vectors.

</details>

## Go deeper

- [HNSW paper](https://arxiv.org/abs/1603.09320), [pgvector](https://github.com/pgvector/pgvector), [Qdrant documentation](https://qdrant.tech/documentation/).
- [MTEB ranking](https://huggingface.co/spaces/mteb/leaderboard).

<!-- nav -->
← [15. Access control and secrets](15-access-and-secrets.md) | [Contents](README.md) | [17. RAG pipelines and how to evaluate them](17-rag-pipelines.md) →
<!-- /nav -->
