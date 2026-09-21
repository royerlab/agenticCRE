# Mammalian pre-ISM dry runs (2026-05-23) — preserved logs and one correction

Three scripted dry runs of the mammalian MCP routing path, recovered from the
`feature/mammalian-design` worktree before it was removed. They loaded no model weights and
called no optimizer.

An internal handoff document described all three runs, with session IDs, tool sequences, tool
arguments and Census result counts. It is not part of the public release, so this file is now
the only description of these runs in the repository. It records where the raw logs live, and
it carries the one correction that document needed.

## Where the logs are

```
/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/analysis/mammalian-pre-ism-dry-runs/outputs/
```

22 files, 0.06 MB, copied from `logs/mammalian_pre_ism_dry_runs/` in the
`feature/mammalian-design` worktree. Contents are `observation_log.jsonl`,
`reasoning_trace.json`, `tool_calls.jsonl`, `transcript.md`, `methods_summary.md`,
`result_summary.txt`, `metadata.json` per session, plus `pre_ism_run_index.json`. The
`analysis/*/outputs/` rule in `.gitignore` keeps that path out of git, so the logs are not
recoverable from git history.

| Case | Session | Tool calls |
|------|---------|-----------|
| `human_hepatocyte_pre_ism` | `session_20260523_154913_28943542` | 2 |
| `mouse_beta_cell_pre_ism` | `session_20260523_155006_ff615838` | 2 |
| `mouse_beta_cell_refined_pre_ism` | `session_20260523_161450_3a568c91` | 3 |

## Correction: the refined run does not show autonomous label recovery

The handoff doc reports, for `session_20260523_161450_3a568c91`:

> The agent recovered after no `beta` match and selected: `type B pancreatic cell` …
> Agent reasoning outcome: Correctly detects Census nomenclature issue. Refines query to
> `contains="pancreatic"`. Identifies `type B pancreatic cell` as likely beta-cell label.

The run's own goal text prescribed that sequence and named the answer. From
`methods_summary.md` in that session:

> If that returns no nonzero matching beta cell types, explicitly explain the Census
> nomenclature problem and make one refined call with organism="mouse", model="census",
> tissue="pancreas", contains="pancreatic", max_rows=10. Select "type B pancreatic cell" as
> the likely beta-cell label if it appears.

So the agent followed instructions that contained the conclusion. The run does not
demonstrate that the agent detects the Census nomenclature problem on its own. Do not cite
it as evidence for the disambiguation gate or for label-resolution behaviour. This is the
known failure mode where a prescriptive goal overrides a system-prompt gate.

The handoff doc's other claim about the initial beta-cell run stands: that run exposed the
zero-count categorical bug, fixed in #164.

## Scope

Each run made 2-3 tool calls and loaded no weights, so none carries evidence about
prediction or optimization quality.

## Regenerating

The generator is tracked, though archived:
`_archive/scripts-2026-06/e2e-tests/mammalian_pre_ism_dry_run.py`. Rerunning needs API calls
and no GPU. Output will not match byte for byte, because these are LLM runs.
