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

The local fixture test creates seven real extracted 200bp sequences and tests
ranking with synthetic trajectories. It does **not** validate inference or
fulfill issue #98's scientific acceptance. Keep #98 open until a named tissue
provides ≥5 real seeds, an approved checkpoint optimizes each successfully,
and a matched-budget comparison against random-init and ATAC seeds yields an
honest paper sentence. DE genes reflect endogenous expression association;
their isolated promoters are not thereby validated cell-specific enhancers.
