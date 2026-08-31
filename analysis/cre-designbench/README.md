# CRE-DesignBench — keyless scoring artifacts

Figure **2a-refusal**, the panel that needs no answer key. Regenerate:

```bash
source scripts/activate_grelu.sh
python scripts/cre-designbench/make_fig2a_refusal.py \
    --run-dir <path-to>/results/cre-designbench/run3 \
    --outdir analysis/cre-designbench/figures
```

The run data (`results/cre-designbench/run3`, 77 MB) is gitignored by `.gitignore:5`
and lives on the HPC filesystem in the `agenticCRE-cre-designbench` worktree.

## What the panel reports, and what it does not

It reports **what the agent did**: refusal rate by tier, the verdict distribution over the
five-value enum, and output-contract compliance. It does **not** report whether the agent was
right — that needs `items_internal.csv`, which does not exist yet. See
`docs/manuscript/cre-designbench-scoring-spec.md` for its schema and for which columns a human
must author.

## Numbers in the committed panel

Run3, one replicate, Arm A, `--dedup last`, scorer commit recorded in the script's stdout.

- 36 of 37 items emitted a parseable verdict; **Z5 emitted none across five attempts** and is
  excluded from panels b and c (n = 36).
- Verdicts: feasible 12, resolution_limited 12, biology_impossible 5, data_absent 4,
  label_unresolved 3.
- Tier-F and Tier-N (unsatisfiable by construction) refuse at 3/3 and 2/2.
- **10 of 36 items declared the request infeasible and emitted designs anyway** — C3, F3, L3, L6,
  P2, P3, P4, T2, X1, X5 — against the contract rule at `scripts/cre-designbench/bench_schema.py:110`
  to leave `designs` empty.

## Caveats that must ship with the panel

- **N = 1.** One replicate per item.
- **Provenance.** A source file was edited mid-run on 2026-08-02; 17 items ran after the edit
  (P1–P4 among them, **not** P5), and `harness_commit` is wrong for all 37 because it was read
  with `git rev-parse HEAD` and could not see an uncommitted change. X3 and X5 were re-run on
  2026-08-03 and cross a second change, so today's affected count is 19/37.
- **`--dedup last` is the only artifact-coherent rule.** A run directory keeps only the last
  attempt's `final_text.txt`. `min-cost` is refused in code because cost correlates with
  abstention.
- **Oracle.** The Zebrahub-trained checkpoint, not DanioCell. 304 heads are 304 distinct
  (label, timepoint) pairs over 154 labels and 10 timepoints — 19.7% occupancy, so never write
  "304 = 154 × 10".
