# Biologist Agent — Peaks-Parts-List Distal Enhancer Workflow

**Date:** 2026-05-26
**Branch:** `biologist-peaks-distal`
**Status:** design approved (interview answers locked, see § Decision log)
**Author session:** "design-schema-fine-tune"

## Problem

The Biologist sub-agent currently anchors candidates to top DE genes and TSS-proximal regions or the existing `atac_peaks_near_tss` tool (2 kb default window, no celltype-specificity z-score, no Cicero distal links). The MHB design panel in the May 2026 PI handoff calls out two pax2a-anchored peaks (-4.1 kb distal + -2.2 kb proximal) recovered from the Zebrahub-Multiome peaks-parts-list (V3) — neither is reachable through the current tool surface.

The lab already maintains a queryable resource (`marker_gene_peaks.py` + 77 MB prebuilt `peak_metadata_cache.parquet` covering 640 K peaks × 31 celltype z-scores × Cicero links) but the Biologist agent has no MCP path to it. Goal: bridge that gap without compromising the agent's role boundary (mechanistic motif claims remain comp-biologist's).

## Decision log (interview answers, 2026-05-26)

| Question | Answer |
|---|---|
| Form factor | Tool + SKILL content |
| Workflow scope | Generalizable by (celltype, timepoint); validate on MHB |
| 500-bp chop strategy | Emit motif scan + windows; LLM picks |
| Intragenic filter | Exclude all intragenic (strict) — keep `intergenic` + `promoter` |
| Tool layout | New parallel `peaks_from_de_genes`; keep `atac_peaks_near_tss` |
| Motif DB | `cisBP_v2_danio_rerio` for zebrafish; JASPAR2024 for human/mouse |
| Ranking | Augment with V3 z-score as 4th composite signal |
| Session deliverable | Full: design + implement + validate on MHB |
| Role boundary | Biologist emits raw motif counts; comp-biologist interprets |
| Window tool home | New analysis-server tool `score_motif_windows` (reusable) |
| Validation | Full panel + comparison vs MHB doc Candidates 1 & 2 |

## Architecture

```
Biologist agent flow (new):

  de_analysis(celltype, timepoint) ─► DE gene list
        │
        ▼
  peaks_from_de_genes(genes, organism, target_celltype, ...)   ◄── NEW (discovery_server)
        │   returns: per-peak rows with V3 z-score, Cicero linked_gene,
        │   peak_type, side (upstream/downstream, strand-aware),
        │   distance_to_tss, top1/2/3 celltypes
        ▼
  filter rules (applied in tool):
        - side == "upstream"  (strand-aware, 5' of TSS)
        - distance_to_tss ≤ 50 kb
        - peak_type ∈ {intergenic, promoter}   (excludes exonic + intronic)
        │
        ▼
  fetch_sequence  (existing FASTA primitive; danRer11)
        │
        ▼
  score_motif_windows(seq, organism, ...)    ◄── NEW (analysis_server)
        │   returns: full_length payload + top-K 500-bp windows + per-TF
        │   hit counts. NO mechanistic claims.
        │   - zebrafish → cisBP_v2_danio_rerio (115 motifs, consensus regex)
        │   - human/mouse → JASPAR2024 (PWM, via existing jaspar_scan)
        ▼
  rank candidates (composite score with V3 z-score signal)
        │
        ▼
  write BiologistReport JSON (schema updated for new fields)
```

## Tool 1 — `peaks_from_de_genes` (new in `discovery_server.py`)

Thin wrapper around `marker_gene_peaks.py` (lives on shared FS at `/hpc/projects/data.science/yangjoon.kim/zebrahub_multiome/zebrahub-multiome-analysis/scripts/utils/`). Reads the 77 MB prebuilt parquet cache.

Signature:

```python
peaks_from_de_genes(
    genes: list[str],
    organism: str = "zebrafish",            # zebrafish-only initially; h/m raises NotImplementedError
    target_celltype: str | None = None,     # for top1_celltype filtering & ranking
    min_z: float = 2.0,                     # V3 z-score floor
    max_distance_bp: int = 50_000,
    peak_type_keep: list[str] = ["intergenic", "promoter"],   # excludes exonic + intronic
    side: str = "upstream",                 # "upstream" | "downstream" | "both"; strand-aware
    include_linked: bool = True,
    include_nearest: bool = False,          # off by default (nearest can mis-anchor)
    return_wide: bool = False,
    cache_path: str | None = None,
) -> dict
```

Returns:

```python
{
  "peaks": [
    {
      "peak_id": "13-29766310-29767145",
      "chrom": "13",
      "start": 29766310,
      "end": 29767145,
      "length": 835,
      "gene": "pax2a",                       # query gene that matched
      "peak_type": "intergenic",
      "distance_to_tss": 3136,               # absolute distance (cache convention)
      "side": "upstream",                    # NEW: computed from gene strand
      "tss_position": 29770837,              # NEW: TSS used for side computation
      "strand": "+",                         # gene strand
      "top1_celltype": "midbrain_hindbrain_boundary",
      "top1_z": 3.778,
      "top2_celltype": ..., "top2_z": ...,
      "top3_celltype": ..., "top3_z": ...,
      "max_z": 3.778,
      "tau": ..., "gini": ...,
      "via_linked": true,
      "via_nearest": false
    },
    ...
  ],
  "notes": "..." ,
  "n_total": <int>,             # before filters
  "n_returned": <int>,
  "filter_summary": { ... }
}
```

Implementation notes:
- `side` filtering needs gene-strand info. Use the existing `get_tss_coordinates` tool / GTF lookup at `/hpc/reference/.../GRCz11/genes/genes.gtf.gz`. Strand `+` → upstream = peak_center < TSS; strand `-` → upstream = peak_center > TSS.
- `marker_gene_peaks.peaks_for_genes()` is called via `sys.path` insert (no install required); the parquet cache path is the canonical one.
- The cache's `distance_to_tss` is **absolute** (always positive). The new `side` field disambiguates direction.

Risk classification: `LOW_RISK` (read-only).

## Tool 2 — `score_motif_windows` (new in `analysis_server.py`)

```python
score_motif_windows(
    sequence: str,
    organism: str,                          # "zebrafish" | "human" | "mouse"
    window: int = 500,
    stride: int = 50,
    top_k: int = 3,
    celltype_motifs: list[str] | None = None,   # optional re-weight by these TFs
    pval_threshold: float = 1e-4,           # JASPAR only
) -> dict
```

Returns:

```python
{
  "full_length": 835,
  "motif_db": "cisBP_v2_danio_rerio",       # or "JASPAR2024_CORE_vertebrates"
  "n_motifs_in_db": 115,
  "windows": [
    {
      "rank": 1,
      "start": 100,
      "end": 600,
      "sequence": "ACAGGTT...",
      "hit_count": 47,
      "celltype_weighted_count": 12,        # if celltype_motifs given
      "per_tf_counts": { "pax2a": 3, "en2a": 2, "sox10": 1, ... },
      "hit_positions": [{"tf": "pax2a", "pos": 134, "strand": "+", "match": "ACGTGT"}, ...]
    },
    ...
  ]
}
```

Implementation:
- **Zebrafish path** (cisBP): load `info_cisBP_v2_danio_rerio_motif_factors_consensus.csv`, convert IUPAC consensus to regex (`n`→`[ACGT]`, `w`→`[AT]`, `s`→`[CG]`, `r`→`[AG]`, `y`→`[CT]`, `k`→`[GT]`, `m`→`[AC]`, `b`→`[CGT]`, `d`→`[AGT]`, `h`→`[ACT]`, `v`→`[ACG]`), scan both strands. TF name extracted from `direct` + `indirect` columns (CSV-joined; first direct hit takes precedence).
- **Human/mouse path** (JASPAR): call existing `agenticcre.sdk.tools.jaspar_tools.jaspar_scan` (no new dependency).
- Window sliding: `for i in range(0, len(seq) - window + 1, stride)` then aggregate hits whose `start` falls inside `[i, i+window)`.

Risk classification: `LOW_RISK` (CPU-only, no GPU).

## Schema deltas (`sdk/result.py`)

`CandidateSequence` gains three optional fields (all default `None` to preserve back-compat with PR #114 draft):

```python
@dataclass
class ChoppedWindow:
    start: int
    end: int
    sequence: str
    motif_hit_count: int
    per_tf_counts: dict[str, int]
    hit_positions: list[dict] = field(default_factory=list)

@dataclass
class CandidateSequence:
    # existing fields ...
    full_length_sequence: str | None = None        # NEW
    chopped_500bp_windows: list[ChoppedWindow] | None = None  # NEW
    peak_metadata: dict | None = None              # NEW (peak_type, side, top1_*, ...)
```

`provenance` dict gains a `specificity_z_norm` key (0–1 normalized V3 z-score for the target celltype).

`BiologistReport` gains `motif_db_used: str | None = None`.

Composite-score docstring updated:

```
rank_score = 0.40 * de_rank_norm
           + 0.25 * literature_support_norm
           + 0.15 * atac_strength_norm        # 0 if no ATAC
           + 0.20 * specificity_z_norm        # V3 z-score for target celltype
```

Weights renormalized from the 0.5/0.3/0.2 baseline. Rationale: V3 z-score is the strongest signal we have for celltype restriction, so it deserves weight; literature support is the most subjective so it gets less than DE rank.

## SKILL.md deltas (`docs/design/skill-drafts/biologist.md`)

1. **Q3 split** into Q3a (proximal/TSS anchors — existing content) and Q3b (distal peaks via peaks-parts-list — new). Q3b enumerates:
   - When to call `peaks_from_de_genes` vs `atac_peaks_near_tss` (the new tool is preferred when the requested organism is zebrafish and V3 cache exists).
   - The `peak_type_keep=["intergenic","promoter"]` strict filter rule + biological justification ("ignore peaks within gene body").
   - The `side="upstream"` (strand-aware) filter — emphasize this is NOT the same as `distance_to_tss < 0` since the cache stores absolute distance.
   - Role-boundary reminder: `score_motif_windows` returns counts only; agent must not say "this peak drives celltype X via TF Y" — that's comp-biologist.
2. **Worked example replaced** with the pax2a panel-from-doc flow: pax2a DE → `peaks_from_de_genes(["pax2a"])` → recover the -4.1 kb intergenic + -2.2 kb promoter peaks → `score_motif_windows` on each → top-3 500-bp windows.
3. **New domain-knowledge bullet**: "V3 z-score ≥ 2.0 is a celltype-specificity gate, not an activity prediction. Peaks-parts-list answers *which loci are celltype-restricted*, not *which loci express transcription*. ATAC peak-seeds negative result (PR #75) still applies — celltype-restricted accessibility ≠ celltype-restricted Decima output."

## Validation plan (this session, after implementation)

1. Run `peaks_from_de_genes(genes=["pax2a"], organism="zebrafish", target_celltype="midbrain_hindbrain_boundary", min_z=2.0, max_distance_bp=50_000, peak_type_keep=["intergenic","promoter"], side="upstream", include_linked=True, include_nearest=True)`.
2. **Pass criterion A**: peak `13-29766310-29767145` (intergenic, -4.1 kb-ish from pax2a TSS at 29,770,837) is in the result.
3. **Pass criterion B**: peak `13-29768232-29769128` (promoter, -2.2 kb from pax2a TSS) is in the result.
4. Run `score_motif_windows` on each peak's danRer11 sequence (extracted via pysam on `/hpc/reference/.../GRCz11/fasta/genome.fa`).
5. Confirm top 500-bp windows contain expected MHB-driver motif hits (PAX, OTX, EN, GBX, LMX). The user's hand-curated Candidate 1 (chr13:29,766,363-29,766,863) is a 500 bp subset of the -4.1 kb peak — check whether the tool's top-1 window overlaps this hand-curated window (positional Jaccard ≥ 0.5 is a "pass").
6. Write `BiologistReport` to `${SESSION_DIR}/biologist_report_mhb_validation.json`.
7. Write `docs/research/biologist-peaks-distal-mhb-validation.md` with recovery results, motif-hit summaries, and a Jaccard-overlap comparison to the hand-curated 500 bp candidates.

## Out of scope

- Human/mouse `peaks_from_de_genes` (no equivalent peak parts list resource yet — raises `NotImplementedError`).
- Updating comp-biologist SKILL.md to consume the new motif-counts payload (separate session).
- Integration tests that hit GPU (the biologist alone doesn't call decima; downstream ML scientist would).
- Updating the agent's `sdk_agents.py` `BIOLOGIST_AGENT_PROMPT` `allowed_tools` list — done as part of the SKILL.md update.

## Risks / open issues

- The cisBP consensus regex scanner is less sensitive than a true PWM scan (no per-position information content). Acceptable trade-off: the user's signal of interest is "celltype-relevant motif presence", not "high-confidence motif call". JASPAR/PWM path on human/mouse is the higher-fidelity reference.
- The V3 cache is built once and shared across worktrees. If the upstream peak parts list is rebuilt, the tool's behavior changes silently. The tool returns the cache path + a checksum in `notes` for auditability.
- pax2a `distance_to_tss` in the cache appears to use peak-center; documented as part of the tool's `notes` so the agent doesn't misinterpret.
