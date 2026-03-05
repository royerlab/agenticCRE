# drl CRE Design — Reasoning Trace

**Date**: 2026-03-05
**Gene**: drl (draculin)
**Target tissue**: lateral plate mesoderm (16hpf), blood (24hpf)
**Input**: `drl_knowledge.md` (literature review)
**General design plan**: `docs/design/gene-examples/per-gene-design-plan.md`

---

## How drl differs from tbxta

| | tbxta | drl |
|---|---|---|
| Target tissue | Notochord (single, stable) | LPM → blood/heart (dynamic, multi-lineage) |
| Temporal pattern | Sustained (4-30+ hpf) | Pulse: ramp-up → restriction → off |
| Regulatory grammar | Well-characterized (T-box, E1/E2) | **Unknown** — EomesA, FoxH1, MixL1, Smads identified but binding sites unmapped |
| Design goal | Validate (recover known motifs) | **Discover** (generate novel hypotheses about regulatory grammar) |
| Auto-detection | `lookup_target_celltype("tbxta")` → notochord | `lookup_target_celltype("drl")` → None (needs KNOWN_MARKERS update) |

## Step 0: Add LPM markers to KNOWN_MARKERS

drl is not in any existing marker list. Add a new entry to
`motif_validate_tools.py`:

```python
"lateral_plate_mesoderm": {
    "markers": ["drl", "hand2", "tbx5a", "foxf1", "eomesa", "foxh1", "mixl1",
                "gata5", "gata6", "lmo2"],
    "tf_families": ["Zinc finger", "T-box", "Forkhead", "Homeodomain", "GATA"],
    "evidence": "Mosimann 2015, Prummel 2019, tissue groups JSON"
}
```

This enables:
- `lookup_target_celltype("drl")` → `"lateral_plate_mesoderm"`
- `get_marker_genes("lateral_plate_mesoderm")` → seed generation from co-markers

## Step 1: Target cell type strategy

drl has a **shifting expression domain**:

- **16hpf**: broad LPM → target `"lateral plate mesoderm"` or `"lateral mesoderm"` in Decima
- **24hpf**: restricted to blood/heart → target `"blood"` / `"hematopoietic"` cell types

**Decision**: Start with `"lateral plate mesoderm"` at 16hpf (primary identity).
Cross-predict at 24hpf using blood/hematopoietic cell types. This tests whether
LPM-optimized sequences also show blood enrichment (expected from lineage relationship).

## Step 2: Temporal dynamics

The "ramp-up → restriction → off" pattern is fundamentally different from tbxta's
sustained expression. `decima_optimize` supports `temporal_pattern="pulse"` with
`peak_timepoint="16hpf"`.

**Decision**: Start with single-timepoint (16hpf) for the baseline. Temporal pattern
optimization (`"pulse"`) saved as a follow-up experiment.

## Step 3: Seed strategy

With the new KNOWN_MARKERS entry, `generate_seeds(strategy="marker_promoters")`
will extract promoters from top co-markers (after removing drl):

```
1. endogenous_drl       (source=endogenous)
2. marker_hand2         (source=marker_promoter)
3. marker_tbx5a         (source=marker_promoter)
4. marker_foxf1         (source=marker_promoter)
5. marker_eomesa        (source=marker_promoter)
6. marker_foxh1         (source=marker_promoter)
7. random_0             (source=random)
```

These are the upstream regulators from Prummel 2019 — their promoters should
share LPM regulatory grammar.

## Step 4: Motif validation — hypothesis generation

Unlike tbxta where we validate known motifs, drl is a **discovery** case:

| Expected motif | Family | Biological basis |
|----------------|--------|------------------|
| EomesA | T-box | Upstream activator of +2.0drl (Prummel 2019) |
| FoxH1 | Forkhead | Interaction partner of EomesA |
| MixL1 | Homeodomain | LPM specification |
| Smad2/3 | SMAD | BMP/Nodal pathway, binds enhancer region |

Since the specific binding sites within the 6.35kb region are **not mapped**,
any motifs the model enriches for are novel hypotheses about drl regulatory grammar.

## Step 5: Notebook structure

```
examples/drl/
├── drl_knowledge.md                  ← done (literature review)
├── design-schema-reasoning-drl.md    ← this file
├── 01_explore_target.py              ← GeneTarget("drl", target_celltype="lateral_plate_mesoderm")
├── 02_design_lpm_cre.py              ← multi-seed optimization at 16hpf
└── 03_motif_analysis.py              ← hypothesis generation
```

### drl-specific parameters

| Parameter | Value | Rationale |
|-----------|-------|-----------|
| `GENE` | `"drl"` | Target gene |
| `TARGET_CELLTYPE` | `"lateral_plate_mesoderm"` | Primary drl identity; set explicitly (auto-detect after KNOWN_MARKERS update) |
| `PRIMARY_TP` | `"16hpf"` | Broad LPM expression |
| `SECONDARY_TP` | `"24hpf"` | Restricted to blood — tests lineage specificity |
| `n_markers` | `5` | hand2, tbx5a, foxf1, eomesa, foxh1 |

## Implementation order

1. Add `lateral_plate_mesoderm` to KNOWN_MARKERS in `motif_validate_tools.py`
2. Write `01_explore_target.py` (thin wrapper)
3. Write `02_design_lpm_cre.py` (copy from tbxta, change 4 config lines)
4. Write `03_motif_analysis.py` (copy from tbxta, change config + update expected motifs table)

## Deferred items

- **Temporal pulse optimization**: `temporal_pattern="pulse"` run — follow-up after single-timepoint results
- **Multi-lineage comparison**: compare LPM-optimized vs blood-optimized designs
- **Sequence shortening**: can the model produce a <2kb element matching the 6.35kb construct? (future, requires longer-element support)
