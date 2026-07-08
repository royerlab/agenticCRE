# MHB (midbrain-hindbrain boundary) @ 16hpf — synthetic enhancer design report

Campaign: SLURM job 34667013 · scaffold: pIGLET14a + mouse β-globin minimal promoter (129 bp) + mNeonGreen + SV40 polyA · motif DB: CisBP_v2 Danio rerio · target: `midbrain hindbrain boundary` @ 16 hpf (1 target task vs 24 background celltypes).

> **Provenance note.** The design agent hit the async-ISM fire-and-forget bug (fixed in PR #220) and abandoned the run before the comp-biologist executed. The ISM SLURM array itself COMPLETED, so the 3 designs + Decima metrics are real. The comp-bio audit below (off-target 50%-rule, Polygraph, QC, CisBP grammar) was **re-scored 2026-07-05** (job 34675005) by reproducing the notochord comp-bio logic on the 3 designs at the proper scaffold — T/B reproduce the ISM values exactly (e.g. seed42 T=1.123, B=0.331). QC uses the real `compute_qc` (stronger than notochord's local-estimate fallback).

## ⚠️ Headline: all 3 MHB designs FAIL the specificity audit

Unlike notochord (which mostly passed the 50%-rule), **every MHB design fails the mandatory 50%-of-target off-target rule** — and the QC composite is **FAIL** (not WARN) for all three. The blocking issue is the same in each case: **telencephalon activity slightly EXCEEDS the MHB target** (ratio 1.03–1.06 > 1.0 → "off-target exceeds target → non-specific"), plus neural tube / spinal-cord / optic-vesicle leakage above 50% of target. The designs have good target activity (T≈0.9–1.1) and strong, on-target CisBP grammar (six7/pax/irx), but those same neural TFs drive broad activity across the neural plate — so the sequences are potent but **not MHB-specific** on Decima. These are not wet-lab-ready as-is; they need a specificity-focused re-optimization (e.g. a `log_gap` / off-target-penalized objective that down-weights telencephalon + neural tube).

## Summary (ranked by target activity)

| Rank | Design | T_mean | B_mean | log_gap | passes 50%? | worst off-target (ratio) | polygraph | QC | verdict |
|---|---|--:|--:|--:|:--:|---|--:|---|---|
| 1 | `ism_seed42` | 1.123 | 0.331 | 1.222 | ❌ | telencephalon (1.025) | 0.924 | 0.708 FAIL | caveat |
| 2 | `ism_seed888` | 0.962 | 0.289 | 1.203 | ❌ | telencephalon (1.055) | 0.923 | 0.669 FAIL | caveat |
| 3 | `ism_seed137` | 0.942 | 0.271 | 1.245 | ❌ | telencephalon (1.031) | 0.924 | 0.702 FAIL | caveat |

## Per-design detail (Decima + off-target audit + CisBP grammar + QC + full sequence)

### ism_seed42
- **Decima:** target_mean=1.1228, background_mean=0.3307, background_max=1.1507 (celltype: telencephalon, ratio 1.025), log_gap=1.2224 (ln(T/B)).
- **Off-target 50%-rule audit:** FAILS — 3 background celltype(s) > 0.5×target: neural tube (0.72×T), spinal cord neural tube (0.542×T), telencephalon (1.025×T).
- **CisBP_v2 grammar:** 57 hits / 13 TFs. MHB-driver families → PAX 4 (pax7a×4); IRX 1 (irx3b×1); SIX 9 (six7×9).
- **Polygraph naturalness:** 0.924 (zebrafish_promoters ref; in-distribution).
- **QC composite:** 0.708 / **FAIL**. Components: expression=0.561, specificity=0.801, ot_safety=0.792, naturalness=0.924, motif=0.083, complexity=1.000.
  - blocking: 1 off-target(s) exceed target activity. Designed sequence is non-specific.
  - warnings: 22 of 24 expected motifs missing.
- **Verdict:** caveat.
- **Designed sequence (200 bp):**
  ```
  AGTGGTAAGGGGGCTATTTGCACTTCCCCAAGTCCAAAAGGGCTTTTGCTGTGGGTTAGAGGAAGCTATCCCGCAATTGTGCATGGCATGCCGCCCCTCGGCCTCCCTCGTGTTGTACTATAAGCTCACTGAAACAAAGAGCTTAGTGATGGAGACGCATCTTCCATTGCTAGTTTAGGGGGCGAAAAGCGGGGGTCCCG
  ```

### ism_seed888
- **Decima:** target_mean=0.9617, background_mean=0.2889, background_max=1.0149 (celltype: telencephalon, ratio 1.055), log_gap=1.2025 (ln(T/B)).
- **Off-target 50%-rule audit:** FAILS — 4 background celltype(s) > 0.5×target: neural tube (0.728×T), optic vesicle (0.523×T), spinal cord neural tube (0.533×T), telencephalon (1.055×T).
- **CisBP_v2 grammar:** 74 hits / 14 TFs. MHB-driver families → PAX 8 (pax7a×8); SIX 9 (six7×9).
- **Polygraph naturalness:** 0.923 (zebrafish_promoters ref; in-distribution).
- **QC composite:** 0.669 / **FAIL**. Components: expression=0.481, specificity=0.786, ot_safety=0.750, naturalness=0.923, motif=0.042, complexity=0.900.
  - blocking: 1 off-target(s) exceed target activity. Designed sequence is non-specific.
  - warnings: 23 of 24 expected motifs missing.
- **Verdict:** caveat.
- **Designed sequence (200 bp):**
  ```
  GGCTATTGCGACACCACTAGGTGGCGTATTGCGTCACAAGGTCTGTGGCCGCAAGGGCTGTGGCGCCAATTTCAAAAGTGTGAAATGAATGGAATGCGAATATACTAAGATGAAAAGAGGGTTTCACGCGGGGAGCAGCATCTTCTATTCATCCTCTGTCAGAGAGGAACAAAGGCAGAACGAAAGACGGGAACAGGGGC
  ```

### ism_seed137
- **Decima:** target_mean=0.9422, background_mean=0.2712, background_max=0.9718 (celltype: telencephalon, ratio 1.031), log_gap=1.2451 (ln(T/B)).
- **Off-target 50%-rule audit:** FAILS — 2 background celltype(s) > 0.5×target: neural tube (0.722×T), telencephalon (1.031×T).
- **CisBP_v2 grammar:** 87 hits / 18 TFs. MHB-driver families → PAX 9 (pax7a×9); IRX 2 (irx3b×2); SIX 13 (six7×13).
- **Polygraph naturalness:** 0.924 (zebrafish_promoters ref; in-distribution).
- **QC composite:** 0.702 / **FAIL**. Components: expression=0.471, specificity=0.813, ot_safety=0.833, naturalness=0.924, motif=0.083, complexity=1.000.
  - blocking: 1 off-target(s) exceed target activity. Designed sequence is non-specific.
  - warnings: 22 of 24 expected motifs missing.
- **Verdict:** caveat.
- **Designed sequence (200 bp):**
  ```
  GCCAATGTCCGCCTCTACAAAAGAATCAATTGTTCTGCAATAAGCGTAGTACCCCATGCCTAACTTGTGAGACGGAAAATCGTTACTGACCACTTCCTATTGGTCTGCGCGTACAGTGTGGTGTTAGCATGCAGTGGCTGGGGGGAATTGAAACATTTTGAATCACAAAGAATGAGGGGCTTGGGGATGCTTTGTATGTC
  ```

## Notes

- **`motif` QC component ≈ 0.04–0.08** = only 1–2 of 24 *canonical MHB marker TF names* matched by exact name (same artifact as notochord). The CisBP scan DID detect real MHB/midbrain driver families — **SIX (six7 ×9–13), PAX (×4–9), IRX (×1–2)** — so the low motif score is a name-list-coverage artifact, not an absence of MHB grammar.
- **Absolute activity T≈0.9–1.1** is the realistic pIGLET14a scaffold level (vs the old inflated chr4 T=10.36).
- **seed42 ≈ seed137 ≈ seed888** all converge to the same six7/pax/irx neural grammar and the same telencephalon-leak failure mode — this is a systematic specificity limitation for MHB at this locus, not a per-seed fluke.

## Re-optimization for the telencephalon off-target (min_gap) — 2026-07-06

The original designs used the `log_gap` objective (`log T − log(mean background)`), which
penalizes the *mean* over 24 background celltypes and therefore dilutes any single leaky
neighbor — the reason telencephalon slipped through. We re-optimized with the
**off-target-penalized `min_gap`** objective (`target − λ·mean(top-K worst background)`,
`top_k=4`, `λ=1.5`), which puts the penalty directly on the worst off-targets
(telencephalon + neural tube + spinal cord + optic vesicle). Batched scaffold-aware ISM,
5 seeds (3 warm-starts from the designs above + 2 random), SLURM array 34680818.

| Design | T (was) | telencephalon (was) | neural tube | log_gap | QC | 50%-rule |
|---|--:|--:|--:|--:|---|:--:|
| `reopt_ism_seed42` | 0.782 (1.124) | 0.847× (1.025) | 0.594× | 1.252 | WARN (was FAIL) | ❌ |
| `reopt_ism_seed137` | 0.697 (0.944) | 0.803× (1.031) | 0.626× | **1.317** | WARN (was FAIL) | ❌ |
| `reopt_ism_seed888` | 0.635 (0.963) | 0.911× (1.055) | 0.606× | 1.248 | WARN (was FAIL) | ❌ |

Sequences: `sequences/mhb_reopt_sequences.fasta`; summary: `sequences/mhb_reopt_ranked.csv`.

**Outcome — partial win, then a genuine ceiling.** `min_gap` removed the *hard* fail on all
3 warm-starts: telencephalon dropped from *above* target (1.03–1.06×) to *below* it
(0.80–0.91×), so the "off-target exceeds target" blocking issue cleared and **QC improved
FAIL → WARN**. But no design clears the full 50%-rule: telencephalon and neural tube plateau
at **0.6–0.9× target** by ~round 20 and won't go lower without further target loss (the two
random seeds collapsed to T ≈ 0.001 — the trivial "silence everything" min_gap solution,
which is why a target floor / warm-start is required). Knocking telencephalon down promoted
**neural tube** to the new co-limiting off-target — whack-a-mole *within* the anterior-neural
cluster. `six7` remained 11–13 hits after optimization: the Six/neural grammar drives both
MHB and forebrain, so it cannot be removed without killing the target.

**Interpretation — a real MHB specificity ceiling at this locus.** Telencephalon and neural
tube share too much regulatory grammar with the MHB target for Decima to separate them beyond
~1.2–1.6× on this scaffold. This is biology (pan-neural-plate TF code; Six3-family motifs
anchor anterior forebrain), not an optimization bug. **Decision (2026-07-06): accept the
ceiling.** Keep `reopt_ism_seed42` (most target retained, T=0.782, telencephalon below target)
and `reopt_ism_seed137` (highest log_gap, 1.317) as the more-specific variants. For lightsheet
imaging this may be acceptable if MHB is spatially resolvable from forebrain/neural tube.
Regenerate: `campaigns_scaffold/reopt/mhb_reopt.sbatch` (batched min_gap ISM + audit).