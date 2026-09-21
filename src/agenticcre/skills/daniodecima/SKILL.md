---
role: ai-ml-scientist-agent
loaded_when: "ai-ml-scientist-agent picks model='decima' for zebrafish; this skill documents the active checkpoint that 'decima' resolves to"
status: production
spec_anchors:
  - DECISIONS.md D-1 (gReLU is a family; Decima is single architecture, two checkpoints — Decima-original and DanioDecima)
---

# daniodecima — SKILL

DanioDecima is the **zebrafish-specific checkpoint of the Decima
architecture** trained on the Zebrahub multiome. It is the active
checkpoint that ``model="decima"`` resolves to throughout this
project. Read together with ``decima/SKILL.md`` — that file documents
the architecture and Inputs / Outputs contract; this file documents
the checkpoint specifics and lab artifact path.

## Inputs

- **Sequence length:** 200 bp design slot, embedded in 524 kb genomic
  context window (same as Decima — same architecture).
- **Organism:** zebrafish (*Danio rerio*) GRCz11 reference.
  - Reference genome: ``/hpc/reference/sequencing_alignment/alignment_references/zebrafish_genome_GRCz11/fasta/genome.fa``
  - Reference annotations:
    ``/hpc/reference/sequencing_alignment/alignment_references/zebrafish_genome_GRCz11/genes/genes.gtf.gz``
- **Cell-type taxonomy:** 304 celltype × timepoint pairs derived from
  Zebrahub clustering. Names round-trip through
  ``decima_list_celltypes()``.

## Outputs

Same as Decima — see ``decima/SKILL.md`` Outputs section. The
checkpoint changes the *weights*, not the *interface*.

## Checkpoint provenance

| Attribute | Value |
|---|---|
| **Lab artifact path** | ``/hpc/scratch/group.data.science/REDACTED-USER/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0`` |
| **Training data** | Zebrahub multiome (annotated_data/objects_v2) |
| **Head count** | 304 heads, where one head = (anatomical label, timepoint). 154 labels x 10 timepoints, SPARSE (~20% occupancy) — not a cross product, and not 304 per timepoint. |
| **Reference genome** | GRCz11 |
| **Pretraining** | Initialized from the human Decima checkpoint, then zebrafish-tuned (lr=3e-5, seed=42) |
| **Owner** | Royer lab; see CLAUDE.md "Reference Data Paths". Contributor credit is in `AUTHORS` and `CITATION.cff`. |

## Default parameters

Inherits all defaults from ``decima/SKILL.md``. Notable additions for
zebrafish-specific use:

| Parameter | Default | Notes |
|---|---|---|
| ``insertion_site`` | ``MHB_default`` (chr4:29480218) | Use ``pIGLET14a`` for the wet-lab constructs (see CLAUDE.md construct registry). |
| ``cargo`` | EBFP (717 bp; FP registry) | Other FPs available: GFP, eGFP, sfGFP, mStayGold, mNeonGreen, mCherry, mKate2, mScarlet3, tdTomato, iRFP670. |
| ``conda env`` | ``gReLu`` | Do NOT ``pip install decima`` — pins gReLU ≤ 1.0.10 and breaks HuggingFace zoo. |

## Tool integration

DanioDecima is dispatched through the same model-agnostic MCP tools
as Decima — pass ``model="decima"`` (the project's only Decima
checkpoint is DanioDecima):

- ``mcp__prediction__predict_activity(model="decima", ...)``
- ``mcp__optimization__optimize_sequence(model="decima", ...)``

When the project gains a second Decima checkpoint (e.g. a mouse-tuned
variant), the dispatcher will accept ``model="daniodecima"`` /
``model="decima-mouse"`` explicitly. Until then, ``model="decima"``
unambiguously means DanioDecima for zebrafish.

## Trade-offs

| When to load this skill | When the parent decima/SKILL.md is enough |
|---|---|
| Need the lab artifact path for a SLURM job | Almost any other case |
| Need the GRCz11 reference for sequence preparation | — |
| Cross-checking checkpoint reproducibility (lr / seed / init) | — |
| Adding a new Decima checkpoint variant in the future | — |

## Known failure modes (zebrafish-specific)

- **Cell types under-represented in Zebrahub.** Predictions are noisy
  for cell types with low cell counts in the training atlas. The
  biologist agent's "Q1 — atlas: is this celltype well-characterized?"
  check is the line of defense.
- **Timepoint coverage gaps.** Zebrahub's 10 developmental timepoints
  (`10hpf`, `12hpf`, `14hpf`, `16hpf`, `19hpf`, `24hpf`, `2dpf`, `3dpf`,
  `5dpf`, `10dpf`) are not uniform — per-timepoint head counts range from
  12 to 45 — and predictions for timepoints far from the nearest training
  timepoint are extrapolations. Match these strings EXACTLY: tasks are
  selected by string equality, so `48hpf` matches nothing where `2dpf`
  matches 41 heads.
- **GRCz11 vs GRCz12 mismatch.** All training was on GRCz11. Coordinates
  from GRCz12-derived annotations need lift-over before use as
  ``insertion_site`` arguments.

## Citation

> Royer Lab DanioDecima checkpoint, June 2025 training run. Trained
> from the Decima-human pretrained weights with zebrafish-specific
> fine-tuning on the Zebrahub multiome. Refer to ``decima/SKILL.md``
> for the architecture citation; this file documents the lab artifact.

---

> **Anti-recipe disclaimer (M1-domain contract).** Checkpoint paths
> evolve; treat the artifact path as guidance and verify with
> ``ls -la /hpc/scratch/group.data.science/REDACTED-USER/zebrahub-decima/``
> before submitting a long SLURM job.
