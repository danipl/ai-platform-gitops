# 24. Evals and CI/CD for models and prompts

<!-- nav -->
← [23. Observability for AI](23-observability.md) | [Contents](README.md) | [25. Capstone: put it all together](25-capstone.md) →
<!-- /nav -->

> **In one sentence:** evals are the tests of AI systems, and they let you change a prompt or a model with the same safety as normal code.

**You will learn**

- How to test software that gives different answers each time.
- How to use an LLM as a judge without fooling yourself.
- How to build a release pipeline for prompts and models with GitOps.

## Why normal tests are not enough

A normal test says: `assert answer == "42"`. With an LLM:

- Many different answers are correct.
- The same input can give different outputs.
- A small change in the prompt can improve 10 cases and break 3 others that you did not look at.

An **eval** (evaluation) runs many examples and gives a *score*, for example "87% correct". You compare it with the score of the current version.

## Three types of checks

![Types of evaluation](images/eval-pyramid.svg)

**1. Code checks.** Fast, free, and always the same. Is the JSON valid? Did it call the right tool? Does the answer contain the right number? Use them as much as possible.

**2. LLM as a judge.** Another model reads the answer and gives a grade. Good for things that code cannot check: "Is this polite?", "Is every statement supported by the source?"

**3. People.** Slow and expensive, but the real truth. Use them for a small sample and to control the judge.

## Build your first dataset

1. Take 20 to 50 **real** cases from logs, support tickets, or your own use.
2. Include normal cases, difficult cases, and cases where the right answer is "no" or "I do not know".
3. For each case, write what a good answer *must* contain.
4. Save it in Git, next to the prompt.
5. **Every production mistake becomes a new case.** After some months, this dataset is worth more than your prompt.

Example of one case:

```json
{"id": "k8s-017",
 "input": "My Pod stops with exit code 137. Why?",
 "must_contain": ["memory"],
 "must_not_contain": ["reinstall"],
 "judge": "Does the answer say how to check the memory limit?",
 "tags": ["kubernetes", "debugging"]}
```

## A small eval runner

```python
import math

cases = [
    {"input": "exit code 137?", "must": ["memory"], "must_not": ["reinstall"]},
    {"input": "exit code 0?", "must": ["success"], "must_not": []},
    {"input": "price of a GPU?", "must": ["do not know"], "must_not": ["$"]},
]

def app(question):  # replace this with your real application
    return {"exit code 137?": "The container used too much memory.",
            "exit code 0?": "The program finished with success.",
            "price of a GPU?": "It costs $3 per hour."}[question]

def check(case):
    answer = app(case["input"]).lower()
    complete = all(word in answer for word in case["must"])
    forbidden = any(word in answer for word in case["must_not"])
    return complete and not forbidden

def confidence_95(passed, n):
    """Wilson interval: the range where the true pass rate probably is.
    p is the observed pass rate; z = 1.96 is the standard factor for 95% confidence."""
    z, p = 1.96, passed / n
    middle = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return round(middle - half, 2), round(middle + half, 2)

passed = sum(check(c) for c in cases)
print(f"{passed}/{len(cases)} passed")                       # 2/3 passed
print("86% of  50 cases:", confidence_95(43, 50))            # 86% of  50 cases: (0.74, 0.93)
print("85% of 400 cases:", confidence_95(340, 400))          # 85% of 400 cases: (0.81, 0.88)
```

The last two lines are important. With 50 cases, "86%" really means "somewhere between 74% and 93%". So a change from 84% to 88% can be pure luck. **Small datasets find big problems. Small differences need large datasets.**

## LLM as a judge: use it carefully

Judges have known weaknesses:

| Weakness | Protection |
| --- | --- |
| Prefers long answers | Say in the instructions that length does not matter |
| Prefers the first of two answers | Test both orders |
| Prefers its own style | Use a different model as the judge |
| Unclear grades like "7 out of 10" | Ask yes/no questions, one topic at a time |

> [!IMPORTANT]
> Check the judge before you trust it. Let a person grade 50 answers, and compare. If judge and person agree in fewer than about 85% of the cases, improve the instructions of the judge first.

## Evaluating agents

For an agent, the final answer is not enough. Look at:

- **Result:** is the goal reached? Check the real state ("does the file exist?"), not what the agent says.
- **Way:** did it use forbidden tools? How many steps?
- **Cost:** tokens and time per solved task.
- **Reliability:** run each case several times. An agent that succeeds in 70% of the runs is not finished.

If one step works in 95% of cases, a chain of 10 such steps works in only 0.95¹⁰ ≈ 60%. This is why long agent tasks are difficult.

## Everything is a version

An answer depends on many things. If you do not save the versions, you can never repeat a problem:

| Part | How to version it |
| --- | --- |
| Prompt | File in Git |
| Model | Exact version or hash, never "latest" |
| Settings | Temperature, limits: in Git |
| Tools and their descriptions | Version of the MCP server |
| RAG index | Date + embedding model + chunk settings |
| Eval dataset | In Git, or a versioned file in storage |

For external providers, use a dated model version if they offer one. Providers also retire old models. Track these dates, and test the next version early.

## The pipeline

![CI/CD for prompts and models](images/cicd.svg)

1. **Pull request.** Somebody changes a prompt, a model version, or an engine flag.
2. **Fast tests** (under 5 minutes): format, rules, and 20 important cases.
3. **Full eval:** all cases, quality **and** cost **and** latency. The result appears in the pull request as a comparison with the current version.
4. **Merge.** Argo CD brings the change to the test environment.
5. **Canary:** 5% of real traffic. Compare quality signals, not only errors.
6. **100%**, or back with `git revert`.

A clear rule for the gate, for example:

- No critical case may fail (security, legal).
- Total score not more than 2 points lower than now.
- Cost per request not more than 10% higher.
- p95 TTFT inside the target.

> [!TIP]
> A gate with random results makes people angry, and then they ignore it. Run unstable cases three times and use the majority. Separate "must pass" cases from "watch" cases.

### Models in GitOps

Weights are too large for Git. Store them in object storage, in a model registry (such as MLflow), or as OCI images in your container registry. Git has only the **reference** with an exact hash:

```yaml
model:
  uri: oci://registry.example.com/models/llama-3.1-8b-fp8
  digest: sha256:4f8c...   # a tag can move, a digest cannot
engine:
  image: vllm/vllm-openai@sha256:91ab...
```

So the usual GitOps promise stays true: the Git history tells you exactly what was running last Tuesday.

### Should prompts live in Git or in a tool?

*Git* gives reviews, history, and one pipeline. *Prompt tools* let people without Git knowledge edit and test. A good compromise: edit in the tool, but publish through a pull request.

## Online evaluation

Offline evals use known cases. Real users always do something new. So also:

- Grade 1% of the production answers with the judge, and watch the trend.
- Run **A/B tests** for important changes: half of the users get version B, and you compare a business number (solved tickets), not only the judge score.
- Look at 20 real conversations every week. No tool replaces this.

## Common mistakes

- "We tried five questions, and it looks better."
- Developing the prompt with the same cases that you use for the final score.
- Only one total number. A good average can hide that all Spanish questions fail. Use tags.
- Evaluating the model, but not the complete application.

## Practice

1. Write 20 cases for something that you use every day, such as a prompt for commit messages.
2. Run them with the current prompt and with a new one. Is the difference larger than the luck range?
3. Add the runner to a GitHub Actions workflow that writes the result in the pull request.

## Check yourself

1. The score goes from 82% to 85% with 40 cases. Do you release?
2. How do you know that your judge is good?
3. Why is "latest" dangerous for a model version?

<details>
<summary>Answers</summary>

1. The difference is one case. That is luck, not proof. Look at the single cases that changed, and add more cases.
2. Compare it with grades from people on the same answers.
3. The model can change without a change in Git. Answers become different, and nobody knows why. You also cannot go back.

</details>

## Go deeper

- [Your AI product needs evals](https://hamel.dev/blog/posts/evals/) by Hamel Husain.
- [Judging LLM-as-a-judge](https://arxiv.org/abs/2306.05685).
- [promptfoo](https://www.promptfoo.dev/docs/intro/), [Inspect](https://inspect.aisi.org.uk/), and [MLflow](https://mlflow.org/docs/latest/).

<!-- nav -->
← [23. Observability for AI](23-observability.md) | [Contents](README.md) | [25. Capstone: put it all together](25-capstone.md) →
<!-- /nav -->
