Revise Round 1 verified successful (`has_blocking_issues=False`, HIGH count 3→0, both key ML claims independently confirmed). No Round 2 needed. Proceeding to final master-report assembly — emitting `summary_markdown` as final output.

---

# Designed enhancer for zebrafish notochord @ 16hpf

**Session**: `session_20260701_234910_3be1390a`
**Organism**: *Danio rerio* (GRCz11) · **Target**: notochord · **Timepoint**: 16hpf
**Downstream experiment**: transgenic reporter (Tol2 / pIGLET) · **Tolerance**: balanced · **Element length**: 200 bp
**Revise rounds executed**: 1 of max 2 (specificity-aware objective + forced seed diversity)

## Population summary
- **20 endogenous candidates** proposed by the biologist from Zebrahub-Multiome V3 notochord-specific ATAC peaks (top1_celltype=notochord for all 20; anchor genes ihhb, tbxta, foxa2, col2a1a/b, sox9a, entpd5a, loxl1, twist2). All 20 predict at T ≈ 0.03–0.05 on Decima — consistent with the documented endogenous-ceiling for zebrafish enhancers (~0.2 T), not a pipeline defect.
- **3 Round-1 ISM designs** with distinct warm-starts + `min_gap` objective; all 3 unique. Round-0 log_gap-optimized designs were rejected for off-target dominance (paraxial mesoderm 73% of T, plus pronephros / periderm / brain / hatching gland) and RNG seed collapse (n_unique=1).
- **Motif-DB caveat**: JASPAR2024 fallback_basic scan was the only motif DB available; no HOCOMOCO v12 hits for T-box / forkhead (Foxa2) / Sox9 could be verified. This is a *coverage gap*, not negative evidence — the current motif audit cannot confirm nor rule out notochord-canonical grammar.

## Recommended top-3 (agent's cross-population ranking)

### 1. **Pareto-optimal high-activity** — `r1_seedY_ihhb`
Warm-started from the *ihhb* (Indian Hedgehog b) notochord ATAC peak. **T_mean = 10.36 (~207× the best endogenous), log_gap = 1.09, worst off-target = adaxial cell at 47.7% of T** — all 5 originally-blocking off-targets (paraxial mesoderm 42.9%, pronephros 35.1%, periderm 45.1%, brain 32.8%, hatching gland 46.2%) independently confirmed <50%. ~~Polygraph naturalness = 0.924 (no OOD flag), QC composite = 0.81~~ — **RETRACTED 2026-09-17, invalid, do not cite**; see `README.md` item 0 in this directory. The "no OOD flag" conclusion is withdrawn, and the composite carries the contaminated naturalness component at weight 0.15 (`src/agenticcre/sdk/qc.py:327-334`). The WARN status itself stands and is set by the warning list, not by the composite (`:506-512`). **This is the pick to ship to the wet lab**, on the target-activity and off-target numbers alone.

### 2. **Balanced knee-point** — `r1_seedX_col2a1b`
Warm-started from the *col2a1b* peak — col2a1 is the canonical notochord ECM marker, giving this design the strongest biology-anchored rationale of the three. **T_mean = 7.59, log_gap = 1.03, worst off-target = paraxial mesoderm at 49.4%** (just under threshold). Slightly lower T than seedY but a stronger endogenous-grammar anchor; keep as **backup construct** and use as a diversifier if two constructs are being cloned in parallel.

### 3. **Biology anchor / diagnostic** — `r1_seedZ_tbxta`
Warm-started from *tbxta* (Brachyury) — the notochord master regulator. **T_mean = 1.6, log_gap = 0.76**, but 3 of 5 original off-targets remain >50% (pronephros 52%, periderm 56%, brain 57%). Do not ship as-is; useful as a **mechanistic control** to test whether tbxta-locus warm-start biases towards T-box grammar in future revise rounds (contingent on HOCOMOCO v12 becoming available).

## Key evidence
- **Off-target discrimination**: seedY_ihhb and seedX_col2a1b independently pass the per-celltype 50%-of-target rule (mandatory audit per `docs/lessons/objective-function-evaluation-protocol.md`).
- ~~**Naturalness**: Polygraph scores >0.9 for all 3 Round-1 designs — warm-starting from endogenous peaks kept the ISM search in-distribution.~~ **RETRACTED 2026-09-17.** The scorer returned a near-constant around 0.92 whatever it was given, so ">0.9 for all 3" is what you would see whether the search stayed in distribution or left it. It cannot distinguish the two and supports nothing. See `README.md` item 0.
- **Objective choice**: `min_gap` (max-off-target penalty) directly targeted the failure mode; `log_gap` alone allowed adaxial/myotome off-targets via bHLH E-box accumulation.
- **Motif shift**: bHLH E-box density dropped from 4 hits (Round-0 collapsed seq, drove paraxial off-target) → 2 hits (seedY_ihhb).

## Caveats & recommended next steps
1. **Insertion-site**: all ISM ran at the Decima default MHB TSS (chr4:29480218), not pIGLET14a (chr14:32826253). Before cloning, re-predict the winning design at pIGLET14a to confirm target activity holds in the safe-harbor context (memory: `cross_locus_ism` — scores are consistent, but sequences diverge).
2. **Motif DB gap**: install HOCOMOCO v12 / Vierstra archetype PWMs and re-scan; JASPAR2024 fallback_basic missed T-box/Fox/Sox9 which are the notochord-canonical grammar (memory: `feedback_jaspar_mhb_motif_gaps`).
3. **Endogenous baseline**: all 20 endogenous candidates peak at T ≈ 0.05 — do NOT substitute an endogenous peak for the ISM design in wet lab (~200× lower expected reporter signal).
4. **Wet-lab validation**: submit `r1_seedY_ihhb` (+ `r1_seedX_col2a1b` as backup) to the wet lab for Tol2 injection with EBFP@pIGLET14a reporter; observe at 16–24hpf; expect strong notochord signal with residual adaxial/paraxial expression at ≤50% of notochord intensity.

**Artifacts on disk** (all three role-reports + snapshots preserved for D-4 audit):
- `biologist_report.json`
- `ml_prediction_report.json` (Round-1) + `ml_prediction_report.round_0.json` (snapshot)
- `interpretation_report.json` (Round-1) + `interpretation_report.round_0.json` (snapshot)