# Working on the evaluation itself

Start here if you are changing the rubric, the guide, or anything a reviewer reads.

## Where to work

```
worktree : /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-cre-designbench
branch   : cre-designbench
state    : 25 commits ahead of origin/main, unpushed, no PR open yet
```

Everything in this document lives in `analysis/designbench-review/`.

Do **not** work in the root `agenticCRE/` worktree — it tracks `main`, and a feature branch
left checked out there has previously absorbed stray commits from parallel work.

## Rebuild and check, after any change

```bash
cd analysis/designbench-review
python3 make_review_v2.py                    # ~1 s, rewrites the HTML, runs.json, the CSV
python3 scratchpad/engA/check_schema.py      # data + escaping invariants
python3 scratchpad/engA-score/mutate.py      # 23 checks on score_report.py
scratchpad/engC/run_all.sh                   # endpoint + reviewer-facing claims
```

The build is reproducible: rebuilding without editing must leave the HTML's md5 unchanged.
If it changes, something non-deterministic crept into the generator.

**Use these as the gate, not `node --check` or a syntax parse.** A commit in this branch
shipped an endpoint whose `KEY_SEP` was referenced once and declared nowhere: valid syntax,
failed at runtime, passed the syntax gate. `scratchpad/engC/check_globals.js` now catches
that class and is regression-tested against the actual bad commit.

## Changing the rubric — read this first

**The 13 items exist in four places, and three of them are maintained by hand.**

| where | what it is | maintained |
|---|---|---|
| `make_review_v2.py:76` `RUBRIC` | the authoritative list: code, label, hint | **by hand** |
| `make_review_v2.py:120` `RAIL_SHORT` | one-line rail labels | **by hand** |
| `make_scoring_form.gs:37` `var ITEMS` | the Google Form's own copy | **by hand** |
| `score_report.py:52` `RUBRIC_ORDER` | the reader's order | **by hand** |
| `scores_template.csv`, `REVIEWER-GUIDE.md`, `NON-EXPERT-SCORING.md`, `runs.json` | derived | regenerated |

So adding, removing or renaming an item means editing **four** lists. Nothing currently
fails if you edit only one. This is the single largest drift risk in the evaluation, and it
is the same shape as two defects already fixed here: one flag with two names, and one n/a
value with two spellings.

If you touch the rubric, change all four and then rebuild and run every check above.

**The answer vocabulary is a separate list**, and it is five values, not three:
`Y`, `N`, `n/a item`, `n/a agent`, `Abstain`. Defined for the page around
`make_review_v2.py:2453` (`OPTS_A` / `OPTS_B` / `SC_KEY`), for the Form at
`make_scoring_form.gs` `var cols`, for the endpoint in `SCORE_VOCAB`, and explained to
reviewers in `REVIEWER-GUIDE.md` section 4.

`n/a agent` is counted as No in one analysis mode and `n/a item` is not, so the two are not
interchangeable. The endpoint's `SCORE_VOCAB` also accepts a bare `NA` and an empty string,
so a wrong value is **not** rejected — `check_schema.py` refuses a generic `NA` by name for
exactly that reason.

## What a reviewer reads, in the order they meet it

1. `REVIEWER-GUIDE.md` — section 4 defines the five answers; per-item sections give the
   boundary rules. **Contains worked examples citing 24 of the 36 runs, 13 with an explicit
   verdict.** Those are answer keys for runs in the scoring set and are due to be stripped;
   see Open below.
2. `designbench-review-v2.html` — the page. Rebuild it, never edit it.
3. `ux-prototypes/A2-rail-answers.html` — the redesign under review. Self-contained.

## Reading marks back

```bash
python3 score_report.py --meta runs.json exported.csv [more.csv ...]
```

**Always pass `--meta runs.json`.** Without it the anchored/unanchored agreement split
cannot be derived, and the tool now refuses to compute agreement rather than reporting an
empty bucket — an empty anchored bucket is indistinguishable from a correct one.

`--na-agent-as-no` applies the rule that counts `n/a agent` as No. Off by default,
deliberately: it would score the nine zero-failure runs as No on DEC-3.

## Open, and deliberately not done

- **Guide surgery**: strip the 24 run citations and 13 printed verdicts, replaced by one
  worked tutorial task outside the scoring set (notochord @ 19 hpf). Held pending the re-run.
- **`RUN3` parameterisation**: the corpus path is a constant at `make_review_v2.py:30`, plus
  `BUILD = "run3"` and a UI string — 15 references. `BUILD` namespaces every reviewer's
  `localStorage`, so rendering a new corpus without bumping it would restore old answers
  into a new page. Held pending the re-run.
- **The re-run itself** supersedes run3. Structure survives it; evidence does not — worked
  examples, `reviewer-prescore.csv`, the defect flags and the session table are all pinned
  to run3 traces.
- **10 of 36 runs carry `oracle_caveat`**: group A `F1 F3 L5 N1 N2 P3 T2 T3`, group B
  `P5 S3`. `DEFECT-RECONCILIATION.md` has the per-run evidence. Do not filter these by
  grepping for `18hpf` — that is close to anti-correlated with the harm.
- **DEC-2 cannot discriminate** (36/36 Y) and will contribute no agreement evidence.
  `RUBRIC-DISCRIMINATION-NOTES.md` records why, and it is a record, not a change.

## Environment

- HPC login `python3` is **3.6**: no `datetime.fromisoformat`, no f-string `=`, and
  `python3 -m http.server` has **no `--directory` flag** — `cd` first.
- Every Bash call from an agent needs `dangerouslyDisableSandbox: true` on RHEL8.
- Chrome 145 at `/usr/bin/google-chrome`, works on the login node with `--no-sandbox`.
- Serve the directory: `cd analysis/designbench-review && python3 -m http.server 8903`
