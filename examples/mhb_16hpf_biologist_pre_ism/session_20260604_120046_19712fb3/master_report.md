# Pre-ISM Biologist Discovery — MHB @ 16 hpf

**Report location:** `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/logs/zebrafish_mhb_16hpf_pre_ism/session_20260604_120046_19712fb3/biologist_report.json`

**Atlas / data sources:**
- RNA: Zebrahub developmental atlas (Lange et al. 2024), 16 hpf, label = `midbrain hindbrain boundary` (exact match, 667 cells; n_background = 5,630). No label substitution needed.
- ATAC: Zebrahub-Multiome **V3 peaks-parts-list cache** (per `memory/peaks_parts_list.md`). The legacy `atac_peaks.bed` route was absent — V3 is the canonical zebrafish ATAC source in this codebase.
- Genome: GRCz11. NO prediction/optimization/motif-scoring tools were run (CPU-only pre-ISM scope respected).

---

## (a) DE / marker genes the biologist anchored on

**Wilcoxon DE (top 30 at 16 hpf MHB vs all other celltypes):** dominated by pan-neural progenitor markers — `sox2`, `sox3`, `sox19a`, `pou3f3a/b`, `pou3f1`, `pou3f2b`, `msi1`, `gfap`, `nova2`, `plp1a`, `cspg5a`, `celsr1b`, `mbd3b`, `pcna`, `marcksb`, etc.

**Canonical MHB regulators recovered (top 200):**
| Gene | DE rank | log2FC | padj |
|---|---|---|---|
| her8a | 35 | 1.74 | 8e-114 |
| irx1b | 64 | 1.93 | 2.9e-88 |
| irx1a | 76 | — | — |
| en2b | 109 | 2.64 | 5.5e-79 |
| otx1 | 143 | 1.42 | 1.7e-54 |
| otx2b | 165 | 2.60 | 3.1e-76 |

**Literature-anchored regulators NOT in top 200** but retained based on literature priors (PMIDs stored per candidate): `pax2a`, `pax5`, `pax8`, `en1a/b`, `en2a`, `gbx1`, `gbx2`, `wnt1`, `fgf8a`, `her5`, `her11`. The agent flagged the likely reason: at 16 hpf these genes are shared across neural domains, so the wilcoxon contrast won't rank them — endogenous accessibility was confirmed instead via the V3 peaks cache.

---

## (b) Candidate regions chosen (18 total)

All 200 bp, centered on ATAC peak midpoint (or TSS−150 for the two fallbacks). Composite `rank_score = 0.40·de_rank + 0.25·lit_support + 0.15·atac_strength + 0.20·specificity_z`.

| # | Gene | Coords (GRCz11) | Source | Peak class | dist→TSS | V3 max_z | V3 top1 ct | rank |
|---|---|---|---|---|---|---|---|---|
| 1 | **en2b** | chr2:29,975,673-29,975,873 | ATAC | promoter | 645 up | **9.549** | midbrain_hindbrain_boundary | 0.861 |
| 2 | **en2b** | chr2:29,967,670-29,967,870 | ATAC | intergenic | 8,648 up | **9.432** | midbrain_hindbrain_boundary | 0.857 |
| 3 | **en2b** | chr2:29,964,315-29,964,515 | ATAC | intergenic | 12,003 up | **9.257** | midbrain_hindbrain_boundary | 0.851 |
| 4 | otx2b | chr17:44,249,766-44,249,966 | ATAC | promoter | 259 up | 3.881 | floor_plate (MHB top2 z=2.27) | 0.708 |
| 5 | en2b | chr2:29,973,125-29,973,325 | ATAC | intergenic | 3,193 up | 3.406 | midbrain_hindbrain_boundary | 0.646 |
| 6 | irx1b | chr19:28,131,791-28,131,991 | ATAC | promoter | 1,233 up | 2.799 | neural_posterior (MHB top3 z=2.24) | 0.468 |
| 7 | otx1 | chr17:24,317,180-24,317,380 | ATAC | promoter | 1,241 up | 3.463 | floor_plate | 0.460 |
| 8 | her5 | chr14:30,541,652-30,541,852 | ATAC | promoter | 785 up | 5.542 | PSM (MHB top2 z=1.76) | 0.381 |
| 9 | pax2a | chr13:29,766,627-29,766,827 | ATAC | intergenic | 3,136 up | 3.778 | midbrain_hindbrain_boundary | 0.382 |
| 10 | wnt1 | chr23:27,639,759-27,639,959 | ATAC | intergenic | 6,129 up | 3.779 | hemangioblasts | 0.370 |
| 11 | her8a | chr7:26,436,486-26,436,686 | **TSS-prox** | — | TSS−150 | — | — | 0.369 |
| 12 | wnt1 | chr23:27,651,807-27,652,007 | ATAC | promoter | 998 up | 3.499 | midbrain_hindbrain_boundary | 0.360 |
| 13 | pax2a | chr13:29,768,580-29,768,780 | ATAC | promoter | 2,156 up | 2.546 | midbrain_hindbrain_boundary | 0.339 |
| 14 | pax5 | chr1:21,724,257-21,724,457 | ATAC | promoter | 1,028 up | 3.922 | midbrain_hindbrain_boundary | 0.337 |
| 15 | wnt1 | chr23:27,649,233-27,649,433 | ATAC | promoter | 1,564 up | 2.890 | midbrain_hindbrain_boundary | 0.339 |
| 16 | pax5 | chr1:21,718,329-21,718,529 | ATAC | intergenic | 4,404 up | 3.664 | midbrain_hindbrain_boundary | 0.328 |
| 17 | gbx1 | chr24:34,113,129-34,113,329 | ATAC | promoter | 194 up | 3.121 | neural_posterior | 0.259 |
| 18 | **en2a** | chr7:40,993,506-40,993,706 | **TSS-prox** | — | TSS−150 | — | — | 0.213 |

**Why these specifically:**
- **en2b dominates the V3 specificity rank** — its promoter and two distal upstream peaks (−8.6 kb, −12 kb) are the only candidates whose V3 leave-one-out z exceeds 9, all with MHB as top1 celltype. These are the strongest endogenous MHB-specific elements in the upstream cache.
- **pax5, pax2a, wnt1 promoters/distal peaks** are V3 MHB-top1 even though their parent genes did not make the wilcoxon top 200 — included as literature-priority anchors with confirmed endogenous accessibility.
- **otx2b, otx1, her5** are included as MHB regulators even though their top1 celltype in V3 is floor_plate or PSM — kept because MHB sits in the top-3 and the genes are required for MHB identity (literature).
- **en2a and her8a** had NO V3 peak ≥ z=2 in the upstream 50 kb → fell back to a TSS−150 promoter window per D-9. `fallback_reason` is recorded in provenance.
- **fgf8a was intentionally excluded** as a primary MHB candidate: its strongest upstream peaks are NMP/tail-bud-specific at 16 hpf in V3 — the MHB-driving fgf8a elements are not in the upstream-50 kb window.

**Caveats (from `notes`):**
- No `predict_activity` / Decima / DanioDecima scoring was run — all activity ranking is deferred to the ML scientist phase.
- No motif scoring (the scope barred coupling motif scoring to model inference; comp-biologist domain).
- DE-rank component is 0 for pax/wnt/her5/en2a candidates because those genes did not enter the wilcoxon top 200 — the `rank_score` for those candidates is driven by literature + ATAC specificity, not by transcriptional DE. The ML scientist should treat the literature-anchored candidates as priors to be confirmed by model scoring, not as already-ranked picks.

STOPPING — pre-ISM biologist discovery complete.