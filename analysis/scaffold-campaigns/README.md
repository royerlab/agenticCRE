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

This is the ground-truth reporter from the wet-lab collaborator's SnapGene plasmids (PR #218). Absolute Decima
target activity on this scaffold is **T ≈ 0.8–1.1** — the realistic pIGLET locus level, ~10×
lower than the old inflated `element@chr4-TSS + EBFP` model (T ≈ 10.4). Do not compare across
scaffolds.

## Results at a glance

| Campaign | SLURM job | Designs | Best T / log_gap | 50%-rule | QC | Bottom line |
|---|---|--:|---|---|---|---|
| **notochord** | 34667012 | 6 ISM rows, 5 molecules | 1.119 / 1.725 (`ISM_random_seed_42`) | 5/6 pass | WARN | Specific; `ISM_random_seed_42` is the top pick. `tbxta` marginal (caveat). |
| **MHB** | 34667013 | 3 ISM | 1.123 / 1.222 (`ism_seed42`) | **0/3 pass** | **FAIL** | Potent + on-target grammar, but **telencephalon > target** → not MHB-specific. Re-optimized (see below). |

Notochord CisBP grammar: foxo4 + sox19b driver hits. MHB CisBP grammar: six7 / pax / irx
(genuine midbrain families) — but those same neural TFs drive broad neural-plate leakage.

**The notochord panel holds six rows and five molecules.** `ISM_random_seed_777` is the
same 200 bp sequence as `ISM_random_seed_42`, because the greedy ISM path
(`decima_optimize`) takes no seed argument: the two names are one deterministic search run
twice, and the fourth-decimal difference in T (1.1187 against 1.1182) is the noise of two
forward passes. Both `sequences/notochord_final_sequences.fasta` and
`sequences/notochord_ranked.csv` carry a `duplicate_of` field that says so, and
`tests/regression/test_design_panel_uniqueness.py` checks the annotation against the
sequences on every run. The three `random_seed` names therefore cover two distinct
molecules, `seed_42` and `seed_1337`. Do not delete the row: the Fig 1c and SI harnesses
both read six rows and derive the five molecules themselves, and each asserts the
duplicate pair on every build.

**MHB re-optimization (min_gap, job 34680818):** switching the objective from `log_gap`
(background *mean*) to `min_gap` (penalize top-4 *worst* off-targets, λ=1.5) removed the hard
fail — telencephalon dropped from above target (1.03–1.06×) to below it (0.80–0.91×), QC
FAIL → WARN — but **no design clears the full 50%-rule**: telencephalon + neural tube plateau
at 0.6–0.9× target, and pushing lower collapses the target (random seeds → T≈0). **Decision:
accept the ceiling** — MHB and its anterior-neural neighbors share too much regulatory grammar
for Decima to separate beyond ~1.2–1.6× at this locus. Kept `reopt_ism_seed42` (most target,
T=0.782) and `reopt_ism_seed137` (best log_gap, 1.317) as the more-specific variants. Full
write-up in `mhb_report.md` § *Re-optimization*.

## Files

- `notochord_report.md` — 6 designs: full 200 bp sequences + Decima (T/B/log_gap) + comp-bio
  (off-target 50%-rule, Polygraph, QC, CisBP grammar, verdict).
- `mhb_report.md` — 3 designs, same structure. **Comp-bio was re-scored 2026-07-05** (see below).
- `sequences/{notochord,mhb}_final_sequences.fasta` — designed enhancers, metrics in FASTA headers.
- `sequences/{notochord,mhb}_ranked.csv` — ranked summary tables.
- `sequences/mhb_reopt_sequences.fasta` + `mhb_reopt_ranked.csv` — the min_gap-re-optimized,
  more-specific MHB variants (`reopt_ism_seed42/137/888`).
- `figures/noto_temporal_specificity.png` (+ `.pdf`) + `sequences/noto_temporal_daniocell.csv` —
  notochord temporal-specificity check on the independent DanioCell DanioDecima checkpoint
  (see notochord_report.md § *Temporal robustness*).

**Notochord temporal robustness (DanioCell, job 34784867):** the 3 notochord leads (designed at
16 hpf on Zebrahub) were forward-passed on the independent DanioCell checkpoint (3–120 hpf).
Specificity **holds and strengthens across 16→48 hpf** (only ~4–9% of cell types >50% of target;
log_gap 1.7–2.2) with activity rising over the window — a genuine cross-model robustness result.
It **collapses ≥60 hpf** (25–39% off-target load; pigment lineage + RPE bleed-through), so these
are validated as **early-to-mid embryonic (≤48–58 hpf) tools**.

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
