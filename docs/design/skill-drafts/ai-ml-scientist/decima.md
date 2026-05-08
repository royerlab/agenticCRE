---
model: decima
title: Decima (DanioDecima checkpoint, zebrafish)
status: production
organism: zebrafish
genome: GRCz11
loaded_when: ai-ml-scientist consults model-selection/SKILL.md and selects model="decima" for a zebrafish design
spec_anchors:
  - src/agenticcre/sdk/tools/decima_tools.py  # Python wrapper
  - src/agenticcre/tools/zebrafish_decima_tools.py  # underlying ZebrafishDecimaTools class
  - src/agenticcre/sdk/prompts.py::REGULATORY_DESIGN_KNOWLEDGE  # M1-domain canonical knowledge
  - docs/design/cross-locus-ism-comparison.md  # cross-locus rankings don't transfer
  - docs/research/MHB-benchmark.md  # log_gap baseline 1.324
---

# Decima (DanioDecima checkpoint) — zebrafish RNA expression predictor

This is the **default and only** sequence-to-function model for
zebrafish designs in AgenticCRE. The DanioDecima checkpoint is a
zebrafish-specific fine-tune of the Decima architecture, trained on
the Zebrahub multiome atlas.

## What this model does

Predicts per-celltype RNA expression activity for a 200 bp regulatory
element in genomic context. Output is a 304-dimensional vector — one
score per (celltype × developmental timepoint) combination in the
Zebrahub atlas.

## Inputs

| Field | Default | Notes |
|---|---|---|
| `sequence` | required | 200 bp DNA sequence (the *element*; not the full 524 kb input) |
| `cargo_seq` | `EBFP_CARGO_SEQ` (717 bp) | Appended downstream of the element. **Required** for reproducibility — DanioDecima was trained on EBFP-bearing constructs. Pass `""` only if you know what you're doing. |
| `fp_name` | None | Alternative to `cargo_seq` — looks up the FP sequence from the construct registry (`EBFP`, `eGFP`, `mCherry`, etc.). Cannot combine with `cargo_seq`. |
| `insertion_site` | `MHB_default` | Genomic context the element is dropped into. Affects predictions! See "Insertion sites" below. |
| `include_utr` | False | If True (and `fp_name` is set), appends SV40 polyA UTR after the FP cargo. |

The full input to the underlying model is:
`flanking_genomic_context (~262 kb) + element (200 bp) + cargo (717 bp) + flanking_genomic_context (~262 kb)`
= 524 kb total. The flanks come from the insertion site's genomic
neighborhood; the construct registry handles assembly.

## Outputs

| Field | Type | Notes |
|---|---|---|
| `predictions` | `numpy array (304,)` | Per-task expression score. Tasks correspond to (celltype × timepoint) pairs. |
| `target_mean` | `float` | Mean of `predictions[target_indices]` (filtered by `decima_filter_tasks` / `filter_celltypes`). |
| `background_mean` | `float` | Mean of `predictions[background_indices]`. |
| `gap` | `float` | `target_mean - background_mean`. |
| `log_gap` | `float` | `log(target_mean + ε) - log(background_mean + ε)` with `ε = 0.01` default. |
| `most_active_celltype` | `str` | Argmax over `predictions`. Useful for off-target diagnosis. |

Units are model-trained activations (not RNA-seq counts directly).
Comparable across designs in the same atlas; not comparable to gReLU
or CODA outputs.

## Default parameters for ISM (`optimize_sequence`)

| Parameter | Default | Notes |
|---|---|---|
| `max_iterations` | 100 | Paper-grade. Smoke tests use 10; thorough runs use 200. |
| `objective_mode` | `"log_gap"` | The MHB-benchmark winner for specificity (only 4/24 off-targets exceed 50% target). |
| `ratio_epsilon` | 0.01 | The ε in `log_gap`. **Important**: ε=0.01 vs ε=0.1 gives a 5× difference in final log_gap for the same seed. ε=0.01 is the lab default. |
| `early_stopping_patience` | 10 | Rounds without improvement before stopping. |
| `min_improvement` | 0.001 | Absolute log_gap change considered "improvement". |

ISM runs ~30 minutes wall-time for 100 iterations on H200 (with cold
start ~28-55 sec, then ~17 sec per round amortized).

## Tool integration

### Production MCP tools (post PR-C, model-agnostic names)

```python
predict_activity(sequence=..., model="decima", insertion_site="MHB_default")
filter_celltypes(target_celltype="midbrain hindbrain boundary", timepoint="16hpf", model="decima")
list_celltypes(timepoint="16hpf", model="decima")
optimize_sequence(target_celltype=..., model="decima", objective_mode="log_gap", insertion_site="MHB_default", max_iterations=100)
```

### Legacy aliases (deprecation shim, removed in v2)

```python
decima_predict(sequence=..., insertion_site="MHB_default")     # → predict_activity(model="decima")
decima_filter_tasks(target_celltype=..., timepoint=...)         # → filter_celltypes(model="decima")
decima_list_celltypes(timepoint=...)                            # → list_celltypes(model="decima")
decima_optimize(target_celltype=..., objective_mode="log_gap")  # → optimize_sequence(model="decima")
```

These emit `DeprecationWarning` post PR-C. Don't write new code with
them; existing M6 / autoresearch scripts continue to work.

## Insertion sites (zebrafish)

Cross-locus rankings **do not transfer** (Spearman ρ ≈ 0 across
loci — see `docs/design/cross-locus-ism-comparison.md`). Always set
`insertion_site` to match the user's downstream construct.

| Insertion site | Coordinates | Use when |
|---|---|---|
| `MHB_default` | chr4:29480218 | Default for MHB benchmark / Tol2 reporters at the original locus. |
| `pIGLET14a` | chr14:32826253 | Safe-harbor attP site. Use for pIGLET-based transgenic constructs (Vera Janssen's preferred locus). |
| `pIGLET24b` | chr24:26386749 | Alternate safe-harbor attP site. |

If the user's downstream experiment doesn't specify a locus,
**escalate to the orchestrator** rather than defaulting silently.
The choice affects the predictions.

## Checkpoint location

```
DECIMA_CHECKPOINT_DIR=/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0
```

Set in the SLURM environment. The Python wrapper auto-resolves from
the env var if not passed explicitly.

The checkpoint name says "decima-human" but it's the **DanioDecima**
zebrafish fine-tune — the project name reflects the architecture's
human-Decima origin. Don't be confused by the path.

## Known limits and quirks

- **Cell counts under ~50 in the atlas mean noisy predictions.** Some
  rare cell types in the Zebrahub atlas are under-represented; the
  model interpolates and target_mean estimates may be unreliable.
  The biologist agent's "Q1 — celltype well-characterized?" check is
  the line of defense.
- **EBFP cargo is hard-coded.** Trained on EBFP constructs; designs
  intended for non-EBFP cargos (eGFP, mCherry) require explicit
  `fp_name` lookup OR running the experiment to verify the fluorophore
  doesn't change the regulatory output. *Source:
  `docs/design/peak-seed-analysis.md` and Mathias Voges baseline
  scripts.*
- **JASPAR2024 motif gaps for MHB drivers** (OTX/EN/GBX/LMX/DMBX/IRX).
  This is a downstream comp-biologist concern, not a Decima issue —
  but worth noting because the M1-domain knowledge propagates this
  warning into the orchestrator.
- **The Decima model has cargo-cargo interactions.** Predicting an
  enhancer + EBFP construct may give different per-celltype scores
  than the same enhancer + a different cargo. Stick with EBFP unless
  the wet-lab construct dictates otherwise.
- **Random-seed ISM can match endogenous warm-starts.** AutoDesign V9
  found `random_seed_008` outperformed `en2a` for MHB. The 2 random
  controls in D-13 exist precisely because of this.

## Worked invocation — MHB enhancer at 16hpf

```python
from agenticcre.sdk.tools.decima_tools import decima_optimize  # or post-PR-C: optimize_sequence(model="decima")

result = decima_optimize(
    target_celltype="midbrain hindbrain boundary",   # exact atlas name; spaces matter
    timepoint="16hpf",
    element_length=200,
    objective_mode="log_gap",
    ratio_epsilon=0.01,
    max_iterations=100,
    insertion_site="MHB_default",
    fp_name="EBFP",                                  # explicit (or use cargo_seq=EBFP_CARGO_SEQ)
)

# result["best_sequence"]    -> 200 bp string
# result["best_score"]       -> final log_gap (~1.21-1.31 for this celltype)
# result["history"]          -> pandas DataFrame with per-round trajectory
# result["output_csv"]       -> path to optimization_history_*.csv (under SLURM_OUTPUT_DIR per PR #111)
```

For forward inference only (no ISM):

```python
from agenticcre.sdk.tools.decima_tools import decima_predict

result = decima_predict(
    sequence="ATCG..." * 50,                         # 200bp
    fp_name="EBFP",
    insertion_site="MHB_default",
)
# result["predictions"]      -> np.array(304,) per-task scores
# result["target_mean"]      -> filtered by decima_filter_tasks
# result["log_gap"]          -> with ε=0.01
```

## When NOT to use Decima

- **Designing for human or mouse.** Decima is zebrafish-only. Use gReLU
  (`model="borzoi" / "catlas" / "mpra-gosai"`) per
  `model-selection/SKILL.md`.
- **Designing for a celltype not in the Zebrahub atlas.** Run
  `list_celltypes(timepoint=..., model="decima")` first. If the
  celltype isn't there, the agent can't reliably predict for it.
- **Designing for embryonic timepoints earlier than 6hpf or later
  than 7dpf.** The Zebrahub atlas covers ~6hpf-7dpf with sparse later
  coverage. Outside this window, predictions may be unreliable.

## References

- DanioDecima checkpoint: Mathias Voges, 2025-06-18 training run.
- Decima architecture: Avsec et al., adapted for zebrafish multiome.
- Zebrahub multiome atlas: `https://zebrahub.ds.czbiohub.org`.
- MHB-benchmark with log_gap: `docs/research/MHB-benchmark.md`.
- Cross-locus rankings: `docs/design/cross-locus-ism-comparison.md`.
- AutoDesign V9 random vs endogenous: project memory,
  `MEMORY.md` AutoDesign V9 Phase 1 results.
