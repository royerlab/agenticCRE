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

## Recommendation

Ship at **pIGLET14a**. Best balance: **`col2a1b_pIGLET14a`** (T=3.10, best log_gap=0.708). If maximizing raw target activity, `ihhb_pIGLET14a` (T=3.27) is a close alternative with weaker discrimination. Both are far above the endogenous ceiling.

## Caveats / next steps
- Coarse discrimination only (T / B / gap). The full **per-celltype off-target audit** (50%-of-target rule) + Polygraph naturalness + QC were NOT run here (direct ISM, no comp-biologist). Recommend a comp-biologist re-score on `col2a1b_pIGLET14a` (+ `ihhb_pIGLET14a`) before cloning.
- `min_gap` top_k=1 objective (matches the MHB-default Round-1 recipe).

## Artifacts
- `cross_locus_comparison.csv` — the table above
- `multisite_sequences.fasta` — the 4 re-optimized 200 bp elements
- Trajectories + per-run JSON on scratch: `/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/notochord_16hpf_multisite/direct_34658342/` (`ism_<tag>.csv`, `result_<tag>.json`)
- Launcher (reproducibility, in this dir): `run_one_ism.py`, `submit_multisite_ism_array.sh`
