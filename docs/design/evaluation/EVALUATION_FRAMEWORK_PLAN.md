# Evaluation & Analysis Framework for AgenticCRE

## Overview

Build a comprehensive evaluation framework in the `evaluation-analysis` worktree with three tiers:
1. **TF Motif Detection Pipeline** - Enhance existing infrastructure with literature validation
2. **MPRA Benchmark Validation** - Use Gosai et al. 2024 dataset for external validation
3. **Quick Validation Suite** - Sanity checks for agent outputs

## Existing Infrastructure (Already Implemented)

| File | Status | Capability |
|------|--------|------------|
| `scripts/evaluation/evaluate_sequence.py` | **FUNCTIONAL** | Full pipeline: motif scanning, ISM weighting, scoring, visualization |
| `src/agenticcre/sdk/tools/jaspar_tools.py` | **FUNCTIONAL** | JASPAR scanning via gReLU with fallback |
| `src/agenticcre/sdk/tools/motif_validate_tools.py` | **FUNCTIONAL** | KNOWN_MARKERS for 12 zebrafish celltypes |
| `scripts/utils/FishEnrichR.py` | **FUNCTIONAL** | FishEnrichR API client |

**Key Gap**: `annotate_motifs_with_pathways()` in evaluate_sequence.py is a PLACEHOLDER.

---

## Implementation Plan

### Phase 1: Complete TF Motif Pipeline (Priority: High)

#### 1.1 Implement Literature Cross-Reference
**File**: `scripts/evaluation/literature_validation.py`

```python
def validate_motifs_with_literature(
    motifs_df: pd.DataFrame,
    target_celltype: str,
    species: str = "zebrafish"
) -> pd.DataFrame:
    """
    Cross-reference detected TFs with:
    1. KNOWN_MARKERS database (existing)
    2. FishEnrichR pathway enrichment
    3. Web search for novel TF-celltype associations (optional)
    """
```

**Tasks**:
- [ ] Wire FishEnrichR into `annotate_motifs_with_pathways()`
- [ ] Add pathway category mapping (Development, Signaling, etc.)
- [ ] Extend KNOWN_MARKERS with 10+ more zebrafish celltypes
- [ ] Add confidence scores and literature references (PMIDs)

#### 1.2 Enhance KNOWN_MARKERS Database
**File**: `data/tf_databases/known_markers_extended.json`

Add celltypes:
- somite, presomitic_mesoderm, tailbud
- hindbrain, forebrain, midbrain
- liver_progenitor, pancreas_progenitor
- ionocyte, keratinocyte
- pharyngeal_arch

#### 1.3 Batch Analysis Script
**File**: `scripts/evaluation/batch_motif_analysis.py`

Process all designs in a directory, aggregate results into summary CSV.

---

### Phase 2: MPRA Benchmark Validation (Priority: High)

#### 2.1 Data Acquisition
**File**: `scripts/evaluation/mpra/fetch_gosai_data.py`

**Data Source**: [Gosai et al. Nature 2024](https://www.nature.com/articles/s41586-024-08070-z)
- GitHub: https://github.com/sjgosai/boda2
- Zenodo: https://zenodo.org/records/10698014

**Dataset**:
- 776,474 sequences (200bp)
- 3 cell lines: K562, HepG2, SK-N-SH
- Test set: chr7 + chr13 (62,582 elements)

```python
def fetch_mpra_data(output_dir: Path, subset: str = "test") -> Path:
    """Download and preprocess Gosai MPRA data from Zenodo."""
```

#### 2.2 Prediction Pipeline
**File**: `scripts/evaluation/mpra/predict_mpra.py`

Two approaches:
1. **Cross-species validation**: Use DanioDecima (zebrafish) to predict human sequences, check correlation
2. **Same-species validation**: If human Decima available, direct comparison

```python
def predict_activities(
    sequences: List[str],
    model: str = "decima_zebrafish"  # or "malinois"
) -> pd.DataFrame
```

#### 2.3 Metrics Calculator
**File**: `scripts/evaluation/mpra/mpra_metrics.py`

Key metrics from Gosai et al.:
- **MinGap**: target_activity - max(off_targets) → cell-type specificity
- **MaxGap**: target_activity - min(off_targets) → stringency
- **Pearson r**: predicted vs measured correlation
- **AUROC**: classification of high/low activity sequences

```python
@dataclass
class MPRAMetrics:
    pearson_r: float
    spearman_rho: float
    min_gap: float
    max_gap: float
    auroc_high_activity: float
```

#### 2.4 Validation Workflow
**File**: `scripts/evaluation/mpra/validate_designs.py`

Test whether agenticCRE designs fall in correct prediction regime:
- High predicted → High measured
- Low predicted → Low measured
- Specific (high gap) → Actually specific in MPRA

---

### Phase 3: Quick Validation Suite (Priority: Medium)

**File**: `scripts/evaluation/sanity_checks.py`

```python
@dataclass
class SanityCheckResult:
    check_name: str
    passed: bool
    message: str
    severity: str  # "warning", "error", "info"

def run_all_sanity_checks(result: DesignResult) -> List[SanityCheckResult]:
    """Run all validation checks on a design result."""
```

**Checks to implement**:
1. `check_sequence_validity()` - Length, valid bases, GC content (30-70%)
2. `check_synthesis_complexity()` - No homopolymers >10bp, no problematic restriction sites
3. `check_improvement_magnitude()` - Improvement >1.5x but <10x (avoid overfitting)
4. `check_off_target_suppression()` - Target >2x mean off-target
5. `check_expected_markers_present()` - At least 2 known TFs for celltype
6. `check_unexpected_markers_absent()` - No conflicting TFs dominating

---

### Phase 4: Visualization & Reporting (Priority: Medium)

**File**: `scripts/evaluation/visualize_evaluation.py`

Extend existing visualization in evaluate_sequence.py:
- `plot_mpra_correlation()` - Scatter with regression line
- `plot_specificity_radar()` - Spider plot of celltype activities
- `plot_validation_summary()` - Multi-panel dashboard

---

## Directory Structure

```
scripts/evaluation/
├── __init__.py                      # EXISTS
├── evaluate_sequence.py             # EXISTS - enhance annotate_motifs_with_pathways()
├── batch_evaluate_designs.py        # EXISTS
├── literature_validation.py         # NEW
├── batch_motif_analysis.py          # NEW
├── sanity_checks.py                 # NEW
├── visualize_evaluation.py          # NEW
└── mpra/
    ├── __init__.py                  # NEW
    ├── fetch_gosai_data.py          # NEW
    ├── predict_mpra.py              # NEW
    ├── mpra_metrics.py              # NEW
    └── validate_designs.py          # NEW

data/
├── tf_databases/
│   └── known_markers_extended.json  # NEW
└── mpra/
    └── gosai_test_set.parquet       # NEW (downloaded)
```

---

## Critical Files to Modify

| File | Change |
|------|--------|
| `scripts/evaluation/evaluate_sequence.py` | Implement `annotate_motifs_with_pathways()` with FishEnrichR |
| `src/agenticcre/sdk/tools/motif_validate_tools.py` | Extend KNOWN_MARKERS database |

---

## Verification Plan

### Phase 1 Verification
```bash
# Test motif scanning with literature validation
python scripts/evaluation/evaluate_sequence.py \
    --sequence "ATCG..." \
    --celltype myotome \
    --output_dir results/test_eval
# Check: motifs.csv has pathway annotations, celltype_relevance scores
```

### Phase 2 Verification
```bash
# Fetch MPRA data
python scripts/evaluation/mpra/fetch_gosai_data.py --subset test

# Run validation on sample sequences
python scripts/evaluation/mpra/validate_designs.py \
    --designs results/designs/*.fasta \
    --mpra_data data/mpra/gosai_test_set.parquet
# Check: Correlation metrics, regime validation report
```

### Phase 3 Verification
```bash
# Run sanity checks on existing designs
python scripts/evaluation/sanity_checks.py \
    --designs results/agent-test-V6/
# Check: All checks pass for good designs, warnings for edge cases
```

---

## Implementation Strategy

**Priority**: All phases in parallel

**MPRA Approach**: Wait for human model (Malinois or human Decima) before running validation. For now:
- Set up data fetching and preprocessing infrastructure
- Implement metrics calculator
- Skip cross-species correlation (zebrafish → human) since it won't give meaningful results

---

## Execution Order

1. **Phase 1.1**: Implement `annotate_motifs_with_pathways()` with FishEnrichR
2. **Phase 1.2**: Extend KNOWN_MARKERS database (can do quickly)
3. **Phase 2.1**: Fetch and preprocess MPRA data (infrastructure ready for when human model available)
4. **Phase 2.3**: Implement metrics calculator (reusable for any model)
5. **Phase 3**: Implement sanity checks (straightforward)
6. **Phase 4**: Visualization enhancements
