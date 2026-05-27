# Biologist peaks-distal — MHB @ 16hpf validation (pax2a recovery)

**Date:** 2026-05-26
**Branch:** `biologist-peaks-distal`
**Validation script:** `scripts/biologist_peaks_distal/01_validate_mhb_pax2a.py`
**Validation artifacts:** `analysis/biologist_peaks_distal_mhb/` (gitignored — regenerate via the script)

## TL;DR

The new `peaks_from_de_genes` tool, with default filters (5'-of-TSS strand-aware, `peak_type ∈ {intergenic, promoter}`, V3 z ≥ 2.0, max-distance ≤ 50 kb), **recovers both pax2a-anchored peaks from the May 2026 PI handoff design panel**. The new `score_motif_windows` tool, scoring 500-bp windows with the cisBP_v2_danio_rerio motif set, produces top-1 windows that overlap the hand-curated 500-bp candidates with Jaccard ≥ 0.81.

## Pass criteria

| Criterion | Threshold | Result |
|---|---|---|
| **A.** `13-29766310-29767145` (pax2a distal -4.1 kb, intergenic) recovered | present in `peaks_from_de_genes` output | **PASS** |
| **B.** `13-29768232-29769128` (pax2a proximal -2.2 kb, promoter) recovered | present in `peaks_from_de_genes` output | **PASS** |
| **C.** Top-1 500-bp window overlaps hand-curated Candidate 1 (`chr13:29766363-29766863`) | Jaccard ≥ 0.5 | **PASS** (Jaccard = 0.81) |
| **D.** Top-1 500-bp window overlaps hand-curated Candidate 2 (`chr13:29768602-29769102`) | Jaccard ≥ 0.5 | **PASS** (Jaccard = 0.92) |

## Tool inputs

```python
peaks_from_de_genes(
    genes=["pax2a"],
    organism="zebrafish",
    target_celltype="midbrain_hindbrain_boundary",
    min_z=2.0,
    max_distance_bp=50_000,
    peak_type_keep=["intergenic", "promoter"],
    side="upstream",
    include_linked=True,
    include_nearest=True,
)
```

The pax2a TSS is at chr13:29,770,837 (Ensembl `ENSDARG00000028148`, `+` strand). "Upstream" = peak center < TSS, recovered via GTF lookup inside the tool.

## Raw output (filtered, sorted by celltype match + V3 z-score)

| peak_id | peak_type | side | distance_to_tss | top1_celltype | top1_z | gene_match |
|---|---|---|---|---|---|---|
| **`13-29766310-29767145`** | intergenic | upstream | 3 136 | midbrain_hindbrain_boundary | **3.78** | pax2a (linked+nearest) |
| **`13-29768232-29769128`** | promoter   | upstream | 2 156 | midbrain_hindbrain_boundary | **2.55** | pax2a (linked+nearest) |
| `13-29741918-29742878`     | intergenic | upstream | 12 894 | neural_posterior | 3.08 | pax2a (linked) |
| `13-29762756-29763884`     | promoter   | upstream | 271 | neural_crest | 2.73 | pax2a (linked) |

Filter outcome from `n_total = 33` pax2a-matched peaks in the V3 cache:

- `n_dropped_side = 28` (downstream / 3' of TSS — biologically intragenic for `+` strand pax2a)
- `n_dropped_peak_type = 1` (one intronic peak that passed the side filter)
- `n_dropped_distance = 0`, `n_dropped_min_z = 0`
- `n_returned = 4`

The two MHB-specific peaks rise to the top of the sort because their `top1_celltype` matches `midbrain_hindbrain_boundary`. The other two upstream peaks (neural_posterior, neural_crest) are returned but rank lower — biologically reasonable additional context for a "broad neural" enhancer panel.

## 500-bp window scoring

```python
score_motif_windows(
    sequence=<peak DNA from danRer11 FASTA>,
    organism="zebrafish",          # → cisBP_v2_danio_rerio
    window=500, stride=50, top_k=3,
    celltype_motifs=[<MHB-driver TFs>],
)
```

`celltype_motifs` was the curated MHB driver list (PAX, EN, GBX, LMX, DMBX, OTX, IRX, HER5, WNT1, FGF8A).

### Candidate 1 (distal intergenic, `13-29766310-29767145`, 835 bp)

| rank | window (abs coords) | hits | MHB-weighted | jaccard vs hand-curated `13:29766363-29766863` |
|---|---|---|---|---|
| 1 | `13:29766310-29766810` | 172 | 78 | **0.81** |
| 2 | `13:29766360-29766860` | 168 | 56 | (top-1 already passes; not separately scored) |
| 3 | `13:29766410-29766910` | 173 | 54 | — |

Top-1 per-TF top-8: `[('six7', 28), ('CABZ01057488.2', 28), ('kdm2ba', 26), ('e2f3', 16), ('gata3', 12), ('pax7a', 11), ('foxo4', 8), ('sox19b', 6)]`. These are the raw cisBP regex-scan counts — high values for `six7` and `kdm2ba` reflect the permissive consensus scanner (no IC threshold), not mechanistic dominance. The MHB-weighted count of 78 (out of 172 total) is the more biologically meaningful aggregate.

### Candidate 2 (proximal promoter, `13-29768232-29769128`, 896 bp)

| rank | window (abs coords) | hits | MHB-weighted | jaccard vs hand-curated `13:29768602-29769102` |
|---|---|---|---|---|
| 1 | `13:29768582-29769082` | — | 107 | **0.92** |

Top-1 per-TF top-8: `[('six7', 37), ('e2f3', 27), ('CABZ01057488.2', 27), ('pax7a', 21), ('kdm2ba', 16), ('gata3', 10), ('arid5b', 9), ('foxo4', 8)]`. MHB-weighted = 107 (higher than the distal peak, consistent with promoter-proximal motif density being elevated).

## Interpretation caveats (these are NOT mechanistic claims — see role boundary)

- The high per-TF counts for `six7` and `kdm2ba` reflect their short / degenerate consensus motifs in cisBP, not mechanistic dominance. The comp-biologist downstream should re-score with PWM-aware scanning if a quantitative ranking is needed.
- The MHB-weighted count is the cleanest signal at the biologist-agent level — it filters hits to only TFs we expect to drive MHB.
- The Jaccard ≥ 0.81 overlap with the hand-curated 500-bp candidates says the tool's window picker would converge on essentially the same fragment a human curator chose by eye.

## Outputs produced

| File | Purpose |
|---|---|
| `analysis/biologist_peaks_distal_mhb/biologist_report_mhb_pax2a_validation.json` | Full `BiologistReport` with 4 candidates, `full_length_sequence`, `chopped_500bp_windows`, `peak_metadata`, `motif_db_used="cisBP_v2_danio_rerio"`. |
| `analysis/biologist_peaks_distal_mhb/raw_peaks_response.json` | Raw `peaks_from_de_genes` payload. |
| `analysis/biologist_peaks_distal_mhb/jaccard_report.json` | Hand-curated vs top-1 window overlap stats. |

The `analysis/` directory is gitignored — re-run `01_validate_mhb_pax2a.py` to regenerate.

## What this validation does NOT cover

- **Downstream Decima/DanioDecima scoring** — the biologist agent does not call activity predictors per the existing role boundary (D-14, Pitfalls §"Pre-screening with predict_activity"). Forward-pass validation against the V3-on-DanioDecima negative result (`peaks-parts-list-preliminary.md`) is a separate ML-scientist task.
- **Multi-gene panels** — only pax2a was used here. Multi-gene calls (e.g. full MHB driver list `[pax2a, en2a, fgf8a, her5, gbx2]`) are wired through the same code path; the per-gene TSS lookup and side filter generalize, but Jaccard-overlap validation against hand-curated 500-bp picks is gene-specific and was not run for the other anchor genes in this session.
- **Human / mouse path** — `peaks_from_de_genes` raises `NotImplementedError` for non-zebrafish organisms; `score_motif_windows` routes to JASPAR2024 via `jaspar_scan` for human / mouse but was not exercised in this validation.

## Next steps

1. Curate the comp-biologist SKILL.md to consume `CandidateSequence.chopped_500bp_windows[*].per_tf_counts` as input to mechanistic interpretation.
2. Run the same workflow for the remaining 5-tissue paper panel: adaxial, neuron, LPM/drl, notochord/tbxta, hematopoietic (project memory: 3/5 already have designs from `design-seq-examples`; this would add a "peaks-parts-list distal" arm to all 5).
3. Wire `score_motif_windows` with PWM-aware scanning for zebrafish (the current consensus regex is intentionally permissive; an IC-weighted scan would tighten the ranking signal).
