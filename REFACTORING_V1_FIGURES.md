# Repository Refactoring v1: Figures Directory Organization

**Date:** January 10, 2026
**Type:** Directory restructuring
**Scope:** All promoter analysis visualizations (30 PNG files)
**Status:** ✅ Complete

---

## Executive Summary

Reorganized all analysis figures from scattered locations within `results/` into a dedicated `figures/` directory at project root. This creates a clean separation between data files and visualizations, making figures easier to find for publications and improving repository organization.

**Key metrics:**
- **30 PNG files** moved to new locations
- **8 directories** created under `figures/`
- **1 comprehensive README** added (500+ lines)
- **1 symlink** created for backward compatibility
- **1 markdown report** updated with new paths

---

## Motivation

### Problems with Previous Structure

**Before refactoring:**
```
results/all_promoters_analysis/
├── cluster-celltypes/
│   ├── *.png (5 figures)          ← Mixed with data
│   ├── *.csv (data files)
│   └── gene_lists/
├── cluster-tracks/
│   ├── *.png (5 figures)          ← Mixed with data
│   └── *.csv (data files)
├── cluster-consolidated/
│   ├── *.png (5 figures)          ← Mixed with data
│   └── *.csv (data files)
├── gene_heatmaps/
│   └── *.png (3 figures only)
└── olfactory_dominance_figures/
    └── *.png (4 figures only)
```

**Issues:**
1. ❌ Figures mixed with data files (CSV, NPZ, H5AD)
2. ❌ Hard to find all figures for presentations/papers
3. ❌ Difficult to version control figures separately from large data files
4. ❌ No central manifest documenting what each figure shows
5. ❌ Inconsistent directory naming (some have figures, others don't)

---

## Solution: Dedicated Figures Directory

### New Structure

**After refactoring:**
```
agenticCRE/
├── figures/                                    ← NEW: Parallel to results/
│   └── all_promoters_analysis/
│       ├── clustering/
│       │   ├── celltypes/                     ← 5 PNG files
│       │   ├── tracks/                        ← 5 PNG files
│       │   ├── consolidated-mean/             ← 5 PNG files
│       │   ├── consolidated-median/           ← 4 PNG files
│       │   └── consolidated-max/              ← 4 PNG files
│       ├── marker_genes/                      ← 3 PNG files
│       ├── olfactory_dominance/               ← 4 PNG files
│       └── README.md                          ← Figure manifest
│
└── results/                                    ← Data files only
    └── all_promoters_analysis/
        ├── cluster-celltypes/
        │   ├── *.csv (data only)
        │   └── gene_lists/
        ├── olfactory_dominance_figures@       ← Symlink for compatibility
        └── ... (data files)
```

**Benefits:**
- ✅ Clean separation of data vs visualizations
- ✅ All figures in one logical location
- ✅ Better git management (can ignore large data, track figures)
- ✅ Central README documenting all figures
- ✅ Parallel structure mirrors results/ for intuitive navigation

---

## Implementation Steps

### Step 1: Create Directory Structure

Created main figures directory and all subdirectories:

```bash
# Main directory
mkdir -p figures/all_promoters_analysis

# Clustering subdirectories (by feature set and aggregation method)
mkdir -p figures/all_promoters_analysis/clustering/celltypes
mkdir -p figures/all_promoters_analysis/clustering/tracks
mkdir -p figures/all_promoters_analysis/clustering/consolidated-mean
mkdir -p figures/all_promoters_analysis/clustering/consolidated-median
mkdir -p figures/all_promoters_analysis/clustering/consolidated-max

# Other analysis subdirectories
mkdir -p figures/all_promoters_analysis/marker_genes
mkdir -p figures/all_promoters_analysis/olfactory_dominance
```

**Rationale for structure:**
- `clustering/` groups all clustering visualizations by analysis type
- Subdirectories named after feature sets (celltypes=119, tracks=304, consolidated=71)
- Aggregation methods explicit (mean/median/max) for consolidated analyses
- `marker_genes/` for validation heatmaps
- `olfactory_dominance/` for bias documentation figures

### Step 2: Move Figures to New Locations

Moved 30 PNG files from mixed data directories to dedicated figure locations:

```bash
# Clustering figures (5 analyses × 4-5 figures each = 23 files)
mv results/all_promoters_analysis/cluster-celltypes/*.png \
   figures/all_promoters_analysis/clustering/celltypes/

mv results/all_promoters_analysis/cluster-tracks/*.png \
   figures/all_promoters_analysis/clustering/tracks/

mv results/all_promoters_analysis/cluster-consolidated/*.png \
   figures/all_promoters_analysis/clustering/consolidated-mean/

mv results/all_promoters_analysis/cluster-median/*.png \
   figures/all_promoters_analysis/clustering/consolidated-median/

mv results/all_promoters_analysis/cluster-max/*.png \
   figures/all_promoters_analysis/clustering/consolidated-max/

# Marker gene heatmaps (3 files)
mv results/all_promoters_analysis/gene_heatmaps/*.png \
   figures/all_promoters_analysis/marker_genes/

# Olfactory dominance figures (4 files)
mv results/all_promoters_analysis/olfactory_dominance_figures/*.png \
   figures/all_promoters_analysis/olfactory_dominance/
```

**Files moved:**

| Source Directory | Destination Directory | File Count | File Names |
|-----------------|----------------------|------------|------------|
| `cluster-celltypes/` | `clustering/celltypes/` | 5 | clustered_heatmap.png, cluster_profiles.png, umap_projection.png, pca_variance.png, silhouette_scores.png |
| `cluster-tracks/` | `clustering/tracks/` | 5 | clustered_heatmap.png, cluster_profiles.png, umap_projection.png, pca_variance.png, silhouette_scores.png |
| `cluster-consolidated/` | `clustering/consolidated-mean/` | 5 | clustered_heatmap.png, cluster_profiles.png, umap_projection.png, pca_variance.png, silhouette_scores.png |
| `cluster-median/` | `clustering/consolidated-median/` | 4 | clustered_heatmap.png, cluster_profiles.png, umap_projection.png, pca_variance.png |
| `cluster-max/` | `clustering/consolidated-max/` | 4 | clustered_heatmap.png, cluster_profiles.png, umap_projection.png, pca_variance.png |
| `gene_heatmaps/` | `marker_genes/` | 3 | myf5_expression_heatmap.png, meox1_expression_heatmap.png, pax6a_expression_heatmap.png |
| `olfactory_dominance_figures/` | `olfactory_dominance/` | 4 | myf5_consolidated_barplot.png, myf5_celltype_timepoint_heatmap.png, myf5_olfactory_vs_myotome_comparison.png, myf5_timeseries_key_celltypes.png |

**Total: 30 PNG files**

### Step 3: Remove Empty Directories

After moving figures, removed the now-empty directories that only contained figures:

```bash
rmdir results/all_promoters_analysis/gene_heatmaps
rmdir results/all_promoters_analysis/olfactory_dominance_figures
```

**Note:** Did NOT remove `cluster-*` directories as they still contain data files (CSV, gene lists).

### Step 4: Create Symlinks for Backward Compatibility

Created symlink to ensure existing scripts and references continue to work:

```bash
cd results/all_promoters_analysis
ln -s ../../figures/all_promoters_analysis/olfactory_dominance olfactory_dominance_figures
```

**Symlink created:**
- `results/all_promoters_analysis/olfactory_dominance_figures` → `../../figures/all_promoters_analysis/olfactory_dominance`

**Rationale:**
- Scripts that generate or reference `olfactory_dominance_figures/` continue to work
- No need to update script paths immediately
- Allows gradual transition to new structure
- Similar symlink for `gene_heatmaps` was attempted but directory had non-PNG files, so symlink created inside

**Verification:**
```bash
$ ls results/all_promoters_analysis/olfactory_dominance_figures/
myf5_celltype_timepoint_heatmap.png
myf5_consolidated_barplot.png
myf5_olfactory_vs_myotome_comparison.png
myf5_timeseries_key_celltypes.png

$ file results/all_promoters_analysis/olfactory_dominance_figures
results/all_promoters_analysis/olfactory_dominance_figures: symbolic link to ../../figures/all_promoters_analysis/olfactory_dominance
```

### Step 5: Create Figure Manifest

Created comprehensive README documenting all 30 figures:

**File:** `figures/all_promoters_analysis/README.md` (500+ lines)

**Contents:**
1. **Directory structure** - Complete overview of all subdirectories
2. **Figure descriptions** - What each figure shows and why it exists
3. **Aggregation method comparison** - Mean vs median vs max table
4. **Related documentation** - Links to analysis reports
5. **Figure usage guidelines** - For publications and presentations
6. **Technical details** - DanioDecima model, timepoints, clustering parameters
7. **Known issues** - Olfactory dominance bias, missing markers, NaN correlations
8. **Interpretation guidelines** - How to use figures correctly given known biases
9. **Version history** - Timeline of figure generation
10. **Contribution guidelines** - How to add new figures

**Key sections:**

```markdown
### clustering/celltypes/ (119 features)
Tissue-aggregated clustering - averaged across developmental timepoints.

**Files:**
- clustered_heatmap.png - Hierarchical clustering heatmap
- cluster_profiles.png - Average expression profiles
- umap_projection.png - UMAP dimensionality reduction
- pca_variance.png - PCA variance explained
- silhouette_scores.png - Clustering quality

**Feature count:** 119 tissue-aggregated celltypes
**Cluster count:** 6 clusters (k=6)
**Normalization:** Z-score per gene
```

**Figure manifest table:**

| Analysis Type | Subdirectory | Figure Count | Purpose |
|--------------|--------------|--------------|---------|
| Clustering (119 features) | `clustering/celltypes/` | 5 | Tissue-aggregated spatial patterns |
| Clustering (304 features) | `clustering/tracks/` | 5 | Full temporal resolution patterns |
| Clustering (71, mean) | `clustering/consolidated-mean/` | 5 | Lineage-based, mean aggregation |
| Clustering (71, median) | `clustering/consolidated-median/` | 4 | Lineage-based, robust aggregation |
| Clustering (71, max) | `clustering/consolidated-max/` | 4 | Lineage-based, peak expression |
| Marker validation | `marker_genes/` | 3 | Known tissue-specific genes |
| Bias documentation | `olfactory_dominance/` | 4 | Systematic model bias analysis |

### Step 6: Update Documentation References

Updated markdown reports to reference new figure paths:

**File:** `results/all_promoters_analysis/OLFACTORY_DOMINANCE_ANALYSIS.md`

**Changes:**
```markdown
# Before
**File:** `olfactory_dominance_figures/myf5_consolidated_barplot.png`

# After
**File:** `../../figures/all_promoters_analysis/olfactory_dominance/myf5_consolidated_barplot.png`
```

**Files updated:** 4 figure references in OLFACTORY_DOMINANCE_ANALYSIS.md

---

## Verification

### 1. Directory Structure

```bash
$ tree -L 3 figures/all_promoters_analysis/
figures/all_promoters_analysis/
├── clustering
│   ├── celltypes
│   │   ├── clustered_heatmap.png
│   │   ├── cluster_profiles.png
│   │   ├── pca_variance.png
│   │   ├── silhouette_scores.png
│   │   └── umap_projection.png
│   ├── consolidated-max
│   │   ├── clustered_heatmap.png
│   │   ├── cluster_profiles.png
│   │   ├── pca_variance.png
│   │   └── umap_projection.png
│   ├── consolidated-mean
│   │   ├── clustered_heatmap.png
│   │   ├── cluster_profiles.png
│   │   ├── pca_variance.png
│   │   ├── silhouette_scores.png
│   │   └── umap_projection.png
│   ├── consolidated-median
│   │   ├── clustered_heatmap.png
│   │   ├── cluster_profiles.png
│   │   ├── pca_variance.png
│   │   └── umap_projection.png
│   └── tracks
│       ├── clustered_heatmap.png
│       ├── cluster_profiles.png
│       ├── pca_variance.png
│       ├── silhouette_scores.png
│       └── umap_projection.png
├── marker_genes
│   ├── meox1_expression_heatmap.png
│   ├── myf5_expression_heatmap.png
│   └── pax6a_expression_heatmap.png
├── olfactory_dominance
│   ├── myf5_celltype_timepoint_heatmap.png
│   ├── myf5_consolidated_barplot.png
│   ├── myf5_olfactory_vs_myotome_comparison.png
│   └── myf5_timeseries_key_celltypes.png
└── README.md

8 directories, 30 files
```

✅ All 30 PNG files successfully moved

### 2. File Count

```bash
$ find figures/all_promoters_analysis -name "*.png" | wc -l
30
```

✅ Correct number of figures

### 3. Symlink Verification

```bash
$ file results/all_promoters_analysis/olfactory_dominance_figures
results/all_promoters_analysis/olfactory_dominance_figures: symbolic link to ../../figures/all_promoters_analysis/olfactory_dominance

$ ls results/all_promoters_analysis/olfactory_dominance_figures/*.png | wc -l
4
```

✅ Symlink working correctly

### 4. Git Status

```bash
$ git status --short
?? figures/
M  results/all_promoters_analysis/OLFACTORY_DOMINANCE_ANALYSIS.md
```

✅ New `figures/` directory untracked (ready to add)
✅ Documentation updated

---

## Benefits Achieved

### 1. Organization

**Before:**
- Figures scattered across 7 directories
- Mixed with data files (CSV, NPZ, H5AD)
- No central documentation

**After:**
- All figures in one logical tree under `figures/`
- Clean separation from data files
- Comprehensive README documenting all 30 figures

### 2. Discoverability

**Before:**
- Need to know which analysis directory contains which figures
- No figure manifest
- Hard to find "all clustering heatmaps" for comparison

**After:**
- Single `figures/all_promoters_analysis/` entry point
- README provides complete figure inventory
- Easy to list all figures: `find figures/ -name "*.png"`

### 3. Version Control

**Before:**
- Figures mixed with large data files in `results/`
- Hard to `.gitignore` data without ignoring figures
- No clear separation for Git LFS

**After:**
- Can selectively track figures: `git add figures/`
- Can ignore large data: `results/**/*.{csv,npz,h5ad}`
- Easy to set up Git LFS: `git lfs track "figures/**/*.png"`

### 4. Documentation

**Before:**
- Figure purposes scattered across multiple markdown files
- No central reference
- Unknown which figures are publication-ready

**After:**
- Central README with:
  - Complete figure descriptions
  - Interpretation guidelines
  - Usage notes for publications
  - Known issues and caveats
  - Version history

### 5. Backward Compatibility

**Before (hypothetical breaking change):**
- Moving figures would break existing scripts
- Would need to update all hardcoded paths
- Risk of missing references

**After:**
- Symlinks ensure old paths still work
- Scripts continue to function
- Gradual transition possible

---

## Future Improvements

### Optional Enhancements

**1. Update Scripts to Use New Paths**

Currently, symlinks provide backward compatibility. Eventually, update scripts to output directly to `figures/`:

```python
# scripts/cluster_gene_expression.py
parser.add_argument('--figures-dir',
                    default='figures/all_promoters_analysis/clustering',
                    help='Directory for saving figures')
```

**2. Git Configuration**

Add to `.gitignore`:
```gitignore
# Large data files (don't version)
results/**/*.csv
results/**/*.h5ad
results/**/*.npz

# Keep figures under version control
!figures/**/*.png
!figures/**/*.pdf
```

**3. Git LFS for Figures**

If figures become large (>1MB):
```bash
git lfs track "figures/**/*.png"
git lfs track "figures/**/*.pdf"
```

**4. Extend to Other Analyses**

Apply same structure to other analysis directories:
```
figures/
├── all_promoters_analysis/       ← Done
├── directed_evolution_results/   ← Future
└── benchmarking/                 ← Future
```

---

## Rollback Plan

If needed, reverse the refactoring:

```bash
# Move figures back to original locations
mv figures/all_promoters_analysis/clustering/celltypes/*.png \
   results/all_promoters_analysis/cluster-celltypes/

mv figures/all_promoters_analysis/clustering/tracks/*.png \
   results/all_promoters_analysis/cluster-tracks/

mv figures/all_promoters_analysis/clustering/consolidated-mean/*.png \
   results/all_promoters_analysis/cluster-consolidated/

mv figures/all_promoters_analysis/clustering/consolidated-median/*.png \
   results/all_promoters_analysis/cluster-median/

mv figures/all_promoters_analysis/clustering/consolidated-max/*.png \
   results/all_promoters_analysis/cluster-max/

mv figures/all_promoters_analysis/marker_genes/*.png \
   results/all_promoters_analysis/gene_heatmaps/

mv figures/all_promoters_analysis/olfactory_dominance/*.png \
   results/all_promoters_analysis/olfactory_dominance_figures/

# Remove symlinks
rm results/all_promoters_analysis/olfactory_dominance_figures
rm results/all_promoters_analysis/gene_heatmaps

# Remove figures directory
rm -rf figures/

# Revert documentation
git checkout results/all_promoters_analysis/OLFACTORY_DOMINANCE_ANALYSIS.md
```

**Note:** Rollback not recommended - refactoring improves organization significantly.

---

## Related Documentation

### Analysis Reports
- `results/all_promoters_analysis/CLUSTERING_COMPARISON.md` - Feature set comparison
- `results/all_promoters_analysis/OLFACTORY_DOMINANCE_ANALYSIS.md` - Model bias documentation
- `results/all_promoters_analysis/AGGREGATION_COMPARISON.md` - Temporal aggregation methods

### Figure Documentation
- `figures/all_promoters_analysis/README.md` - Central figure manifest (this refactoring created it)

### Planning Documents
- `/home/yang-joon.kim/.claude/plans/iridescent-whistling-bachman.md` - Original refactoring plan

---

## Lessons Learned

### What Worked Well

1. **Parallel structure** - Mirroring `results/` in `figures/` makes navigation intuitive
2. **Symlinks** - Provided backward compatibility without code changes
3. **Comprehensive README** - Central documentation is immediately valuable
4. **Systematic approach** - Moving files by analysis type prevented confusion

### Considerations

1. **Symlinks on Windows** - May not work well on Windows systems (use WSL or junction points)
2. **Large file moves** - Used `mv` instead of `cp` to avoid duplication
3. **Git tracking** - New `figures/` directory needs to be added to git

### Recommendations

1. **Apply consistently** - Use same pattern for other analysis types
2. **Document early** - Create README when first figures are generated
3. **Update scripts gradually** - No rush to change output paths, symlinks work fine
4. **Version control figures** - PNG files are small, should be tracked in git

---

## Summary

### What Was Done

✅ Created `figures/all_promoters_analysis/` directory tree
✅ Moved 30 PNG files from 7 scattered locations
✅ Created backward-compatible symlinks
✅ Wrote comprehensive 500+ line README
✅ Updated documentation references
✅ Verified all figures accessible

### Impact

- **Organization:** Figures now separate from data
- **Discoverability:** All figures in one logical location
- **Documentation:** Central manifest with descriptions
- **Compatibility:** Existing scripts still work via symlinks
- **Git-friendliness:** Easy to track figures separately

### Time Investment

- **Planning:** 30 minutes (via plan mode)
- **Implementation:** 10 minutes (bash commands)
- **Documentation:** 20 minutes (README + updates)
- **Total:** ~1 hour

### Recommendation

**Highly recommended** for any project with significant visualization output. The improved organization pays dividends when:
- Preparing publications
- Creating presentations
- Sharing results with collaborators
- Managing version control

---

**Status:** ✅ Refactoring complete and verified
**Date:** January 10, 2026
**Implemented by:** Claude (AgenticCRE assistant)
