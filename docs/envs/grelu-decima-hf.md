# `gReLu-decima-hf` environment

This environment isolates mammalian Decima checkpoint loading from the default
AgenticCRE `gReLu` env used by the zebrafish MVP.

## Why this environment exists

The default project env, `gReLu`, intentionally avoids installing the native
`decima` package because Decima/gReLU dependency pins can perturb the zebrafish
MVP stack. Mammalian Decima checkpoints from HuggingFace are loaded with the
model-card recipe from [`Genentech/decima-model`](https://huggingface.co/Genentech/decima-model):

```python
from decima.model.lightning import LightningModel
from huggingface_hub import hf_hub_download

ckpt_path = hf_hub_download(
    repo_id="Genentech/decima-model",
    filename="rep0.safetensors",  # .ckpt fails under torch>=2.6
)
model = LightningModel.load_from_checkpoint(ckpt_path)
model.eval()
```

For safetensor files, use:

```python
model = LightningModel.load_safetensor(path)
```

Activation:

```bash
module load anaconda
module load data.science
conda activate gReLu-decima-hf
export LD_LIBRARY_PATH="${CONDA_PREFIX}/lib:/usr/lib/jvm/jre/lib/amd64/server:/usr/lib/jvm/jre/amd64:${LD_LIBRARY_PATH:-}"
```

The `LD_LIBRARY_PATH` line matters on the HPC because the R module can otherwise
place an older `libstdc++.so.6` ahead of the conda env and break SciPy/PyTorch
imports.

## Create/update the environment

From the mammalian worktree root:

```bash
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-mammalian
bash scripts/envs/create_grelu_decima_hf.sh
```

Useful overrides:

```bash
ENV_NAME=gReLu-decima-hf PYTHON_VERSION=3.10 bash scripts/envs/create_grelu_decima_hf.sh
```

Optional gReLU model-zoo install for broader model browsing/loading:

```bash
INSTALL_GRELU_MODEL_ZOO=1 bash scripts/envs/create_grelu_decima_hf.sh
```

The script installs the checkout with `pip install -e . --no-deps` so it does not
pull project dependency pins into the Decima-HF env.

## Loader defaults

```python
from agenticcre.oracles import MammalianDecimaLoader

loader = MammalianDecimaLoader(
    organism="human",
    checkpoint="Genentech/decima-model",
    filename="rep0.safetensors",  # .ckpt fails under torch>=2.6
    device="cpu",  # or 0 / "cuda:0" on a GPU node
)
model = loader.load()
```

Shortcut for another replicate/file:

```python
loader = MammalianDecimaLoader(checkpoint="Genentech/decima-model::rep1.ckpt")
loader = MammalianDecimaLoader(filename="rep0.safetensors")
```

Mouse Decima checkpoints are mentioned in the broader Genentech gReLU model-zoo
collection, but the default `Genentech/decima-model` loader path is currently
validated only for human. Use gReLU Borzoi for mouse until the exact mouse
Decima repo/filename and task metadata are validated.

## Smoke tests

### Env guard should fail in the default env

```bash
module load anaconda
module load data.science
conda activate gReLu
PYTHONPATH=src python - <<'PY'
from agenticcre.oracles import MammalianDecimaLoader, DecimaEnvUnavailable
try:
    MammalianDecimaLoader().load()
except DecimaEnvUnavailable as exc:
    print(exc)
PY
```

Expected: message tells you to activate `gReLu-decima-hf`.

### Loader should import and load in `gReLu-decima-hf`

Run on a node with outbound HuggingFace access; for GPU testing, request a GPU
node first.

```bash
module load anaconda
module load data.science
conda activate gReLu-decima-hf
export LD_LIBRARY_PATH="${CONDA_PREFIX}/lib:/usr/lib/jvm/jre/lib/amd64/server:/usr/lib/jvm/jre/amd64:${LD_LIBRARY_PATH:-}"
PYTHONPATH=src python - <<'PY'
from agenticcre.oracles import MammalianDecimaLoader
loader = MammalianDecimaLoader(device="cpu")
print(loader.repo_id, loader.checkpoint_filename)
model = loader.load()
print(type(model))
PY
```

Expected: `Genentech/decima-model rep0.safetensors` and a Decima Lightning model class.
(`rep0.ckpt` raises `UnpicklingError` under torch >= 2.6; the loader defaults to safetensors.)

## Integration-test policy

Unit tests mock `huggingface_hub.hf_hub_download` and
`decima.model.lightning.LightningModel`; they do not require network/GPU. A real
Decima load should remain a manual/`TEST_MODE=full` smoke until the
`gReLu-decima-hf` env is validated on the cluster.

## Future model-zoo work

The [Genentech gReLU model-zoo collection](https://huggingface.co/collections/Genentech/grelu-model-zoo)
should eventually become a discoverable resource for the agent when selecting
among mammalian models. For this patch, only the native Decima loader path is
changed.
