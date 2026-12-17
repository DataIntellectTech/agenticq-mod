@AGENTS.md

## In Claude Code

- The tools are `mcp__agenticq__<tool>`. `.mcp.json` here connects to the edge at `http://localhost:8080/mcp`;
  start agenticq and its edge first (`README.md`) and run `/mcp` to check it is connected.
- The `agenticq` skill (`.claude/skills/agenticq/`) has the full method and, in `refusals.md`,
  every refusal kind and the fixes agenticq offers. Use it for any question about the data.
- For a long or multi-part investigation, hand it to the `agenticq-analyst` subagent
  (`.claude/agents/`): it can only use agenticq's tools, and returns the answer with its receipts.
- Use agenticq's tools for the data, not Bash, Read or any other route to the database or its
  files.
