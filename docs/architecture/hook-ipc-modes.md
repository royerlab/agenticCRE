# Hook IPC Modes

Historical. This page records the 2026 choice between the one-shot `query()` path and the bidirectional client. `AgenticCREAgent.run_once()` now always drives a bidirectional `ClaudeSDKClient` (`src/agenticcre/agent.py`); see `docs/architecture/headless-delegation.md`.

How the `AgenticCREAgent` captures reasoning traces and audit logs, and why
the chosen implementation works reliably on HPC compute nodes.

## Background

The Claude Agent SDK supports **hook callbacks** — async Python functions that
fire before and after every tool use, subagent start/stop, etc. These are
registered via `ClaudeAgentOptions.hooks` and power the `ReasoningTrace`
(the paper-ready audit trail in `DesignResult.reasoning`).

The problem: hooks communicate back to the parent Python process via an IPC
socket. This socket is created by the SDK's `query()` or `ClaudeSDKClient`
machinery. In practice, two different transports are available, with very
different HPC behaviour.

---

## Option A — Bidirectional `ClaudeSDKClient` (IPC works, hangs on compute nodes)

```python
client = ClaudeSDKClient(options=options)
await client.connect(prompt=goal)
async for msg in client.receive_response():
    ...
```

**Pros:**
- Hook IPC socket stays open for the full session
- `pre_tool_use` / `post_tool_use` callbacks fire reliably
- `ReasoningTrace` is populated in real-time

**Cons (observed on SLURM compute nodes):**
- `receive_response()` hangs after `ResultMessage` and never terminates
- Root cause: bidirectional socket keeps the event loop alive waiting for
  the next message that never arrives (the subprocess has already exited)
- Requires manual timeout / cancellation logic to work around

**Status:** Works in interactive mode (`agenticcre stream`) where the process
stays alive for follow-up queries. Not used in one-shot `run()`.

---

## Option B — One-shot `query()` + post-hoc trace rebuild ✅ **Chosen in 2026, later superseded**

```python
async for msg in query(prompt=goal, options=options):
    agent._process_message(msg)  # captures tool calls from SDK messages
```

**Pros:**
- Terminates cleanly after `ResultMessage` — no hanging
- Tool call records (name, input, output) are captured directly from
  `AssistantMessage.content` (ToolUseBlock) and `UserMessage.content`
  (ToolResultBlock) — no IPC required
- `rebuild_from_tool_calls()` reconstructs a `ReasoningTrace` from those
  records after the run completes

**Cons:**
- Hook callbacks (`pre_tool_use` etc.) still fire "Stream closed" errors
  during the run — the IPC socket opens briefly then closes
- Trace is reconstructed post-hoc, so timing information and outcome details
  are approximate (tool_output present → "success", error key → "failure")
- No live reasoning updates during the run (only final trace)

**Implementation:**

```
query() run completes
    │
    ▼
agent._result.tool_calls = [
    {"tool_name": "mcp__optimization__decima_optimize",
     "tool_input": {...}, "tool_use_id": "xyz",
     "tool_output": "{best_sequence: ...}"},   ← captured from UserMessage
    ...
]
    │
    ▼
agent.get_reasoning_trace()
    │  calls hooks.rebuild_from_tool_calls(tool_calls)
    ▼
ReasoningCaptureHooks.rebuild_from_tool_calls()
    │  if self._trace.steps: return  ← no-op if IPC hooks fired
    │  else: build ReasoningStep per tool call
    ▼
ReasoningTrace.steps = [
    ReasoningStep(step_number=1, chosen_tool="decima_optimize",
                  task_category=DESIGN, outcome="success", ...)
    ...
]
```

The `rebuild_from_tool_calls()` method is a **no-op if IPC hooks already
populated the trace** — so it degrades gracefully when IPC works (e.g., in
future SDK versions that fix the "Stream closed" issue).

---

## Option C — Local socket / file-based hooks (not implemented)

Instead of the SDK's IPC socket, write hook events to a shared file or
local Unix socket that both the parent process and the Claude subprocess can
reach.

**Pros:**
- Full timing and live-update support
- Works even when the SDK IPC socket is broken

**Cons:**
- Requires monkey-patching the SDK hook dispatch or spawning a sidecar process
- Significant implementation complexity
- File-based approach has race conditions under parallel seeds

**Status:** Not implemented. Option B covers all current requirements.

---

## Summary

| | Option A | Option B ✅ (chosen in 2026, later superseded) | Option C |
|---|---|---|---|
| Terminates cleanly | ✗ hangs | ✓ | ✓ |
| IPC hooks fire | ✓ | ✗ (Stream closed) | ✓ |
| ReasoningTrace populated | real-time | post-hoc | real-time |
| HPC compute node | ✗ | ✓ | ✓ |
| Implementation complexity | low | low | high |

---

## Related Files

- [`src/agenticcre/hooks.py`](../../src/agenticcre/hooks.py) — `ReasoningCaptureHooks.rebuild_from_tool_calls()`
- [`src/agenticcre/agent.py`](../../src/agenticcre/agent.py) — `get_reasoning_trace()` calls `rebuild_from_tool_calls()`
- [`docs/architecture/execution-model.md`](execution-model.md) — where each component runs (login node vs SLURM)
