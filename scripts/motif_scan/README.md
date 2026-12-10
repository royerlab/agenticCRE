# Motif Scan Module

Reusable TF binding motif scanning and biological validation for ISM-optimized CRE sequences.

## Overview

Two scripts that form a pipeline:

| Script | Purpose | Speed |
|--------|---------|-------|
| `motif_scanner.py` | Scan sequences against PWM database, compute enrichment vs background | Seconds (CPU only) |
| `tf_cross_reference.py` | Annotate enriched TFs with biological evidence (curated DB, ZFIN, PubMed) | Instant offline; ~30s with web lookups |

## Quick Start

```bash
# Activate environment
module load anaconda && module load data.science
conda activate gReLu

# Step 1: Scan sequences and compute enrichment
python scripts/motif_scan/motif_scanner.py \
    --ism-dir results/seed-exploration-mhb/ \
    --output-dir results/motifs/mhb/

# Step 2: Cross-reference enriched TFs against biology
python scripts/motif_scan/tf_cross_reference.py \
    --enrichment results/motifs/mhb/motif_enrichment.csv \
    --target-tissue "midbrain hindbrain boundary" \
    --query-pubmed \
    --output-dir results/motifs/mhb/

# Optional: generate a markdown report
python scripts/motif_scan/motif_scanner.py \
    --ism-dir results/seed-exploration-mhb/ \
    --output-dir results/motifs/mhb/ \
    --report --target-tissue "midbrain hindbrain boundary"
```

## motif_scanner.py

Scans DNA sequences against the database that `motif_db.resolve_motif_db` resolves; the default preference order starts with `jaspar_consensus` (about 182 motifs), then jaspar2026_vertebrates, then hocomoco_v13 (FIMO via `grelu.interpret.motifs.scan_sequences`), compares against GC-matched dinucleotide-shuffled background, and computes per-motif enrichment via Fisher's exact test + Benjamini-Hochberg FDR.

### Input formats

```bash
--fasta sequences.fa                       # FASTA file
--csv results.csv --seq-column sequence    # CSV column
--ism-dir results/mhb/                     # ISM trajectory dir (auto-extracts final sequences)
--sequences ATCG... GCTA...                # Direct strings
```

### Key options

```
--motif-db NAME                 # Named motif DB (see "Motif databases" below)
--motifs /path/to/jaspar.meme   # Explicit MEME file (overrides --motif-db)
--pthresh 0.001                 # FIMO p-value threshold (default: 0.001)
--n-shuffles 5                  # Dinucleotide shuffles per input (default: 5)
--fdr 0.05                      # Significance threshold (default: 0.05)
--report                        # Generate markdown report (off by default)
--target-tissue "MHB"           # Target tissue (used in report + cross-reference)
```

### Motif databases

Resolution lives in `motif_db.py`. Default preference order (used when neither
`--motif-db` nor `--motifs` is given):

1. **`jaspar_consensus`** — 182 motifs, bundled in grelu's `jaspar_2024_consensus.meme`.
   Vertebrate consensus PWMs; small, fast, matches what most published Decima/CRE
   benchmarks have used.
2. **`jaspar2026_vertebrates`** — 1,019 motifs, full JASPAR 2026 CORE Vertebrates,
   fetched on first use via `pyjaspar` and cached as MEME under
   `~/.cache/agenticcre/motifs/`. ~5× more motifs than `jaspar_consensus`, including
   recent ZNF additions and refined SOX/HOX families.
3. **`hocomoco_v13`** — 1,611 motifs, bundled in grelu's `H13CORE_meme_format.meme`.
   Most comprehensive; useful when the JASPAR set misses a TF you care about.

Also available: `jaspar2024_vertebrates` (879 motifs), `hocomoco_v12` (1,443 motifs).

```bash
# Probe what is installed
python scripts/motif_scan/motif_db.py

# Explicitly pick a DB
python scripts/motif_scan/motif_scanner.py --motif-db jaspar2026_vertebrates ...
```

`pyjaspar` ships in the gReLu env. If it is missing, the JASPAR vertebrate sets
become unavailable; `jaspar_consensus` and `hocomoco_v13` continue to work since
they are bundled with grelu.

### Outputs

| File | Description |
|------|-------------|
| `motif_enrichment.csv` | One row per motif in the resolved database, with fold enrichment, p-value, FDR |
| `motif_hits_per_sequence.csv` | Per-hit positions, strand, score, TF family |
| `motif_report.md` | Markdown report with interpretation (if `--report`) |
| stdout | Top enriched motifs + TF family summary |

### Methodology

- **Scanner**: FIMO (via pymemesuite) through `grelu.interpret.motifs.scan_sequences()`
- **Database**: the database that `motif_db.resolve_motif_db` resolves; the default preference order starts with `jaspar_consensus` (about 182 motifs), then jaspar2026_vertebrates, then hocomoco_v13
- **Background**: Dinucleotide shuffle (Altschul-Erickson Eulerian path) preserving exact dinucleotide composition (GC within ~0.1%)
- **Statistics**: Fisher's exact test (two-sided, presence/absence per sequence) + Benjamini-Hochberg FDR
- **No GPU required**: Pure CPU, runs in seconds for 100 sequences

## tf_cross_reference.py

Annotates enriched TF motifs against three evidence layers:

| Layer | Source | Speed | What it provides |
|-------|--------|-------|------------------|
| **Curated DB** (always on) | Offline | Instant | 13 TF families, 50+ zebrafish genes with ZFIN IDs + tissue mappings to DanioDecima cell types |
| **ZFIN** (`--query-zfin`) | Web | ~0.5s/gene | Expression summaries from gene pages |
| **PubMed** (`--query-pubmed`) | NCBI E-utilities | ~0.4s/TF | Literature co-occurrence count + paper titles |

### Usage

```bash
# Curated database only (instant)
python scripts/motif_scan/tf_cross_reference.py \
    --enrichment motif_enrichment.csv \
    --target-tissue adaxial \
    --output-dir results/motifs/adaxial/

# With web lookups (richer, ~30s)
python scripts/motif_scan/tf_cross_reference.py \
    --enrichment motif_enrichment.csv \
    --target-tissue "midbrain hindbrain boundary" \
    --query-zfin --query-pubmed \
    --output-dir results/motifs/mhb/
```

### Supported target tissues

Tissue aliases map to DanioDecima cell types:

| Target tissue | Matched terms |
|---------------|---------------|
| `midbrain hindbrain boundary` / `MHB` | MHB, midbrain, hindbrain, cerebellum, neural tube, brain |
| `adaxial` | adaxial, somite, myotome, muscle |
| `notochord` | notochord, floor plate, mesoderm |
| `neuron` / `neural` | neural tube, brain, spinal cord, neuron, eye |
| `hematopoietic` | hematopoietic, blood, erythrocyte, myeloid |
| `LPM` | lateral plate mesoderm, heart, blood, hematopoietic |
| `heart` | heart, cardiac |
| `eye` | eye, retina, lens, optic cup |

### Output

| File | Description |
|------|-------------|
| `tf_cross_reference.csv` | Enrichment table annotated with relevance, matched genes, ZFIN summaries, PubMed hits |

### Relevance scoring

| Score | Meaning |
|-------|---------|
| `high` (1.0) | Specific genes in family are known to be expressed in target tissue |
| `moderate` (0.5) | Family's generic tissue set overlaps with target |
| `low` (0.1) | Family is ubiquitous / non-specific (e.g., C2H2_ZF) |
| `unknown` (0.0) | Family not in curated database |

PubMed literature support adds up to +0.5 to the score.

## Field Context

This approach (FIMO + Vierstra/JASPAR + dinucleotide shuffle + Fisher/BH FDR) matches the methodology in:
- **Yin et al. Cell Systems 2025** — JASPAR 2022, FIMO, dinucleotide shuffle
- **D3 preprint 2024** — JASPAR, FIMO, enrichment vs shuffled controls
- **gReLU (Nature Methods 2025)** — same `scan_sequences()` wrapper we use

For an application paper focused on agentic workflow (not model interpretation), this PWM-scanning layer is sufficient. TFMoDISco-lite would add attribution-based discovery if needed for model interpretation.
