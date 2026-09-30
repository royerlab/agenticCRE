# SI-3 audit and discussion draft

Audit date: 2026-09-17. Status: **REAL_DATA**. All four panels are regenerated from measured run outputs; no synthetic figure panels are required. The August 4 plan is superseded by the real-reporter replication and the August 24 Ledidi correction.

## Materials and provenance

Canonical source root: `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE`.
Raw-output worktree: `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-si3-replication`.
All paths below are relative to the indicated root. Exact absolute paths, sizes, tracked state and SHA-256 digests for all 32 frozen files are in `data/provenance.json`.

| Asset | Location / availability | Preservation in this draft |
|---|---|---|
| Selected replication matrix | Canonical root `analysis/mhb-optimizer-benchmark/sequences/si3_replication_results.csv`; tracked, 25 rows | Byte-for-byte `data/si3_replication_results.csv` |
| Every collected run, including Ledidi superseded and sweep runs | Canonical root `analysis/mhb-optimizer-benchmark/sequences/si3_replication_all_runs.csv`; tracked | Byte-for-byte `data/si3_replication_all_runs.csv` |
| Five matched start sequences | Canonical root `analysis/mhb-optimizer-benchmark/sequences/si3_start_sequences.fasta`; tracked | Byte-for-byte `data/si3_start_sequences.fasta` |
| Run summaries including endpoint sequences, all 304 predictions, 25-head panel and construct metadata | Sibling root `analysis/mhb-optimizer-benchmark/outputs/{method}_real_s{0..4}/summary.json`, except corrected Ledidi uses `ledidi_real_s{0..4}_ybar5/summary.json`; 25 existing files, untracked/gitignored | All 25 copied to `data/raw_summaries/` |
| Original collector and figure generator | Canonical root `analysis/mhb-optimizer-benchmark/{collect_si3_replication.py,make_si3_replication_figure.py}`; tracked | Frozen copies in `data/source_code/` |
| Run code and shared config | Canonical root `analysis/mhb-optimizer-benchmark/{run_optimizer.py,si3_config.py}`; tracked | Frozen copies in `data/source_code/` |
| Existing rendered figure | Canonical root `analysis/mhb-optimizer-benchmark/figures/si3_replication.{pdf,png}`; present | Replaced here by a fresh composition, rather than reused |
| Existing notes | Canonical root `analysis/mhb-optimizer-benchmark/README.md` and `figures/si3_replication_caption.txt` | Read for audit; contradictory statements resolved against CSV and raw summaries |

The replication matrix's last source commit is `3f80315cbefd1bd9cb951bf13341a56c800abe3d` (2026-08-24), “fix(ledidi): make the objective a maximisation, and re-run the SI-3 arm.” The canonical root's full HEAD is recorded in the provenance manifest.

## What changed from the pasted SI plan

1. **Real reporter is now available.** All 25 summaries specify pIGLET14a + β-globin minimal promoter + mNeonGreen + SV40 polyA. No legacy absolute activity is used.
2. **The old six-arm ranking is obsolete.** The current matrix has five methods, five shared starts each. It includes the corrected Ledidi setpoint-5.0 runs, whose mean log gap is 1.0680, not the README's obsolete 0.9928. FastSeqProp-Gumbel is not part of this replicated matrix.
3. **“Matched compute” requires qualification.** Discrete counts are nearly equal, but are not exactly 60,000: AdaLead spans 59,994–60,000 and SA is 60,001. Gradient arms have substantially fewer forward rows, with additional unmeasured backward work; the figure does not equate these with total compute.
4. **“ISM dominates” is unsupported.** AdaLead has a slightly greater mean endpoint than ISM, but the paired start-level contrast is +0.0133 with a wide 95% t interval [−0.0238, +0.0504]. No superiority/equivalence claim is made from overlap or nonsignificance.
5. **Shared starts require paired comparisons.** The earlier generator uses an independent-samples standard error for its top-two contrast and pools different methods for a family comparison. This draft instead shows individual endpoints and explicitly paired contrasts, without a pooled “discrete beats gradient” claim.
6. **Existing caption has a placement error.** It describes the CRE as downstream of the promoter. Config and run construction place the 200 bp CRE upstream of the 129 bp promoter, with element start 163511 and TSS offset 163840. The draft fixes the order.
7. **Wall-clock cannot rank these methods.** Mixed A6000/H100/A100/H200/L40S assignments are recorded in the CSV. The draft makes no elapsed-time speedup assertion.

## Verification performed

`build.py` validates all of the following before rendering:

- Exactly 25 unique method/start cells, covering all five methods and starts 0–4.
- Shared starting DNA across methods, and 200 bp element length.
- Same real reporter, correct promoter, fluorophore and polyA; 25 cell-type heads and one target.
- Every endpoint log gap, target prediction and background prediction equals its corresponding raw summary value to <1e−12.
- Every log gap reproduces from the stored T and B with epsilon 0.1 to <1e−12.
- Forward count equals the maximum applicable instrumented row counter in each raw summary.
- All selected Ledidi summaries use the corrected setpoint 5.0.

No GPU jobs or new optimization runs were launched. Output PNG was visually inspected for clipping and label overlap; PDF/SVG retain text as text. `validation.json`, `summary_statistics.csv`, and `paired_differences.csv` record verification and computed values.

## Limits and remaining publication work

- Five random starts, one target, one developmental timepoint, one checkpoint, and one reporter; not biological replication and not a universal method benchmark.
- Chosen method settings differ, particularly optimization budget and stopping conditions; a full equal-total-compute study is still absent.
- Descriptive t intervals use a small n and normality assumption; unadjusted paired intervals should not be promoted to a confirmatory family-wide significance claim.
- Frozen source-code copies document provenance. The standalone plotting script is executable without repository modules, but the original GPU pipeline still needs its model checkpoint, construct registry and software environment.
- All raw endpoint summaries are now copied into this authorized draft folder. Full per-call trajectories were located in the sibling run-output directories but are not needed for these four panels and have not been copied or exhaustively re-audited.
- Source README and caption remain contradictory; this task writes only this SI-03 folder, so upstream prose corrections remain for a later manuscript integration pass.

## Regenerate

From any directory:

```bash
python /path/to/SI-03/build.py
```

Dependencies: Python, numpy, pandas, matplotlib. On this HPC environment:

```bash
LD_LIBRARY_PATH=/home/yang-joon.kim/.conda/envs/gReLu/lib /home/yang-joon.kim/.conda/envs/gReLu/bin/python build.py
```

Outputs: `SI-03.pdf`, `SI-03.png`, `SI-03.svg`, computed statistics and validation JSON. Everything used by the figure is local to `SI-03/data/`; no scratch mount, external style helper, GPU, model inference or network access is required to redraw it.
