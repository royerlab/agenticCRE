# Biological model support for V1

Follow-up: [executed checks and remaining gates](CHECK_RESULTS.md).
The assessment below records the original main snapshot.

Recommend DanioDecima as the first qualified design workflow. MPRA-Gosai is the
strongest candidate for one additional model. Human CATlas is next. Do not make
six model entries into six supported design promises.

This is an assessment of biological prediction models, not LLM providers.
It uses main `7d2bd61b7dd7850db94b741c0bbce7ea52930ca9`, existing execution receipts,
and official upstream sources reviewed on 14 November 2026. It includes no new
model execution. The tiers below are recommendations, not completed qualifications.
See the [launch gates](README.md) for requirements shared by all models.

## Recommended scope

A core model must have a reproducible installed path and an executed acceptance
receipt for each advertised operation. A preview model has a narrower, explicit
contract. Adapter code alone does not qualify a preview runtime.

| Model | Implemented interface | Executed evidence in this repository | Recommended V1 treatment |
| --- | --- | --- | --- |
| DanioDecima, zebrafish | Prediction and several optimization methods. A 524,288-base context contains the reporter scaffold. Task metadata depend on the checkpoint. | Staged epoch-5 weights produced 304 finite, repeatable, input-sensitive outputs on Linux CPU. The corrected public acquisition and full installed design remain unqualified. | Core after the launch gates. Qualify one exact checkpoint and one bounded optimizer first. |
| Additional Danio checkpoint families/replicates | The same loader can use checkpoint-specific model parameters and weights. | The new public manifest lists 16 files. Publication is not per-file runtime acceptance. | Advanced preview after per-file checks. These are additional zebrafish models, not native human or mouse support. |
| MPRA-Gosai, human | Direct sequence prediction and ISM optimization. Three outputs: K562, HepG2, and SKNSH log2 fold change. No reference genome is required. | Three real pretrained CPU inference receipts: Mac arm64/Python 3.11 and two Linux/Python 3.12 environments. Test inputs were 200 bases. No complete current design receipt. | First additional candidate. Qualify current prediction first; promote optimization only after a real bounded ISM run. |
| ATAC-CATlas, human | Direct sequence prediction and ISM. 204 accessibility outputs. Input length comes from checkpoint metadata. No reference genome is required. | No checked-in real-weight acceptance receipt was found. Historical installation evidence explicitly excludes CATlas. | Next preview candidate. Retain accessibility units; do not describe its output as reporter expression. |
| Borzoi, human and mouse | Prediction and ISM adapters. A 524,288-base genomic context; 7,611 human or 2,608 mouse tracks. Short candidates replace sequence in genomic flanks. | No checked-in real-weight acceptance receipt was found. Context tests use synthetic references. | Qualify contextual prediction as a preview. Defer a general optimization promise. |
| Native Decima, human | Gene-anchored prediction only. DNA plus a fifth gene-mask channel; 8,856 tracks summarized into 201 labels. Optimization explicitly raises `NotImplementedError`. | A real-weight integration test exists, but no committed executed receipt was found. | Preview prediction only after context, runtime, and terms checks. Do not promise native-human optimization. |

The registry contains four gReLU combinations: human/mouse Borzoi, human CATlas,
and human MPRA-Gosai. Native human Decima and zebrafish Danio use separate paths.
See the [gReLU registry and wrapper](../../../src/agenticcre/tools/grelu_tools.py),
[mammalian SDK tools](../../../src/agenticcre/sdk/tools/mammalian_tools.py), and
[existing installation evidence](../../validation/installation-2026-10-08/README.md).

Relative implementation cost is an engineering judgment. Alternate Danio files
need the least new adapter work. MPRA needs the least additional model-runtime
qualification because real inference receipts already exist. CATlas needs its
first such receipt. Borzoi and native human Decima also need explicit genomic
context contracts. No calendar or runtime estimate is justified by this audit.

## First addition: MPRA-Gosai

This artifact is the gReLU Enformer fine-tune on Gosai data. It is not the original
Malinois model. The official card specifies three cell-line log2FC outputs.
Do not generalize these outputs to arbitrary human cell types.
[Official model card](https://huggingface.co/Genentech/human-mpra-gosai-2024-model).

The existing receipts establish finite predictions, identical repeated predictions,
and a response to changed input. They do not establish biological accuracy,
optimization benefit, GPU support, or the current agent workflow. Inspect the
[Mac receipt](../../validation/installation-2026-10-08/macos-py311-mpra.json),
[Ubuntu receipt](../../validation/installation-2026-10-08/ubuntu-py312-mpra.json), and
[independent Linux receipt](../../validation/installation-2026-10-08/linux-py312-mpra.json).

To qualify this model:

1. Reproduce inference through the candidate wheel. Preserve both weight identities:
   MPRA revision `8c44633863ab457833767dfca08d5db330bf22cc` and Enformer initialization
   revision `eaadc28563b1532e3ac3e8fa52bad73f32dac2bf`. Use the SHA256 values in the receipts.
2. Verify the selected checkpoint's length and task metadata. The historical test
   used 200 bases; the current model card alone is not a universal length guarantee.
3. Run one short ISM design with an explicit target and background. Use a difference
   objective for the signed log2FC scores. A ratio of signed log2FC values needs a
   separately justified interpretation.
4. Check the mutation limit and editable positions. Recompute the initial and final
   scores through the ordinary prediction path. Check sequence, FASTA, and reports.
5. Retain assay controls and measured time/memory limits. State that predictions
   apply to these three assay cell lines, with no wet-lab efficacy guarantee.

The Enformer initialization file is a dependency. It does not provide standalone
Enformer support. No mammalian gradient optimizer is currently wired in this wrapper.

## Next addition: human CATlas

The official artifact predicts accessibility for 204 human cell-type outputs.
The official tutorial records a 200-base training window and hg38 metadata.
Upstream also demonstrates sequence design for microglial accessibility.
These facts support a qualification effort; they do not establish a tested
AgenticCRE workflow. [Model card](https://huggingface.co/Genentech/human-atac-catlas-model),
[input metadata tutorial](https://genentech.github.io/gReLU/tutorials/5_variant.html),
[design tutorial](https://genentech.github.io/gReLU/tutorials/4_design.html).

Pin the actual checkpoint and metadata. Run the existing inference acceptance
harness, then one bounded ISM run with accessible/inaccessible sequence controls.
Check exact task IDs, target/background selection, input policy, and final rescoring.
Use accessibility as the output name in every report.

No mouse CATlas artifact was found in the scoped official gReLU collection.
This is not a claim that no mouse accessibility model exists. Do not infer a mouse
capability from the human checkpoint. [Official collection](https://huggingface.co/collections/Genentech/grelu-model-zoo).

## Keep long-context models narrow

### Borzoi

The converted checkpoints use hg38 for human and mm10 for mouse. Outputs contain
RNA and chromatin assay tracks across genomic positions. The original source and
converted checkpoints have separate license statements.
[Checkpoint card](https://huggingface.co/Genentech/borzoi-model),
[original source](https://github.com/calico/borzoi),
[source license](https://github.com/calico/borzoi/blob/main/LICENSE).

The current AgenticCRE builder inserts the candidate into safe-harbor genomic
flanks. It does not insert a minimal promoter and reporter cargo. Thus this path
is contextual genomic prediction, not a simulated reporter construct. See the
[context builder](../../../src/agenticcre/construct/borzoi_context.py).

Before qualification, require the model-compatible assembly, exact assay tracks,
scored region, and editable interval. Explicit GRCm39 contexts are currently possible
for the mouse path, although the checkpoint uses mm10. Add a compatibility guard.
The generic objective sums output bins and can select mixed assays through broad
text matching. Replace that ambiguity with an explicit biological objective.

A long input and repeated mutation evaluation imply greater compute demand than
short-sequence scoring. This is an architectural inference, not a measured budget.
Measure memory and elapsed time before promising interactive optimization.

### Native human Decima

This path predicts an anchored native gene. A candidate substitutes for equal-length
sequence at a transcription-relative offset; it does not recreate the zebrafish
reporter assay. Preserve the gene mask, gene orientation, genome context, and task
metadata. Edited-minus-reference predictions help distinguish the effect of the
candidate from the anchor gene's baseline. See the
[native worker](../../../src/agenticcre/oracles/_decima_worker.py),
[checkpoint card](https://huggingface.co/Genentech/decima-model), and
[native data API](https://genentech.github.io/decima/api/decima.data.html).

Execute the existing [integration test](../../../tests/integration/test_mammalian_decima_smoke.py)
and retain the receipt. Add reference/alternate and both-strand context checks.
Pin the isolated environment, weights, metadata, and genome. The underlying loader
can accept revisions, but the public wrapper does not expose the pin. The manifest
also still describes a gReLU `rep0.ckpt`; the implemented native path uses
`rep0.safetensors`. Reconcile that record.

The HF checkpoint card declares MIT. The native software uses the Genentech
Non-Commercial Software License. Record and review these separate terms before
making distribution or usage claims. Do not label the whole dependency MIT.
[Source license](https://github.com/Genentech/decima/blob/main/LICENSE.txt).

## Additional Danio checkpoints

The [new public manifest](https://zenodo.org/records/23699899/files/MANIFEST.md?download=1)
lists 16 best-validation checkpoints: three pretrained initialization families with
four replicates each, plus four random-initialization seeds. Names that contain
`Human_Decima`, `Human_Borzoi`, or `Mouse_Borzoi` describe initialization sources.
All published fine-tunes are zebrafish models.

Qualify each file's hash, source parameters, task table, and forward pass. Use one
exact `*epoch*.ckpt` in a dedicated checkpoint directory, with a fresh process or
model instance. The selector takes the lexically first matching file; the SDK cache
checks locus changes, not checkpoint-directory changes. Do not promise hot switching
or ensembles. See the [loader](../../../src/agenticcre/tools/zebrafish_decima_tools.py)
and [SDK cache](../../../src/agenticcre/sdk/tools/decima_tools.py).

## Reuse the existing acceptance tools

[check_model_inference.py](../../../scripts/check_model_inference.py) already supports
all four gReLU model/species combinations. It verifies immutable revisions and
SHA256 values, isolates the offline cache, and checks finite, task-aligned,
repeatable, input-sensitive predictions. It also validates auxiliary checkpoints.
Use this harness for prediction qualification, then add the advertised optimization
operation and normal final rescoring.

Production gReLU loading still passes no immutable revision. Its extra pins gReLU
1.1.0, not the complete scientific environment. Carry the acceptance provenance into
the supported production setup. Current code uses the Hugging Face API correctly;
the upstream move from W&B is not an unresolved loader bug in this snapshot.
[Current upstream installation/API guidance](https://github.com/Genentech/gReLU).

Tests with simulated models establish adapter behavior. They cannot substitute for
weights, genome acquisition, task identities, biological controls, or real runtime
limits. Existing installation receipts explicitly exclude CUDA/MPS, Borzoi, CATlas,
native human Decima, and complete LLM-driven design.

## Defer new frameworks from V1

| Candidate | Reason to defer |
| --- | --- |
| Standalone Enformer | Public checkpoints exist, but this repository has an explicit unimplemented skill stub. A new adapter adds context, track, and aggregation contracts that overlap Borzoi. [Checkpoint card](https://huggingface.co/Genentech/enformer-model). |
| AlphaGenome | No AgenticCRE adapter or qualification evidence. Hosted APIs and local research weights require different environment, version, access, and terms checks. Current APIs do expose gradient endpoints; absence of gradients is not the reason to defer. [API limits](https://www.alphagenomedocs.com/faqs.html), [local research implementation and terms](https://github.com/google-deepmind/alphagenome_research). |
| CREsted DeepMouseBrain1 | A concrete mouse alternative: mm10, 500 bases, 23 brain outputs. It needs a new runtime adapter. Software is academic non-commercial; the model page does not separately establish checkpoint redistribution terms. [Model](https://crested.readthedocs.io/en/latest/models/Brain/deepmousebrain1.html), [license](https://crested.readthedocs.io/en/latest/license.html). |
| DNADiffusion | The repository has a [future integration proposal](../../research/dna-diffusion-integration.md), not an implemented runtime. A generator also needs a selection/evaluation workflow. |

Keep V1's core promise small: one qualified Danio workflow, then MPRA if its current
acceptance run passes. Publish broader model entries only with operation-specific
status, biological meaning, tested device, pinned assets, and known limits.
