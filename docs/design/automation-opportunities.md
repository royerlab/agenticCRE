# Automation Opportunities

Identified during session wrap-up (Mar 2026). These are repetitive patterns
in the codebase that could be automated as Claude Code skills or CI checks.

---

## 1. MCP Tool-Count Drift Detector (`/check-mcp-tool-counts`)

**Problem**: The MCP server files each maintain a list of tools. Tests assert
specific counts (e.g., `len(server.tools) == 12`). When a new tool is added to
the server function but not the factory list — or vice versa — tests fail with
a confusing count mismatch, not a missing-function error.

**Proposed skill**: `/check-mcp-tool-counts`
- Grep each MCP server file for `@tool` decorators and function definitions
- Compare against the factory `list_tools()` output
- Compare against test assertions in `test_mcp_servers.py`
- Report any drift between the three sources

**Files to scan**:
- `src/agenticcre/mcp/prediction_server.py`
- `src/agenticcre/mcp/optimization_server.py`
- `src/agenticcre/mcp/analysis_server.py`
- `src/agenticcre/mcp/discovery_server.py`
- `tests/unit/test_mcp_servers.py`

---

## 2. Mock-Patch Target Validator (`/validate-mock-patches`)

**Problem**: `unittest.mock.patch("a.b.C")` silently creates a new attribute
when `C` doesn't exist at module scope in `a.b` — the patch has no effect and
the test passes vacuously (false green). This is exactly what happened with
`test_compat_updated.py` patching `agenticcre.sdk.compat.AgenticCREAgent` when
that name was only a local import inside `__init__`.

**Proposed skill**: `/validate-mock-patches`
- Grep all test files for `patch("agenticcre...` strings
- For each patch target `"a.b.C"`, import `a.b` and check `hasattr(module, "C")`
- Report any patch targets that don't exist at module scope (likely false-green)

**Related principle**: Prefer lazy initialization and dependency injection to
eliminate the need for module-scope patching altogether.

---

## 3. MCP Prefix Coverage Reviewer

**Problem**: `hooks.py` uses `_categorize_tool()` and `_strip_mcp_prefix()` to
map MCP tool names (`mcp__server__tool_name`) to risk tiers and task categories.
When a new tool is added to an MCP server, it may not appear in
`TOOL_RISK_CLASSIFICATION` in `prompts.py` or in the `_categorize_tool()`
pattern map, causing the tool to fall through to the `EXPLORATION` (LOW risk)
default — silently wrong for GPU/destructive tools.

**Proposed agent**: After any MCP server edit, run a cross-check:
- Extract `@tool` names from all server files
- Check each name against `TOOL_RISK_CLASSIFICATION` keys in `prompts.py`
- Check each name against patterns in `_categorize_tool()` in `hooks.py`
- Report gaps (tools that will fall through to defaults)

**Files to check**:
- `src/agenticcre/mcp/*.py` (source of truth for tool names)
- `src/agenticcre/sdk/prompts.py` (`TOOL_RISK_CLASSIFICATION`)
- `src/agenticcre/hooks.py` (`_categorize_tool`)

---

## 4. ClaudeSDKClient Turn-Loop Documentation Skill

**Problem**: The pattern for handling `AskUserQuestion` and other bidirectional
SDK interactions requires a specific `ClaudeSDKClient` turn-loop inside
`StreamingUI`. This pattern is subtle (you can't just call `query()` — you need
`receive_response()` + `send_message()` for multi-turn), and will need to be
re-implemented or explained each time a new interactive agent is built.

**Proposed skill**: `/claude-sdk-bidirectional`
- Documents the turn-loop pattern for `ClaudeSDKClient`
- Explains when to use `query()` (one-shot) vs `ClaudeSDKClient` (multi-turn)
- Includes the `AskUserQuestion` response injection pattern from `stream.py`
- References `docs/architecture/hook-ipc-modes.md` for hook IPC context

**Reference implementation**: `src/agenticcre/cli/stream.py` — `StreamingUI._run_agent_loop()`

---

## Priority

| # | Effort | Impact | Priority |
|---|--------|--------|----------|
| 2 (mock-patch validator) | Low | High — prevents false-green tests | P0 |
| 1 (MCP tool-count drift) | Medium | High — catches silent regressions | P1 |
| 3 (MCP prefix coverage) | Medium | Medium — correctness of risk tiers | P1 |
| 4 (SDK turn-loop docs) | Low | Medium — developer experience | P2 |
