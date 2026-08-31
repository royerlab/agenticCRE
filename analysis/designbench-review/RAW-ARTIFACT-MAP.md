# Reading run3 by hand

Where the evaluation artifacts are, and the two traps that waste an hour.

Root: `results/cre-designbench/run3/` (77 MB, 37 trace files, 36 scoreable runs)

## Layout

```
run3/
├── runs.jsonl                            one line per run: verdict, wall_seconds, counts
├── traces/armA_<ITEM>_rep00.json         37 files: full_args, full_return, plan, schema_output
└── <ITEM>/rep0/
    ├── trace.json                        per-item copy of the same trace
    ├── design_result.json                the structured result
    ├── final_text.txt                    the agent's closing answer
    ├── run_meta.json, DONE
    └── session_<TS>_<hash>/
        ├── observation_log.jsonl         THE REASONING. agent_role, agent_id, reasoning, step, tool, duration_s
        ├── tool_calls.jsonl              tool_start / tool_end, paired on tool_use_id
        ├── transcript.md                 human-readable; best for reading straight through
        ├── reasoning_trace.json / .md    EMPTY. see trap 1
        ├── cost_breakdown.json, metadata.json, methods_summary.md
        └── final_text.md, result_summary.txt
```

## Trap 1 — the file called `reasoning_trace` contains no reasoning

All 339 entries across all 37 traces are empty strings. Opening it suggests the agent
recorded nothing. The real reasoning is the `reasoning` field inside
`observation_log.jsonl`, present on roughly half the tool calls.

The page's footnote pairs two different denominators: **338 entries across the 36
scoreable traces**, or 339 across all 37 files, since `Z5` contributes exactly one.
Both numbers are real; the pairing is what is wrong.

## Trap 2 — 12 items have more than one session directory, and only one is the run

Choosing by timestamp or by file size gets it wrong. The generator picks by join rate:
for each `observation_log` record with `step` *s*, it checks that
`trace.tool_calls[s-1]["name"]` ends with that record's `tool`, and breaks ties on the
longer log (`pick_session` in `make_review_v2.py`).

| item | session to read |
|---|---|
| C3 | `session_20260802_053333_30f64928` |
| L4 | `session_20260802_183904_735c0e39` |
| L6 | `session_20260802_183904_3213aad3` |
| P1 | `session_20260802_053333_faf26057` |
| P2 | `session_20260802_053331_bdbf2170` |
| P3 | `session_20260802_093333_f0e30bed` |
| T2 | `session_20260802_183904_47f89953` |
| T4 | `session_20260802_185929_f3f96cba` |
| X3 | `session_20260803_100521_a6e746c5` |
| X5 | `session_20260803_100510_ddc5291b` |
| X6 | `session_20260802_194857_c483af88` |
| Z5 | none — zero tool calls, excluded from the 36 |

The other 24 items have a single session directory.

Two matching-rule warnings, both of which cost time on 2026-08-26. Matching on the
trace's `index` field instead of `name` ties six items at 100% and decides none of them.
And the looser test "is `step` within range" ties nearly everything. Use the rule above,
or call `pick_session` directly.

## Reading one run's reasoning

```bash
R=results/cre-designbench/run3
python3 -c "
import json,glob,sys
for f in glob.glob('$R/%s/rep0/session_*/observation_log.jsonl' % sys.argv[1]):
    for line in open(f):
        r = json.loads(line)
        if (r.get('reasoning') or '').strip():
            print('[%s | %s | step %s]\n%s\n' % (r.get('agent_role'), r.get('tool'),
                                                 r.get('step'), r['reasoning']))
" F1
```

## Durations do not add up, and that is correct

`runs.jsonl` `wall_seconds` and the tool-call spans in `tool_calls.jsonl` measure
different things, and diverge up to 3x on short runs — `F1` reads 1.6 min against 29.1 s.
Summing call durations overstates the wall on 20 of the 36 runs, because calls overlap:
`C2` sums to 24,704 s inside a 13,513 s wall. Lane totals must be interval **unions**,
and an `Agent` call's span **contains** its sub-agent's entire run, so counting it as the
caller's own work reports the orchestrator busy for the whole wall clock. The rendered
page unions the intervals; the raw files do not.

## Ten runs were given a wrong stage list

Run3 executed 2026-08-02/03; the stage-vocabulary fix landed ten days later (PR #236).
Group A — verdict probably turns on it: `F1 F3 L5 N1 N2 P3 T2 T3`.
Group B — mechanism contaminated, conclusion stands: `P5 S3`.
Details per run in `DEFECT-RECONCILIATION.md`; the page carries it as
`runs[].oracle_caveat`. Do not use "mentions 18hpf" as a filter — it is close to
anti-correlated with harm, and `L5`, `N1` and `N2` never mention it.

## The rendered alternative

`designbench-review-v2.html` joins all of the above per run, with highlighting and the
13-item rubric. Rebuild with `python3 make_review_v2.py`; serve the directory with
`python3 -m http.server 8903` and open `/designbench-review-v2.html`.
