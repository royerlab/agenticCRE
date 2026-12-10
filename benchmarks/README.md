# Natural Enhancer Benchmark Suite

**Purpose**: Provide reference sequences of validated natural enhancers for comparison scoring.

---

## Data Format

CSV file with the following columns:

```csv
enhancer_id,sequence,celltype,timepoint,reference,validated,notes
myoD_promoter,ATCGATCG...,myotome,16hpf,PMID:12345678,TRUE,Core promoter region
mef2_enhancer,GCTAGCTA...,myotome,16hpf,PMID:87654321,TRUE,Muscle-specific enhancer
neg_control_1,NNNNNNNN...,myotome,16hpf,Generated,FALSE,Random sequence control
```

### Required Columns

- **enhancer_id**: Unique identifier (e.g., "myoD_promoter", "neural_crest_enhancer_1")
- **sequence**: DNA sequence (200bp recommended, must match design length)
- **celltype**: Target celltype (must match design celltypes exactly)
- **timepoint**: Developmental stage (e.g., "16hpf", "24hpf")
- **reference**: Citation (PMID, DOI, or "Generated" for controls)
- **validated**: TRUE/FALSE (experimentally validated in vivo?)
- **notes**: Additional metadata (optional)

---

## Usage

The benchmark CSV files described below are not distributed with the repository; create them in `benchmarks/` with the columns listed here.

### Basic Evaluation

```bash
python scripts/evaluation/batch_evaluate_designs.py \
    --celltypes "myotome"
```

### Example: Compare All Cell Types

```bash
# Evaluate all sequences
python scripts/evaluation/batch_evaluate_designs.py \
    --celltypes "all"
```

---

## Output

Evaluation results include distance metrics in `composite_score.json`:

```json
{
  "distance_to_natural": {
    "min_distance": 0.35,
    "mean_distance": 0.52,
    "median_distance": 0.48,
    "closest_benchmark": "myoD_promoter",
    "distance_percentile": 15.3
  }
}
```

**Interpretation**:
- Lower distance = More similar to natural enhancers
- `distance_percentile`: Where candidate ranks among benchmarks (lower = more similar)

---

## Creating Benchmark Files

### Option 1: Literature-Curated Enhancers

Extract validated enhancers from publications:

1. Search ZFIN (zebrafish.org) or PubMed for validated enhancers
2. Extract DNA sequences (200bp centered on functional region)
3. Record citations and validation methods
4. Format as CSV

### Option 2: Genome-Wide Scans

Use chromatin accessibility data (ATAC-seq) to identify active enhancers:

1. Download ATAC-seq peaks for target cell type
2. Extract genomic sequences at peak centers
3. Filter for cell-type-specific peaks
4. Validate expression predictions with Decima

### Option 3: Negative Controls

Include random or off-target sequences:

```python
import numpy as np

# Generate random DNA sequence
def random_sequence(length=200):
    bases = ['A', 'T', 'C', 'G']
    return ''.join(np.random.choice(bases, length))

# Generate GC-matched control
def gc_matched_shuffle(sequence):
    bases = list(sequence)
    np.random.shuffle(bases)
    return ''.join(bases)
```

---

## Example Benchmark Files

### Myotome (Muscle) Enhancers

**File**: `benchmarks/myotome_enhancers.csv`

Known muscle-specific enhancers:
- myoD core promoter
- myf5 enhancer elements
- mef2 regulatory regions
- Muscle-specific lncRNA promoters

### Neural Crest Enhancers

**File**: `benchmarks/neural_crest_enhancers.csv`

Known neural crest enhancers:
- sox10 enhancers
- foxd3 regulatory regions
- tfap2 binding sites

---

## Benchmark Quality Guidelines

**High-Quality Benchmarks Should**:
✅ Be experimentally validated (reporter assays, transgenics)
✅ Show cell-type-specific activity
✅ Have published references
✅ Match sequence length of designed sequences (200bp)
✅ Cover range of expression levels (weak, moderate, strong)

**Avoid**:
❌ Computationally predicted enhancers without validation
❌ Sequences with unknown cell-type activity
❌ Very short (<100bp) or very long (>500bp) sequences
❌ Sequences from distantly related organisms (unless conserved)

---

## Citation

If you use these benchmarks in your research, please cite:

- Original enhancer publications (see `reference` column)
- AgenticCRE pipeline documentation
- ZFIN database (zebrafish.org)

---

**For questions or to contribute benchmarks, see project documentation.**

**Last Updated**: December 15, 2025
