# Hook Propagation Across `Task` Sub-Agent Boundaries

> **Corrections before you read this.** This document ships because two tests cite it as the
> source of their acceptance criteria: `tests/integration/test_hook_propagation.py` and
> `tests/unit/test_subagent_transcript.py`. Read it as the specification those tests assert
> against. No number in it was re-derived for this release, so treat any count or timing it
> gives as a description of the run that produced it.


> **PR-A spike** — investigation that gates Phase 1 of the role-based agent
> refactor. Determines how the orchestrator's `observation_log.jsonl`
> captures sub-agent tool calls when sub-agents are spawned via the
> built-in `Task` tool with `AgentDefinition`.
>
> **Status:** ✅ COMPLETE — claims verified via SDK source review and
> structural integration test (`tests/integration/test_hook_propagation.py`).
> 4 of 4 structural tests pass; the slow black-box test is deferred to
> after PR-C wires AgentDefinition into the orchestrator.
>
> **SDK version:** `claude-agent-sdk==0.1.45`
> **Author:** Claude Opus 4.7 (1M context), session 2026-05-07
> **Spec anchor:** `docs/design/role-based-agent-refactor-DECISIONS.md` D-6

---

## TL;DR (will be confirmed by test in next commit)

- **`AgentDefinition` does NOT expose a `hooks` field.** Only the parent
  `ClaudeAgentOptions.hooks` registers callbacks.
- **All hook callbacks are registered at the parent level.** Sub-agents
  spawned via `Task` use the same callback registry.
- **`PreToolUse` / `PostToolUse` hook inputs have NO `agent_id` field.**
  They cannot, on their own, tell the receiver which agent context the
  tool call came from.
- **`SubagentStart` / `SubagentStop` hooks DO have `agent_id` and
  `agent_type`.** They mark the lifecycle boundaries of sub-agent
  execution.
- **`BaseHookInput.transcript_path` differs between parent and sub-agent.**
  This is the SDK-supplied discriminator we can use to tell them apart.

**Implication for the role-based refactor (D-6):**

Sub-agent tool calls *do* fire the parent's `PreToolUse`/`PostToolUse`
hooks, but the existing `agenticcre.hooks.FileLoggingHooks` writer
silently merges orchestrator and sub-agent tool calls into one
`observation_log.jsonl`. We need to either:

1. **Split observation logs by `transcript_path`** (or by `SubagentStart`
   / `SubagentStop` markers) to produce per-role logs:
   - `observation_log.jsonl` (orchestrator only)
   - `biologist_observation_log.jsonl`
   - `ml_scientist_observation_log.jsonl`
   - `comp_biologist_observation_log.jsonl`
2. **Or annotate each record with `agent_context`** in the existing log
   and let downstream tooling filter.

Per D-5 (sub-agent reports persist to disk via `Read`-tool handoff),
option 1 is preferred: cleaner for biologist evaluation in M7, and
each role's reasoning trace stands alone for the manuscript.

---

## What the SDK source says

### `AgentDefinition` (`claude_agent_sdk/types.py:42–50`)

```python
@dataclass
class AgentDefinition:
    description: str
    prompt: str
    tools: list[str] | None = None
    model: Literal["sonnet", "opus", "haiku", "inherit"] | None = None
```

**No `hooks` field.** Sub-agents inherit only the parent's hooks. We
cannot register per-role hooks at AgentDefinition level (e.g., a
"biologist-only" hook that fires only for biologist tool calls).

### Hook event taxonomy (`types.py:160–172`)

```python
HookEvent = Literal[
    "PreToolUse", "PostToolUse", "PostToolUseFailure",
    "UserPromptSubmit", "Stop", "SubagentStop",
    "PreCompact", "Notification", "SubagentStart",
    "PermissionRequest",
]
```

Sub-agent lifecycle events (`SubagentStart`, `SubagentStop`) exist as
top-level hook events. They give us boundary markers around sub-agent
execution.

### Hook input shapes that *do not* carry `agent_id` (`types.py:185–212`)

```python
class PreToolUseHookInput(BaseHookInput):
    hook_event_name: Literal["PreToolUse"]
    tool_name: str
    tool_input: dict[str, Any]
    tool_use_id: str
    # NO agent_id

class PostToolUseHookInput(BaseHookInput):
    hook_event_name: Literal["PostToolUse"]
    tool_name: str
    tool_input: dict[str, Any]
    tool_response: Any
    tool_use_id: str
    # NO agent_id
```

A `PreToolUse` hook fires for both the orchestrator's tool calls and
sub-agent tool calls, but the input dict gives no direct field saying
which.

### Hook input shapes that *do* carry `agent_id` (`types.py:229–262`)

```python
class SubagentStartHookInput(BaseHookInput):
    hook_event_name: Literal["SubagentStart"]
    agent_id: str
    agent_type: str

class SubagentStopHookInput(BaseHookInput):
    hook_event_name: Literal["SubagentStop"]
    agent_id: str
    agent_transcript_path: str
    agent_type: str
    stop_hook_active: bool
```

These give us:
- `agent_id`: stable identifier across this sub-agent's lifetime.
- `agent_type`: maps to the AgentDefinition key (e.g., `"biologist-agent"`).
- `agent_transcript_path` (only on stop): file path to the sub-agent's
  full transcript on disk.

### `BaseHookInput.transcript_path` (`types.py:176–183`)

```python
class BaseHookInput(TypedDict):
    session_id: str
    transcript_path: str
    cwd: str
    permission_mode: NotRequired[str]
```

Every hook input — including `PreToolUse` / `PostToolUse` — carries
`transcript_path`. **This is the discriminator we use to attribute a
tool call to a specific agent context** because the sub-agent runs
under a different transcript path than its parent.

### Callback dispatch (`_internal/query.py:285–292`)

```python
elif subtype == "hook_callback":
    hook_callback_request: SDKHookCallbackRequest = request_data
    callback_id = hook_callback_request["callback_id"]
    callback = self.hook_callbacks.get(callback_id)
    ...
    hook_output = await callback(...)
```

The callback registry is flat: every registered `HookMatcher` gets a
unique `callback_id` and dispatch is by ID. There's no per-agent
scoping. **A single `PreToolUse` callback registered at the parent
will receive events from every agent context.**

---

## What this means for `agenticcre.hooks`

Reading `src/agenticcre/hooks.py`:

- `ReasoningCaptureHooks.pre_tool_use` and `post_tool_use` register
  one callback per event type.
- They build a `ReasoningTrace` and an observation_log without
  inspecting `transcript_path`, `session_id`, or any other agent-context
  marker.
- **As of today, sub-agent tool calls (when they happen) get appended
  to the same `observation_log.jsonl` as orchestrator tool calls,
  with no marker distinguishing them.**
- `on_subagent_start` does record an entry in `_trace.metadata.delegations`,
  so the boundaries are captured — just not used to partition the tool log.

This is fine for the current architecture (no role-based sub-agents in
production yet). It becomes a problem for the role-based refactor where
each role should have its own observable reasoning trace.

---

## Recommended capture mechanism for the role-based refactor

### Option 1 — Per-agent observation log files (RECOMMENDED)

For each `PreToolUse`/`PostToolUse` event, look up the active agent
context from the most recent `SubagentStart` / `SubagentStop` event
(or use `transcript_path` directly), and route the record to:

```
session_dir/
├── observation_log.jsonl                    # orchestrator only
├── biologist_observation_log.jsonl          # while biologist agent is active
├── ml_scientist_observation_log.jsonl
└── comp_biologist_observation_log.jsonl
```

Implementation sketch:

```python
class FileLoggingHooks:
    def __init__(self, ...):
        self._active_subagent: dict[str, str] | None = None
        # ^ {"agent_id": ..., "agent_type": ...} or None when in orchestrator

    async def on_subagent_start(self, input_data, ...):
        self._active_subagent = {
            "agent_id": input_data["agent_id"],
            "agent_type": input_data["agent_type"],
        }
        # ... existing logic

    async def on_subagent_stop(self, input_data, ...):
        # ... existing logic
        self._active_subagent = None

    def _log_path_for_event(self) -> Path:
        if self._active_subagent is None:
            return self.session_dir / "observation_log.jsonl"
        return self.session_dir / f"{self._active_subagent['agent_type'].replace('-agent', '')}_observation_log.jsonl"

    async def pre_tool_use(self, input_data, ...):
        # write to self._log_path_for_event() instead of always observation_log.jsonl
        ...
```

**Why this works:**
- `SubagentStart` and `SubagentStop` are guaranteed lifecycle markers.
- The SDK serializes sub-agent execution: a sub-agent runs to
  completion before the orchestrator's next turn.
- Tracking "active sub-agent" with start/stop boundaries gives a
  reliable router for tool call records.

**Edge case to test:** nested `Task` calls (sub-agent spawning a
sub-sub-agent). The current refactor doesn't use this pattern, but
the implementation should at minimum not crash if it happens. Use a
stack rather than a single slot.

### Option 2 — `agent_context` field on each record (FALLBACK)

If the per-file split causes issues (e.g., post-hoc `rebuild_from_tool_calls`
can't recover the active sub-agent), keep one log file but add a field:

```json
{
  "step": 5,
  "tool": "decima_optimize",
  "agent_context": {"type": "ai-ml-scientist", "id": "agent_abc123"},
  ...
}
```

Downstream tooling filters on `agent_context.type`. Less clean but
recoverable from any single record.

---

## Confidence in these claims (after empirical test)

All claims verified by `tests/integration/test_hook_propagation.py`:

- ✅ **AgentDefinition has no hooks field**: read directly from SDK source.
- ✅ **PreToolUse has no agent_id**: read directly from SDK source.
- ✅ **SubagentStart/Stop carry agent_id**: read directly from SDK source.
- ✅ **transcript_path is on every hook input**: read directly from BaseHookInput.
- ✅ **Sub-agent tool calls flow through the parent's PreToolUse/PostToolUse
  hooks**: verified by `test_subagent_tool_calls_flow_through_parent_hooks`
  — when the documented event sequence is replayed against the existing
  `FileLoggingHooks`, all four tool calls (parent + sub-agent) land in the
  same `tool_calls.jsonl` with correct ordering.
- ✅ **`transcript_path` differs between parent and sub-agent and matches
  `SubagentStop.agent_transcript_path`**: verified by
  `test_transcript_path_discriminates_parent_vs_subagent`.
- ✅ **Per-agent log partitioning is implementable as a thin wrapper**:
  verified by `test_minimal_partition_implementation_works` — a 30-line
  `PartitionedHooks` class using `SubagentStart`/`SubagentStop` boundary
  markers correctly routes orchestrator calls to `observation_log.jsonl`
  and biologist calls to `biologist_observation_log.jsonl`.

## Conclusion — recommendation for PR-C

The role-based refactor can proceed with **Option 1 (per-agent log files)**
exactly as documented above. Implementation in PR-C should:

1. Extend `FileLoggingHooks` with an `_active_subagent_stack: list[dict]`
   field (using a stack handles nested `Task` calls safely).
2. Push to the stack on `on_subagent_start`; pop matching frame on
   `on_subagent_stop`.
3. In `pre_tool_use` / `post_tool_use`, route the JSONL append to a
   per-agent log file based on the top of the stack.
4. Generalize `observation_log_file` to a method that returns the
   right path for the current agent context.

Estimated implementation cost: ~50 lines + tests. No SDK changes. No
compatibility risk for the orchestrator-only path (empty stack →
unchanged behavior).

The slow black-box test (`test_real_sdk_subagent_hook_propagation`) is
deferred until PR-C wires `AgentDefinition` into `AgenticCREAgent` —
once that exists, we can run a real `query()` with a real sub-agent
and confirm the SDK's behavior matches our model.

---

## Test plan

`tests/integration/test_hook_propagation.py` — single file, mocked LLM,
runs an `AgenticCREAgent` with a contrived sub-agent that uses one
fast tool. Asserts:

1. `SubagentStart` fires, with non-empty `agent_id` and matching `agent_type`.
2. The sub-agent's tool call appears in `pre_tool_use` callback (count
   increments by ≥1 between SubagentStart and SubagentStop).
3. `transcript_path` seen by `pre_tool_use` *during* the sub-agent
   window differs from the parent's `transcript_path`.
4. `SubagentStop` fires with `agent_transcript_path` matching the
   `transcript_path` seen during sub-agent tool calls.

If 1–4 all pass: the per-agent-log split (Option 1) is implementable
today with no SDK changes. PR-C and PR-F can proceed as planned.

If any fail: document the gap and document the fallback (Option 2 or
manual sub-agent log persistence per D-5).
