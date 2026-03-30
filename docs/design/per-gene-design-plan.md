# Per-Gene CRE Design — Implementation Plan

**Date**: 2026-03-03
**Status**: In progress
**Running example**: tbxta → notochord
**Depends on**: PR #22 (gene-explore-utils)
**Related**: `docs/archive/superseded-plans/seed-strategy-design.md`

---

## Overview

Each per-gene example follows a three-notebook structure:

```
examples/<gene>/
├── 01_explore_target.py        ← gene exploration + baseline specificity
├── 02_design_<tissue>_cre.py   ← multi-seed optimization + comparison
└── 03_motif_analysis.py        ← motif validation against known biology
```

Plus shared code in `src/agenticcre/utils/` that makes each notebook
~30 lines instead of 150+.

**Running example throughout**: tbxta (notochord, 16hpf/24hpf)

---

## Step 1: Parameterize Seed Strategy

### Goal

Add a `generate_seeds()` function that produces a list of named seed
sequences from different sources, so the design notebook can loop over
them uniformly. This is gene-agnostic — works for any gene/cell-type pair.

### 1a. Add `Seed` dataclass and `generate_seeds()` to `src/agenticcre/utils/explore.py`

New function (not a class change — keeps GeneTarget simple):

```python
@dataclass
class Seed:
    """A named seed sequence for optimization."""
    name: str           # e.g. "endogenous_tbxta", "marker_noto", "random_0"
    sequence: str       # 200bp DNA
    source: str         # "endogenous" | "marker_promoter" | "random"
    gene: Optional[str] = None  # source gene (if from a promoter)


def generate_seeds(
    target: GeneTarget,
    strategy: str = "marker_promoters",
    n_markers: int = 5,
    n_random: int = 1,
) -> List[Seed]:
    """
    Generate seed sequences for optimization.

    Strategies:
      - "endogenous": just the target gene's own promoter
      - "marker_promoters": top N marker gene promoters + random controls
      - "random": only random sequences

    Returns list of Seed objects.
    """
```

### Implementation details

**`"endogenous"` strategy:**
- Calls `_extract_sequence()` for `target.gene_name`
- Returns 1 Seed (name=`"endogenous_{gene}"`, source=`"endogenous"`)

**`"marker_promoters"` strategy:**
1. Resolve target celltype via `_resolve_gene_info(target)`
2. `get_marker_genes(celltype)` → take first `n_markers`
3. Call `extract_promoters(markers, upstream=target.upstream, downstream=target.downstream)` once (batch)
4. One `Seed` per successfully extracted promoter (source=`"marker_promoter"`, gene=marker name)
5. Plus `n_random` random seeds

**`"random"` strategy:**
- Only random sequences, `n_random` count
- `"".join(np.random.choice(list("ACGT"), target.upstream + target.downstream))`

**Future:** `"atac_peaks"` → raises `NotImplementedError` until Tier 2 is built

### Deduplication logic

The target gene is often already in the marker list (e.g., `tbxta` is a
notochord marker). To avoid extracting the same promoter twice:

- Always include the target gene's own promoter first
  (name=`"endogenous_{gene}"`, source=`"endogenous"`)
- When building marker seeds, **skip the target gene** from the marker list
- Take the next `n_markers` genes after filtering

Example for `GeneTarget("tbxta")` with `n_markers=5, n_random=1`:

```
Markers for notochord: ['ta', 'tbxta', 'tbx6', 'ntla', 'noto', 'foxa2', 'shha', 'col2a1a']
After removing tbxta:  ['ta', 'tbx6', 'ntla', 'noto', 'foxa2', 'shha', 'col2a1a']
Take first 5:          ['ta', 'tbx6', 'ntla', 'noto', 'foxa2']

Final seed list (7 total):
  1. endogenous_tbxta   (source=endogenous)
  2. marker_ta          (source=marker_promoter)
  3. marker_tbx6        (source=marker_promoter)
  4. marker_ntla        (source=marker_promoter)
  5. marker_noto        (source=marker_promoter)
  6. marker_foxa2       (source=marker_promoter)
  7. random_0           (source=random)
```

### Why a separate function (not baked into GeneTarget)?

- GeneTarget describes *what* to explore; seed generation describes *how* to initialize optimization
- Keeps `explore_target()` unchanged
- Users can also pass their own Seed objects without using `generate_seeds()`

### 1b. Update `__init__.py` exports

Add `Seed` and `generate_seeds` to `src/agenticcre/utils/__init__.py`.

### 1c. Tests (no GPU needed)

- `generate_seeds(GeneTarget("tbxta"), strategy="random", n_random=3)` → 3 Seeds, all source="random"
  - Testable anywhere (no file I/O)
- `generate_seeds(GeneTarget("tbxta"), strategy="endogenous")` → 1 Seed with source="endogenous"
  - Needs genome FASTA (pyfaidx), testable on HPC only
- Verify marker lookup returns expected genes for target cell type

### Branch strategy

All changes go on the `design-seq-examples` branch in the examples worktree.

---

## Step 2: Design Notebook (`02_design_<tissue>_cre.py`)

### Goal

Run `decima_optimize()` from multiple seeds, compare convergence and
final specificity, cross-predict at a second timepoint.

### Format

`.py:percent` jupytext notebook (same format as `01_explore_target.py`).
Lives in the examples worktree (`agenticCRE-design-seq-examples`).

The notebook does NOT submit SLURM jobs — it runs inside a GPU session
(interactive `srun` or `sbatch` with jupytext/papermill).

### Notebook structure — 7 cells (gene-agnostic)

**Cell 1: Setup**
```python
import sys
sys.path.insert(0, "../../src")
from agenticcre.utils import GeneTarget, explore_target
from agenticcre.utils.explore import generate_seeds
from agenticcre.sdk.tools.decima_tools import decima_optimize, decima_predict, decima_filter_tasks
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

GENE = "tbxta"
PRIMARY_TP = "16hpf"
SECONDARY_TP = "24hpf"
```

**Cell 2: Baseline exploration**
```python
target = GeneTarget(GENE)
baseline = explore_target(target)
# Prints specificity at both timepoints
```

**Cell 3: Generate seeds**
```python
seeds = generate_seeds(target, strategy="marker_promoters", n_markers=5, n_random=1)
# Print table: name, source, gene, sequence[:40]
```

**Cell 4: Run optimization (the long cell)**
```python
results = []
for seed in seeds:
    res = decima_optimize(
        target_celltype=baseline.target_celltype,
        start_sequence=seed.sequence,
        timepoint=PRIMARY_TP,
        max_iterations=100,
        lambda_offtarget=1.0,
        output_csv=f"optimization_{seed.name}.csv",
        verbose=True,
    )
    res["seed_name"] = seed.name
    res["seed_source"] = seed.source
    results.append(res)
```

**Cell 5: Compare results**
- Build pandas DataFrame from `results` list
- Table: seed_name | start_score | best_score | improvement | converged | n_iterations
- Convergence plot: read each `optimization_{name}.csv`, overlay score vs iteration
- Plotting is **inline** (~15 lines of matplotlib, not a reusable helper) — keeps
  it visible and easy to customize per gene

**Cell 6: Cross-predict at secondary timepoint**
```python
tasks_secondary = decima_filter_tasks(baseline.target_celltype, SECONDARY_TP)
for res in results:
    pred = decima_predict(res["best_sequence"], return_full=True)
    preds = np.array(pred["predictions"])
    target_act = preds[tasks_secondary["target_indices"]].mean()
    bg_act = preds[tasks_secondary["background_indices"]].mean()
    res["specificity_secondary"] = target_act - bg_act
# Table: seed_name | specificity_primary | specificity_secondary
```

**Cell 7: Select best design(s)**
- Rank by primary specificity
- Save top sequence(s) to `best_designs.fasta`
- Print summary

### tbxta-specific parameters

| Parameter | Value | Rationale |
|-----------|-------|-----------|
| `GENE` | `"tbxta"` | Target gene |
| `TARGET_CELLTYPE` | `"notochord"` | Auto-detected from gene |
| `PRIMARY_TP` | `"16hpf"` | Strongest tbxta expression |
| `SECONDARY_TP` | `"24hpf"` | Sustained expression check |
| `max_iterations` | `100` | Convergence typically by 50-100 |
| `lambda_offtarget` | `1.0` | Default, confirmed |
| `n_markers` | `5` | Top 5 notochord markers (after dedup) |
| `n_random` | `1` | Single random control for first pass |

For a **different gene** (e.g., myod1/myotome), only the first 4 rows change.
Everything else is the same structure.

### SLURM considerations

- Each `decima_optimize()` call (100 iters) ≈ 10-15 minutes on GPU
- N seeds × 15 min + cross-prediction overhead
- For 7 seeds (5 marker + 1 endogenous + 1 random): ~2 hours GPU
- Request: 1 GPU, 4 hours wall time (buffer), 32GB RAM
- `decima_optimize` does NOT support multiple seeds in one call — must loop

### Output files (per gene)

```
examples/<gene>/
├── optimization_<seed_name>.csv    # per-iteration history (one per seed)
├── convergence_comparison.png      # all trajectories overlaid
├── cross_prediction_<tp>.png       # primary vs secondary specificity
└── best_designs.fasta              # top sequence(s)
```

---

## Step 3: Motif Analysis Notebook (`03_motif_analysis.py`)

### Goal

Validate that optimized sequences contain biologically expected motifs
and compare motif composition across seeds. This tests whether the model
has learned real regulatory grammar for the target cell type.

### Format

Same `.py:percent` jupytext notebook. Depends on Step 2's output
(`best_designs.fasta`). If run before Step 2, should fail with a clear
file-not-found message.

### Tools used

| Tool | Module | Purpose |
|------|--------|---------|
| `jaspar_scan()` | `agenticcre.sdk.tools.jaspar_tools` | Scan sequence for JASPAR TF motifs (uses gReLU) |
| `validate_motifs()` | `agenticcre.sdk.tools.motif_validate_tools` | Cross-ref motifs against known cell-type markers |
| `get_known_markers()` | `agenticcre.sdk.tools.motif_validate_tools` | Get expected markers for a cell type |

### Notebook structure — 6 cells (gene-agnostic)

**Cell 1: Setup**
```python
import sys
sys.path.insert(0, "../../src")
from agenticcre.sdk.tools.jaspar_tools import jaspar_scan
from agenticcre.sdk.tools.motif_validate_tools import validate_motifs, get_known_markers
from agenticcre.utils import GeneTarget, explore_target
import pandas as pd
import matplotlib.pyplot as plt

GENE = "tbxta"
TARGET_CELLTYPE = "notochord"
```

**Cell 2: Load sequences**
- Read `best_designs.fasta` (all optimized sequences)
- Extract endogenous sequence via `explore_target()` as comparison baseline

**Cell 3: JASPAR scan**
- Loop over all sequences (endogenous + optimized):
  `hits = jaspar_scan(seq, pval_threshold=0.0001, top_n=50)`
- Collect into a dict keyed by sequence name

**Cell 4: Validate against known markers**
- Loop: `validate_motifs(motifs=hits["motifs"], target_celltype=TARGET_CELLTYPE)`
- Collect validation_stats per sequence

**Cell 5: Compare motif composition**
- Table: sequence_name | n_motifs | n_validated | validation_rate | T-box_hits | Fox_hits | missing_expected
- Heatmap: TF × sequence presence/absence matrix (matplotlib `imshow` or seaborn)
- Key question: do optimized sequences have MORE expected-family motifs than endogenous?

**Cell 6: Positional analysis + summary**
- For the best optimized sequence: plot motif positions along the 200bp element
- Highlight key TF family sites (T-box in red, Fox in blue)
- Compare positional arrangement to endogenous
- Summary: which TFs enriched, auto-regulatory prediction confirmed?

### Per-gene validation criteria

Each gene has specific expected motifs from literature. Examples:

**tbxta / notochord** (from `tbxta_knowledge.md`, Kemmler et al. 2023):

| Expected motif | Family | Biological basis |
|----------------|--------|------------------|
| TBXT / Brachyury | T-box | Auto-regulatory enhancer |
| Foxa2 | Forkhead/Fox | Notochord co-regulator |
| Noto | Homeodomain | Notochord-specific TF |

**myod1 / myotome** (hypothetical future example):

| Expected motif | Family | Biological basis |
|----------------|--------|------------------|
| MyoD / Myog | bHLH | Myogenic regulatory factors |
| Mef2 | MADS-box | Muscle differentiation |

The `validate_motifs()` function handles this automatically via `KNOWN_MARKERS`,
which has curated marker lists per cell type.

---

## Execution Order

```
Step 1 (code change)     → can do now, no GPU needed
Step 2 (design notebook) → requires GPU (SLURM job, ~2-4 hours per gene)
Step 3 (motif analysis)  → requires GPU for jaspar_scan (gReLU), ~30 min
```

### Dependencies

```
Step 1 ──→ Step 2 ──→ Step 3
              │
              └── outputs: optimization CSVs, best_designs.fasta
                           convergence_comparison.png
```

Step 3 depends on Step 2's output files. Steps 2 and 3 can be in the
same SLURM job or separate submissions.

### Branch strategy

All work (code changes + notebooks) lives in the examples worktree on the
`design-seq-examples` branch. The utility module code (`src/agenticcre/utils/`)
is accessible via `sys.path.insert(0, "../../src")` from the notebooks.

---

## Adding a New Gene

To create a new example (e.g., `examples/myod1/`):

1. Create `<gene>_knowledge.md` with literature review
2. Copy `01_explore_target.py` and change `GeneTarget("<gene>")`
3. Copy `02_design_<tissue>_cre.py` and update `GENE`, `TARGET_CELLTYPE`, timepoints
4. Copy `03_motif_analysis.py` and update `GENE`, `TARGET_CELLTYPE`
5. Run on SLURM

Steps 2-4 are essentially find-and-replace of the gene name and cell type.
The utility module handles everything else (cell-type detection, marker
lookup, seed generation, motif validation).

---

## Deferred Items

- **Number of random seeds**: revisit after first pass (currently n_random=1)
- **Temporal optimization**: `temporal_pattern="sustained"` as follow-up
  after single-timepoint results are analyzed
- **scATAC-seq peak seeds** (Tier 2): separate branch, peak-gene linkage needed
- **Sequence length > 200bp**: future work (sliding-window scoring)
- **Convergence plot helper**: currently inline in notebook; if the pattern
  repeats across 3+ genes, factor into `plotting.py`
