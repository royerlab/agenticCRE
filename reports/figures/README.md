# Figures Directory Structure

This directory contains all visualization outputs from the agenticCRE analysis pipeline.

## Directory Organization

### `trajectory_comparisons/`
3-way comparison of optimization trajectories (Mathias vs Your Simple vs Your Weighted):
- `three_way_comparison_target.png` - Target activity over rounds
- `three_way_comparison_specificity.png` - Specificity over rounds
- `three_way_comparison_background.png` - Background activity over rounds
- `three_way_comparison_efficiency.png` - Efficiency comparison bar chart

### `intermediate_analysis/`
Detailed analysis of intermediate optimization rounds:
- `intermediate_divergence_metrics.png` - Divergence between approaches over time
- `intermediate_offtarget_comparison.png` - Off-target activities at key milestones

### `design_results/`
Results from directed evolution design experiments:
- `trajectories_simple_approach.png` - Simple uniform penalty trajectories
- `trajectories_similarity_weighted.png` - Similarity-weighted penalty trajectories
- `trajectories_comparison_sidebyside.png` - Side-by-side comparison
- `specificity_metrics_comparison.png` - Specificity metrics comparison

### `similarity_analysis/`
Celltype similarity analysis outputs:
- `celltype_similarity_clustermap.png` - PCA-based celltype similarity heatmap

### `mathias_analysis/`
Analysis of Mathias Voges' directed evolution results:
- `comparison/` - Comparative analysis plots
- `myotome_trajectories/` - Myotome-specific trajectory plots
- `summary/` - Summary visualizations

### `approach_comparisons/`
Reserved for general approach comparison plots

### `muscle_promoter_analysis/`
Reserved for muscle promoter-specific analysis

### `motif_analysis/`
Reserved for motif analysis outputs (Phase 2)

## Related Documentation

- Main trajectory comparison report: `../TRAJECTORY_COMPARISON_MATHIAS_VS_YOURS.md`
- Intermediate analysis: `../mathias_analysis/intermediate_analysis.txt`
- Mystery investigation: `../mathias_analysis/mystery_investigation.txt`

## Scripts That Generate These Figures

- `scripts/plot_three_way_trajectory_comparison.py` → `trajectory_comparisons/`
- `scripts/analyze_intermediate_rounds.py` → `intermediate_analysis/`
- `scripts/analyze_muscle_promoter_profile.py` → `design_results/`

## Notes

- All figures are high-resolution PNG (300 DPI)
- Figure dimensions are optimized for publication and reports
- Scripts automatically create subdirectories if they don't exist
