# gReLU Reference

Internal reference for integrating [gReLU](https://genentech.github.io/gReLU/) into agenticCRE for human + mouse synthetic enhancer design.

- Upstream docs: https://genentech.github.io/gReLU/index.html
- GitHub: https://github.com/Genentech/gReLU
- Local checkout: `/hpc/projects/data.science/yangjoon.kim/github_repos/gReLU/`
- Paper: Lal, Eraslan, et al. *Nature Methods* (2025)
- Installed version in `gReLu` conda env: **1.1.0** (HuggingFace-based zoo; WandB is legacy)

---

## 1. What gReLU is

A Python library (PyTorch Lightning) for training, interpreting, and applying deep-learning models to DNA sequences. Ships with a HuggingFace-hosted model zoo, a uniform prediction API, and first-class sequence-design utilities (ISM, directed evolution, Ledidi).

For us, gReLU is the **model backbone layer** for human + mouse CRE design. agenticCRE provides the agent, orchestration, MCP tool surface, and reporting; gReLU provides the models and the ISM/gradient loops.

---

## 2. Model zoo — what we actually use

Discovery: `grelu.resources.list_models()`. Canonical loader: `grelu.resources.load_model(repo_id, filename, device)` → returns a `grelu.lightning.LightningModel`.

| repo_id (HuggingFace) | Filenames | Species | Predicts | Window | Notes |
|---|---|---|---|---|---|
| `Genentech/borzoi-model` | `human_rep0..3.ckpt`, `mouse_rep0..3.ckpt` (also `*_state_dict_rep*.h5`) | human (hg38) 7,611 tracks; mouse (mm10) 2,608 tracks | RNA-seq, ATAC, CAGE, ChIP, DNase @ 32bp bins | **524,288 bp** | 186M params; H100/H200 recommended |
| `Genentech/human-mpra-gosai-2024-model` | `model.ckpt` | human | K562, HepG2, SKNSH log2FC | 200bp in ~15kb ctx | Replaces CODA/Malinois in agenticCRE |
| `Genentech/human-atac-catlas-model` | `model.ckpt` | human | binary accessibility, **204 cell types** | — | 72M params, AUROC 0.905 |
| `Genentech/enformer-model` | `human.ckpt`, `mouse.ckpt` | human 5,313 tracks; mouse 1,643 tracks | DNase/ATAC/ChIP/CAGE @ 128bp bins | 196,608 bp | Backup for Borzoi |
| `Genentech/decima-model` | `rep0..3.ckpt` + `.safetensors` | **human only** (8,856 RNA pseudobulk tracks) | — | ~524kb | ⚠️ **Not wired**: decima PyPI pkg pins gReLU ≤1.0.10 which breaks HF zoo — deferred. |
| `Genentech/human-chromhmm-fullstack-model` | `model.ckpt` | human | chromatin state classification | — | Not wired |
| `Genentech/GM12878_dnase-model` | `model.ckpt` | human | DNase in GM12878 | — | Not wired |

**Key constraint**: **no mouse MPRA / ATAC-CATlas / Decima exists**. For mouse, **Borzoi-mouse is the only viable path** in this repo.

The rows marked "Not wired" need no code change. Add a `repo_id` and a `filename` to `configs/custom_models.yaml` and the name reaches every tool. A local `.ckpt` and an adapted PyTorch module register the same way; see [custom models](custom-models.md).

Load snippet:
```python
import grelu.resources
model = grelu.resources.load_model(
    repo_id="Genentech/borzoi-model",
    filename="human_rep0.ckpt",
    device=0,  # GPU index, or "cpu"
)
```

**Do not** use `load_model(project=..., model_name=...)` — that's the pre-v1.1.0 WandB API. Still accepted by the current `load_model` signature but will fail against the HF collection.

---

## 3. Prediction API

Tutorial: https://genentech.github.io/gReLU/tutorials/1_inference.html

### Tasks metadata (celltype → index)

`model.data_params["tasks"]` is the authoritative map from track index → celltype / assay metadata. Always access via pandas:

```python
import pandas as pd
tasks = pd.DataFrame(model.data_params["tasks"])
seq_len = model.data_params["train"]["seq_len"]  # 524288 for Borzoi, 200 for MPRA

# Example: find all RNA-seq tracks for hepatocyte (human Borzoi)
hep_idx = tasks[
    (tasks["assay"] == "RNA") &
    tasks["sample"].str.contains("hepato", case=False, na=False)
].index.tolist()
```

Column names (`assay`, `sample`, `description`, etc.) vary per model — always inspect `tasks.columns` first for an unfamiliar model.

### Single / small batch

```python
preds = model.predict_on_seqs(
    seqs,          # list[str] or str
    device=0,
)
# shape: (B, Tasks, Length) — numpy array
```

### Larger batches (intervals, bigWig, etc.)

Use the `grelu.data.dataset` classes (`SeqDataset`, `DFSeqDataset`, `LabeledSeqDataset`, `BigWigSeqDataset`, `AnnDataSeqDataset`) plus `model.predict_on_dataset`:

```python
from grelu.data.dataset import SeqDataset
ds = SeqDataset(list_of_seqs)
preds = model.predict_on_dataset(dataset=ds, devices=[0], num_workers=4, batch_size=8)
```

`genome=...` can be passed to dataset classes to auto-fetch sequences from `(chrom, start, end)` intervals via genomepy.

---

## 4. Design API

Tutorial: https://genentech.github.io/gReLU/tutorials/4_design.html
API: https://genentech.github.io/gReLU/autoapi/grelu/design/index.html

### `grelu.design.evolve` — greedy directed evolution (ISM)

```python
import grelu.design

out_df = grelu.design.evolve(
    seqs=[seed_sequence],                  # list[str] or DataFrame
    model=model,
    method="ism",                          # or "pattern" (motif insertion)
    prediction_transform=objective,        # see §5 — REQUIRED for optimization
    seq_transform=None,                    # optional sequence-space penalty
    max_iter=100,
    positions=[start_idx, end_idx],        # restrict ISM to element window (0-indexed)
    devices=0,
    num_workers=4,
    batch_size=64,
    genome="hg38",                         # only used if seqs is a DataFrame of intervals
    for_each=True,                         # evolve each input seed independently
    return_seqs="all",                     # "all" | "best" | "none"
    return_preds=True,                     # include per-iter predictions
    verbose=True,
)
```

Output: `pd.DataFrame` with columns: `iter, seq, prediction_score, total_score, position, allele` (`total_score = prediction_score + seq_transform_score`).

**No `seed` kwarg**: set `torch.manual_seed(...)` globally before the call for reproducibility. Same policy we use for the Decima ISM.

### `grelu.design.ledidi` — gradient-based design

Wraps the `ledidi` package (Schreiber 2020). Useful as a CODA-FastSeqProp analogue.

```python
best = grelu.design.ledidi(
    seq=seed_sequence,
    model=model,
    prediction_transform=objective,
    max_iter=20000,
    positions=None,                        # if None, all positions are mutable
    devices=0,
    lr=0.01,                               # passed via **kwargs
    l=0.01,                                # L1 regularization strength
)
```

### `grelu.interpret.score.ISM_predict` — exhaustive ISM scoring (not optimization)

Returns per-position-per-base scores across an input window. Good for attribution / motif analysis; **not** what we call from `grelu_optimize` (that's `evolve`).

```python
from grelu.interpret.score import ISM_predict

ism_df = ISM_predict(
    seqs=[seq],
    model=model,
    prediction_transform=objective,
    start_pos=0,
    end_pos=200,                           # restrict to 200bp window
    compare_func="log2FC",                 # or "subtract", "divide", callable
    batch_size=64,
    return_df=True,
)
```

---

## 5. Objective construction — `Specificity` transform

Module: `grelu.transforms.prediction_transforms`
API: https://genentech.github.io/gReLU/autoapi/grelu/transforms/prediction_transforms/index.html

### Native-output difference (default)

`objective="difference"` computes `T - B`, where predictions are summed over
length bins, `T` is the mean target-track signal, and `B` is the maximum
individual off-target-track signal. This is the same mathematical objective
previously called `log_gap`; the new name makes the native output scale explicit.

```python
from grelu.transforms.prediction_transforms import Specificity

objective = Specificity(
    on_tasks=[0], off_tasks=[1, 2],
    on_aggfunc="mean", off_aggfunc="max",
    compare_func="subtract", length_aggfunc="sum", model=model,
)
```

MPRA-Gosai predicts signed log2 fold changes. Their difference is meaningful on
that native scale; taking another logarithm is invalid for negative or zero
values. Borzoi and CATlas likewise retain their model's native output scale.
Scores are not directly comparable between model families or assay track families.

Existing `objective="log_gap"` calls still compute the same difference. They emit
a deprecation warning and return `objective="difference"`,
`objective_requested="log_gap"`, and `objective_warning`. New calls should use
`difference`. Both result JSON and trajectory CSV record the requested/resolved
objective, formula, and native prediction scale. No sequence-ranking policy was
changed by this migration. In particular, `(T,B)=(10,8)` beats `(2,0.5)` under
difference (2 versus 1.5), whereas a logarithmic ratio would reverse that ranking.

`objective="fold_change"` retains native-scale `T / B` division. For signed MPRA
log2FC outputs this is **not** a biological expression fold change; a zero
denominator is undefined. Prefer `difference` for these outputs. Neither mode
adds a pseudocount or takes another logarithm. Zebrafish Decima's separate
`log_gap = log(T+epsilon) - log(B+epsilon)` is unchanged.

### Choosing the aggregation

`GReLUTools.optimize_sequence` accepts `on_aggfunc` and `off_aggfunc`
(`sum`, `mean`, `max`, `min`), default `mean` / `max`. Both are echoed in the
result dict and in every row of the trajectory CSV. They decide what ISM
optimises, so pick them per call:

- `on_aggfunc="mean"` is a soft AND over the target set. For a target set of
  distinct cell types, for example `["V Cardiomyocyte", "A Cardiomyocyte"]` on
  the 204-cell-type CATlas model, it asks that **both** rise.
- `on_aggfunc="max"` is an OR: one target track rising is enough. That suits a
  `+`/`-` strand pair of one Borzoi experiment and not two distinct cell types.
- `off_aggfunc="max"` scores against the single worst off-target. `"mean"`
  scores against the panel average and tolerates one bad off-target.

The trajectory CSV keeps the column names `target_mean` / `background_mean`
for `cli/ism_viewer.py`, but their values are whatever the two aggfuncs
produced. Read the `on_aggfunc` / `off_aggfunc` columns before comparing two
CSVs. A gReLU trajectory CSV without those columns was written with the old
hardcoded `mean` / `max`.

`grelu_optimize` does not forward these arguments yet.

### Simple aggregation (no specificity)

```python
from grelu.transforms.prediction_transforms import Aggregate

objective = Aggregate(
    tasks=["hepatocyte_RNA_rep1"],
    task_aggfunc=torch.mean,
    length_aggfunc=torch.sum,
    model=model,
)
```

### Sequence-space penalties

`grelu.transforms.seq_transforms.PatternScore(patterns, weights)` penalizes given k-mers (GC control, restriction-site avoidance).

---

## 6. Motif & evaluation utilities

Tutorial: https://genentech.github.io/gReLU/tutorials/7_simulations.html

| API | Purpose |
|---|---|
| `grelu.interpret.motifs.compare_motifs(ref, alt, motifs="hocomoco_v13", pthresh=1e-4, rc=True)` | Motifs gained / lost between designed vs reference |
| `grelu.io.motifs.read_meme_file("hocomoco_v12" | "v13" | "consensus", names=[...])` | Load MEME-format motifs |
| `grelu.interpret.simulate.marginalize_patterns(...)` | Motif effect in shuffled background |
| `grelu.interpret.simulate.marginalize_pattern_spacing(fixed, moving, stride, ...)` | Motif–motif spacing effects |
| `grelu.interpret.simulate.shuffle_tiles(tile_len, stride, protect_center, n_shuffles, ...)` | Tile-shuffle enhancer discovery |
| `grelu.interpret.modisco` | tf-modisco integration |
| `grelu.interpret.score.get_attributions(model, seqs, prediction_transform, method="deepshap" | "saliency" | "inputxgradient" | "integratedgradients", hypothetical=True)` | Attribution scores (tf-modisco-compatible with `hypothetical=True`) |
| `grelu.interpret.score.get_attention_scores(model, seqs, block_idx=...)` | Attention head visualization |

---

## 7. Data I/O

Module: `grelu.io` — submodules `bed`, `bigwig`, `fasta`, `genome`, `motifs`.

| API | Purpose |
|---|---|
| `grelu.io.genome.get_genome("hg38")` | Load / download genome via genomepy |
| `genome.get_seq(chrom, start, end, rc=False)` | Fetch reference sequence |
| `grelu.io.genome.read_sizes("hg38")` | Chromosome size DataFrame |
| `grelu.io.genome.CustomGenome` | Wrap a local FASTA (needs `.fai`) |
| `grelu.variant.variant_to_seqs(seq_len, genome, chrom, pos, ref, alt)` | Ref/alt sequences around a variant |
| Variant batching | `grelu.variant.VariantDataset` |

**Genomepy cache rule** (project convention, see `CLAUDE.md`): use per-run cache dirs, never `rm -rf` a shared cache:
```bash
export GENOMEPY_CACHE_DIR="$TMPDIR/genomepy_${SLURM_JOB_ID:-$$}"
```

---

## 8. HPC gotchas

### `LD_LIBRARY_PATH` / libstdc++ conflict

On RHEL8 HPC, the shell inherits R 4.3's libstdc++ in `LD_LIBRARY_PATH`, which is older than what scipy/pandas need. Result: `ImportError: .../libstdc++.so.6: version 'GLIBCXX_3.4.30' not found`.

**Fix** (apply in every SLURM script / Bash invocation):
```bash
conda activate gReLu
export LD_LIBRARY_PATH="${CONDA_PREFIX}/lib:/usr/lib/jvm/jre/lib/amd64/server:/usr/lib/jvm/jre/amd64"
```

Do NOT `module load data.science` — it also prepends R libs.

### Do NOT `pip install decima` in the gReLu env

The PyPI `decima` package v0.6.2 hard-pins `gReLU<=1.0.10`. Installing it downgrades gReLU to the WandB-era API (no `list_models()`, no HF `load_model(repo_id=...)`). Use a **separate conda env** for Decima-human if needed.

### Borzoi memory / ISM cost

- Borzoi at 524kb needs small batch size (`batch_size=8` or lower) on H100/H200.
- `grelu.design.evolve(method="ism")` on full 524kb ≈ 1.5M forward passes — infeasible. Restrict via `positions=[start, end]` to the 200bp designed window (3 × 200 = 600 passes per iter, tractable).
- `grelu.interpret.score.ISM_predict` has the same issue — always pass `start_pos` / `end_pos`.

### Seeding

Neither `evolve` nor `ledidi` accepts a `seed` kwarg. Set `torch.manual_seed(seed)` globally before calling.

### Reverse complement

`rc=True` is common in `predict_variant_effects` and dataset classes. Pick one policy (we're using `rc=False` for consistency with Decima) and document it. `Specificity` scores differ subtly between `rc=True`/`False`.

### flash-attn

Borzoi benefits from flash-attn. To install:
```bash
conda install -c conda-forge cudatoolkit-dev
pip install torch ninja && pip install flash-attn --no-build-isolation
```
Optional — slower without but still functional.

---

## 9. Drill-down URLs

- **Docs root**: https://genentech.github.io/gReLU/index.html
- **Tutorials**: https://genentech.github.io/gReLU/tutorials/
  - Inference (1): .../1_inference.html
  - Design (4): .../4_design.html
  - Variant (5): .../5_variant.html
  - Model zoo (6): .../6_model_zoo.html
  - Simulations (7): .../7_simulations.html
- **API reference**: https://genentech.github.io/gReLU/autoapi/index.html
  - `grelu.resources`: .../autoapi/grelu/resources/index.html
  - `grelu.design`: .../autoapi/grelu/design/index.html
  - `grelu.interpret.score`: .../autoapi/grelu/interpret/score/index.html
  - `grelu.transforms.prediction_transforms`: .../autoapi/grelu/transforms/prediction_transforms/index.html
  - `grelu.data.dataset`: .../autoapi/grelu/data/dataset/index.html
  - `grelu.io.genome`: .../autoapi/grelu/io/genome/index.html
- **HuggingFace collection**: https://huggingface.co/Genentech


## AgenticCRE execution devices and iteration counts

`grelu_predict`, `grelu_list_celltypes`, `grelu_optimize`, and their mammalian
wrappers accept `device="cpu"`, `"cuda"`, `"cuda:N"`, or a non-negative GPU
index. Omitted gReLU devices select GPU 0 if CUDA is available on the execution
host, otherwise CPU. An explicit CPU request is retained through scheduler
routing. Cached models are separate for each device. Human Decima continues to
default to CPU. CPU selection is supported; large-context models can still
require substantial RAM and runtime.

Optimization results report `num_iterations` as the executed mutation rounds,
excluding the seed evaluation at round 0. `max_iterations` is the effective
budget after the configured cap, while `requested_max_iterations` records the
budget received by the low-level optimizer. Early stopping can make the
executed count smaller than either budget.

Human Decima resolves the `human_grch38_fasta` artifact staged by `fetch-data`
after explicit hg38 environment/configuration overrides. Missing configured
files raise an error. When a `.fai` index is present, chromosome 1 must use UCSC
naming and its GRCh38 length; this catches common assembly/naming mismatches.
An unindexed custom FASTA is trusted as configured hg38, so its assembly must
be verified by the caller. Selecting every Decima head retains predictions;
background statistics and the gap are null with `comparison_available=false`.
