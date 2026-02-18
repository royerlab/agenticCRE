# Genome-Wide Promoter Activity Analysis

This module implements a complete pipeline for genome-wide promoter activity prediction and clustering using the DanioDecima model.

## Overview

The analysis extracts promoter regions (200bp upstream of TSS) for all zebrafish genes, predicts activity across 304 celltype-timepoint tasks using DanioDecima, and clusters genes based on their predicted activity profiles.

## Quick Start

### 1. Submit Job to SLURM

The easiest way to run the entire pipeline:

```bash
# Submit job with your GTF file
sbatch scripts/submit_genome_wide_prediction.sh /hpc/reference/sequencing_alignment/alignment_references/zebrafish_genome_GRCz11/genes/genes.gtf.gz
```

This will:
- Parse the GTF and extract promoter sequences
- Run genome-wide predictions (~8-10 hours on GPU)
- Perform clustering analysis
- Generate all visualizations

### 2. Check Job Status

```bash
# Check job status
squeue -u $USER

# Monitor output
tail -f reports/genome_wide_*.log
```

### 3. View Results

Results will be saved to `results/genome_wide_promoters/`:
```
results/genome_wide_promoters/
├── gene_metadata.csv                    # Gene annotations with TSS
├── promoter_sequences.fa                # 200bp promoter sequences
├── promoter_activity_matrix.csv         # 24K genes × 304 tasks
├── batches/                             # Intermediate checkpoints
└── cluster_analysis/
    ├── hierarchical_clusters.csv        # Cluster assignments
    ├── kmeans_clusters.csv
    ├── dbscan_clusters.csv
    ├── cluster_comparison.json          # Method comparison
    └── figures/                         # Visualizations
```

## Manual Execution

### Step 1: Run Predictions

```bash
python scripts/run_genome_wide_prediction.py \
    --gtf /path/to/Danio_rerio.GRCz11.110.gtf \
    --checkpoint /path/to/decima/checkpoint \
    --output results/genome_wide_promoters \
    --batch-size 512 \
    --device cuda
```

**Options:**
- `--gtf`: Path to zebrafish GTF file (required)
- `--checkpoint`: DanioDecima checkpoint directory (required)
- `--genome`: Genome assembly (default: GRCz11)
- `--output`: Output directory (default: results/genome_wide_promoters)
- `--batch-size`: Genes per batch (default: 512)
- `--promoter-length`: Promoter region length (default: 200bp)
- `--resume`: Resume from existing batches (flag)
- `--device`: cuda or cpu (default: cuda)

### Step 2: Run Clustering Analysis

```bash
python scripts/analyze_promoter_clusters.py \
    --activity-matrix results/genome_wide_promoters/promoter_activity_matrix.csv \
    --gene-metadata results/genome_wide_promoters/gene_metadata.csv \
    --output results/genome_wide_promoters/cluster_analysis \
    --k-min 5 \
    --k-max 50
```

**Options:**
- `--activity-matrix`: Path to activity matrix CSV (required)
- `--gene-metadata`: Path to gene metadata CSV (required)
- `--output`: Output directory
- `--k-min`: Minimum clusters to test (default: 5)
- `--k-max`: Maximum clusters to test (default: 50)
- `--no-normalize`: Disable z-score normalization (flag)
- `--heatmap-genes`: Genes to sample for heatmap (default: 1000)

## Python API Usage

### Prediction Pipeline

```python
from agenticcre.analysis.genome_wide_predictor import (
    load_gtf,
    extract_canonical_tss,
    qc_gene_annotations,
    extract_promoter_sequences,
    GenomeWidePredictor
)

# 1. Parse GTF
gtf = load_gtf('/path/to/zebrafish.gtf')
gene_metadata = extract_canonical_tss(gtf)
gene_metadata_qc = qc_gene_annotations(gene_metadata)

# 2. Extract sequences
promoter_seqs = extract_promoter_sequences(
    gene_metadata_qc,
    genome='GRCz11',
    output_fasta='promoters.fa'
)

# 3. Run predictions
predictor = GenomeWidePredictor(
    checkpoint_dir='/path/to/checkpoint',
    gene_metadata=gene_metadata_qc,
    promoter_sequences=promoter_seqs,
    batch_size=512
)
activity_matrix = predictor.run_genome_wide()
```

### Clustering Pipeline

```python
from agenticcre.analysis.clustering_analyzer import PromoterClusterAnalyzer
import pandas as pd

# Load data
activity_matrix = pd.read_csv('promoter_activity_matrix.csv', index_col=0)
gene_metadata = pd.read_csv('gene_metadata.csv')

# Initialize analyzer
analyzer = PromoterClusterAnalyzer(
    activity_matrix=activity_matrix,
    gene_metadata=gene_metadata,
    normalize=True
)

# Compare methods
comparison = analyzer.compare_methods()
print(comparison)

# Visualize best method
analyzer.visualize_clusters('hierarchical', output_dir='figures/')

# Access cluster assignments
hier_labels = analyzer.results['hierarchical']['labels']
kmeans_labels = analyzer.results['kmeans']['labels']
```

## Architecture Details

### GTF Parsing Strategy
- Uses PyRanges for efficient GTF parsing
- Selects longest transcript per gene as canonical
- Filters to protein-coding genes on standard chromosomes (chr1-25)

### Sequence Extraction
- Uses gReLU's `intervals_to_strings()` for efficient extraction
- Extracts 200bp upstream of TSS (accounting for strand)
- Quality control: flags genes with >10% N content

### Genomic Context
- Inserts all promoters into standardized locus (chr4:29480218)
- Ensures consistent genomic context across predictions
- Same context as used in DanioDecima training

### Batch Prediction
- Processes 512 genes per batch
- Saves intermediate results for resumability
- GPU memory optimized (~1.3GB per batch)
- Expected runtime: 8-10 hours for ~24,000 genes

### Clustering Methods

#### 1. Hierarchical Clustering
- Linkage: Ward (minimizes within-cluster variance)
- Distance: Euclidean on normalized profiles
- Optimal K selected by silhouette score

#### 2. K-means Clustering
- Initialization: k-means++
- Tests K from 5 to 50
- Elbow method + silhouette scoring

#### 3. DBSCAN
- Density-based clustering
- Auto-determines eps from k-nearest neighbors
- Identifies noise points (outliers)

### Clustering Evaluation Metrics
- **Silhouette score**: Measures cluster separation (higher is better)
- **Davies-Bouldin index**: Cluster compactness (lower is better)
- **Calinski-Harabasz score**: Variance ratio (higher is better)

## Output Files

### Gene Metadata (`gene_metadata.csv`)
```
gene_id,gene_name,chromosome,strand,tss,promoter_start,promoter_end,transcript_id
ENSDARG00000000001,unc119b,5,+,50234567,50234367,50234567,ENSDART00000000001
```

### Activity Matrix (`promoter_activity_matrix.csv`)
```
gene_id,myotome_16hpf,heart_16hpf,brain_16hpf,...
ENSDARG00000000001,0.234,0.123,0.456,...
```
- Shape: (24000 genes, 304 tasks)
- Values: Predicted activity levels (0-1 scale)

### Cluster Assignments (`hierarchical_clusters.csv`)
```
gene_id,cluster,gene_name
ENSDARG00000000001,5,unc119b
ENSDARG00000000002,12,myod1
```

### Comparison Metrics (`cluster_comparison.json`)
```json
{
  "comparison_table": [
    {"method": "hierarchical", "optimal_k": 18, "silhouette_score": 0.342},
    {"method": "kmeans", "optimal_k": 22, "silhouette_score": 0.356},
    {"method": "dbscan", "optimal_k": 15, "silhouette_score": 0.289}
  ],
  "methods": {
    "hierarchical": {...},
    "kmeans": {...},
    "dbscan": {...}
  }
}
```

## Visualizations

For each clustering method, the following visualizations are generated:

1. **Dendrogram** (hierarchical only): Shows hierarchical cluster structure
2. **Heatmap**: Activity profiles colored by cluster (sampled genes)
3. **PCA Projection**: 2D PCA with cluster colors
4. **Cluster Sizes**: Bar plot of genes per cluster

All figures saved as high-resolution PNG (300 DPI).

## Computational Requirements

### Resources
- **GPU**: 1× GPU with 16GB VRAM (A100 or V100 recommended)
- **RAM**: 64GB
- **Storage**: ~4GB (GTF 500MB, FASTA 1.2GB, outputs 2GB)
- **Time**: ~12 hours total (10h prediction + 2h clustering)

### Optimization Tips
- Use `--batch-size 256` if GPU memory limited
- Enable `--resume` to continue from checkpoints
- Run clustering separately if prediction completes but clustering fails

## Quality Control

The pipeline includes automatic QC checks:

### GTF Parsing QC
- Validates chromosome names
- Checks for missing TSS annotations
- Filters unplaced scaffolds

### Sequence Extraction QC
- Counts N's in sequences (reports genes with >10%)
- Verifies sequence lengths
- Detects duplicate sequences

### Prediction QC
- Checks for NaN predictions
- Validates activity value ranges
- Reports failed predictions

### Clustering QC
- Validates cluster sizes (not 1 giant cluster)
- Checks silhouette scores (>0.2 acceptable)
- Identifies noise points (DBSCAN)

## Troubleshooting

### Common Issues

**1. GTF file not found**
```bash
Error: GTF file not found: /path/to/file.gtf
```
Solution: Check GTF path is correct and file exists

**2. gReLU genome not installed**
```bash
Error extracting sequences: Genome GRCz11 not found
```
Solution: Install genome with gReLU:
```python
from genomepy import install_genome
install_genome("GRCz11", "Ensembl")
```

**3. GPU out of memory**
```bash
RuntimeError: CUDA out of memory
```
Solution: Reduce batch size:
```bash
--batch-size 256
```

**4. Checkpoint not found**
```bash
Error: Checkpoint directory not found
```
Solution: Verify checkpoint path and check permissions

**5. Job killed (OOM)**
```bash
slurmstepd: error: Detected [N] oom-kill event(s)
```
Solution: Increase memory allocation:
```bash
#SBATCH --mem=128G
```

### Resume from Failure

If job fails mid-prediction:
```bash
# Resume from existing batches
python scripts/run_genome_wide_prediction.py \
    --gtf /path/to/zebrafish.gtf \
    --checkpoint /path/to/checkpoint \
    --output results/genome_wide_promoters \
    --resume
```

## Expected Results

### Typical Output Statistics
- **Genes after QC**: ~24,000 (from ~26,000 initial)
- **Prediction success rate**: >99%
- **Optimal cluster number**: 15-25 (varies by method)
- **Silhouette scores**: 0.25-0.35 (acceptable for biological data)

### Biological Validation
Expected patterns:
- Muscle genes (myod1, myogenin, acta1) cluster together
- Housekeeping genes (actb, gapdh, tubb) show ubiquitous activity
- Tissue-specific TFs cluster by tissue type
- Developmental genes show stage-specific patterns

## Citation

If you use this pipeline in your research, please cite:

```
[Your paper citation here]
```

## Support

For questions or issues:
1. Check this documentation
2. Review plan file: `~/.claude/plans/hashed-giggling-finch.md`
3. Check log files in `reports/`
4. Open an issue on GitHub

## Advanced Usage

### Custom Promoter Length

```bash
python scripts/run_genome_wide_prediction.py \
    --gtf /path/to/zebrafish.gtf \
    --checkpoint /path/to/checkpoint \
    --promoter-length 500  # Use 500bp instead of 200bp
```

### Analyze Specific Chromosomes

```python
# Filter to specific chromosomes before prediction
gene_metadata_chr1 = gene_metadata[gene_metadata['chromosome'] == '1']
```

### Custom Clustering Parameters

```bash
# Test wider K range
python scripts/analyze_promoter_clusters.py \
    --activity-matrix promoter_activity_matrix.csv \
    --gene-metadata gene_metadata.csv \
    --k-min 10 \
    --k-max 100
```

### Export to Other Formats

```python
import pandas as pd

# Load cluster assignments
hier_clusters = pd.read_csv('hierarchical_clusters.csv')

# Export for external tools
hier_clusters.to_csv('clusters_for_GO.txt', sep='\t', index=False)
```

## Known Limitations

1. **Genomic context**: All promoters use same insertion locus (chr4:29480218)
   - Ignores endogenous flanking sequences
   - Mitigation: Consistent predictions, same as training data

2. **TSS ambiguity**: Multiple isoforms reduced to longest transcript
   - May miss alternative promoters
   - Mitigation: Standard genomics practice

3. **Computational cost**: 8-10 hours for full genome
   - Mitigation: Batch processing with checkpoints

4. **Memory requirements**: 64GB RAM recommended
   - Mitigation: Reduce batch size if needed

5. **Cluster interpretability**: Optimal K not always biologically obvious
   - Mitigation: Compare multiple methods, validate with GO enrichment

## Future Enhancements

Potential improvements for future versions:
- [ ] Parallel GPU execution (multiple GPUs)
- [ ] Alternative TSS selection strategies
- [ ] GO term enrichment analysis per cluster
- [ ] Motif analysis per cluster
- [ ] Integration with expression data
- [ ] Interactive visualization dashboard
- [ ] Support for other organisms

---

**Last updated**: 2025-12-10
**Version**: 1.0.0
**Authors**: Claude Code & Computational Biology Team
