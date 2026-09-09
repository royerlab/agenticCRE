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

## Launching the viewers

Four separate things. None needs a network, a server account, or a build step beyond
`python3`. All paths are relative to this directory.

### 1. The review page — what a reviewer actually uses

```bash
cd analysis/designbench-review
python3 -m http.server 8903 --bind 127.0.0.1
# open http://localhost:8903/designbench-review-v2.html
```

`python3 -m http.server` on this HPC login node is Python 3.6, which has **no `--directory`
flag** — `cd` into the directory first or the server silently serves the wrong tree.

Opening the file directly with `file://` also works and is fully supported; the page is
self-contained and was verified rendering with every hostname blackholed. Serving it over
a port is only more convenient for sharing a link with yourself across a tunnel.

Deep links: `?task=P4` opens one run directly. `?rv=R3` locks the page to reviewer slot 3.

Scoring is saved in that browser's `localStorage`, keyed by build and slot. **Export CSV
is how marks leave the page.** Submit needs an Apps Script endpoint and is disabled until
`ENDPOINT` is set — the solo path never needs it.

### 2. Reading the marks back

```bash
python3 score_report.py path/to/exported.csv                 # one reviewer
python3 score_report.py r1.csv r2.csv r3.csv                 # several
python3 score_report.py --na-agent-as-no r*.csv              # apply spec 9 H1
```

Prints completeness first, then per-item distribution, per-run summary, pre-fill overrides
and agreement. It refuses to compute a kappa for an item with zero variance rather than
printing a number whose chance correction divides by zero. Stdlib only.

### 3. Raw traces, by hand

Everything is under `results/cre-designbench/run3/`. Read `RAW-ARTIFACT-MAP.md` first —
it has the layout, the command for dumping one run's reasoning as prose, and the two traps:
the file named `reasoning_trace` holds no reasoning, and 12 items have more than one
`session_*` directory where only one is the real run.

### 4. The Google Form path (alternative to the page)

`make_scoring_form.gs` builds a Form with all 36 tasks. Paste it into a new Apps Script
project bound to a Sheet and run `buildForm()`. It collects email addresses, so identity is
enforced rather than assigned. Regenerate the Form if you created one before 2026-08-26 —
earlier versions offered three answers where the rubric has five.

### Before any of this goes to reviewers

`REAL-SHEET-PREFLIGHT.md` is a nine-step, roughly twenty-minute protocol that closes the
six things nobody could verify from HPC — real Apps Script latency, quota, the 6-minute
limit, `getLastRow()` after `clearContents`, CORS on error responses, and lock contention.
It runs on a throwaway Sheet, so production cannot be left altered.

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

## Reading the scores back — `score_report.py`

Nothing else reads the CSV the page exports. This does.

```bash
python3 score_report.py mine.csv                 # your own pass
python3 score_report.py R1.csv R2.csv R3.csv     # the study, same invocation
python3 score_report.py R*.csv                   # metadata found from the build in the CSVs
```

The metadata file is found from the `build` column the scorecards carry: run4b
scorecards load `runs-run4b.json`. If that file is missing, or the CSVs name a build
that is not here, the report stops rather than scoring against the wrong corpus.
Run4 has no `oracle_caveat` runs. The report still separates marks a reviewer actually made from
confirmations of a pre-filled DEC-2/DEC-3 value — a confirmation is not independent
evidence, so lumping them together would inflate agreement.

Sections, in this order: **completeness first** (a distribution over a quarter-empty sheet
is misleading), per-item distribution, per-run summary, pre-filled versus reviewer-made,
agreement, then free text and false-premise flags.

It **refuses to print a kappa** for an item where every mark is the same value, and names
the item instead. Agreement is undefined there — the chance correction divides by zero, and
implementations variously return 0, NaN or 1, all meaningless. `ABSTAIN` is dropped from
agreement rather than treated as a category, because the guide defines it as missing data.
Every item without a kappa is listed with its reason.

Stdlib only, python 3.6. Columns are resolved by name, so both CSV shapes in this repo work
unchanged: the spec §6c client export (`slot,name,build,run,item,score,…`) and
`scores_template.csv` (`task,rubric_item,…`). An unexpected score value is an error naming
the row, never a silent skip.

**The `_META` provenance row.** The export carries `run=_META, item=PRESCORE_MODE` with
`display` or `mark` in `comment`. It is read as provenance, never as a 37th run, and the
mode is reported in section 0 — because it changes what the marks *are*:

- `mark` — an untouched cell exports as a confirmation of the pre-filled value, so those
  cells are excluded from agreement.
- `display` — the pre-fill was only shown as guidance and every exported mark is the
  reviewer's own, so **nothing is excluded**.
- absent — reported as "mode not recorded"; nothing is inferred from the filename, and the
  conservative exclusion is applied and labelled as a choice rather than a fact.

**Agreement is reported in two buckets and never pooled into one number.** The headline is
computed over the **unanchored** cells; the **anchored** cells — those that carried a
pre-filled value, DEC-2 and DEC-3 in this build — are reported separately and labelled. In
`display` mode both get a figure, because every reviewer saw the same suggested answer
before answering, so agreement there is partly measuring the shared suggestion rather than
two independent judgements; the anchor is common to all reviewers, so it does not cancel and
it pushes agreement up on exactly those items. In `mark` mode the anchored bucket prints as
**excluded, not as a zero**. The split is per *cell*, not per item — DEC-3 is anchored on
the nine zero-failure runs and unanchored on the other 27, so it appears in both buckets
with different cells in each.

**Instrument feedback — `FLAG` rows.** A fifth channel, distinct from the four that judge a
run: it says *the instrument* is at fault. Shape agreed with eng-frontend before either side
wrote code:

```
per-run flag    run=<real id>  item=FLAG            score=""  comment=text
per-item flag   run=<real id>  item=FLAG:BIO-3      score=""  comment=text
```

Flags are pulled out at parse time next to `NOTE`, so they never become marks, never enter
completeness, distributions, the run set, or agreement. They get their own section, grouped
by rubric item then by run, so a cluster is visible as a finding about the item — *four flags
on BIO-3* is about BIO-3, not about those four runs. Reported as composition, **never as a
rate**: a denominator would invite "3.2 flags per run" and make a reviewer who writes
carefully look more critical. An empty flag is legal and reported as "(filed, no text)".

Matched as an **exact set** of 14 strings built from the live rubric, not by prefix — so
`FLAGGED` is not a flag, and a malformed `FLAG:BIO-99` fails the rubric gate loudly instead
of being swallowed.

**The anchored set comes from `runs-<build>.json`, not from the CSV.** The anchor is what the
reviewer was *shown*, and both builds show it on the same 45 cells — so keying the bucket on
the exported mark would empty it in `display` mode and put every anchored cell back into the
headline. `--meta` is therefore required for the split: **without it the split is refused**
and no agreement number is printed, rather than reporting an empty anchored bucket that is
indistinguishable from a correct one.

**Passing files with different modes refuses agreement**, for the same reason a kappa is
refused on zero variance: a `display` mark is a judgement and a `mark` mark may be an
untouched default, so comparing them measures the build rather than the reviewers.
Everything above that line — completeness, distributions, per-run summaries — still prints,
since none of it compares files. A repeated `_META` key with conflicting values is an error;
an unrecognised key is carried and reported so a later metadata row cannot break the reader
the way the first one did.

Evidence: `scratchpad/engA-score/` — `make_synthetic.py` builds test CSVs with planted
defects, `mutate.py` breaks one thing at a time and asserts the report says so (33/33).
