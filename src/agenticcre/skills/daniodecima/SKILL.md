---
role: ai-ml-scientist-agent
loaded_when: "ai-ml-scientist-agent picks model='decima' for zebrafish; this skill documents the active checkpoint that 'decima' resolves to"
status: production
spec_anchors:
  - DECISIONS.md D-1 (gReLU is a family; Decima is single architecture, two checkpoints — Decima-original and DanioDecima)
---

# daniodecima — SKILL

"DanioDecima" names a **zebrafish-tuned checkpoint of the Decima
architecture**, and the bare name is ambiguous: two such checkpoints
exist and they are not interchangeable. This file documents the
**Zebrahub** checkpoint. Which checkpoint ``model="decima"`` resolves
to at runtime is decided by ``paths.require("decima_checkpoint")``
(``sdk/tools/decima_tools.py``), reading ``DECIMA_CHECKPOINT_DIR`` or
``configs/paths.yaml``; the committed ``legacy_default`` for that
lookup is the Zebrahub path in the table below
(``data/data_manifest.yaml``). The other checkpoint is trained on
**DanioCell** and has a different head space and task schema — see
"Do not conflate the two zebrafish checkpoints" below. Read together
with ``decima/SKILL.md`` — that file documents the architecture and
Inputs / Outputs contract; this file documents the checkpoint
specifics and lab artifact path.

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
| **Lab artifact path (Zebrahub checkpoint)** | ``/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0`` |
| **Training data** | Zebrahub multiome (annotated_data/objects_v2) |
| **Task schema** | V2 — ``obs`` columns ``zebrafish_anatomy_ontology_class_fine`` + ``timepoint``. Reading that column pair is how you confirm you loaded this checkpoint and not the DanioCell one. |
| **Head count** | 304 heads, where one head = (anatomical label, timepoint). 154 labels x 10 timepoints, SPARSE (~20% occupancy) — not a cross product, and not 304 per timepoint. |
| **Reference genome** | GRCz11 |
| **Pretraining** | Initialized from the human Decima checkpoint, then zebrafish-tuned (lr=3e-5, seed=42) |
| **Owner** | Mathias Voges (Royer lab) |

## Do not conflate the two zebrafish checkpoints

Two zebrafish Decima checkpoints exist and both get called
"DanioDecima" in conversation. They are measurably different head
spaces, so a number measured on one does not transfer to the other.

| | Zebrahub (this file) | DanioCell |
|---|---|---|
| Task schema | V2: ``zebrafish_anatomy_ontology_class_fine`` + ``timepoint`` | V3: ``identity.super`` + ``stage.group`` |
| Artifact in this repo | the path in the table above | none committed — ``data/atlases/atlas_registry.json``'s ``daniocell`` entry carries ``local_paths: {}`` |
| Code that recognizes it | works out of the box | ``sdk/tools/decima_tools.py`` (column branch), ``sdk/tools/atlas_tools.py`` (``DANIOCELL_STAGE_GROUPS``), ``tools/zebrafish_decima_tools.py`` all already branch on the V3 column pair in-tree — no extra setup is a property of the checkpoint |

Reporting rule: name the checkpoint in every reported score, figure
caption and ``oracle`` field. Never write one checkpoint name against
both atlases (for example ``"atlas": "Zebrahub/DanioCell"``) — that
claims a head space that does not exist. Do not permit that joint
string in any form, including as an informal shorthand.

## Default parameters

Inherits all defaults from ``decima/SKILL.md``. Notable additions for
zebrafish-specific use:

| Parameter | Default | Notes |
|---|---|---|
| ``insertion_site`` | ``MHB_default`` (chr4:29480218) | Use ``pIGLET14a`` for Vera Janssen wet-lab constructs (see the construct registry in ``agenticcre.construct``). |
| ``cargo`` | EBFP (717 bp; FP registry) | Other FPs available: GFP, eGFP, sfGFP, mStayGold, mNeonGreen, mCherry, mKate2, mScarlet3, tdTomato, iRFP670. |
| ``conda env`` | ``gReLu`` | Do NOT ``pip install decima`` — pins gReLU ≤ 1.0.10 and breaks HuggingFace zoo. |

## Tool integration

This checkpoint is dispatched through the same model-agnostic MCP
tools as Decima — pass ``model="decima"``; the checkpoint that
resolves to is decided by ``paths.require("decima_checkpoint")``, not
by this call site:

- ``mcp__prediction__predict_activity(model="decima", ...)``
- ``mcp__optimization__optimize_sequence(model="decima", ...)``

When the dispatcher accepts an explicit ``model="daniodecima"`` /
``model="decima-mouse"`` argument, "DanioDecima" as a call-site string
will unambiguously mean the Zebrahub checkpoint documented here. Until
then, ``model="decima"`` resolves through the mechanism above, and
"DanioDecima" as a spoken or written name still refers to whichever of
the two checkpoints the speaker means — confirm via the task-column
test in the table above before reporting a number.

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
> ``ls -la /hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/``
> before submitting a long SLURM job.
