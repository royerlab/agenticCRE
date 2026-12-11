# MHB @ 16hpf — Biologist Pre-ISM Reasoning Trace (narrated)

**Prompt:** *"Design a synthetic enhancer for the zebrafish midbrain-hindbrain boundary (MHB) at 16 hpf."* — biologist-discovery only, **stop before ISM**.

This document narrates, step by step, how the AgenticCRE **biologist sub-agent** went from that one-line prompt to a ranked set of endogenous candidate regions. It is the discovery half of the pipeline — the part that decides *which DE genes to anchor on* and *which peaks to draw candidates from* — and it runs on CPU with **no model scoring and no optimization** (those are the AI/ML-scientist's job, deliberately excluded here).

---

## Run at a glance

| | |
|---|---|
| Model | `claude-opus-4-7` (orchestrator + biologist sub-agent) |
| Wall time | ~13 min (2026-06-04 12:00:46 → 12:13:48) |
| Tool calls | 47 total; 15 substantive (non-Bash/Read/Write) graded |
| Reasoning visibility | **15/15 (100%)** — every graded call carries a recorded rationale |
| Status | completed (stopped before ISM, as instructed) |
| Tools used | `atlas_search`, `list_available_celltypes`, `de_analysis` ×2, `atac_check_availability`, `peaks_from_de_genes`, `get_tss_coordinates`, `extract_promoters` ×8 |
| Artifacts | `examples/mhb_16hpf_biologist_pre_ism/session_20260604_120046_19712fb3/` (+ `biologist_reasoning_trace.html`) |

**Target resolution:** the user string "MHB" mapped to the exact Zebrahub label **`midbrain hindbrain boundary`** at 16hpf (667 cells, 5630 background) with no substitution needed.

---

## What it produced

### DE / marker genes (50 retained)

Top markers from `de_analysis` (wilcoxon vs all other 16hpf cell types) — dominated by **pan-neural progenitor** genes:

> `mbd3b, si:ch211-212k18.5, sox19a, cldn5a, gfap, pou3f3b, si:ch211-286o17.1, msi1, pou3f3a, si:ch211-137a8.4, nova2, plp1a, mex3b, pcna, tmem47, sox3, cspg5a, pou3f2b, sox2, tuba1c, zbtb16a, marcksb, sox21a, rrm1, celsr1b, her8a, en2b, irx1b, irx1a, otx2b, otx1, fgfbp3, lfng, pax2a, pax5 …`

**Canonical MHB regulators recovered by expanding to top-200:** `her8a` (#35), `irx1b` (#64), `irx1a` (#76), `en2b` (#109), `irx3a` (#117), `otx1` (#143), `otx2b` (#165). The most canonical drivers (`pax2a, pax5, en1a/b, en2a, gbx1/2, wnt1, fgf8a, her5/her11, lmx1b.1/.2`) did **not** reach top-200 — correctly attributed to being *shared across neural domains at 16hpf in the wilcoxon contrast* — and were **retained on literature support + confirmed endogenous accessibility**, not discarded.

### Chosen candidate peaks (18)

16 ATAC-peak-anchored (Zebrahub-Multiome V3 peaks-parts-list) + 2 TSS-proximal fallbacks. Each is a 200 bp window on the peak midpoint (or TSS−150 bp for fallbacks), with real GRCz11 sequence and audit-grade provenance.

| # | Gene | Source | Coords (GRCz11) | ATAC z | MHB specificity (top1 z vs runner-up) | DE rank | Rank |
|--:|------|--------|-----------------|-------:|----------------------------------------|--------:|-----:|
| 1 | **en2b** | atac_peak | chr2:29,975,673–873 (+) | 9.55 | 9.55 vs neural_floor_plate 1.05 | #109 | 0.861 |
| 2 | **en2b** | atac_peak | chr2:29,967,670–870 (+) | 9.43 | 9.43 vs floor_plate 1.00 | #109 | 0.857 |
| 3 | **en2b** | atac_peak | chr2:29,964,315–515 (+) | 9.26 | high | #109 | 0.851 |
| 4 | **pax5** | atac_peak | chr1:21,724,257–457 (+) | 3.92 | — | retained | 0.337 |
| 5 | **pax2a** | atac_peak | chr13:29,766,627–827 (+) (−3.1 kb) | 3.78 | — | retained | 0.382 |
| 6 | **pax5** | atac_peak | chr1:21,718,329–529 (+) | 3.66 | — | retained | 0.328 |
| 7 | **wnt1** | atac_peak | chr23:27,651,807–2,007 (+) (−1.0 kb) | 3.50 | — | retained | 0.360 |
| 8 | **en2b** | atac_peak | chr2:29,973,125–325 (+) | 3.41 | — | #109 | 0.646 |
| 9 | **wnt1** | atac_peak | chr23:27,649,233–433 (+) (−1.6 kb) | 2.89 | — | retained | 0.339 |
| 10 | **pax2a** | atac_peak | chr13:29,768,580–780 (+) (−2.2 kb) | 2.55 | — | retained | 0.339 |
| 11 | **her5** | atac_peak | chr14:30,541,652–852 (+) (−785 bp) | 5.54 | — | retained | 0.381 |
| 12 | **otx2b** | atac_peak | chr17:44,249,766–966 (−) | 3.88 | — | #165 | 0.708 |
| 13 | **gbx1** | atac_peak | chr24:34,113,129–329 (+) | 3.12 | — | retained | 0.259 |
| 14 | **irx1b** | atac_peak | chr19:28,131,791–991 (−) | 2.80 | — | #64 | 0.468 |
| 15 | **otx1** | atac_peak | chr17:24,317,180–380 (+) | 3.46 | — | #143 | 0.460 |
| 16 | **en2a** | tss_proximal | chr7:40,993,506–706 (−) | — | TSS fallback (no V3 peak ≥z2) | retained | 0.213 |
| 17 | **her8a** | tss_proximal | chr7:26,436,486–686 (−) | — | TSS fallback (no V3 peak ≥z2) | #35 | 0.369 |
| 18 | **wnt1** | atac_peak | chr23:27,639,759–959 (+) | 3.78 | — | retained | 0.370 |

The **en2b** peaks are strikingly MHB-specific in the V3 cache (top1 z ≈ 9.5 vs the next cell type ≈ 1.0). Composite `rank_score = 0.5·de_rank_norm + 0.3·literature_support_norm + 0.2·atac_strength_norm`; each candidate also carries `de_log2fc`, `de_padj`, `literature_citations` (PMIDs), `atac_peak_id/summit`, and `v3_tau`/`v3_gini` specificity stats in `provenance`.

---

## Step-by-step reasoning (verbatim rationale per call)

Each biologist tool call is preceded by a recorded *"what am I trying to learn"* and followed by *"what it implies for the next decision"* (the reasoning protocol baked into `BIOLOGIST_AGENT_PROMPT`). Rationales below are quoted from `biologist_reasoning.jsonl`.

1. **`atlas_search`** (species=zebrafish, timepoint=16hpf) — *"Confirm which zebrafish atlases are available locally for 16hpf MHB. atlas_search shows whether Zebrahub vs DanioCell has 16hpf coverage; if nothing local, fall back without downloading."* → Zebrahub (local, multiome).

2. **`list_available_celltypes`** (timepoint=16hpf) — *"Find the exact cell-type label for MHB at 16hpf — could be 'midbrain-hindbrain boundary', 'MHB', or other. If a literal label is absent, map to the closest brain-progenitor population and document."* → exact label `midbrain hindbrain boundary` found; **no mapping needed.**

3. **`de_analysis`** (celltype="midbrain hindbrain boundary", top_n=30, wilcoxon, min_fc=1.5) — *"Top MHB markers; cross-check explicitly for canonical regulators (pax2a, en1/en2, gbx, wnt1, fgf8a, her5/11, otx2b, lmx1b)."* → top-30 dominated by pan-neural markers; **canonical regulators absent.**

4. **`de_analysis`** (top_n=200, min_fc=0.5) — *"The top-30 is pan-neural; expand to top-200 to surface canonical regulators with their actual log2FC/rank. They may be outside top-30 because they're shared with other neural domains, but they're load-bearing for MHB-specific design."* → recovered her8a/irx1b/irx1a/en2b/otx1/otx2b at lower ranks.

5. **`atac_check_availability`** (atlas=zebrahub, timepoint=16hpf) — *"Decide whether to anchor on ATAC summits over plain TSS windows."* → legacy ATAC path absent (`available=False`).

6. **`peaks_from_de_genes`** (genes=[pax2a, pax5, pax8, en1a/b, en2a/b, gbx1/2, wnt1, fgf8a, her5/11, otx1/2b, lmx1b.1/.2, irx1a/b/3a, her8a, fgfbp3, lfng], side=upstream, min_z=2, max_dist=50 kb) — *"Raw ATAC files are absent, but peaks_from_de_genes uses the V3 peaks-parts-list cache — the supported ATAC-anchoring route in this codebase. Query both the canonical regulators and the top DE genes; fall back to TSS-proximal where it returns nothing."* → **152 peaks returned → 40 kept** after filters.

7. **`get_tss_coordinates`** (13 anchor genes) — *"Get Ensembl IDs + TSS (chrom/pos/strand) to populate provenance.ensembl_id for each anchor."*

8–15. **`extract_promoters` ×8** — *"CandidateSequence.sequence must be real DNA; fetch a window around each peak and slice the 200 bp centered on the peak midpoint."* The biologist sized windows per gene (e.g. en2b needs ~24.5 kb upstream to reach the most distal of its 5 peaks; otx2b is on the minus strand so upstream = higher coords), and used **TSS-proximal fallbacks for en2a and her8a** (no V3 peak ≥z2 upstream). It then wrote `biologist_report.json`.

---

## Cross-validation with prior MHB work

- **Independent rediscovery of the seed-exploration anchors:** the top-3 DE genes here (`mbd3b`, `si:ch211-212k18.5`, `sox19a`) are *exactly* the three endogenous seeds used in the PR #18 MHB seed-exploration study.
- **pax2a panel agreement:** the chr13 pax2a peaks (−3.1 kb / −2.2 kb) line up with the pax2a-anchored MHB panel recovered by PR #166's biologist run.
- **Continuity with the optimization track:** `her5` (chr14), `en2a/en2b`, `wnt1`, and `pax2a` are the same loci behind the AutoDesign her5/en2a basins.

---

## Reproduce

```bash
source scripts/activate_grelu.sh        # module + conda gReLu + LD_LIBRARY_PATH + PYTHONPATH + unset CLAUDECODE
export ANTHROPIC_API_KEY=...            # required
python _archive/scripts-2026-06/e2e-tests/zebrafish_mhb_16hpf_pre_ism.py --model claude-opus-4-7 --max-turns 60

# render the styled HTML walkthrough from a session dir
python _archive/scripts-2026-06/e2e-tests/render_mhb_trace_html.py \
    --session logs/zebrafish_mhb_16hpf_pre_ism/session_<ts>_<id> \
    --out     logs/zebrafish_mhb_16hpf_pre_ism/session_<ts>_<id>/biologist_reasoning_trace.html
```

Both scripts were archived in the 2026-06 cleanup and are kept for the record; they are not maintained.

CPU/login-node safe: the goal forbids all prediction + optimization tools, so the biologist does endogenous-anchored discovery only and stops before ISM.
