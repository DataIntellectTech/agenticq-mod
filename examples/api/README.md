# agenticq from a program

Three clients, against `examples/run.sh equities`. Each acts as a person of the policy: what it
can read, and what it is refused, is what that person would see in the chat.

| file | how | for |
|---|---|---|
| `ask.py` | `POST /api/agent`, server-sent events | asking the agent a question from Python, watching each step, and getting the answer with its receipts and the check of its numbers. Standard library only |
| `calls.sh` | `POST /api/{call}`, JSON | a program that brings its own logic and uses agenticq's tools: a session, the brief, a query and its receipt, a refusal and its fix, a check of an answer's numbers. curl and jq |
| `client.q` | kdb IPC to agenticq's q process | the same calls from q: `` h(`.agenticq;call;args) `` |

```bash
AGENTICQ_PASSWORD=demo examples/api/ask.py "What was NVDA's VWAP on 2026.10.08?" --user quant1
AGENTICQ_PASSWORD=demo examples/api/calls.sh quant1
q examples/api/client.q -port 8090 -user quant1 -pass demo
```

`AGENTICQ_URL` points `ask.py` and `calls.sh` at another edge (the default is
`http://localhost:8080`). Behind SSO, a program signs in with an OIDC bearer token instead of a
password: `AGENTICQ_TOKEN` for `ask.py`.

The same tools are at `/mcp` for MCP clients, such as Claude Code or Claude Desktop (the
[README](../../README.md)).
