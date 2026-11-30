# Census promoter seed experiment

Run from the repository environment. `pipeline.py de` requires target, repeated
`--off-target`, tissue, organism and a pinned `--census-version`. It writes the
complete ranked DE result JSON plus `<output>.tsv`, preserving statistics and Census provenance.
Use `--max-cells 5000 --seed 0` for an initially bounded experiment.

`pipeline.py extract --input de.json --fasta genome.fa --gtf genes.gtf
--assembly GRCh38 --annotation-assembly GRCh38 --annotation-release Ensembl-114
--output seeds.json` produces 200bp seeds. Paths must refer to the declared
build: names alone cannot verify reference identity. Keep immutable reference
files and their provider checksums with the experiment. The parser matches
Ensembl IDs with optional version suffixes and selects GTF **gene-boundary**
TSSs; it does not invent a canonical transcript. Multiple distinct loci,
missing genes/contigs, boundary-truncated windows and non-ACGT sequences have
explicit rejection records. Identical duplicate annotation rows are harmless;
duplicate DE IDs contribute only one candidate. Minus-strand seeds are reverse
complemented, with the TSS at the same oriented position as plus-strand seeds.

`pipeline.py optimize --input seeds.json --index 0 --config optimizer.json
--output optimized-0.json` hands one sequence to the existing `grelu_optimize`.
The JSON config must explicitly supply model, organism, target_celltype,
off_target_celltypes and seed; also set max_iterations and output_csv. Census
labels are not automatically assumed to match model tracks. Run one command
per seed (the index can come from a SLURM array). Borzoi is rejected until a
validated genomic construct-context adapter is supplied. Census supports
human/mouse only; this pipeline does not fabricate a zebrafish Decima mapping.

`pipeline.py rank optimized-*.json --output ranked.tsv` reads the exact `best_iteration` winner from each optimizer trajectory,
cross-checks its sequence and score against the returned optimum, and rejects
empty/nonfinite trajectories or incompatible resolved model/objective/track
identities as well as incompatible configurations. The ranked score column
is `best_specificity`; it is not the last (potentially non-improving) round. Scores from different models, objectives or track mappings
are not comparable. Preserve the JSON artifacts and trajectory CSVs.

## Mouse heart promoter validation

On November 24, 2026, the DE stage compared 50 mouse cardiac muscle cells
with 50 heart fibroblasts from Census release `2025-11-08` (sampling seed 0).
All ten returned genes mapped to 200 bp gene-boundary promoter windows in the
GENCODE M31 GRCm39 Cell Ranger reference. An independent indexed FASTA read
matched the extracted sequence for all ten windows, including five on the
minus strand. The [validation record](../../docs/validation/census-mouse-heart-promoters-2026-11-24.json)
contains the group counts, reference checksums, coordinates, DE statistics and
strand-oriented sequence hashes.

This result covers the DE and extraction stages of [issue #98](https://github.com/royerlab/agenticCRE/issues/98).
The mouse Borzoi checkpoint requires genomic context, and this pipeline rejects
bare promoters for that checkpoint. The model-scored comparison with matched
random and ATAC initializations is still outstanding. The ranking unit test
uses synthetic trajectories.
