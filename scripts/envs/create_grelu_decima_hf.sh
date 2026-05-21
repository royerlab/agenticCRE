#!/usr/bin/env bash
# Create the isolated gReLu-decima-hf environment used by the mammalian Decima
# HuggingFace oracle. This script is documented for manual use and is not
# invoked by CI.

set -euo pipefail

ENV_NAME="${ENV_NAME:-gReLu-decima-hf}"
PYTHON_VERSION="${PYTHON_VERSION:-3.10}"

if command -v module >/dev/null 2>&1; then
  module load anaconda || true
  module load data.science || true
fi

if ! command -v conda >/dev/null 2>&1; then
  echo "ERROR: conda not found. Load anaconda first." >&2
  exit 1
fi

# Make `conda activate` available in non-interactive shells.
CONDA_BASE="$(conda info --base)"
# shellcheck disable=SC1091
source "${CONDA_BASE}/etc/profile.d/conda.sh"

if conda env list | awk '{print $1}' | grep -qx "${ENV_NAME}"; then
  echo "Environment ${ENV_NAME} already exists; skipping conda create."
else
  conda create -y -n "${ENV_NAME}" "python=${PYTHON_VERSION}" pip
fi

conda activate "${ENV_NAME}"
python -m pip install --upgrade pip setuptools wheel

# Native Decima HF loading follows the model-card recipe:
#   from decima.model.lightning import LightningModel
#   from huggingface_hub import hf_hub_download
# Keep this separate from the default AgenticCRE gReLu env so any Decima/gReLU
# dependency pins cannot perturb the zebrafish MVP environment.
python -m pip install \
  "decima" \
  "huggingface_hub>=0.23" \
  "torch>=2.0" \
  "pytorch-lightning>=2.0" \
  "safetensors" \
  "numpy" \
  "pandas" \
  "scipy" \
  "h5py" \
  "biopython" \
  "requests" \
  "pyyaml"

# Optional: gReLU is useful for browsing/loading other models in the Genentech
# model zoo, but the Decima loader itself uses the native `decima` package.
if [[ "${INSTALL_GRELU_MODEL_ZOO:-0}" == "1" ]]; then
  python -m pip install "grelu"
fi

# Install the current AgenticCRE checkout without pulling/changing dependency
# pins from pyproject.toml. Run this script from the repo root.
if [[ -f "pyproject.toml" && -d "src/agenticcre" ]]; then
  python -m pip install -e . --no-deps
else
  echo "NOTE: not in an AgenticCRE repo root; skipping editable install." >&2
fi

cat <<EOF

Created/updated ${ENV_NAME}.

Activate with:
  module load anaconda
  module load data.science
  conda activate ${ENV_NAME}
  export LD_LIBRARY_PATH=\"\${CONDA_PREFIX}/lib:/usr/lib/jvm/jre/lib/amd64/server:/usr/lib/jvm/jre/amd64:\${LD_LIBRARY_PATH:-}\"

Smoke test:
  PYTHONPATH=src python - <<'PY'
  from agenticcre.oracles import MammalianDecimaLoader
  loader = MammalianDecimaLoader(device='cpu')
  print(loader.repo_id, loader.checkpoint_filename)
  model = loader.load()
  print(type(model))
  PY
EOF
