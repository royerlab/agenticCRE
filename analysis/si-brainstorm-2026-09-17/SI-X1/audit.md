# Cross-locus audit — 2026-09-17

Recovered sources under `/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ism-constructs-piglet/cross-locus/`:
- `cross_locus_summary.csv`: 48 optimization endpoints.
- `cross_locus_transfer_matrix.csv`: 144 evaluated sequences/context combinations.
- 32 pIGLET endpoint `metadata.json` files, with best and starting 200-bp sequence.
- Rendered `panel_B_seqdiv_mhb.{pdf,png}` and `panel_D_score_vs_identity_mhb.{pdf,png}` (the four promotion files), now frozen under `existing_panels/`.

Sixteen corresponding chr4 endpoint `summary.json` files survive in sibling `agenticCRE-seed-exploration/results/seed-exploration-log-gap-{midbrain_hindbrain_boundary,adaxial_cell}/`. These are gitignored (`results/` rule); scratch assets are outside Git. All 48 exact paths, frozen filenames, sizes and SHA-256 hashes are in `sources_manifest.json`.

The four original scripts `plot_cross_locus_panels.py`, `analyze_cross_locus.py`, `cross_predict_scores.py` and `run_cross_locus_ism.py` are tracked in sibling `agenticCRE-seed-exploration` under `scripts/cross_locus/`; frozen copies are in `reference_scripts/`. They use historical absolute source paths. Our standalone builder uses the frozen CSVs and sequence records only; no oracle is loaded.

Checks passed: 48 unique optimization conditions, 144 unique transfer conditions, 200-bp endpoints, identical starting sequences within each target/condition across the three loci, epsilon 0.1 throughout, and log-gap arithmetic from T and B in both tables. Endpoint T/B values agree with the raw metadata. The 48 native rows in the transfer matrix agree with the original endpoints to 9.2e-8 in log-gap. Positional identity is independently rederived: mean 53.8958% for MHB, 55.1042% for adaxial. Identity observations sharing a start are dependent, so no independence-based confidence interval is shown.

The recorded transfer-score matrix is available and reproducible. It must not be called `expression_correlations.csv` or interpreted as a correlation of full cell-type profiles: it measures log-gap of each transferred element, a different quantity. Original rendered MHB sequence-divergence and score-versus-identity panels are preserved for review, while the fresh composition uses endpoints, sequence identity and transfer scores. Full trajectory files were not frozen because they are not inputs to this new composition.

Legacy EBFP classification follows the historical experiment provenance; the endpoint metadata records locus/timepoint but not the full cargo string. The figure does not imply comparison with the current minP+mNeonGreen reporter. Chr4 data were reused from earlier runs and convergence varies, so no exactly matched compute claim is made.

Regenerate with `python build.py` in this directory (numpy, pandas, matplotlib). `freeze_sources.py` records the initial preservation step and needs original HPC paths; it is not part of routine reproduction. No synthetic data and no new GPU experiment.
