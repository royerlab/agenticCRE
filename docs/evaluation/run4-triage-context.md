# Run4 triage — what was already fixed before you touch anything

Run3 ran on **2026-08-02**. Several defects visible in its traces were fixed on `main` *after*
that date and are already present on `cre-designbench`. A trace can therefore show a real defect
that no longer exists in the code. Confirm against the current file before writing a patch.

## Verified timeline

| Fact | Verified how |
|---|---|
| Run3 traces written 2026-08-02 05:17 | mtime of `results/cre-designbench/run3/traces/armA_C2_rep00.json` |
| `runs.jsonl` finalised 2026-08-03 11:47 | mtime |
| PR #236 (`ba21f90`, `6d71fa6`) landed 2026-08-12 | `git log -1 --format=%ad --date=short` |
| PR #236 is an ancestor of `cre-designbench` | `git merge-base --is-ancestor ba21f90 cre-designbench` |

## The timepoint vocabulary, split into a fixed half and a live half

PR #236 corrected the Decima stage vocabularies. On this branch the correct ten timepoints
(`10hpf, 12hpf, 14hpf, 16hpf, 19hpf, 24hpf, 2dpf, 3dpf, 5dpf, 10dpf`) are in place in
`src/agenticcre/sdk/prompts.py:860` and `src/agenticcre/sdk/tools/atlas_tools.py:88`. The
remaining `18hpf` strings in those two files are comments that explain the fix, not live data.

**Already fixed — do not re-fix.** The Run3 system prompt served a wrong vocabulary with a
phantom `18hpf` and a false `24hpf` ceiling. Every Run3 verdict that quotes that ceiling rests on
a defect that is now repaired in the prompt. The correct action is to note the invalidated verdict
for re-running, not to patch `prompts.py` again.

**Still live — a genuine fix.** `data/atlases/atlas_registry.json` still carries the old list:
it contains the phantom `18hpf` and omits `12hpf` and `19hpf`. PR #236 did not reach this data
file. Verify with:

    jq -r '..|objects|select(has("timepoints"))|.timepoints' data/atlases/atlas_registry.json

## Trace telemetry cannot be trusted on failure

Across all 37 Run3 traces there are 3474 tool calls. Every one carries `ok: true` and
`error: null`, while **154** of them return error text in `full_return`. Any failure count taken
from the `ok` or `error` field is zero by construction. `infra_failure_ratio` is 0.0 in 34 of 37
traces for the same reason, including every trace that hit an oversized return and every run
killed by the 1 MB SDK buffer. Judge a call by its return text, never by `ok`.

The digest therefore records `trace_claimed_infra_failure_ratio` beside `observed_failed_calls`,
so the gap between the two is visible in the artifact rather than hidden by it.

### The register's own first version under-reported by 96 calls

The first `defect_register.json` counted 58 failures. It had no signature for the MCP idle-timeout
abort, whose text is `no response or progress for 1800s; aborting`, nor for `timed out after Nm Ns`.
Six scouts found the gap independently, from C1, N2, P2, T4, X5 and X6. With those signatures added
the count is 154, and the largest single defect in the corpus is one the first register showed as
absent:

| signature | tool | calls | runs affected |
|---|---|---|---|
| `MCP_IDLE_TIMEOUT_ABORT` | `decima_optimize_seeds_wait` | 27 | 14 |
| `TOOL_TIMED_OUT` | `Bash` | 13 | 7 |
| `MCP_IDLE_TIMEOUT_ABORT` | `mammalian_optimize` | 5 | 4 |
| `MCP_IDLE_TIMEOUT_ABORT` | `mammalian_predict` | 2 | 2 |
| `MCP_IDLE_TIMEOUT_ABORT` | `decima_optimize` | 2 | 2 |

Long-running optimizer tools send no progress heartbeat, so the MCP client kills them at 1800 s.
That is what pushed agents into hand-rolled recovery: shell-polling trajectory CSV line counts and
killing background jobs. A reviewer reading those traces sees improvised behaviour with no visible
cause, because the abort that forced it was recorded as a successful call.

The lesson generalises. Two independent failure detectors — the harness's `infra_failure_ratio` and
this register — both reported zero for the same runs, for the same reason: each matched a fixed
pattern and neither was ever tested against a failure it had not been written to catch.

## Deliberate, not defects

- `AGENTICCRE_MAX_OPT_ITERS=20` and `AGENTICCRE_MAX_OPT_INITS=2` are cost ceilings.
- Endogenous zebrafish enhancer activity near T 0.2 on Decima is the biological floor.
- `distance_to_tss` in the Zebrahub-Multiome V3 peak cache is unsigned by design.
- Empty `reasoning_trace` is documented in `scripts/cre-designbench/README.md`: the SDK discards
  `thinking.display` and Opus 4.8 defaults it to `omitted`. It is a Run4 configuration question.
- Run3 ran at effort `high`, inherited, not `xhigh`. Do not pool Run3 and Run4 across that change.

## Retry: when it is the fix, and when it hides the fix

A generic retry wrapper would repair almost none of the 154 failed calls in Run3, and on the
largest class it would cause harm. Classify the failure before reaching for a retry.

**Retry is only correct for a failure that carries no information.** `api_overload` and
`node_fail` qualify: nothing about the call was wrong, so repeating it is the whole fix. Retry for
those already exists at the cell level in `scripts/cre-designbench/monitor_bench.py`, which
requeues `oom`, `timeout`, `api_overload`, `node_fail` and stalled cells up to three attempts.

Every other class in this corpus carries information about what went wrong, and repeating the call
discards it.

| failure | calls | why retry is the wrong tool |
|---|---|---|
| MCP idle-timeout abort | 36 | The tool did not fail. The client stopped waiting while the server kept working. `decima_optimize_seeds` manages its own SLURM submission, so a retry double-submits GPU work and turns one stalled run into two. Fix the heartbeat, or return a handle and poll. |
| Oversized return | 12 | Deterministic. The same arguments produce the same payload. Needs a cap and pagination. |
| Empty result for an out-of-vocabulary stage | see the vocabulary section | Retry returns the same empty list and *reinforces* the false conclusion, because the agent now has three observations instead of one. The tool must raise on an unknown vocabulary value rather than return `count: 0`. |
| CUDA OOM | 7 | Guaranteed to fail again unchanged. Retrying with a smaller batch is a different call, which is a fallback, not a retry. |
| Missing module | 2 | An environment defect. No number of retries installs a package. |
| `Atlas file not found` | 5 | One retry with backoff is defensible *after* path resolution is fixed. Before that it retries the same wrong path. |

A retry loop already shipped in this repo and does nothing. `_load_atlas` in
`src/agenticcre/sdk/tools/de_tools.py` falls back to a "try alternative path" that resolves to the
identical path, so the second attempt fails for the same reason as the first. The failure looks
handled and is not. Any retry added here needs a test proving the second attempt differs from the
first in some observable way.

**Prefer a loud, actionable failure over a silent repeat.** Two reasons. A reviewer reading a trace
should see one failure, not three identical ones. And a message the agent can act on prevents the
wrong decision, where a retry only delays it. The pattern already exists in this codebase — see
`5b2641d feat(objective): near-miss suggestions for unresolved target cell types` — and extending
it to the stage vocabulary is the smaller change: answer `48hpf is not in the vocabulary; did you
mean 2dpf?` instead of returning an empty list.

The choice of mechanism per defect belongs to the principal who owns it. This section is the
evidence to decide against, not a decision.
