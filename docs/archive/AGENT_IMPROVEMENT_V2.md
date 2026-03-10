# AgenticCRE Agent Improvement v2: Extended Workflow & New Skills

## Overview

This document outlines the plan to extend AgenticCRE with a sophisticated **end-to-end promoter design workflow** that includes:
1. Atlas discovery and data management
2. Differential expression analysis
3. Chromatin accessibility integration (optional)
4. Multi-initialization ISM optimization with similarity-weighted loss
5. Sequence naturalness scoring (Polygraph)
6. TF motif validation (JASPAR + TFmodisco)

---

## Design Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Atlas search | **Curated list** | JSON/YAML of known atlases per species - more reliable than web search |
| ATAC data | **Optional** | Use Zebrahub multiome if available, gracefully skip otherwise |
| TF analysis | **Both** | JASPAR scanning for known motifs + TFmodisco for novel discovery |
| Initializations | **Top 10 DE genes** | Extract promoters from top 10 DE genes, run parallel ISM |
| Species | **Zebrafish first** | Design for extensibility to other species later |

---

## Proposed Workflow (7 Steps)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         PROMOTER DESIGN WORKFLOW                             │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  STEP 1: ATLAS DISCOVERY                                                     │
│  ├─> Search curated registry for species/timepoint                          │
│  └─> Check if atlas is cached locally, download if needed                   │
│                                                                              │
│  STEP 2: DIFFERENTIAL EXPRESSION                                             │
│  ├─> Load atlas (Zebrahub, DanioCell, etc.)                                 │
│  ├─> Compute DE genes for target celltype vs rest                           │
│  └─> Return top 10 DE genes with statistics                                 │
│                                                                              │
│  STEP 3: CHROMATIN ACCESSIBILITY (Optional)                                  │
│  ├─> Check for ATAC-seq data availability                                   │
│  ├─> Find peaks near TSS for DE genes                                       │
│  └─> Use peak boundaries to refine promoter regions                         │
│                                                                              │
│  STEP 4: PROMOTER EXTRACTION                                                 │
│  ├─> Get TSS coordinates for top 10 DE genes                                │
│  ├─> Extract sequences (default: 500bp upstream, 100bp downstream)          │
│  └─> Return 10 starting sequences for optimization                          │
│                                                                              │
│  STEP 5: MULTI-INITIALIZATION ISM OPTIMIZATION                               │
│  ├─> Run ISM from each of 10 starting sequences (parallel)                  │
│  ├─> Use SimilarityWeightedLoss (celltype hierarchy)                        │
│  ├─> 100 rounds of ISM per sequence                                         │
│  └─> Return 10 optimized candidate sequences                                │
│                                                                              │
│  STEP 6: VALIDATION & SCORING                                                │
│  ├─> Polygraph: Score naturalness vs synthetic                              │
│  ├─> JASPAR: Scan for known TF binding sites                                │
│  ├─> TFmodisco: Discover de novo motifs from ISM weights                    │
│  └─> Motif validation: Cross-reference with known markers (ZFIN)            │
│                                                                              │
│  STEP 7: FINAL REPORT                                                        │
│  ├─> Rank candidates by composite score                                     │
│  ├─> Generate TF binding profile for each candidate                         │
│  └─> Summarize biological interpretation                                    │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Existing Implementations (Already Built)

| Component | Status | Location | Notes |
|-----------|--------|----------|-------|
| Atlas loading (Zebrahub) | ✅ Complete | `src/agenticcre/data/atlas_loader.py` | Loads H5AD files |
| DE analysis | ✅ Complete | `src/agenticcre/data/profile_computer.py` | `compute_differential_genes()` |
| Cell-type similarity | ✅ Complete | `src/agenticcre/similarity/similarity_computer.py` | PCA + cosine |
| SimilarityWeightedLoss | ✅ Complete | `src/agenticcre/design/similarity_weighted_loss.py` | Hierarchy-aware loss |
| Motif scanning (gReLU) | ✅ Working | `scripts/evaluation/evaluate_sequence.py` | `scan_for_motifs()` |
| ISM optimization | ✅ Complete | `src/agenticcre/sdk/tools/decima_tools.py` | `decima_optimize()` |
| Pre-computed similarities | ✅ Data | `data/similarities/celltype_similarity_cosine.csv` | 14×14 matrix |

---

## New Components to Build

### Phase 1: Core Workflow Tools (HIGH PRIORITY)

| Tool | File | Function | Dependencies |
|------|------|----------|--------------|
| DE Analysis Tool | `src/agenticcre/sdk/tools/de_tools.py` | `de_analysis()` | Wraps `profile_computer` |
| Promoter Extraction Tool | `src/agenticcre/sdk/tools/promoter_tools.py` | `extract_promoters()` | pyfaidx, gffutils |
| Similarity Optimization Tool | `src/agenticcre/sdk/tools/similarity_optimize_tools.py` | `similarity_optimize()` | Integrates `SimilarityWeightedLoss` |
| Multi-Init Optimization Tool | `src/agenticcre/sdk/tools/multi_init_tools.py` | `multi_init_optimize()` | Parallel ISM |

### Phase 2: Validation Tools (MEDIUM PRIORITY)

| Tool | File | Function | Dependencies |
|------|------|----------|--------------|
| JASPAR Scanning Tool | `src/agenticcre/sdk/tools/jaspar_tools.py` | `jaspar_scan()` | gReLU motifs |
| TFmodisco Tool | `src/agenticcre/sdk/tools/tfmodisco_tools.py` | `tfmodisco_discover()` | gReLU tfmodisco |
| Motif Validation Tool | `src/agenticcre/sdk/tools/motif_validate_tools.py` | `validate_motifs()` | ZFIN API |
| Polygraph Scoring Tool | `src/agenticcre/sdk/tools/polygraph_tools.py` | `polygraph_score()` | DNA embeddings |

### Phase 3: Data Discovery Tools (LOWER PRIORITY)

| Tool | File | Function | Dependencies |
|------|------|----------|--------------|
| Atlas Registry Tool | `src/agenticcre/sdk/tools/atlas_tools.py` | `atlas_search()`, `atlas_download()` | Curated JSON |
| ATAC Analysis Tool | `src/agenticcre/sdk/tools/atac_tools.py` | `atac_peaks_near_tss()` | Optional |

### Phase 4: Orchestration (FINAL)

| Tool | File | Function | Dependencies |
|------|------|----------|--------------|
| Promoter Pipeline | `skills/promoter-pipeline/SKILL.md` | Full workflow orchestration | All above |

---

## New Skills to Create (12 Total)

### Category: Data Discovery (2 skills)
| Skill | Description | Tool |
|-------|-------------|------|
| `atlas-search` | Search curated atlas registry | `atlas_search()` |
| `atlas-download` | Download/cache atlas data | `atlas_download()` |

### Category: Gene Analysis (2 skills)
| Skill | Description | Tool |
|-------|-------------|------|
| `de-analysis` | Compute DE genes for celltype | `de_analysis()` |
| `promoter-extract` | Extract promoter sequences | `extract_promoters()` |

### Category: Optimization (2 skills)
| Skill | Description | Tool |
|-------|-------------|------|
| `similarity-optimize` | ISM with similarity-weighted loss | `similarity_optimize()` |
| `multi-init-optimize` | Parallel ISM from multiple starts | `multi_init_optimize()` |

### Category: TF Analysis (3 skills)
| Skill | Description | Tool |
|-------|-------------|------|
| `jaspar-scan` | Scan for JASPAR motifs | `jaspar_scan()` |
| `tfmodisco-discover` | De novo motif discovery | `tfmodisco_discover()` |
| `motif-validate` | Cross-reference with markers | `validate_motifs()` |

### Category: Validation (1 skill)
| Skill | Description | Tool |
|-------|-------------|------|
| `polygraph-score` | Score sequence naturalness | `polygraph_score()` |

### Category: Chromatin (1 skill)
| Skill | Description | Tool |
|-------|-------------|------|
| `atac-peaks` | Find peaks near TSS | `atac_peaks_near_tss()` |

### Category: Orchestration (1 skill)
| Skill | Description | Tool |
|-------|-------------|------|
| `promoter-pipeline` | Full end-to-end workflow | Orchestrates all |

---

## Detailed Function Specifications

### 1. DE Analysis Tool
```python
def de_analysis(
    celltype: str,
    timepoint: str = "16hpf",
    atlas_path: str = None,
    top_n: int = 10,
    method: str = "wilcoxon",
    min_fold_change: float = 1.5
) -> Dict[str, Any]:
    """
    Compute differentially expressed genes for a target cell type.

    Returns:
        {
            "genes": ["myod1", "myog", "myhz2", ...],
            "log_fold_changes": [3.2, 2.8, 2.5, ...],
            "pvalues": [1e-15, 1e-12, 1e-10, ...],
            "pvalues_adj": [1e-13, 1e-10, 1e-8, ...],
            "celltype": "myotome",
            "timepoint": "16hpf",
            "n_cells_target": 500,
            "n_cells_background": 12000
        }
    """
```

### 2. Promoter Extraction Tool
```python
def extract_promoters(
    genes: List[str],
    species: str = "zebrafish",
    genome: str = "GRCz11",
    upstream: int = 500,
    downstream: int = 100,
    annotation_path: str = None
) -> Dict[str, Any]:
    """
    Extract promoter sequences for given genes.

    Returns:
        {
            "promoters": [
                {
                    "gene": "myod1",
                    "gene_id": "ENSDARG00000035187",
                    "sequence": "ATCGATCG...",
                    "chrom": "chr1",
                    "start": 12345,
                    "end": 12945,
                    "strand": "+",
                    "tss": 12845
                },
                ...
            ],
            "genome": "GRCz11",
            "n_found": 10,
            "n_missing": 0
        }
    """
```

### 3. Similarity-Weighted Optimization Tool
```python
def similarity_optimize(
    target_celltype: str,
    start_sequence: str,
    timepoint: str = "16hpf",
    similarity_matrix_path: str = None,
    similarity_power: float = 2.0,
    lambda_offtarget: float = 1.0,
    max_iterations: int = 100,
    early_stopping_patience: int = 10
) -> Dict[str, Any]:
    """
    ISM optimization with similarity-weighted loss function.

    Loss = target_mean - lambda * weighted_offtarget_mean
    where weight[i] = (1 - similarity[target, i]) ^ power

    Returns:
        {
            "best_sequence": "ATCGATCG...",
            "best_score": 0.234,
            "start_score": 0.05,
            "improvement": 0.184,
            "num_iterations": 75,
            "converged": True,
            "target_mean": 0.45,
            "background_mean": 0.22,
            "similarity_weights": {
                "neural_crest": 0.15,
                "epidermis": 0.85,
                ...
            },
            "history": [...]
        }
    """
```

### 4. Multi-Initialization Optimization Tool
```python
def multi_init_optimize(
    target_celltype: str,
    start_sequences: List[Dict[str, str]],
    timepoint: str = "16hpf",
    max_iterations: int = 100,
    use_similarity_weights: bool = True,
    parallel: bool = True,
    n_jobs: int = -1
) -> Dict[str, Any]:
    """
    Run ISM optimization from multiple starting sequences.

    Args:
        start_sequences: List of {"gene": "myod1", "sequence": "ATCG..."}

    Returns:
        {
            "candidates": [
                {
                    "gene": "myod1",
                    "start_sequence": "ATCG...",
                    "optimized_sequence": "ATCG...",
                    "start_score": 0.05,
                    "final_score": 0.25,
                    "improvement": 0.20,
                    "rank": 1
                },
                ...
            ],
            "best_candidate": {...},
            "summary": {
                "mean_improvement": 0.15,
                "best_score": 0.25,
                "worst_score": 0.12
            }
        }
    """
```

### 5. JASPAR Scanning Tool
```python
def jaspar_scan(
    sequence: str,
    database: str = "JASPAR2024_CORE_vertebrates",
    pval_threshold: float = 0.0001,
    top_n: int = 50
) -> Dict[str, Any]:
    """
    Scan sequence against JASPAR motif database.

    Returns:
        {
            "motifs": [
                {
                    "tf_name": "MyoD",
                    "tf_family": "bHLH",
                    "motif_id": "MA0499.2",
                    "score": 8.5,
                    "pvalue": 1e-5,
                    "start": 45,
                    "end": 52,
                    "strand": "+",
                    "matched_seq": "CAGCTGCC"
                },
                ...
            ],
            "n_motifs": 15,
            "unique_tfs": 10
        }
    """
```

### 6. TFmodisco Discovery Tool
```python
def tfmodisco_discover(
    sequences: List[str],
    ism_scores: np.ndarray,
    top_n_patterns: int = 20,
    min_seqlets: int = 10
) -> Dict[str, Any]:
    """
    De novo motif discovery from ISM importance scores.

    Returns:
        {
            "patterns": [
                {
                    "pattern_id": "pattern_0",
                    "consensus": "CAGCTG",
                    "n_seqlets": 50,
                    "cwm": np.array(...),  # Contribution weight matrix
                    "pfm": np.array(...),  # Position frequency matrix
                    "ic": 12.5  # Information content
                },
                ...
            ],
            "metaclusters": [...],
            "n_patterns": 15
        }
    """
```

### 7. Motif Validation Tool
```python
def validate_motifs(
    motifs: List[Dict],
    target_celltype: str,
    species: str = "zebrafish"
) -> Dict[str, Any]:
    """
    Cross-reference motifs with known cell-type markers.

    Returns:
        {
            "validated_motifs": [
                {
                    "tf_name": "MyoD",
                    "known_marker": True,
                    "marker_for": ["myotome", "muscle"],
                    "evidence": "ZFIN:ZDB-GENE-980526-166",
                    "expression_in_target": "high",
                    "relevance_score": 0.95
                },
                ...
            ],
            "unexpected_motifs": [...],
            "missing_expected": [...],
            "summary": "8/12 motifs are known myotome markers"
        }
    """
```

### 8. Polygraph Scoring Tool
```python
def polygraph_score(
    sequences: List[str],
    reference_set: str = "zebrafish_promoters",
    embedding_model: str = "dnabert"
) -> Dict[str, Any]:
    """
    Score sequence naturalness by comparing embeddings to natural sequences.

    Returns:
        {
            "scores": [
                {
                    "sequence_id": 0,
                    "naturalness": 0.85,  # 0-1, higher = more natural
                    "synthetic_distance": 0.15,
                    "nearest_natural": "myod1_promoter",
                    "nearest_distance": 0.12
                },
                ...
            ],
            "mean_naturalness": 0.78,
            "distribution": {...}
        }
    """
```

---

## File Structure After Implementation

```
agenticCRE/
├── src/agenticcre/sdk/tools/
│   ├── __init__.py
│   ├── decima_tools.py          # Existing
│   ├── motif_tools.py           # Existing (placeholder)
│   ├── registry.py              # UPDATE: register new tools
│   │
│   ├── de_tools.py              # NEW: Phase 1
│   ├── promoter_tools.py        # NEW: Phase 1
│   ├── similarity_optimize_tools.py  # NEW: Phase 1
│   ├── multi_init_tools.py      # NEW: Phase 1
│   │
│   ├── jaspar_tools.py          # NEW: Phase 2
│   ├── tfmodisco_tools.py       # NEW: Phase 2
│   ├── motif_validate_tools.py  # NEW: Phase 2
│   ├── polygraph_tools.py       # NEW: Phase 2
│   │
│   ├── atlas_tools.py           # NEW: Phase 3
│   └── atac_tools.py            # NEW: Phase 3
│
├── skills/
│   ├── de-analysis/SKILL.md           # NEW
│   ├── promoter-extract/SKILL.md      # NEW
│   ├── similarity-optimize/SKILL.md   # NEW
│   ├── multi-init-optimize/SKILL.md   # NEW
│   ├── jaspar-scan/SKILL.md           # NEW
│   ├── tfmodisco-discover/SKILL.md    # NEW
│   ├── motif-validate/SKILL.md        # NEW
│   ├── polygraph-score/SKILL.md       # NEW
│   ├── atlas-search/SKILL.md          # NEW
│   ├── atlas-download/SKILL.md        # NEW
│   ├── atac-peaks/SKILL.md            # NEW
│   └── promoter-pipeline/SKILL.md     # NEW
│
├── data/
│   ├── atlases/
│   │   └── atlas_registry.json        # NEW: Curated atlas catalog
│   ├── annotations/
│   │   └── GRCz11.gtf                 # Gene annotations (external)
│   └── references/
│       └── zebrafish_promoters_embeddings.pkl  # NEW: For Polygraph
│
├── plugin-manifest.json               # UPDATE: Add 12 new skills
└── .claude-plugin/plugin.json         # UPDATE: Bump version
```

---

## Dependencies to Add

```toml
# pyproject.toml additions
[project.dependencies]
pyfaidx = ">=0.7"           # Genome sequence extraction
gffutils = ">=0.12"         # GTF/GFF parsing for TSS coordinates
requests = ">=2.28"         # For ZFIN API queries
```

---

## Implementation Tasks (Parallelizable)

### Task Group A: Core Tools (Can run in parallel)
- [ ] A1: Create `de_tools.py` - wraps existing `profile_computer`
- [ ] A2: Create `promoter_tools.py` - genome coordinate lookup + extraction
- [ ] A3: Create `similarity_optimize_tools.py` - integrates `SimilarityWeightedLoss`
- [ ] A4: Create `multi_init_tools.py` - parallel ISM runner

### Task Group B: Validation Tools (Can run in parallel)
- [ ] B1: Create `jaspar_tools.py` - wrap gReLU motif scanning
- [ ] B2: Create `tfmodisco_tools.py` - wrap gReLU TFmodisco
- [ ] B3: Create `motif_validate_tools.py` - ZFIN API integration
- [ ] B4: Create `polygraph_tools.py` - embedding-based scoring

### Task Group C: Data Tools (Can run in parallel)
- [ ] C1: Create `atlas_tools.py` - registry + download
- [ ] C2: Create `atlas_registry.json` - curated atlas catalog
- [ ] C3: Create `atac_tools.py` - optional ATAC analysis

### Task Group D: Skills Documentation (Can run in parallel)
- [ ] D1: Create SKILL.md for de-analysis, promoter-extract
- [ ] D2: Create SKILL.md for similarity-optimize, multi-init-optimize
- [ ] D3: Create SKILL.md for jaspar-scan, tfmodisco-discover, motif-validate
- [ ] D4: Create SKILL.md for polygraph-score, atlas-search, atlas-download, atac-peaks

### Task Group E: Integration (Sequential, after A-D)
- [ ] E1: Update `registry.py` to register all new tools
- [ ] E2: Update `plugin-manifest.json` with 12 new skills
- [ ] E3: Create `promoter-pipeline/SKILL.md` orchestration skill
- [ ] E4: Write integration tests

---

## Success Criteria

- [ ] `de-analysis` returns top 10 DE genes for myotome at 16hpf
- [ ] `promoter-extract` extracts 500bp upstream sequences for 10 genes
- [ ] `similarity-optimize` uses SimilarityWeightedLoss correctly
- [ ] `multi-init-optimize` runs parallel ISM from 10 starting sequences
- [ ] `jaspar-scan` finds TF binding sites with p-values < 0.0001
- [ ] `tfmodisco-discover` extracts de novo motifs from ISM weights
- [ ] `motif-validate` cross-references with ZFIN markers
- [ ] `polygraph-score` returns naturalness scores 0-1
- [ ] `promoter-pipeline` orchestrates full workflow end-to-end
- [ ] All 12 new skills documented with SKILL.md files
- [ ] Plugin manifest updated and plugin loads correctly

---

## Estimated Effort

| Phase | Tasks | Estimated Lines | Parallelizable |
|-------|-------|-----------------|----------------|
| Phase 1 | 4 tools | ~800 lines | Yes (4 sub-agents) |
| Phase 2 | 4 tools | ~600 lines | Yes (4 sub-agents) |
| Phase 3 | 3 files | ~300 lines | Yes (3 sub-agents) |
| Phase 4 | 12 skills | ~2400 lines | Yes (4 sub-agents) |
| Phase 5 | Integration | ~200 lines | No (sequential) |
| **Total** | **~4300 lines** | | |

---

## Sub-Agent Assignment Recommendations

For maximum parallelization, assign:

1. **Sub-Agent A (Core Tools)**: de_tools.py, promoter_tools.py
2. **Sub-Agent B (Optimization Tools)**: similarity_optimize_tools.py, multi_init_tools.py
3. **Sub-Agent C (Validation Tools)**: jaspar_tools.py, tfmodisco_tools.py, motif_validate_tools.py, polygraph_tools.py
4. **Sub-Agent D (Data Tools)**: atlas_tools.py, atac_tools.py, atlas_registry.json
5. **Sub-Agent E (Skills Documentation)**: All 12 SKILL.md files

After parallel phases complete, run integration sequentially.
