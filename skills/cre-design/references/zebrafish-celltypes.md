# Zebrafish Cell Types Reference

Complete reference of cell types available in the Decima zebrafish model across developmental timepoints.

## Overview

The Decima model provides predictions for **304 cell types** derived from zebrafish single-cell RNA-seq data across multiple developmental timepoints.

## Timepoints

| Timepoint | Hours Post Fertilization | Developmental Stage |
|-----------|--------------------------|---------------------|
| 10hpf | 10 hours | Early segmentation |
| 14hpf | 14 hours | Mid-segmentation |
| 16hpf | 16 hours | Late segmentation |
| 18hpf | 18 hours | Pharyngula |
| 24hpf | 24 hours | 1 day post fertilization |

## Major Cell Type Categories

### Neural Tissues

| Cell Type | Description | Best Timepoint |
|-----------|-------------|----------------|
| `neural_tube` | Central nervous system precursor | 16hpf, 24hpf |
| `neural_crest` | Migratory neural cells | 16hpf, 18hpf |
| `brain` | Brain regions | 24hpf |
| `spinal_cord` | Spinal cord neurons | 24hpf |
| `retina` | Retinal cells | 24hpf |
| `otic_vesicle` | Inner ear precursor | 18hpf, 24hpf |
| `trigeminal` | Trigeminal ganglion | 24hpf |

### Muscle and Mesoderm

| Cell Type | Description | Best Timepoint |
|-----------|-------------|----------------|
| `myotome` | Skeletal muscle | 16hpf, 24hpf |
| `somite` | Segmented mesoderm | 14hpf, 16hpf |
| `notochord` | Axial support structure | 16hpf, 24hpf |
| `lateral_mesoderm` | Lateral plate mesoderm | 16hpf |
| `heart` | Cardiac tissue | 24hpf |
| `pharyngeal_arch` | Pharyngeal arch mesoderm | 24hpf |

### Blood and Immune

| Cell Type | Description | Best Timepoint |
|-----------|-------------|----------------|
| `blood_progenitors` | Hematopoietic stem cells | 24hpf |
| `erythroid` | Red blood cell lineage | 24hpf |
| `myeloid` | White blood cell lineage | 24hpf |
| `endothelium` | Blood vessel lining | 24hpf |

### Epithelial Tissues

| Cell Type | Description | Best Timepoint |
|-----------|-------------|----------------|
| `epidermis` | Outer epithelium | 16hpf, 24hpf |
| `pronephros` | Early kidney | 24hpf |
| `endoderm` | Inner layer (gut) | 16hpf, 24hpf |
| `lens_placode` | Eye lens precursor | 18hpf, 24hpf |

### Other

| Cell Type | Description | Best Timepoint |
|-----------|-------------|----------------|
| `hatching_gland` | Hatching enzyme gland | 24hpf |
| `ionocyte` | Ion-regulating cells | 24hpf |
| `periderm` | Outer protective layer | 16hpf |

## Cell Type Name Conventions

### Naming Pattern
Cell type names follow zebrafish anatomy ontology conventions:
- Lowercase with underscores
- May include numerical suffixes for subtypes
- Some have fine-grained annotations (e.g., `neural_crest_cranial`)

### Examples of Subtypes
```
myotome           # General muscle
myotome_anterior  # Anterior muscle segment
myotome_posterior # Posterior muscle segment

neural_crest          # General neural crest
neural_crest_cranial  # Cranial neural crest
neural_crest_trunk    # Trunk neural crest
```

## Usage Tips

### Finding Cell Types
```python
from agenticcre.sdk.tools.decima_tools import decima_list_celltypes

# List all cell types at 16hpf
result = decima_list_celltypes(timepoint="16hpf")
for ct in result['celltypes']:
    print(ct)

# Search for specific types
neural_types = [ct for ct in result['celltypes'] if 'neural' in ct]
```

### Cell Type Selection

**For specificity design:**
- Choose cell types with clear biological identity
- Consider the developmental timepoint
- Check that target has sufficient tasks (>5 recommended)

**Common design targets:**
1. `myotome` - Well-defined muscle enhancers
2. `neural_crest` - Neural crest specific elements
3. `notochord` - Axial element expression
4. `blood_progenitors` - Hematopoietic elements

### Off-Target Considerations

When designing for one cell type, consider what "background" means:
- Background = all other cell types at same timepoint
- Related cell types may have similar activity
- Specificity score measures target vs. background difference

## Data Source

Cell type annotations derived from:
- Zebrafish single-cell RNA-seq atlases
- Zebrafish Anatomy Ontology (ZAO)
- ZFIN (Zebrafish Information Network)

## See Also

- `decima-list-celltypes` skill - Programmatic cell type discovery
- `decima-filter-tasks` skill - Filter by cell type
- ZFIN: https://zfin.org/
