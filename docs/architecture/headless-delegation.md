# Headless delegation completion

A one-shot run cannot rely on a later background-subagent notification. Both
`Task` and `Agent` must run synchronously. A mandatory `PreToolUse` hook rejects
`run_in_background` unless it is absent or the boolean `false`. The hook only
denies; it never overrides an evaluation guard or grants another permission.
It applies with optional logging hooks disabled and in `trusted-shell` mode.
Interactive sessions retain their existing delegation policy.

`run_once()` always uses the bidirectional SDK client, keeping its hook control
channel writable. `headless_auto_answer=False` disables question recovery only;
it no longer chooses string-based `query()`, which closes stdin before hook
responses in the supported older Python SDK. Calling `run_once()` on an object
constructed with `interactive=True` still installs the headless guard.

Final result assembly independently checks observed tool returns. Pending
specialists, unsupported background launches, and runs containing only tool
search, question, or rationale bookkeeping cannot become successful completion.
A successful synchronous specialist response counts as work even when its child
tool trace is unavailable; this is software completion, not proof of biological
correctness. An empty zero-tool response retains its existing result behavior.
Underlying tool and terminal SDK errors remain inspectable. Partial outputs do
not certify completion of a different, unfinished delegation.

Regression tests simulate the original `ToolSearch` + background launch, both
builtin names, SDK envelopes, denied-call retry, empty results, permission modes,
logging toggles, and both auto-answer settings. They do not run biological models.

SDK reference: [permission evaluation](https://code.claude.com/docs/en/agent-sdk/permissions)
and [hook callbacks](https://code.claude.com/docs/en/agent-sdk/hooks). Hook denials
precede permission modes; `can_use_tool` alone is insufficient for pre-approved
builtin calls.
