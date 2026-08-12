# Notochord @ 16hpf — cross-locus re-optimization (pIGLET14a vs pIGLET24b)

Locus-matched follow-up to the MHB-default design run. The two prior winners
(ihhb, col2a1b warm-starts) were re-optimized **at the intended safe-harbor
insertion sites** via `min_gap` ISM (200 bp, 100 iterations, notochord@16hpf),
so the Decima flanking context matches where the construct will actually be
knocked in.

**How:** deterministic 4-task GPU array (`submit_multisite_ism_array.sh` +
`run_one_ism.py`), SLURM `34658342`, `AGENTICCRE_EXECUTION_MODE=direct`. This
replaced an agentic run (`34657646`) that exited 0 but never ran any ISM
(orchestrator fire-and-forgot the ml-scientist). Tasks 1 & 2 show SLURM state
FAILED, but that is a **benign `Bus error` during CUDA/interpreter teardown
AFTER** the optimization completed and results were written — all 4 results are
complete and valid.

## Cross-locus comparison

| Warm-start | Locus | T_mean | B_mean | simple_gap | log_gap | T vs MHB-default |
|-----------|-------|-------:|-------:|-----------:|--------:|-----------------:|
| ihhb | **MHB_default** (chr4) | 10.36 | 3.41 | 6.95 | 1.09 | 1.00× (baseline) |
| ihhb | pIGLET14a (chr14) | 3.27 | 1.84 | 1.43 | 0.574 | 0.32× |
| ihhb | pIGLET24b (chr24) | 1.80 | 1.01 | 0.79 | 0.578 | 0.17× |
| col2a1b | **MHB_default** (chr4) | 7.59 | 2.66 | 4.93 | 1.03 | 1.00× (baseline) |
| col2a1b | pIGLET14a (chr14) | 3.10 | 1.53 | 1.57 | 0.708 | 0.41× |
| col2a1b | pIGLET24b (chr24) | 2.24 | 1.10 | 1.14 | 0.708 | 0.30× |

## Findings

1. **Activity does NOT fully transfer across loci.** Re-optimized target activity at the safe-harbor sites is **2–6× lower** than the MHB-default numbers — the MHB locus is an unusually accessible/favorable context, so the original T=10.36 overpromises for a pIGLET knock-in. This is exactly why one must optimize at the intended insertion site (cross_locus lesson), not just re-predict the MHB design. Absolute activity is still strong: ~35–65× the endogenous notochord ceiling (~0.05).
2. **pIGLET14a > pIGLET24b** for both warm-starts (higher T and simple_gap). pIGLET14a is the better safe-harbor choice for notochord@16hpf.
3. **col2a1b holds discrimination better.** log_gap at both loci is 0.708 for col2a1b vs 0.574–0.578 for ihhb. ihhb has marginally higher raw T at pIGLET14a (3.27 vs 3.10) but weaker specificity.

## SI figures — cross-locus activity + off-target specificity

**Combined 2-panel composite (for direct SI insertion): `../figures/composite_crosslocus_specificity.{png,pdf}`**
— Panel A (activity) + Panel B (specificity) in one file; built + verified with the
figure-style harness (`plot_composite_figure.py`). The two panels also exist standalone
below.

![Composite A|B](../figures/composite_crosslocus_specificity.png)

All activity values are **Zebrahub Decima (V2)** (checkpoint
`.../pretrained_decima-human_rep0_lr3e-05_seed42/version_0`; 304 heads, 24 background
tasks at 16hpf). Source data `offtarget_profiles.csv` (job 35312751);
`compute_offtarget_profiles.py` + `plot_{crosslocus_activity,offtarget_heatmap}.py`.

**Panel A — target activity across insertion sites** — `../figures/crosslocus_activity.{png,pdf}`

![Cross-locus activity](../figures/crosslocus_activity.png)

Absolute notochord (target) activity T for the two warm-starts across the three
insertion sites (log scale). Filled marker = passes the off-target audit, hollow =
fails. Activity drops **2–6×** from the MHB-default context to the safe-harbor loci
(ihhb 10.3→3.3→1.8; col2a1b 7.6→3.1→2.2) yet stays ~25–65× above the endogenous
notochord ceiling (n=20 candidates, T 0.02–0.09).

**Panel B — off-target specificity heatmap** — `../figures/offtarget_heatmap.{png,pdf}`

![Off-target heatmap](../figures/offtarget_heatmap.png)

Predicted activity of each design as % of the notochord (target) level, for all 24
off-target cell types at 16hpf. Columns = (ihhb, col2a1b) × (MHB-default, pIGLET14a,
pIGLET24b); diverging scale centred on the 50%-of-target audit threshold (cool <50% =
specific, red >50% = off-target); cells failing the rule are outlined; each column is
annotated with absolute target activity T and the audit verdict. Both **MHB** designs
pass (0/24 >50%); all four **safe-harbor** designs fail (10–20/24 >50%) — specificity
is achievable at the MHB locus and collapses when re-optimised at pIGLET14a/24b. The
worst off-targets include notochord's midline/paraxial neighbours (adaxial, floor
plate, somite) but also unrelated types (brain, head mesenchyme, telencephalon, heart),
i.e. a broad specificity loss, not just adjacent-lineage bleed.

## Off-target audit (comp-biologist Q3) — BOTH pIGLET14a designs FAIL

Re-predicted each pIGLET14a winner at its own locus context (same legacy EBFP
cargo) and applied the mandatory 50%-of-target rule. The audit re-predicted
target_mean matches the optimization's recorded T **exactly** (rel.err 0.000),
so the verdict is trustworthy.

| Design | target_mean | worst off-target | #celltypes >50% of target | Verdict |
|--------|------------:|------------------|:-------------------------:|:-------:|
| `ihhb_pIGLET14a` | 3.27 | brain 64.9% | **20 / 24** | **FAIL** |
| `col2a1b_pIGLET14a` | 3.10 | head mesenchyme 59.5% | **12 / 24** | **FAIL** |

**This overturns the earlier "ship col2a1b_pIGLET14a" recommendation.** Neither
locus-matched design is specific enough: a broad shoulder of 12–20 cell types
sits at 50–65% of the notochord target. col2a1b is the *less* bad of the two.

**Why it looked fine but isn't:** the aggregate `log_gap` (0.708) and mean
`background_mean` (~1.5) looked healthy, but the per-celltype audit exposes many
individual off-targets just above 50%. Classic "never judge specificity by
aggregate metrics" (docs/lessons/objective-function-evaluation-protocol.md).
`min_gap` with `top_k=1` only penalizes the single worst off-target each step,
leaving the rest of the background as an unsuppressed shoulder — and at pIGLET14a
the absolute target (~3) is 3× lower than at MHB, so that shoulder clears 50%.

Contrast: the MHB-default winner (`r1_seedY_ihhb`, T=10.36) passed (worst
off-target adaxial 47.7%). Specificity was achievable at MHB but collapsed when
re-optimized at the safe-harbor locus.

Artifact: `offtarget_audit.json`; launcher `run_offtarget_audit.py` +
`submit_offtarget_audit.sh` (SLURM 34675013).

## Recommendation / next steps

**Do NOT ship either pIGLET14a design as-is.** Options:
1. **Re-optimize at pIGLET14a with a specificity-focused objective** — `min_gap`
   with larger `top_k` (penalize the top-N worst, not just top-1), or
   `bent_offtarget_gap` / `similarity_weighted`, plus a hard per-celltype cap
   (<50% of target) as an acceptance gate. `col2a1b` is the better warm-start
   (closest to passing).
2. **Re-audit pIGLET24b + the MHB winner** for a complete specificity picture
   (pIGLET24b's even lower T likely fails worse).
3. If the experiment can tolerate the MHB locus, `r1_seedY_ihhb` is the only
   design that currently passes the audit — but it is optimized at chr4, not a
   safe-harbor site.
- Polygraph naturalness / OOD not yet run (separate check).

## Artifacts
- `cross_locus_comparison.csv` — the table above
- `multisite_sequences.fasta` — the 4 re-optimized 200 bp elements
- Trajectories + per-run JSON on scratch: `/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/notochord_16hpf_multisite/direct_34658342/` (`ism_<tag>.csv`, `result_<tag>.json`)
- Launcher (reproducibility, in this dir): `run_one_ism.py`, `submit_multisite_ism_array.sh`
