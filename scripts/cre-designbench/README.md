# CRE-DesignBench — headless batch runner

Runs the benchmark task set end-to-end through the **full harness**
(`AgenticCREAgent`, harness on, no human present) and persists every log for
later scoring. One SLURM array element == one `(task, replicate)` cell.

Design context: `analysis/si-brainstorm-2026-09-17/SI-07/sources/docs/archive/evaluation/hard-benchmark-design-2026-05-28.md`
(capability R1–R7 × difficulty T0–T3; metrics M1–M5).

## Layout

```
scripts/cre-designbench/
  run_bench_task.py            one cell; DONE/FAILED sentinels
  submit_bench.slurm           array element -> one cell
  monitor_bench.py             watchdog: triage + selective requeue
  score_bench.py               aggregate scorer (keyless and keyed modes)
  bench_schema.py              output contract and trace assembly
  cost_report.py               per-run and per-tool API cost attribution
  make_fig2a_refusal.py        keyless refusal panel (Figure 2a)
  tasks/tasks.jsonl            THE TASK SET (schema: tasks.example.jsonl)

results/cre-designbench/<run>/
  <task_id>/rep<N>/
    DONE | FAILED              sentinels (resumability contract)
    run_meta.json              status, cost, turns, wall, failure_class
    final_text.txt             the agent's answer
    design_result.json         structured result
    session_*/                 observation_log.jsonl, tool_calls.jsonl,
                               reasoning_trace.json, transcript.md
```

## Model / reasoning defaults

All four are **pinned**, never inherited, and recorded per run under
`run_meta.json → run_config`.

| Setting | Default | Why pinned |
|---|---|---|
| `model` (orchestrator) | `claude-opus-4-8` | — |
| **sub-agent model** | **same as `model`** | The role AgentDefinitions hardcode `model="opus"` — an **alias, not a version**. Sub-agents do most of the turns (one cell: ai-ml-scientist 148 vs orchestrator 82), so an alias left the bulk of the reasoning on an unrecorded version. |
| **`effort`** | **`xhigh`** | Unset, the **CLI** resolves its own per-model `default_effort`, which is model- *and* version-specific: in CLI 2.1.223 Opus 4.7 declares `xhigh` while **Opus 4.8 declares none and inherits the API default `high`**. |
| `thinking` | `{"type": "adaptive"}` | On Opus 4.8/4.7, **omitting `thinking` runs *without* it** (unlike Opus 5, where it is on by default), so the default is not safe to rely on. |

Effort values, weakest to strongest: `low` · `medium` · `high` · `xhigh` · `max`.
`high` is the API default; `xhigh` is recommended for coding/agentic work;
`max` trades cost for correctness and can overthink.

**Two caveats worth knowing before trusting a trace:**

1. **`xhigh` is missing from the SDK's type annotation.** `ClaudeAgentOptions.effort`
   is typed `Literal["low","medium","high","max"]` in SDK 0.1.45. Python does not
   enforce `Literal` at runtime and the SDK forwards the value verbatim
   (`cmd.extend(["--effort", ...])`), so `xhigh` reaches the CLI correctly —
   verified by inspecting the built command. A type checker will flag it; that is
   a stale annotation, not a bug.
2. **`thinking.display` cannot be requested through this SDK.** It resolves
   `thinking` to a bare `--max-thinking-tokens` and **discards `display`**
   (verified: `display: "summarized"` does not appear in the built command). Since
   `display` defaults to `"omitted"` on Opus 4.8, thinking-block text is often
   **empty**, and `reasoning_trace` mixes thinking with user-facing prose. Check
   `run_config.reasoning_provenance` (`thinking_blocks` / `thinking_nonempty` /
   `text_blocks`) before treating a trace as model reasoning: `thinking_nonempty
   == 0` with `thinking_blocks > 0` means thinking ran but its text was withheld,
   so anything read as "reasoning" is narration.

> **The CLI version is recorded because it matters.** CLI 2.1.220 was replaced by
> 2.1.223 mid-study and the old binary vanished. Effort defaults live in the CLI's
> model table, so an upgrade can silently change reasoning depth — pinning
> `effort` removes that exposure, and `run_config.cli_version` makes it auditable.

## Run

```bash
cd <path/to/agenticCRE>

TASKS=scripts/cre-designbench/tasks/tasks.jsonl
OUT=results/cre-designbench/run1
REPS=1
N=$(( $(grep -cve '^\s*$' -e '^\s*#' $TASKS) * REPS ))

sbatch --array=0-$((N-1))%6 \
  --export=ALL,TASKS=$TASKS,OUT=$OUT,REPS=$REPS \
  scripts/cre-designbench/submit_bench.slurm

# Override reasoning depth (default xhigh):
sbatch --array=0-$((N-1))%6 \
  --export=ALL,TASKS=$TASKS,OUT=$OUT,REPS=$REPS,EFFORT=max \
  scripts/cre-designbench/submit_bench.slurm
```

Single cell, direct:

```bash
python scripts/cre-designbench/run_bench_task.py \
  --tasks $TASKS --out $OUT --reps 1 --index 0 --effort max
```

`--effort` accepts `low|medium|high|xhigh|max` and rejects anything else.
`EFFORT=` in the SLURM environment sets the same value for a whole array.

> **Warning: changing `effort` breaks comparability.** Cells from an earlier run used
> the then-inherited **`high`**. Cells run at `xhigh` are a different condition —
> do not pool them. Either re-run the full set at `xhigh`, or record effort as a
> factor in the analysis.

`%6` is the concurrency throttle. Raise it for coverage, lower it if the
watchdog starts reporting `api_overload` — concurrent cells multiply API
pressure, because each cell's orchestrator also spawns role sub-agents.

## Monitor

```bash
python scripts/cre-designbench/monitor_bench.py \
  --out $OUT --tasks $TASKS --reps $REPS \
  --array-job-id <ARRAY_JOB_ID> --requeue
```

Reconciles three sources of truth — the results tree (what finished), `squeue`
(what is live), and the sentinels (how things ended) — then resubmits only
cells that failed transiently and still have attempts left. Exit code is 1
when a human is actually needed (permanent failures or a resource alarm), so
it can gate an alerting loop.

Auto-requeued: `oom`, `timeout`, `api_overload`, `node_fail`, and `stalled`
cells (queued/running per neither sentinel nor squeue), up to 3 attempts.
Everything else — including `unknown` — is held for a human on purpose.

## Resumability contract

`DONE` is written **only** on a clean finish, and written last, so a crash
mid-write can never mark a cell complete. Therefore:

- Resubmitting the whole array is always safe; completed cells are skipped.
- **Adding replicates later needs no special handling.** Point a subset
  `tasks.jsonl` at the *same* `--out` with a higher `--reps`; rep0 is skipped
  via its sentinel and only the new replicates run.
- `--force` re-runs a cell that is already DONE.

Index mapping is **replicate-major**: indices `0..T-1` cover every task at
rep0 before any rep1 begins, so a truncated run still yields ≥1 replicate of
every task rather than all replicates of the first few.

## Cost ceilings — do not remove

```
AGENTICCRE_MAX_OPT_ITERS=20   iterations per seed
AGENTICCRE_MAX_OPT_INITS=2    number of seeds
```

Per-round ISM on DanioDecima over a 524 kb context is **~8–13 min**, so
`iters=100` is 13–22 *hours* per seed and cannot fit any reasonable wall.
20 rounds already captures most of the gain (a baseline seed went specificity
0.058 → 0.467 over 17 rounds).

Both caps reach the path the agent actually takes: `clamp_opt_inits` is
applied to `decima_optimize_seeds` in `mcp/optimization_server.py`, not
just to `multi_init_optimize`. An earlier benchmark timed out at a 6 h wall
precisely because that tool was uncapped.

`gpu-i-1` is excluded — its pro6000 (sm_120) crashes the gReLu torch build.

## Known failure modes

| symptom | cause | handling |
|---|---|---|
| cell finishes, `final_text` empty | agent produced no answer | scored as FAILED, requeued |
| 6 h timeout | uncapped seeds/iters | caps above; check the cap log line |
| `Errno 122` / no space | `/hpc/projects/data.science` full | watchdog alarms >90% |
| agent stalls mid-plan | prose clarifying question instead of a tool call | commit-never-defer rule (PR #210) |

Keep task prompts **biological**. A prompt that prescribes a tool plan
overrides the system-prompt grounding gates and invalidates the retrieval
metrics (M1/M5) — the agent will follow the goal instead of the gate.
