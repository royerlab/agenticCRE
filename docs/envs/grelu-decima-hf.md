# `gReLu-decima-hf` environment

Phase 5 of the mammalian track keeps human Decima support isolated from the
zebrafish MVP environment.

## Why this environment exists

The default project env, `gReLu`, is intentionally stable for the zebrafish MVP
and pins older gReLU behavior. Human Decima is loaded from the HuggingFace/gReLU
model zoo (`Genentech/decima-model`) and needs a newer, unpinned gReLU stack plus
`huggingface_hub>=0.23`. Changing the default env would risk zebrafish handoff
work, so Decima-HF runs use a separate env:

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

The script installs the checkout with `pip install -e . --no-deps` so it does not
pull the project dependency pins into the Decima-HF env.

## Loader defaults

```python
from agenticcre.oracles import MammalianDecimaLoader

loader = MammalianDecimaLoader(
    organism="human",
    checkpoint="Genentech/decima-model",
    filename="rep0.ckpt",
    device="cpu",  # or 0 / "cuda" on a GPU node
)
model = loader.load()
```

Shortcut for another replicate:

```python
loader = MammalianDecimaLoader(checkpoint="Genentech/decima-model::rep1.ckpt")
```

Mouse Decima is out of scope for v1; use gReLU Borzoi for mouse.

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

Expected: `Genentech/decima-model rep0.ckpt` and a gReLU/Lightning model class.

## Integration-test policy

Unit tests mock `grelu.resources.load_model` and do not require network/GPU.
A real Decima load should be a manual/full integration smoke until the
`gReLu-decima-hf` env is validated on the cluster.
