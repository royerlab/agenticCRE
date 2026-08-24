# DesignBench evaluator views

Browsable HTML built from CRE-DesignBench **run3**, for human scoring of agent
reasoning. Committed per the repo rule that a browsable trace HTML is what goes
in the repo, while the raw `observation_log.jsonl` / `tool_calls.jsonl` they are
built from stay gitignored on HPC.

| File | What it is | Status |
|---|---|---|
| `designbench-review-v2.html` | **Current.** 4 runs (F2, L2, N1, S1), five blocks each: task, plan, execution lanes, per-decision reasoning, verdict. Live scoring for 4 reviewers. | current |
| `designbench-review-packet.html` | 6 runs flattened for **print**, inline Y/N/NA grids. | usable |
| `designbench-scoring-portal.html` | Earlier live portal, raw-ish trace rendering. | superseded by v2 |
| `agent-log-scoring-bench.html` | The rubric itself — item definitions and guidance. | reference |

Open any of them in a browser. Self-contained apart from Google Fonts.

## Rebuild

```bash
python3 make_review_v2.py      # -> designbench-review-v2.html
python3 make_packet.py         # -> designbench-review-packet.html
python3 make_portal.py         # -> designbench-scoring-portal.html
```

System `python3` is enough (3.6-compatible; no conda, no `fromisoformat`).
Paths to run3 are constants at the top of each generator, as is the item list.

**Edit the generator, never the HTML.** Any hand-edit to a `.html` is lost on the
next rebuild.

## Where the data comes from

```
results/cre-designbench/run3/
├── traces/armA_<ITEM>_rep00.json      full_args / full_return / plan / schema_output
└── <ITEM>/rep0/session_*/
    ├── observation_log.jsonl          agent_role, agent_id, reasoning, duration_s
    └── tool_calls.jsonl               tool_start/tool_end pairs -> real wall clock
```

Join: `observation_log.step == trace.tool_calls[step-1].index + 1` (verified exact,
2553/2553 calls, 0 mismatches). Pick the session dir by **join rate**, not by name —
12 items have more than one and only one is the real attempt.

## Things that are true and easy to get wrong

- `trace.reasoning_trace` is **empty in every run** (339 empty strings across 37).
  The model's private thinking was never captured. The reasoning shown in block 3
  is the agent's *stated* reasoning from `observation_log.reasoning`, ~53% of calls.
- **Never sum durations.** Calls overlap: P4's sum to 4.48 h against a 2.69 h wall.
  Lane totals are interval unions.
- An `Agent` call's span **contains** its sub-agent's entire run. Counting it as the
  caller's own work reports the orchestrator busy for the whole wall clock. Shown
  separately as "delegated", drawn as a dashed bar.
- `final_text` has no heading spine (226 anchors, 212 singletons) and ~67% of it is
  a ```json fence that *is* `schema_output`. Rendered as one prose block with the
  fence stripped.
- Celltype highlighting uses a **per-item** lexicon. A whole-vocabulary matcher
  fires 90 false hits on `fin` alone.
- P2 and P4 are the only runs with sub-agents. The current 4-run set therefore
  shows a single orchestrator lane everywhere; re-add either to `ITEMS` in
  `make_review_v2.py` to get the multi-agent view back.
