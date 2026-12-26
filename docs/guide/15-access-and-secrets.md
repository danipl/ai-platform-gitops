# 15. Access control and secrets

<!-- nav -->
← [14. Cost: caching, GPU usage, and FinOps](14-cost-optimization.md) | [Contents](README.md) | [16. Embeddings and vector search](16-embeddings-and-vector-search.md) →
<!-- /nav -->

> **In one sentence:** every person, service, and agent has its own identity with few permissions, and the real provider keys never leave the platform.

**You will learn**

- How users, services, and agents prove who they are.
- How to store and rotate secrets with GitOps.
- What is special about permissions for AI.

## The goal

![Identity flow](images/identity.svg)

Three rules explain the picture:

1. The **developer** never has a provider key. They have a short-lived company token.
2. The **gateway** adds the provider key at the last moment.
3. **Git** contains only a *reference* to the secret, never the value.

If a laptop is stolen, you block one user. You do not need to change the key for the whole company.

## Who is calling?

| Caller | Good identity | Avoid |
| --- | --- | --- |
| Person | Single sign-on (OIDC), token valid for hours | Shared password |
| Service in the cluster | Workload identity (Kubernetes ServiceAccount token) | Static key in an environment variable |
| CI job | OIDC token from the CI system | Long-lived key in CI settings |
| Tool that supports only API keys | *Virtual key* made by the gateway, with a budget and an end date | The real provider key |
| Agent | Its own identity, *plus* the user it works for | The admin account |

**OIDC** is a standard for login. A trusted server gives you a signed token, and others can check the signature. **Workload identity** is the same idea for programs: the platform proves which Pod is calling, so no password is needed.

## What may they do?

Authentication answers "who are you?". **Authorization** answers "what may you do?". For AI, you need more than "yes" or "no":

- **Which models?** For example, interns may not use the most expensive one.
- **Which data class?** Private data may go only to self-hosted models.
- **How much?** Tokens and budget.
- **Which tools?** An agent may read tickets, but not delete them.

Keep these rules in Git as code and review them like any other change.

### The most common AI leak: shared search

A company puts all documents into one vector database. An employee asks the chatbot about salaries. The search finds a private HR document, and the model gives a friendly summary.

The model did nothing wrong. The *search* ignored the permissions.

> [!IMPORTANT]
> Check permissions **in the search step**, before the text reaches the model. Never ask the model to keep a secret. If a text is in the context, treat it as visible to the user. OWASP calls this problem **Sensitive Information Disclosure**.

[Chapter 17](17-rag-pipelines.md) shows how to save access tags with each document.

## Secrets with GitOps

Git is the source of truth, but secrets must not be in Git. There are two common ways:

| Way | How it works | Good and bad |
| --- | --- | --- |
| **External store** (Vault, AWS Secrets Manager...) with *External Secrets Operator* | Git has a reference. An operator reads the value and creates a Kubernetes Secret | Central, easy rotation, audit. You need the store |
| **Encrypted in Git** (SOPS, Sealed Secrets) | Git has the encrypted value | Simple, no extra service. Rotation is manual, and the main key is critical |

```yaml
apiVersion: external-secrets.io/v1
kind: ExternalSecret
metadata:
  name: provider-keys
  namespace: ai-gateway
spec:
  refreshInterval: 1h
  secretStoreRef: { kind: ClusterSecretStore, name: company-store }
  target: { name: provider-keys }
  data:
    - secretKey: ANTHROPIC_API_KEY
      remoteRef: { key: ai-platform/anthropic, property: api_key }
```

Remember that a Kubernetes Secret is only *encoded*, not encrypted. Turn on encryption for etcd (the database of the cluster), and limit with RBAC who can read Secrets.

### Rotation without downtime

1. Create key B at the provider. Key A still works.
2. Save key B in the store. Wait until all gateway replicas use it.
3. Check that nobody uses key A any more.
4. Delete key A.

Practise this before you need it. In a real leak you have minutes, not days.

> [!CAUTION]
> If a key was pushed to Git, deleting the file is not enough. The history keeps it, and automatic programs search public repositories all the time. **Revoke the key first**, then clean the repository.

## Secrets and agents

An agent reads untrusted text and can run commands. So a secret inside its environment can leak through a trick in a web page ([chapter 20](20-ai-security.md)). Better options:

- Keep the secret **outside**. A small proxy adds the key to the request after it leaves the sandbox. The agent never sees it.
- Use tokens that live for minutes and are valid for one task only.
- Never write secrets into prompts. Prompts are stored in logs, traces, and caches.

When an agent works for a user, it should have the permissions of *both*: what the agent may do **and** what the user may do. If the user cannot open a file, the agent must not open it for them. If the agent uses one powerful account for everyone, any user can reach everything through it. This is known as the **confused deputy** problem.

## Audit

For each request, save: who, which application, which model and version, when, how many tokens, which tools, and the decision (allowed or blocked).

Do you also save the text of prompts and answers? They can contain personal data. A good default is **not** to save the text, or to save it with masking, short storage time, and limited access. Talk to your legal team, because laws such as the GDPR apply.

## Network borders

Identity is the first wall, the network is the second:

- `inference` accepts traffic only from `ai-gateway`.
- Agents and sandboxes have **no** internet by default. Allow single addresses.
- Only the gateway may call external providers.

## In this repository

[ADR-0001](../adr/ADR-0001-network-default-cni.md) and ADR-0002 already require default-deny network policies for platform namespaces. The admin account of Argo CD is still active for the local setup, and session 005 notes that it must be disabled when SSO exists. A secrets solution has no ADR yet. It is a good next candidate, because the gateway needs provider keys.

## Practice

1. Draw the path of a provider key in a system you know. On how many machines, files, and logs does it exist?
2. Write a NetworkPolicy that allows only the namespace `ai-gateway` to reach Pods in `inference` on port 8000. Test it with a temporary Pod in another namespace.
3. Write the list of steps for "our provider key was leaked". Who does what in the first 15 minutes?

## Check yourself

1. Why should developers not receive provider keys, even if you trust them?
2. A chatbot shows a private document. The team wants to add "do not show private data" to the system prompt. What do you say?
3. What is the confused deputy problem?

<details>
<summary>Answers</summary>

1. Keys get lost in laptops, scripts, and Git. You also cannot see who used a shared key, and you cannot stop one person.
2. That is not a real protection. The document must not reach the model. Filter by user permissions in the search step.
3. A program with many permissions is used by somebody with few permissions to do something they are not allowed to do.

</details>

## Go deeper

- [External Secrets Operator](https://external-secrets.io/latest/), [SOPS](https://getsops.io/), [Kubernetes Secrets good practices](https://kubernetes.io/docs/concepts/security/secrets-good-practices/).
- [SPIFFE](https://spiffe.io/): a standard for workload identity.

<!-- nav -->
← [14. Cost: caching, GPU usage, and FinOps](14-cost-optimization.md) | [Contents](README.md) | [16. Embeddings and vector search](16-embeddings-and-vector-search.md) →
<!-- /nav -->
