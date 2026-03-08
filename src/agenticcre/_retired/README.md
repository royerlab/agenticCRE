# Retired Infrastructure

These files are superseded by the Claude Agent SDK migration. They are preserved
here for reference but are no longer actively maintained.

## What was retired and why

| Retired File | Replaced By | Reason |
|---|---|---|
| `client.py` | `src/agenticcre/agent.py` | Custom 1300-line agent loop replaced by Claude Agent SDK `ClaudeSDKClient` |
| `registry.py` | `src/agenticcre/mcp/` | Manual tool registry replaced by 4 in-process MCP servers |
| `llm/` | Claude Agent SDK | Multi-provider LLM abstraction (~1200 lines) no longer needed; SDK handles LLM |

## Can I still use the old code?

The old `AgenticCREClient` from `client.py` is still importable from its original
location (`agenticcre.sdk.client`) and continues to work. It is not deleted, only
copied here for documentation. The `MetaAgentCompat` layer with `use_sdk="legacy"`
routes to the old client.

## Migration date

March 2026 — Claude Agent SDK v0.1.45+
