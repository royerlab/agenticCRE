# DNA-Diffusion integration proposal

**Status:** Future research option; no generator integration or zebrafish diffusion
checkpoint has been implemented or validated by this proposal. Assessment dated
2026-10-16, recorded 2026-10-19.

DNA-Diffusion is a promising optional source of 200 bp candidate regulatory
sequences for AgenticCRE. The proposed first implementation generates candidates,
scores them with the existing DanioDecima expression objective, selects diverse
high-scoring sequences, and optionally refines them with ISM. Keep this work
separate from the V1 agent and manuscript until a controlled benchmark establishes
its value.

```text
DNA-Diffusion -> 200 bp candidates -> sequence QC -> DanioDecima scoring
                                                -> diverse selection -> optional ISM
```

The main scientific dependency is a suitable zebrafish training set and model.
The released human workflow can test the software integration, but does not
establish zebrafish expression specificity or an improvement over current ISM.

## Evidence and source versions

The [Nature Genetics paper](https://www.nature.com/articles/s41588-025-02441-6)
and its [final author manuscript](https://pmc.ncbi.nlm.nih.gov/articles/PMC13221708/)
describe 200 bp generation from chromatin-accessibility data with categorical
cell-type conditioning. Experimental evidence includes a 5,850-element STARR-seq
library, including controls, across three human cell lines, and endogenous AXIN2
regulation. The Discussion states that random generated sequences resemble
endogenous DHS activity; stronger activity emerges after oracle-based selection.
This supports using DanioDecima as a second-stage expression scorer.

The paper reports approximately ten hours of training on four 40 GB A100 GPUs,
and approximately 15 generated sequences per second on one A100. These are
published reference measurements, not estimates for a zebrafish model or the
combined AgenticCRE workflow. Higher classifier-free guidance trades motif
diversity for increased predicted activity and specificity.

| Component | Assessed version |
|---|---|
| DNA-Diffusion source | [`fdc760716a06b20b51b5a8730601863784d3eadd`](https://github.com/pinellolab/DNA-Diffusion/tree/fdc760716a06b20b51b5a8730601863784d3eadd) |
| Public checkpoint | [`ssenan/DNA-Diffusion`, revision `dd52f05cd60520c2cdb72f2a52234ca7e0d57924`](https://huggingface.co/ssenan/DNA-Diffusion/tree/dd52f05cd60520c2cdb72f2a52234ca7e0d57924) |
| AgenticCRE source assessment | `94c759dd8807e494a85dbcf7a07f98a205628000`; integration points rechecked against `44fd57ace70d5480bb8d7fb30920494a9ca2cc79` |

Upstream findings below are source-level observations at that pinned commit.
Checkpoint inference, dependency installation, retraining, and GPU measurements
remain implementation milestones. The checkpoint model card does not establish
that the distributed weights are the exact weights used for the final paper.

## What guidance means

| Mode | Mechanism | Role in the proposal |
|---|---|---|
| Native classifier-free guidance | Strengthens a learned discrete class condition | Supported by upstream; requires an appropriate trained class |
| Generation with predictor selection | Scores completed sequences with DanioDecima, then selects and optionally refines them | First integration |
| Predictor-guided denoising | Uses expression-objective gradients during diffusion sampling | Separate research extension |

The [upstream sampler](https://github.com/pinellolab/DNA-Diffusion/blob/fdc760716a06b20b51b5a8730601863784d3eadd/src/dnadiffusion/models/diffusion.py)
uses `epsilon_guided = (1 + w) * epsilon_class - w * epsilon_null`.
Its `guidance_scale=0` means ordinary class-conditional generation, not
unconditional generation. Preserve that convention explicitly in the adapter.
The sampler has no external predictor callback, and its sampling methods use
`torch.no_grad()`.

A learned cell-type label is not an arbitrary expression vector. Multi-tissue and
temporal targets should initially remain DanioDecima scoring objectives. Continuous
conditioning would require a different training formulation.

## Zebrafish training data

Build a curated set of 200 bp accessible regions using the genome, Zebrahub ATAC
data, and peak metadata already represented in the
[data manifest](../../src/agenticcre/data/data_manifest.yaml). Begin with a small
set of well-supported cell types. An accessible-sequence prior without biological
class conditioning is another experiment, but the upstream unconditional sampling
path needs verification before it is exposed.

The parts-list cache supplies cell-type specificity information. Full temporal
conditioning needs the underlying stage-resolved ATAC matrix and an explicit
mapping to the selected DanioDecima checkpoint's tasks. ATAC somite labels and RNA
atlas stage labels are different vocabularies; do not equate them by string
matching. RNA expression profiles alone are not a labeled CRE sequence training
set. Verify current data paths rather than assuming historical local paths exist.

Training preparation should:

- Record the genome build, extraction coordinates, peak-selection rules, class
  counts, and biological label-to-ID mapping.
- Validate entire rows before encoding, including length and A/C/G/T alphabet;
  filtering only the sequence array can misalign labels.
- Choose chromosome-held-out training, validation, and test splits, and prevent
  overlapping windows or near-duplicates from leaking across splits.
- Assess label balance and how broadly accessible regions are handled. Do not
  assume every peak belongs to exactly one tissue.
- Compare generated sequences with the training set for memorization, as well as
  testing downstream expression objectives.

The distributed dataset contains human GM12878, HepG2, K562, and hESCT0 labels.
These cannot simply be renamed to zebrafish tissues. Training from scratch and
fine-tuning human weights are alternative experiments; neither has been validated
here.

## Proposed implementation

Keep generation, scoring, and refinement independently selectable. The following
is a proposed configuration sketch, not an existing API:

```yaml
generator: dna_diffusion
scorer: daniodecima
refiner: ism  # alternatively: none
```

Introduce a lazy-loading adapter such as
`src/agenticcre/generation/dna_diffusion.py`, with a dedicated generator worker.
Exchange sequences and a manifest through files or a JSON job interface so the
generator environment can be isolated from the scorer environment. The adapter
should return sequences directly and accept explicit output paths, counts,
random seeds, checkpoint revisions, class labels, and device settings.

The manifest should record upstream and checkpoint revisions, checkpoint hash,
species, genome build, class mapping, alphabet order, sequence length, diffusion
schedule, guidance convention, RNG seed, and software versions. Preserve generated
candidate IDs through scoring and refinement. Raw generation records should be
distinct from ISM results; refined designs can record `seed_source="dna_diffusion"`
using the existing [result schema](../../src/agenticcre/sdk/result.py).

Expose generation through an explicitly enabled SDK/MCP tool, with execution
routing, resource settings, prompt guidance, and report ingestion updated together.
Keep the V1 default generation and optimization behavior intact. Check actual tool
registration and execution logs rather than relying only on prompt text or a role
allowlist; see the [optimizer routing map](../reference/optimizer-routing-map.md).

### Reuse the existing scorer and optimizer

| Integration point | Existing implementation | Required behavior |
|---|---|---|
| Candidate scoring | `ZebrafishDecimaTools.predict_activity_batch` in [zebrafish_decima_tools.py](../../src/agenticcre/tools/zebrafish_decima_tools.py) | Score raw candidate predictions in the same reporter context as refinement |
| Objective evaluation | `resolve_targets`, `_compute_objective`, `_compute_multitarget_objective`, and the temporal-objective path | Preserve target/background groups, stage semantics, weights, and invalid-score flags |
| ISM refinement | `decima_optimize(start_sequence=...)` in [SDK decima_tools.py](../../src/agenticcre/sdk/tools/decima_tools.py) | Forward the complete objective and scaffold configuration |
| Multiple seed jobs | `decima_optimize_seeds` in [optimization_server.py](../../src/agenticcre/mcp/optimization_server.py) | Extend argument forwarding before using it for general temporal/scaffold requests |

Use a shared objective specification for ranking and refinement. The current
`decima_predict` summary uses a canonical pooled score with epsilon 0.1; it is not
a general scorer for arbitrary epsilon, per-stage backgrounds, or temporal
patterns. Ranking must reuse the objective actually requested by the design task.
Preserve degenerate/invalid flags so a finite fallback value cannot silently become
a preferred candidate.

The individual `decima_optimize` route already accepts a supplied starting
sequence and the richer temporal/scaffold options. The assessed multi-seed wrapper
does not forward every temporal weight, insertion-site, or reporter option. Use
individual calls through the execution router first, or extend and verify the
batch contract on the experimental branch.

Current zebrafish scoring embeds the mutable element in a **524,288 bp** genomic
window with a fifth insert-mask channel. Preserve the insertion site, minimal
promoter, cargo, and assembly geometry across candidate ranking and ISM. Start
with small scoring batches and measure memory use rather than assuming the 200 bp
generator's batch size also fits DanioDecima.

### Harden the upstream adapter

At the pinned upstream commit, address these issues before trusting generated
sequences:

1. **Checkpoint loading:** the local
   [sample.py](https://github.com/pinellolab/DNA-Diffusion/blob/fdc760716a06b20b51b5a8730601863784d3eadd/sample.py)
   `.safetensors` branch reads tensors without applying them to the model;
   `load_state_dict` appears only in the other branch. Use the pretrained wrapper
   or explicit strict loading, and verify that all expected tensors are loaded.
2. **Output contract:**
   [create_sample](https://github.com/pinellolab/DNA-Diffusion/blob/fdc760716a06b20b51b5a8730601863784d3eadd/src/dnadiffusion/utils/sample_util.py)
   drops remainder batches, writes fixed relative class filenames, and returns
   `None`. Implement exact counts, per-run output paths, returned sequences, and
   deterministic seed plumbing.
3. **Class identity:** the
   [loader](https://github.com/pinellolab/DNA-Diffusion/blob/fdc760716a06b20b51b5a8730601863784d3eadd/src/dnadiffusion/data/dataloader.py)
   reconstructs IDs from dataset row order. Persist a validated label manifest;
   `num_classes=10` in the checkpoint config is embedding capacity, not ten
   documented biological classes. Unsupported labels should fail explicitly.
4. **Encoding and length:** the code uses A/C/G/T channel order and values +1/-1
   during diffusion training. The model input is `(batch, 1, 4, 200)`; decode the
   final state with argmax over the nucleotide axis. Length 200 is hardcoded in
   several model components, not just the dataloader.
5. **Configuration provenance:** the final manuscript and current code differ in
   the reported noise-schedule endpoint and written nucleotide order. Keep
   checkpoint, schedule, and encoding coupled and verify them before claiming a
   paper reproduction. Avoid replacing a checkpoint's schedule from prose alone.
6. **Sampling memory:** upstream retains intermediate states and attention arrays
   even when only final sequences are wanted. Optimize this only after checking
   equivalence with the pinned sampler under identical seeds and settings.

Retain the [upstream license](https://github.com/pinellolab/DNA-Diffusion/blob/fdc760716a06b20b51b5a8730601863784d3eadd/LICENSE.md)
with any packaged code. It describes academic/nonprofit use under Apache 2.0 and
asks for-profit users of code or generated sequences to contact the authors;
the Hugging Face metadata alone does not capture that wording.

## Later predictor-guided denoising

Full DanioDecima guidance during sampling needs a custom denoising loop and a
differentiable expression objective. The ordinary prediction API uses
`torch.no_grad()`, detaches outputs, and normally converts them to NumPy.

The existing `_build_gradient_input` in
[zebrafish_decima_tools.py](../../src/agenticcre/tools/zebrafish_decima_tools.py)
is a useful starting point: it places a differentiable element into the same
scaffold while keeping genomic flanks, minimal promoter, and cargo fixed.
Existing differentiable optimizers support fewer objective modes than the ISM
path, so general temporal guidance needs objective-parity tests.

Develop guidance through a denoised-sequence estimate or a noise-aware predictor,
with validated conversion to the predictor's DNA representation. Direct scoring
of raw noisy diffusion states would move the predictor outside its usual input
distribution. Always re-score discrete final sequences. Profile repeated backward
passes through the 524 kb model before choosing the number of guided timesteps
or batch size.

## Worktree and runtime isolation

Start implementation from an explicitly selected main/V1 baseline in a separate
worktree. For example, when resuming from the latest main:

```bash
git fetch origin
git worktree add -b research/dna-diffusion ../agenticCRE-dna-diffusion origin/main
```

Record the resolved baseline commit. Use a pinned V1 commit instead if the
comparison must reproduce the manuscript's exact implementation.

The assessed [upstream dependencies](https://github.com/pinellolab/DNA-Diffusion/blob/fdc760716a06b20b51b5a8730601863784d3eadd/pyproject.toml)
require Python >=3.12 and PyTorch >=2.6. AgenticCRE's
[validated DanioDecima environment](../validation/installation-2026-10-08/README.md)
includes Python 3.11. Use a dedicated generator environment rather than changing
the V1 scorer environment to satisfy the new dependency set.

A worktree isolates tracked source, not shared environments, caches, checkpoints,
outputs, or running jobs. Give generator artifacts and runs their own paths.
The [Slurm runner](../../scripts/slurm/slurm_tool_runner.sh) honors
`AGENTICCRE_REPO_ROOT` and `AGENTICCRE_CONDA_ENV`; point each job at its intended
source and environment. Configure the scorer's checkpoint explicitly through
`AGENTICCRE_DECIMA_CHECKPOINT` or `DECIMA_CHECKPOINT_DIR`; historical fallback paths
are not portable. Verify `agenticcre.__file__` before believing tests or results
from a new worktree; the repository provides
[assert_agenticcre_tree.sh](../../scripts/assert_agenticcre_tree.sh).

## Milestones and acceptance criteria

1. **Generator smoke test:** pin source and weights; run a small GPU sampling job
   with supported human labels. Verify strict weight loading, exact counts
   including partial batches, valid 200 bp outputs, class IDs, and fixed-seed
   repeatability in the pinned environment. This establishes software operation.
2. **Zebrafish data and model:** audit accessible-region coverage and stage
   mappings, publish a split/label manifest, and train or fine-tune a pilot model.
   Assess held-out sequence statistics and training-set similarity before
   interpreting expression scores.
3. **Agent integration:** verify ranking/refinement agreement for the same
   sequence, objective, and scaffold. Test optional-dependency absence, explicit
   rejection of unsupported conditions, isolated outputs, and complete provenance.
   Run relevant scaffold, objective, execution-routing, and MCP registration
   regression checks; retain the V1 defaults.
4. **Controlled benchmark:** run the comparison below before considering adoption.
   Predictor-guided denoising remains a subsequent milestone if simple selection
   establishes enough value to justify the additional work.

Compare current seed selection plus ISM, endogenous/random candidate selection,
diffusion generation plus selection, and diffusion generation plus selection and
ISM. Use the same target tasks, scaffold, objective definitions, and several random
seeds. Match DanioDecima candidate-evaluation budgets and report GPU wall time;
count sequences evaluated rather than API batches. Report generator training cost
separately so its amortization is visible.

Measure target activity, off-target activity, temporal-pattern fit when requested,
number of useful distinct sequences, sequence/motif diversity, GC/repeat
properties, and nearest-training-sequence similarity. Predefine useful-candidate
criteria and preserve all candidate scores, including failures. Higher scores on
the optimized predictor alone establish computational utility, not improved
biological activity. Independent predictors or checkpoint ensembles can provide
additional checks; zebrafish assay validation is needed for biological claims.

The adoption decision should ask whether diffusion supplies more useful, diverse
candidates at a comparable design budget. Keep it optional if the gains are
restricted to particular tasks or do not justify training and maintenance costs.
