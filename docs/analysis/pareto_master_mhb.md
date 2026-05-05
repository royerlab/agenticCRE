# Master Pareto Scatter — MHB @ 16hpf (Quick-and-Dirty)

## Context

User wants a master scatter plot of all candidate MHB @ 16hpf zebrafish CRE
designs collected across three design schemes:

1. **AutoDesign** — V5–V9 best sequences (LLM-guided ISM, agentic strategy)
2. **ISM** — plain ISM seed exploration in
   `agenticCRE/results/seed-exploration-mhb/` (5 random + 3 endogenous seeds)
3. **ISM-locus** — cross-locus ISM at chr4 / pIGLET14a / pIGLET24b in
   `scratch/.../ism-constructs-piglet/cross-locus/midbrain_hindbrain_boundary/`

Layout: 1×2 figure. Left panel x = `simple_gap`, right panel x = `log_gap`.
Y axis = predicted activity at MHB @ 16hpf (`target_mean`). **Color = design
scheme** (AutoDesign / ISM / ISM-locus). Top-3 Pareto-optimal sequences
highlighted/annotated per panel.

**Quick-and-dirty**: defer the per-celltype off-target percentage entirely.
Use only the `target_mean` and `background_mean` already recorded in
optimization summaries / trajectory CSVs. **No GPU job needed.** This is a
fast first-pass plot to see the landscape; the per-celltype color metric
can be added later if useful.

## Worktree / Branch

Stay clean: create a new sibling worktree off `origin/main` (current branch
`feat/agent-stream-repl-logdir` has unrelated WIP).

```
/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-pareto-mhb
branch: pareto-master-mhb
```

After creation, `pip install -e .` inside (per memory gotcha — editable
installs don't follow worktree paths automatically).

## Output Locations

- **Code (committed)**: `scripts/pareto_master_mhb/`
  - `01_build_manifest.py` — collect sequences + claimed metrics
  - `02_plot_scatter.py` — compute gaps, identify Pareto front, plot
- **Plan doc (committed)**: `docs/analysis/pareto_master_mhb.md`
  (a copy of this plan, so it lives with the code)
- **Artifacts (committed)**: `analysis/pareto_master_mhb/`
  - `manifest.csv` — one row per candidate
  - `metrics.csv` — manifest + computed gap columns
  - `master_pareto_mhb_16hpf.{png,pdf}` — the scatter plot
  - `top3_simple_gap.fasta`, `top3_log_gap.fasta`

No scratch outputs needed (no large prediction matrices in this version).

## Manifest Builder (`01_build_manifest.py`)

Output schema (one row per candidate):
```
seq_id, scheme, sub_source, run_label, sequence, native_locus,
target_mean, background_mean, claimed_log_gap, source_path
```

`scheme` ∈ {AutoDesign, ISM, ISM-locus}. `target_mean` and
`background_mean` come from the run's own optimization output.

**Source 1 — AutoDesign V9 phase1** (28 seeds):
- Path: `agenticCRE-auto-design/auto_design/v9/phase1/<seed_id>/summary.json`
- Fields: `best_sequence`, `T` → `target_mean`, `B` → `background_mean`,
  `log_specificity` → `claimed_log_gap`
- Subdirs: seed_000…seed_019 + en2a, fgf8a, gbx2, her5, otx2b, pax2a, pax5
- native_locus = MHB_default

**Source 2 — AutoDesign V9 exploit/exploit2**:
- Path: `agenticCRE-auto-design/auto_design/v9/exploit*/<basin>_<run>/`
- Recurse for `summary.json` (same schema as phase1) or fall back to
  reading the last row of `trajectory.csv` (`target_mean`, `background_mean`
  columns).
- native_locus = MHB_default

**Source 3 — AutoDesign V5–V8 best sequences**:
- Path: `agenticCRE-auto-design/auto_design/v{5,6,7,8}/best_sequence.fasta`
- Parse FASTA header for metrics. If header lacks T/B, fall back to
  recomputing from the same dir's `results.tsv` (V8 has this).
- If neither available, drop with a warning logged.
- native_locus = MHB_default

**Source 4 — ISM seed exploration**:
- Path: `agenticCRE/results/seed-exploration-mhb/<seed_subdir>/<one csv>.csv`
- Trajectory schema:
  `Round,Position,Base,Specificity,Target_Mean,Background_Mean,Current_Element,...`
- Take the row with maximum `Target_Mean - Background_Mean` (matches
  "specificity" the run was optimizing). Sequence = `Current_Element`.
- Subdirs: random_seed{0,1,42,123,999} + endogenous_{mbd3b,sox19a,
  si:ch211-212k18.5}
- native_locus = MHB_default (chr4)

**Source 5 — ISM-locus cross-locus**:
- Path:
  `scratch/.../ism-constructs-piglet/cross-locus/midbrain_hindbrain_boundary/<locus>/<condition>/`
  for `locus` ∈ {pIGLET14a, pIGLET24b}, plus chr4 entries are already
  captured under `cross_locus_summary.csv`.
- Per-condition `metadata.json` should have `best_sequence`, `target_mean`,
  `background_mean`, `log_gap`. If not, parse `cross_locus_summary.csv`
  (it explicitly has those columns — verified during exploration).
- native_locus ∈ {MHB_default, pIGLET14a, pIGLET24b}

Expected total: ~70–90 sequences.

## Plot Script (`02_plot_scatter.py`)

For each row of the manifest:
- `simple_gap = target_mean − background_mean`
- `log_gap = log((target_mean + 0.1) / (background_mean + 0.1))` —
  matches ε=0.1 convention (verified in V9 summary.json)

Pareto front (per panel):
- Non-dominated points on (specificity_x, target_mean_y) — neither metric
  exceeded by any other candidate on both axes.
- Top-3 selection:
  1. Highest x (extreme specificity)
  2. Highest y (extreme activity)
  3. Knee point along the Pareto front (point closest to the upper-right
     corner after min-max normalizing both axes)

Plot:
- `matplotlib`, 1×2 layout, ~12×5 in.
- **Color by `scheme`**: AutoDesign = tab:blue, ISM = tab:orange,
  ISM-locus = tab:green (or palette of choice).
- Marker shape encodes `native_locus` for ISM-locus only (pIGLET14a = ○,
  pIGLET24b = △, MHB_default = default ○).
- Top-3 highlighted with a black ring + `seq_id` annotation.
- Save `master_pareto_mhb_16hpf.{png,pdf}` to `analysis/pareto_master_mhb/`.

Also save:
- `metrics.csv` — manifest + simple_gap + log_gap + on_pareto flags
- `top3_simple_gap.fasta`, `top3_log_gap.fasta`

## Caveats (acknowledge in the figure caption)

- `target_mean` / `background_mean` come from the **original optimization
  run** (each on its own random batch / cargo masking), not a uniform
  re-scoring. Cross-source comparisons are approximate.
- `background_mean` is the average across all off-target cell types in the
  Decima output (~28 cell-types × multiple timepoints ≈ 304 outputs);
  it is NOT restricted to 16hpf. Comparing to a 16hpf-only background
  would require re-scoring (deferred).
- ISM-locus pIGLET sequences use a different insertion site, so their
  absolute `target_mean` baseline differs from chr4 sequences.

## Verification

1. `wc -l analysis/pareto_master_mhb/manifest.csv` ≈ 80; 5-row spot check:
   sequences are 200 bp ACGT-only, `target_mean > background_mean`.
2. For seed_008 (V9 phase1), confirm `claimed_log_gap ≈ 1.04` and
   recomputed `log_gap` matches within 0.05.
3. Open the PDF; Pareto-front candidates lie on the upper-right boundary;
   top-3 annotations are legible.
4. Top-3 FASTAs: each has 3 entries, sequences are distinct.

## Critical Files (read-only references)

| File | Purpose |
|------|---------|
| `agenticCRE-auto-design/auto_design/v9/phase1/seed_008/summary.json` | V9 schema (`best_sequence`, T, B, log_specificity) |
| `agenticCRE/results/seed-exploration-mhb/random_seed42/evolved_promoter_*.csv` | ISM trajectory schema (Specificity, Target_Mean, Background_Mean, Current_Element) |
| `scratch/.../ism-constructs-piglet/cross-locus/cross_locus_summary.csv` | Cross-locus per-condition metrics (`target_mean`, `background_mean`, `log_gap`) |
| `agenticCRE-auto-design/auto_design/v5/best_sequence.fasta` | V5–V8 best_sequence FASTA format |

## Resolved decisions

- **Worktree**: new sibling `agenticCRE-pareto-mhb` on branch
  `pareto-master-mhb` (off `origin/main`).
- **Color encoding**: design scheme (AutoDesign / ISM / ISM-locus).
- **Off-target percentage metric**: deferred — not in this pass.
- **Locus mixing**: pIGLET sequences kept in the same plot using their
  optimization's recorded `target_mean` / `background_mean`; locus
  encoded as marker shape, with caveat in figure caption.

## Optional follow-up (not in scope here)

If the quick-and-dirty plot is informative, extend later by:
- Submitting one GPU job to re-score every candidate at chr4 MHB_default
- Adding a third panel (or replacing color) with `frac_50pct` filtered to
  16hpf cell types only — the original full-fat ask.
