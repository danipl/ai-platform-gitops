# 1. The big picture

<!-- nav -->
[Contents](README.md) | [2. How an LLM works](02-how-llms-work.md) →
<!-- /nav -->

> **In one sentence:** an AI platform is the shared system that lets many teams use AI models safely, quickly, and at a known cost.

**You will learn**

- What an AI platform engineer does, and how the job differs from similar jobs.
- The layers of an AI platform.
- What happens to one request, step by step.

## The problem

Imagine a company with 20 teams. Every team wants to use AI models. Without a platform, this happens:

1. Each team buys its own API key. Some keys end up in Git.
2. Nobody knows who spends the money.
3. One team rents a GPU server and uses it 5% of the time.
4. A provider has an outage, and four products stop working.
5. Somebody changes a prompt, and answers get worse. Nobody notices for two weeks.

An AI platform solves these problems once, for everyone.

## Three jobs that sound the same

| Job | Main question | Typical work |
| --- | --- | --- |
| Machine learning engineer | "Is the model good?" | Data, training, model quality |
| AI engineer | "Is the AI product useful?" | Prompts, RAG, agents, evaluation |
| **AI platform (or infrastructure) engineer** | "Can everybody run AI safely, fast, and cheaply?" | GPUs, serving, gateways, cost, security, CI/CD |

The borders are not strict. A good platform engineer understands enough of the other two jobs to build the right tools for them. That is why this guide also covers RAG, agents, and training.

If you come from platform engineering, you already have half of the skills: Kubernetes, GitOps, networking, observability, and security. The new half is how models behave on GPUs, and how to operate software that does not always give the same answer.

## The layers

![The layers of an AI platform](images/platform-map.svg)

Read the picture from top to bottom:

- **Users and apps** send requests. A user can be a person or a program.
- **The AI gateway** is the front door. It checks who you are, counts tokens, and chooses a model.
- **Knowledge and tools** give the model facts it does not know and actions it can take.
- **Inference servers** run the model. *Inference* means using a trained model to produce an answer.
- **Kubernetes** places the servers on machines and restarts them when they fail.
- **GPUs** do the calculations.

Two columns touch every layer: **observability** (can we see what happens?) and **quality** (are the answers good?).

## The journey of one request

![The journey of one request](images/request-journey.svg)

A developer asks a coding agent: *"Why does this test fail?"*

1. The **client** sends the text to one internal URL.
2. The **gateway** checks the key and the remaining quota.
3. The **router** chooses a model, and then a replica (one running copy) of that model.
4. The request may wait in a **queue** if all replicas are busy.
5. **Prefill:** the GPU reads the whole prompt.
6. **Decode:** the GPU writes the answer, one token at a time. A *token* is a small piece of text.
7. The answer is **streamed**: the user sees each piece as soon as it exists.
8. The gateway **records** tokens, cost, and timing.

Almost every chapter in this guide improves one of these eight steps.

## How AI workloads break your habits

| Habit from normal web services | Why it fails with LLMs | Chapter |
| --- | --- | --- |
| Round-robin load balancing | Each replica has a different cache in memory | [7](07-prefix-caching-and-disaggregation.md) |
| Autoscaling on CPU usage | The CPU is almost idle while the GPU is full | [11](11-serving-and-autoscaling.md) |
| New Pods start in seconds | Loading a big model can take minutes | [11](11-serving-and-autoscaling.md) |
| Rate limits per request | One request can cost 1,000 times more than another | [13](13-ai-gateways.md) |
| Tests check for one exact output | The same question can give different correct answers | [24](24-evals-and-cicd.md) |
| Input is data, code is code | Text inside a document can act like an instruction | [20](20-ai-security.md) |

> [!TIP]
> Keep this table in mind. In interviews, "where do normal patterns break?" is a very common question for platform engineers who move to AI.

## In this repository

This repository builds an internal AI platform step by step. [ADR-0002](../adr/ADR-0002-gitops-argocd.md) already describes the target: developers and agents call a **common AI gateway**, which sends requests to a **shared vLLM deployment** or to external providers. The guide explains the theory. The repository is where you practise it.

## Practice

1. Draw the eight steps from memory on paper. Compare with the picture.
2. For each step, write one thing that can fail. Keep the list. You will add solutions as you read.

## Check yourself

1. What is the difference between an AI engineer and an AI platform engineer?
2. Which two steps of the journey run on the GPU?
3. Why is a limit of "100 requests per minute" not enough for an LLM API?

<details>
<summary>Answers</summary>

1. The AI engineer makes one AI product useful. The platform engineer makes it possible for many teams to run AI safely, fast, and at a known cost.
2. Prefill and decode.
3. Requests have very different sizes. One can use 50 tokens and another 100,000. You must also limit tokens or money.

</details>

<!-- nav -->
[Contents](README.md) | [2. How an LLM works](02-how-llms-work.md) →
<!-- /nav -->
