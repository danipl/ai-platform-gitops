# 18. Tool calling and MCP

<!-- nav -->
← [17. RAG pipelines and how to evaluate them](17-rag-pipelines.md) | [Contents](README.md) | [19. Agents, long tasks, and memory](19-agents-and-workflows.md) →
<!-- /nav -->

> **In one sentence:** tool calling lets a model ask your program to do something, and MCP is the common standard to connect tools to any AI application.

**You will learn**

- How tool calling really works.
- The ReAct loop, the heart of every agent.
- What MCP is, what changed in 2026, and how to run it on a platform.

## Tool calling

A model can only write text. It cannot read a file or call an API. With **tool calling** (also *function calling*), the model writes a *structured request*, and **your code** decides if it runs it.

1. You send the question plus a list of tools. Each tool has a name, a description, and a schema for its arguments.
2. The model answers: "call `get_logs` with `pod = web-1`".
3. **Your program** checks the request and runs the function.
4. You send the result back to the model.
5. The model writes the answer, or asks for another tool.

> [!IMPORTANT]
> The model never runs anything. Your code does. So your code is the place for permissions, limits, and checks.

### Writing good tools

The model chooses a tool only from its name and description. Write them like documentation for a new colleague.

| Bad | Good |
| --- | --- |
| `query(q)` "runs a query" | `get_pod_logs(namespace, pod, lines)` "Returns the last log lines of one Pod. Use it when a Pod crashes or restarts." |
| 80 small tools | 10 tools that match real tasks |
| Returns 5 MB of JSON | Returns 50 lines and says how to get more |
| Error: "failed" | Error: "Pod not found in namespace `dev`. Existing Pods: web-1, web-2" |

The error message is important. A good one lets the model correct itself.

## The ReAct loop

**ReAct** means *Reason + Act*. The model thinks, acts with a tool, looks at the result, and thinks again.

![ReAct loop](images/react-loop.svg)

This is the complete idea of an **agent**: *a model that uses tools in a loop until the goal is reached*. Here is a working loop with a fake model, so you can see all the parts:

```python
def get_pod_status(name):
    return {"web-1": "CrashLoopBackOff, last exit code 137 (OOMKilled)"}.get(name, "not found")

TOOLS = {"get_pod_status": get_pod_status}

def fake_model(messages):
    """A real model would decide this. Here we use simple rules."""
    if messages[-1]["role"] == "user":
        return {"tool": "get_pod_status", "args": {"name": "web-1"}}
    return {"answer": f"The Pod needs more memory. Evidence: {messages[-1]['content']}"}

def run_agent(question, max_steps=5):
    messages = [{"role": "user", "content": question}]
    for _ in range(max_steps):                       # limit 1: never loop forever
        reply = fake_model(messages)
        if "answer" in reply:
            return reply["answer"]
        if reply["tool"] not in TOOLS:               # limit 2: only known tools
            result = f"Unknown tool. Available: {list(TOOLS)}"
        else:
            result = TOOLS[reply["tool"]](**reply["args"])
        messages.append({"role": "tool", "content": result})
    return "Stopped: too many steps"

print(run_agent("Why is web-1 down?"))
```

Modern models have the "think" step built in, and SDKs offer the loop. But you should know it, because almost every agent problem is a problem in this loop.

## MCP: one standard for tools

Without a standard, each AI application needs its own code for each tool. The **Model Context Protocol** (MCP) defines one common language between AI applications and tools.

![MCP](images/mcp.svg)

| Word | Meaning |
| --- | --- |
| **Host** | The AI application, for example a coding agent |
| **Client** | The part of the host that speaks MCP |
| **Server** | Offers tools (actions), resources (data), and prompts (templates) |
| **Transport** | How they talk: *stdio* (local program) or *Streamable HTTP* (network) |

MCP does not make the model smarter, and it does not replace your API. It is an adapter: a clear, common way to offer your API to models.

### What changed in 2026

The version **2026-07-28** changed how servers are operated. This is good news for platform teams:

| Before | Since 2026-07-28 |
| --- | --- |
| Connection starts with a handshake, then a session with an ID | **No sessions.** Every request is complete by itself |
| Load balancer must send a client to the same Pod | Any Pod can answer any request |
| Server could send its own requests to the client | Server answers "input required", and the client asks again with the input |
| Long tasks were an experimental core function | Long tasks are an official **extension** (`io.modelcontextprotocol/tasks`) |

A request over HTTP now looks like this:

```http
POST /mcp HTTP/1.1
Content-Type: application/json
Accept: application/json, text/event-stream
MCP-Protocol-Version: 2026-07-28
Mcp-Method: tools/call
Mcp-Name: get_pod_logs

{"jsonrpc": "2.0", "id": 7, "method": "tools/call",
 "params": {
   "name": "get_pod_logs",
   "arguments": {"namespace": "dev", "pod": "web-1", "lines": 50},
   "_meta": {
     "io.modelcontextprotocol/protocolVersion": "2026-07-28",
     "io.modelcontextprotocol/clientCapabilities": {}}}}
```

The headers `Mcp-Method` and `Mcp-Name` let a gateway route, limit, and log calls without reading the body.

> [!NOTE]
> Many servers and clients still use older versions with sessions. Check what your SDKs support before you remove sticky sessions from a load balancer.

## Running tools on a platform

One developer with three local MCP servers is easy. A company with 200 developers needs structure:

1. **A catalog.** A list of approved servers with owner, version, and risk level.
2. **A gateway in front.** One place for login, allowed tools per team, rate limits, and logs. Many AI gateways can do this now.
3. **Real user identity.** The server must know *for whom* the agent works. MCP uses OAuth for HTTP servers. Never pass a user's token to other systems without a check.
4. **Pinned versions.** A tool description is part of the prompt. If a server changes it, it can change the behaviour of your agent. This is a supply chain risk.
5. **Isolation.** Run each server in its own container, without root, with network rules, and with few permissions.
6. **Read before write.** Start with tools that only read. Mark tools that change something, and ask a person first.

### The cost of tools

Every tool definition is sent with every request. 100 tools can use 20,000 tokens or more before the user says one word, and the model chooses worse when the list is long. Solutions: load only the tools for this task, let the model *search* for tools, and keep the order fixed, so that prompt caching works ([chapter 14](14-cost-optimization.md)).

## Tools for agents that talk to agents

MCP connects an agent to **tools**. For communication between **agents** of different teams or companies, there is another open protocol, **A2A** (Agent2Agent). You do not need it at the beginning. Inside one application, an agent can simply be offered to another one as a tool.

## Common mistakes

- Converting every API endpoint into one tool automatically.
- Returning huge results that fill the context window.
- Trusting the arguments. The model can write `../../etc/passwd`. Validate everything, like any user input.
- Installing MCP servers from the internet without a review.

## Practice

1. Change the Python agent: add a second tool `get_pod_memory_limit`, and let the fake model call both before it answers.
2. Write a small MCP server with an official SDK. Offer one read-only tool: "list the Pods of a namespace". Connect it to your coding agent.
3. Give this server a Kubernetes ServiceAccount that can only read Pods. Then ask the agent to delete one. What happens?

## Check yourself

1. Who runs the tool: the model, or your code? Why does this matter?
2. Why is an MCP server from 2026 easier to scale on Kubernetes?
3. An agent has 120 tools and often chooses the wrong one. What do you do?

<details>
<summary>Answers</summary>

1. Your code. So all security checks belong in your code, not in the prompt.
2. There are no sessions. Each request contains everything, so a normal load balancer can send it to any replica.
3. Offer fewer tools per task, improve names and descriptions, join tools that belong together, or let the model search for tools.

</details>

## Go deeper

- [ReAct paper](https://arxiv.org/abs/2210.03629).
- [MCP specification 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28) and [its changes](https://modelcontextprotocol.io/specification/2026-07-28/changelog).
- [Writing effective tools for agents](https://www.anthropic.com/engineering/writing-tools-for-agents).

<!-- nav -->
← [17. RAG pipelines and how to evaluate them](17-rag-pipelines.md) | [Contents](README.md) | [19. Agents, long tasks, and memory](19-agents-and-workflows.md) →
<!-- /nav -->
