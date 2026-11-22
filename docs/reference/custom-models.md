# Custom model checkpoints

`agenticcre.tools.grelu_tools.MODEL_REGISTRY` holds four built-in gReLU
checkpoints: Borzoi human, Borzoi mouse, ATAC-CATlas human and MPRA-Gosai human.
Register any other checkpoint through `agenticcre.tools.custom_models`. The
built-in four are read first and a custom entry may not shadow them.

This covers the gReLU path only. Zebrafish DanioDecima and human Decima have
their own loaders and are unaffected.

## Where entries come from

The registry reads one YAML file, once per process, on the first model lookup
that the built-in registry does not answer:

1. The file named by `AGENTICCRE_CUSTOM_MODELS`, when that variable is set. The
   file must exist, otherwise the lookup raises `FileNotFoundError`.
2. Otherwise `configs/custom_models.yaml` in the source checkout.

That file is not bundled into the wheel, because it names local checkpoints and
local Python callables. An installed wheel reaches a custom model through
`AGENTICCRE_CUSTOM_MODELS` or through `register_custom_model` in Python.

A SLURM job inherits `AGENTICCRE_CUSTOM_MODELS` from the submitting shell,
because `sbatch` exports the environment by default. Export it before you
submit.

## Fields

| Field | Required | Meaning |
|---|---|---|
| `name` | yes | the model name callers pass |
| `organism` | yes | the organism name callers pass |
| `source` | yes | `huggingface`, `checkpoint` or `factory` |
| `description` | no | free text, returned by `list_models` |
| `genome` | no | assembly label such as `hg38`. Metadata only |
| `seq_len` | see below | input length in bp |
| `needs_insertion_site` | no | `true` for a whole-locus model such as Borzoi. The tools then reject any input that is not exactly `seq_len` long |

Omit `seq_len` to read it from the checkpoint's
`data_params['train']['seq_len']`. The `factory` source requires it.

## source: huggingface

Another gReLU model-zoo repository. `grelu.resources.load_model` downloads
`filename` from `repo_id`. This needs no code change at all.

```yaml
models:
  - name: enformer
    organism: human
    source: huggingface
    repo_id: Genentech/enformer-model
    filename: human.ckpt
    genome: hg38
    seq_len: 196608
    needs_insertion_site: true
```

`filename` is the file inside the repository, and it is not always `model.ckpt`: the Enformer
repository ships `human.ckpt` and `mouse.ckpt`. The table in
[grelu-doc.md](grelu-doc.md) lists the filenames of the repositories this project has surveyed.

gReLU 1.1.0's `load_model` takes no revision argument, so the download follows
the repository's default branch. Pin a checkpoint by downloading it once and
registering it as a `checkpoint` entry.

## source: checkpoint

A local `.ckpt` that `LightningModel.load_from_checkpoint` can open. gReLU
writes the task table into the checkpoint under `data_params`, so the cell-type
names travel with the file. A relative `path` resolves against the directory
holding the YAML file.

```yaml
models:
  - name: lab-mpra
    organism: human
    source: checkpoint
    path: /hpc/projects/.../lab_mpra_rep0.ckpt
    genome: hg38
    seq_len: 200
```

## source: factory

A callable `module.path:callable` that takes no arguments. It returns either a
`LightningModel` or a plain `torch.nn.Module`.

A plain module is adapted the way the gReLU documentation describes for external
PyTorch models. The last `nn.Linear` child becomes the head, the children before
it the embedding, and a single trailing child the activation. gReLU takes inputs
of shape `(N, 4, seq_len)` and returns `(N, n_tasks, output_len)`, so a model
that returns `(N, n_tasks)` gets a trailing axis. The loader runs one forward
pass of length `seq_len` to decide whether that axis is needed, which is why
`seq_len` is required here.

`tasks` names the outputs, one row per task, each with a `name` key. Use
`tasks_csv` for a table on disk with a `name` column.

```yaml
models:
  - name: lab-cnn
    organism: human
    source: factory
    factory: mylab.models:build_enhancer_cnn
    seq_len: 200
    genome: hg38
    tasks:
      - name: K562
        assay: MPRA
      - name: HepG2
        assay: MPRA
```

Split the model yourself when it is not a flat `nn.Sequential`:

```python
from agenticcre.tools.custom_models import adapt_torch_module

model = adapt_torch_module(
    embedding=trunk, head=final_linear, activation=torch.nn.Softplus(),
    tasks=[{"name": "K562"}, {"name": "HepG2"}], seq_len=200,
)
```

## Registering from Python

```python
from agenticcre.tools.custom_models import register_custom_model

register_custom_model(
    "lab-mpra", "human", "checkpoint",
    path="/hpc/projects/.../lab_mpra_rep0.ckpt", genome="hg38",
)
```

`register_custom_model` raises when the key names a built-in model, and when it
duplicates a registered custom model without `overwrite=True`.

## Using a registered model

The name reaches every layer:

```python
grelu_predict(sequence=seq, model="lab-mpra", organism="human")
grelu_optimize(target_celltype="K562", model="lab-mpra", organism="human")
grelu_list_celltypes(model="lab-mpra", organism="human")
```

The model-agnostic dispatchers take the same name with a `grelu-` prefix:

```python
predict_activity(sequence=seq, model="grelu-lab-mpra")
optimize_sequence(target_celltype="K562", model="grelu-lab-mpra")
list_celltypes(model="grelu-lab-mpra")
```

Any name carrying that prefix routes to gReLU, so the dispatchers need no edit
when a model is added. `GReLUTools` rejects a name neither registry holds.

The `list_models` MCP tool returns every registered pair, with its source, input
length and dispatcher name. It loads no weights. The ai-ml-scientist agent holds
that tool, because its prompt names the four built-in checkpoints and cannot
name a checkpoint the user registers.

## Two models in one process

Each `GReLUTools` instance holds its own loaded model, and
`get_grelu_tools_instance` caches one instance per `(model, organism, device)`
triple. Two custom models therefore coexist in one process, each with its own
task table. This is tested in
`tests/unit/test_custom_models.py::test_two_custom_models_load_in_one_process`.

The zebrafish oracle singleton behaves differently: it ignores `checkpoint_dir`,
so asking it for a second checkpoint returns the first. That limit is on the
Decima path and does not apply here.

## What the model argument no longer validates

The `model` and `organism` fields of the gReLU tool schemas were enumerations of
the built-in values. They are now free strings with a description, because an
enumeration of four names can never hold a checkpoint the user registers.
`GReLUTools` still rejects an unknown pair, and its error lists every registered
pair, so a wrong name fails at the call rather than at the schema.
