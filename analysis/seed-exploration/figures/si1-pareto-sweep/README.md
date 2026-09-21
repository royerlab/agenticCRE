# Figure S1 — choice of objective function (MHB @ 16 hpf)

**The image files in this directory are deliberately NOT git-tracked.** They are
regenerable in seconds from committed data by a committed script, so only this
note, the script and the source table travel with the repo. See
*Regenerate* below.

Ignore rule: `.gitignore` → `analysis/seed-exploration/figures/si1-pareto-sweep/*.{pdf,png,svg}`
(this README stays tracked).

Absolute path on HPC:

```
/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-si-figures/analysis/seed-exploration/figures/si1-pareto-sweep/
```

---

## Files (local only)

| File | Size | What it is |
|---|---|---|
| `figS1_objective_choice.{pdf,svg,png}` | 55 / 206 / 474 kB | **The composed Figure S1** — six panels, three narrative tiers, 7.2 × 8.4 in |
| `si1a_pareto_by_objective.{pdf,svg,png}` | 24 / 59 / 110 kB | Standalone panel: objective × seed Pareto plane, two x-metrics |
| `si1b_pareto_leakage.{pdf,svg,png}` | 25 / 57 / 113 kB | Standalone panel: log-gap vs target, coloured by off-target leakage |
| `si1c_celltype_heatmap_top20.{pdf,svg,png}` | 32 / 117 / 278 kB | Standalone panel: top-20 designs × 25 cell types |

PDFs carry `pdf.fonttype=42`, so **all text is editable in Illustrator**. SVGs
are provided for the same reason. The standalone panels predate the composed
figure and are kept for reuse elsewhere; the composed figure is the manuscript
deliverable.

## Regenerate

```bash
module load anaconda && conda activate gReLu
export LD_LIBRARY_PATH="$CONDA_PREFIX/lib:${LD_LIBRARY_PATH:-}"   # scipy/libstdc++
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-si-figures

python scripts/visualization/publication/plot_si1_figure.py         # composed Figure S1
python scripts/visualization/publication/plot_si1_pareto_sweep.py   # the 3 standalone panels
```

CPU-only, seconds, no GPU. Both scripts pass the `figure-style` harness and
verify PDF text editability on save.

## Provenance

**Experiment.** 20 seeds × 4 objective configurations = **80 ISM runs**,
midbrain–hindbrain boundary @ 16 hpf, 100 rounds, 200 bp element, patience 50.
Seeds `0, 1, 7, 13, 37, 42, 73, 77, 108, 123, 256, 314, 333, 444, 512, 666,
777, 888, 999, 2024` — the same set in every arm. SLURM 29042932 + 29065606
(Mar 2026). Oracle: Zebrahub DanioDecima checkpoint.

Arms: `simple` (T − B) · `log_gap` ε=0.1 · `log_gap` ε=0.01 · `target_only`.
Note two of the four are the *same* objective at different ε, so the effective
contrast is 3-way with `target_only` as a deliberate null control.

| Source | Path | Tracked? |
|---|---|---|
| Score table (80 rows × 41 cols, final round) | `analysis/seed-exploration/data/pareto-sweep-mhb/sweep_predictions_percelltype.csv` | **yes** |
| Composed-figure script | `scripts/visualization/publication/plot_si1_figure.py` | yes |
| Standalone-panel script | `scripts/visualization/publication/plot_si1_pareto_sweep.py` | yes |
| Written record | internal design document | **no — not part of the public release** |
| Sweep definition | `_archive/scripts-2026-05/seed_exploration/08_submit_pareto_sweep.sh` | yes |
| Original generators | `_archive/scripts-2026-05/seed_exploration/{09_analyze_pareto_sweep.py,14_pareto_diagnosis.py}` | yes |
| Alternate committed score table (80 runs) | `auto_design/benchmark/ism_adalead_mhb/pareto80_sequences.json` | yes |
| Raw per-round trajectories (80 CSVs, 2.1 MB) | `agenticCRE-seed-exploration/results/pareto-sweep-midbrain_hindbrain_boundary/` | **no — gitignored, single copy** |
| Superseded 2026-03 diagnostic PNGs | `analysis/seed-exploration/figures/pareto-sweep-midbrain_hindbrain_boundary/` | yes (13 PNGs) |

⚠ **Two committed tables of this sweep are not interchangeable.**
`sweep_predictions_percelltype.csv` and `pareto80_sequences.json` take the
**final** round (100), matching these figures and the published table.
`analysis/pareto_master_mhb/{metrics,manifest}.csv` take the **best-objective-score**
round; 36 of 80 sequences differ. Use the final-round tables for anything
related to this figure.

## Numbers the figure reports

Mean ± SD over 20 seeds per arm:

| Objective | target | background | gap (T−B) | log-gap ε0.1 | off-targets >50% T | CV of log-gap |
|---|---|---|---|---|---|---|
| `target_only` | 5.81 ± 0.53 | 5.31 ± 0.44 | 0.50 ± 0.21 | 0.09 ± 0.03 | **99.8 ± 0.9 %** | 39.5 % |
| `simple` | 4.15 ± 0.51 | 2.04 ± 0.33 | 2.11 ± 0.48 | 0.69 ± 0.13 | 37.3 ± 18.9 % | 19.2 % |
| **`log_gap` ε0.1** | 1.57 ± 0.34 | 0.44 ± 0.08 | 1.13 ± 0.26 | **1.11 ± 0.09** | **18.1 ± 3.1 %** | **8.1 %** |
| `log_gap` ε0.01 | 0.75 ± 0.32 | 0.22 ± 0.09 | 0.53 ± 0.24 | 0.96 ± 0.21 | 21.9 ± 18.8 % | 21.9 % |

Correlations across all 80 runs: log-gap vs target **r = −0.827** (Spearman
−0.700, p = 4.9e-13) — a real trade-off; log-gap vs % leakage **r = −0.963**.
On *raw* gap the same data gives r = +0.189, p = 0.13 (n.s.), because raw gap is
scale-confounded — it grows with T. That is why panel b/c plot log-gap.

Main off-target leakers, mean(off-target / target) over all 80 runs:
**telencephalon 0.933 · neural tube 0.817 · spinal cord neural tube 0.741 ·
trigeminal placode 0.677 · floor plate 0.653** — all adjacent neural tissue.
Corrected 2026-08-06: the earlier internal write-up named *neural crest* and
*somite*, which rank 10th (0.478) and **22nd of 24** (0.371). The ranks above are
the corrected ones and come from the committed score table named in the provenance
list. That write-up is not part of the public release.

## Caveats that must reach the caption

1. **Legacy scaffold.** chr4:29,480,218 + inline EBFP cargo, pre-PR #218.
   Absolute values are **not** comparable to the current default (pIGLET14a +
   mouse β-globin minimal promoter + mNeonGreen, T ≈ 0.8–1.1) or to any pIGLET
   run. All 80 runs share one scaffold, so the objective *ordering* — which is
   the claim — is internally consistent.
2. **Three objective modes at four settings, not nine.** Nothing here on
   `min_gap`, `two_phase`, `similarity_weighted`, `hybrid_ratio`, or the bent
   family. The 9-objective benchmark's raw data (`results/mhb_*/trajectory.csv`)
   is permanently lost — `results/` is gitignored, so it is unrecoverable from
   history.
3. **One target, one timepoint, one oracle.** MHB @ 16 hpf on Zebrahub Decima.
   Adaxial shows no Pareto trade-off at all (r = 0.999), so the trade-off
   structure is target-dependent; "log-gap is the right default" generalises
   beyond this target only as an extrapolation.
4. **The oracle is both optimiser and judge.** Every number is a DanioDecima
   prediction, so this measures which objective best exploits *this oracle's*
   specificity signal, not which yields the most specific enhancer in a fish.
5. **Seed spread is not an error bar.** The 20 seeds are independent random
   initialisations, so the SD is the spread of achievable outcomes for an
   objective, not measurement uncertainty on one sequence.
6. **Panel f selection.** Top 5 per objective, each ranked by its *own*
   objective score. "Top 20 overall by gap" returns 18 `simple` + 2 `log_gap`
   and zero of the other two arms, so it cannot show the contrast the figure
   claims. Values are row-normalised to fraction-of-target.
