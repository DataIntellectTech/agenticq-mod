# Agent files for agenticq

Instructions that teach an AI agent to answer questions through agenticq's MCP server. The
folder is laid out as a project: run `claude` (or another agent) inside it, or copy its contents
into your own project.

| File | For | What it does |
|---|---|---|
| `AGENTS.md` | Any agent that reads `AGENTS.md` (Codex, Cursor, Copilot, ...) | The ground rules and the method: act as the signed-in user, never probe, read refusals, compute in q, `check`, cite receipts |
| `CLAUDE.md` | Claude Code | Imports `AGENTS.md`, plus the Claude Code tool names, the skill and the subagent |
| `.mcp.json` | Claude Code | Connects to agenticq's edge at `http://localhost:8080/mcp` |
| `.claude/skills/agenticq/SKILL.md` | Claude Code | The `agenticq` skill: every tool, the method, follow-ups |
| `.claude/skills/agenticq/refusals.md` | Claude Code | The skill's reference: refusal fields and kinds, the fixes agenticq offers, plan verdicts |
| `.claude/agents/agenticq-analyst.md` | Claude Code | A subagent that may use only agenticq's tools and returns its answer with receipts and check counts |

## Use it

```bash
# 1. start agenticq and its edge (README.md: a qsp server, then agenticq up), here with
#    [auth] user = "ops_lead" in agenticq.toml for one person on their own machine
.venv/bin/agenticq up

# 2. run Claude Code in this folder: it reads CLAUDE.md, .mcp.json, the skill and the subagent
cd agents && claude
```

To use them in another project, copy them in:

```bash
cp -r agents/{AGENTS.md,CLAUDE.md,.mcp.json,.claude} /path/to/project/
```

or install the skill for all your projects:

```bash
cp -r agents/.claude/skills/agenticq ~/.claude/skills/
claude mcp add --transport http agenticq http://localhost:8080/mcp
```

Change the URL in `.mcp.json` if the edge is elsewhere. With the edge's `--user`, every request is
that user; behind an SSO proxy (`--auth-header`), the proxy supplies the user; with OIDC
(`--oidc-issuer`), the client signs in with a bearer token; with basic auth (`--users-file`), add
`"headers": {"Authorization": "Basic ..."}` to the server's entry.

## How these relate to the server's own instructions

agenticq already sends its method to every MCP client: `primer.md` as the server's MCP
`instructions`, and `primer.md` plus qsp's q primer from the `primer` tool. These files restate
the method where each kind of agent looks for it, so it applies whether or not a client shows the
server's instructions. `primer.md` stays the source: change the method there first, then here.

`test.csv` checks that every `mcp__agenticq__` tool these files name is one the server offers.

## Guidance for the server's agent

`guidance/` holds what the browser chat's agent should know of a dataset - its terms of art,
traps and conventions - for `[agent] guidance` in agenticq.toml. agenticq's own prompt is
domain-neutral; `guidance/equities.md` is the one for market data.
