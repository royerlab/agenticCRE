# Scaffold-validation campaigns — MHB & notochord @ 16 hpf

Two `agenticcre design` campaigns (2026-07-03) re-running synthetic-enhancer design for
zebrafish **MHB** and **notochord** at 16 hpf on the **real wet-lab reporter scaffold**,
using the **CisBP** zebrafish motif database (not JASPAR).

## Scaffold (what the agent actually optimizes)

```
[synthetic enhancer, 200 bp — ISM mutates ONLY this]
  → mouse β-globin minimal promoter (129 bp, TATA)
  → mNeonGreen (711 bp) → SV40 polyA
integrated at pIGLET14a (chr14:32,826,253)
```

This is the ground-truth reporter from Vera's SnapGene plasmids (PR #218). Absolute Decima
target activity on this scaffold is **T ≈ 0.8–1.1** — the realistic pIGLET locus level, ~10×
lower than the old inflated `element@chr4-TSS + EBFP` model (T ≈ 10.4). Do not compare across
scaffolds.

## Results at a glance

| Campaign | SLURM job | Designs | Best T / log_gap | 50%-rule | QC | Bottom line |
|---|---|--:|---|---|---|---|
| **notochord** | 34667012 | 6 ISM | 1.119 / 1.725 (`ISM_random_seed_42`) | 5/6 pass | WARN | Specific; `ISM_random_seed_42` is the top pick. `tbxta` marginal (caveat). |
| **MHB** | 34667013 | 3 ISM | 1.123 / 1.222 (`ism_seed42`) | **0/3 pass** | **FAIL** | Potent + on-target grammar, but **telencephalon > target** → not MHB-specific. Needs specificity re-optimization. |

Notochord CisBP grammar: foxo4 + sox19b driver hits. MHB CisBP grammar: six7 / pax / irx
(genuine midbrain families) — but those same neural TFs drive broad neural-plate leakage.

## Files

- `notochord_report.md` — 6 designs: full 200 bp sequences + Decima (T/B/log_gap) + comp-bio
  (off-target 50%-rule, Polygraph, QC, CisBP grammar, verdict).
- `mhb_report.md` — 3 designs, same structure. **Comp-bio was re-scored 2026-07-05** (see below).
- `sequences/{notochord,mhb}_final_sequences.fasta` — designed enhancers, metrics in FASTA headers.
- `sequences/{notochord,mhb}_ranked.csv` — ranked summary tables.

## MHB comp-bio provenance (important)

The MHB design agent hit the **async-ISM fire-and-forget bug** (fixed in PR #220) and abandoned
the run after 1h34m, before the comp-biologist executed — so the campaign produced no
`interpretation_report.json`. The **ISM SLURM array itself completed**, so the 3 designs +
Decima metrics are real. The comp-bio audit in `mhb_report.md` was **re-scored 2026-07-05**
(SLURM job 34675005) by reproducing the notochord comp-bio logic on the 3 designs at the proper
scaffold: T/B reproduce the ISM values exactly (seed42 T=1.123, B=0.331), QC uses the real
`agenticcre.sdk.qc.compute_qc`. Contributing checkpoint/paths bug fixed in PR #221.

Regenerate the MHB comp-bio re-score:

```bash
# on the main worktree; needs a GPU (~15 s after model load)
sbatch <hpc>/campaigns_scaffold/reports/mhb_rescore.sbatch   # → mhb_interpretation_report.json
```

## Heavy / regenerable outputs (gitignored, on HPC scratch)

Full run trees (ISM trajectories, per-seed result JSONs, reasoning logs, prediction/interpretation
JSONs) live under:

```
/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/{mhb,notochord}_16hpf/piglet14a_minP_mNG_job_346670{13,12}/
/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/campaigns_scaffold/reports/   # reports + mhb_rescore.{py,sbatch} + mhb_interpretation_report.json
```
