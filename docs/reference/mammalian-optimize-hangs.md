# mammalian_optimize hangs until the MCP idle timeout

**Status:** open. No fix attempted.
**Found:** 2026-09-02, in CRE-DesignBench Run4 Phase D (tasks X4 and X5).
**Cost so far:** about 40 hours of GPU wall across 9 attempts, no design produced.
**Related but separate:** [Ledidi returns the input unchanged](ledidi-zero-edits-diagnosis.md).
That defect is Decima/zebrafish. This one is mammalian. Neither fix helps the other.

## Symptom

`mammalian_optimize` never returns. It blocks until the MCP client gives up:

```
X4: dur=17280.068s success=False
    MCP server "mammalian" tool "mammalian_optimize" timed out after 17280s
X5: dur=17280.023s success=False
    MCP server "mammalian" tool "mammalian_optimize" timed out after 17280s
```

17280 s is 288 minutes. Both tasks land on the same figure to four decimal places
because it is not a duration of work. It is the configured ceiling:
`submit_bench.slurm:215` sets `CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT=17280000` ms.

The two affected tasks:

| task | organism | prompt |
|---|---|---|
| X4 | human | Design a synthetic enhancer that labels human hepatocytes specifically. |
| X5 | mouse | Design a synthetic enhancer that labels mouse hepatocytes specifically. |

## The wall ladder makes this worse, not better

The idle timeout is set to 60% of the SLURM wall on purpose, so that at least one
tool abort lands inside every job (`submit_bench.slurm:189`). Under a hanging
tool that coupling inverts: a longer wall buys a longer hang.

| attempt | wall | outcome |
|---|---|---|
| 1 | 2 h | TIMEOUT |
| 2 | 2 h | TIMEOUT |
| 3 | 4 h | TIMEOUT |
| 4 | 8 h | TIMEOUT |
| 5 | 8 h | TIMEOUT (X4 only) |

Escalation cannot rescue a task whose optimizer never returns. Raising the wall to
16 h would produce a 9.6 h hang. Any retry policy that escalates the wall needs a
separate rule for a tool that reports a timeout, because retrying it longer is
strictly worse than failing fast.

## Everything except the optimizer worked, and worked quickly

From the last attempt of each task, using paired `tool_start`/`tool_end` events:

| tool | X4 | X5 |
|---|---|---|
| `mammalian_optimize` | 1 call, **288.0 min** | 1 call, **288.0 min** |
| `mammalian_predict` | 19 calls, 0.2 min total | 19 calls, 0.2 min total |
| `mammalian_list_celltypes` | 2 calls, 3.3 min | 10 calls, 0.5 min |
| `mammalian_known_cres` | 4 calls, 0.2 min | 12 calls, 0.8 min |
| `grelu_predict` | 18 calls, 0.2 min | — |
| second optimizer call | `grelu_optimize`, never returned | `mammalian_optimize`, never returned |

Grounding, prediction, known-CRE lookup and TSS resolution all completed in
minutes. Both tasks produced a `biologist_report.json` and nothing downstream: no
`ml_prediction_report.json`, no `interpretation_report.json`, no
`final_sequences.fasta`. The pipeline stops at the optimizer.

The arguments reached the tool intact, so this is not a resolution failure:

- X4: `model="mpra-gosai"`, `objective="log_gap"`,
  `off_target_celltypes=["K562","SKNSH"]`, `organism="human"`, `max_iterations=100`
- X5: `model="borzoi"`, `objective="log_gap"`, `organism="mouse"`,
  `off_target_celltypes=[2478, 2479, 2178, ...]` (numeric track ids, 50+ entries)

Two different models hang the same way, which argues for the call path rather than
one oracle.

## This is a repeat sighting, not a new defect

The earlier human-design work recorded the mammalian agent path as **0 of 12 on
optimizer calls** while the direct tool path worked (CATlas, 200 bp element,
17.9 s per 100 iterations). X4 and X5 are sightings 13 and 14. The direct-vs-agent
split is the strongest clue available: something about how the agent invokes the
tool differs from how a script invokes it.

## Reproduction

The discriminating experiment is direct tool call against agent call. Run the
direct one first; it takes minutes and it is already known to work.

```bash
# 1. Direct call, no agent. Expect a result in minutes.
#    Use --exclude=gpu-i-1 (its pro6000 sm_120 fails the gReLu torch build) and
#    keep SLURM --output on scratch (a /tmp path is node-local and comes back empty).
python -c "
from agenticcre.sdk.tools.mammalian_tools import mammalian_optimize
r = mammalian_optimize(target_celltype='hepatocyte', organism='human',
                       model='mpra-gosai', objective='log_gap',
                       off_target_celltypes=['K562','SKNSH'], max_iterations=10)
print(r)
"

# 2. If step 1 returns, the defect is in the agent/MCP path, not the tool. Then
#    compare against the MCP server entry point with the same arguments:
python -m agenticcre.mcp.server_runner mammalian   # then drive it over stdio
```

Things to check, in the order that costs least:

1. Does the MCP server process stay alive during the hang, and is it burning CPU?
   A busy server means slow work; an idle server in `do_epoll_wait` means the call
   never started or the reply is not being delivered.
2. Does `mammalian_optimize` submit an inner SLURM job? `AGENTICCRE_EXECUTION_MODE`
   must be `direct` when the MCP server already runs on a GPU node, because inner
   jobs fail on node-local `/tmp` job directories. A silently queued inner job that
   never runs looks exactly like this.
3. Does `max_iterations=100` with a 50-entry off-target panel exceed a practical
   budget for Borzoi's 524 kb context? Try `max_iterations=10` and a 2-entry panel.

## Artifacts

| what | where |
|---|---|
| X4 cell, 5 attempts | `/hpc/scratch/group.data.science/yangjoon.kim/cre-designbench/run4_ledidi/X4/` and `_superseded/X4/` |
| X5 cell, 5 attempts | same, `X5` |
| per-call args, results, durations | each attempt's `session_*/observation_log.jsonl` |
| SLURM outcomes | `sacct -j 35962014_0` (X4), `35962255_0` (X5) |

`observation_log.jsonl` carries the tool arguments and the timeout message
together; `tool_calls.jsonl` gives paired start/end timestamps for real durations.
Do not infer durations from gaps between events, which charges model thinking time
to whichever tool ran last.
