# Lesson: async-ISM fire-and-forget in headless `agenticcre design` runs

**Symptom.** A headless campaign (`agenticcre design --no-ui`) reports
`Status: COMPLETED (analysis task)` after a suspiciously short wall time and
produces a stub `master_report.md` with no `final_sequences.fasta` /
`ranked_candidates.csv` — even though the ISM SLURM jobs it launched *do* finish
later. Observed on MHB@16hpf (job 34667013: 1h34m, no assembly) and the earlier
notochord cross-locus multisite run. Non-deterministic: the single-tissue
notochord campaign (job 34667012) took the synchronous path and completed in 9h.

**Root cause.** `AgenticCREAgent.run` (headless) drives a bidirectional
`ClaudeSDKClient` turn loop (`_run_once_bidirectional`) that ends as soon as a
turn completes without an `AskUserQuestion`. The agent, trained on Claude Code,
**assumes Claude-Code-style background-task-completion notifications exist** — so
after submitting an asynchronous ISM (either the non-blocking built-in
`decima_optimize_seeds`, or a hand-rolled `sbatch` when the built-in tool failed)
it "arms a background waiter" and ends its turn expecting to be woken. That wake
mechanism does **not** exist in this runtime, so the loop breaks, the run
terminates, and the comp-biologist audit + ranking + `final_sequences` assembly
(Steps 4–5) never run.

Contributing cause (separate, deferred): the built-in Decima MCP tools failed in
those campaigns because `paths.resolve("decima_checkpoint")` was `None` (no
`DECIMA_CHECKPOINT_DIR` and no `configs/paths.yaml`), which pushed the agent onto
the fragile hand-rolled `sbatch` path in the first place.

**Fix (this branch).** Two layers:

1. **Deterministic guard** (`agenticcre/ism_guard.py` +
   `_run_once_bidirectional`): `detect_uncollected_ism(tool_calls)` returns
   run_ids submitted via `decima_optimize_seeds` but never passed to
   `decima_optimize_seeds_wait`. Before the turn loop is allowed to complete, if
   any ISM is uncollected the loop injects an `ISM_WAIT_SENTINEL` directive
   (telling the agent to call `decima_optimize_seeds_wait` now) and continues —
   so the built-in async path can no longer be fire-and-forgot. Bounded by
   `max_turns`.
2. **Prompt hard-rule** (ai-ml-scientist prompt in `sdk_agents.py` + the
   `decima_optimize_seeds` / `_wait` tool descriptions): "no background
   notification exists; you MUST block on `decima_optimize_seeds_wait` before
   ending your turn; never arm a waiter and stop; never hand-roll an async
   `sbatch`." This covers the hand-rolled path the guard can't see.

**Scope note.** The guard covers the built-in `decima_optimize_seeds` path (the
supported path); the prompt covers hand-rolled async. The MCP-env / checkpoint
resolution issue that forces hand-rolling is a *separate* fix (not in this PR).

**How to detect it in a run.** In the coordinator `.out`, a line like
"Background waiter `<id>` is armed and will notify me when ISM array `<job>`
completes" followed by "COMPLETED (analysis task)" is the fingerprint. Check
`ism_csv` / `sacct` for ISM jobs that finished *after* the coordinator exited.
