#!/usr/bin/env bash
# Create the isolated `crested` environment used by the CREsted (DeepZebraFish)
# chromatin-accessibility oracle. OPTIONAL / PHASE 2 / ISOLATED — this env is
# separate from the default AgenticCRE `gReLu` env so Keras 3 / TensorFlow /
# CREsted dependency pins cannot perturb the zebrafish MVP environment.
#
# CREsted is gated off by default; nothing here runs unless you also set
# AGENTICCRE_ENABLE_CRESTED=1 (see scripts/crested/README.md).

set -euo pipefail

ENV_NAME="${ENV_NAME:-crested}"
PYTHON_VERSION="${PYTHON_VERSION:-3.11}"   # CREsted requires Python 3.11+
KERAS_BACKEND_DEFAULT="${KERAS_BACKEND:-torch}"  # torch backend for CUDA consistency

if command -v module >/dev/null 2>&1; then
  module load anaconda || true
  module load data.science || true
fi

if ! command -v conda >/dev/null 2>&1; then
  echo "ERROR: conda not found. Load anaconda first." >&2
  exit 1
fi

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

# PyTorch backend first (CREsted docs: install a DL backend before crested).
# Keep this env fully separate from gReLu.
python -m pip install "torch>=2.0"
export KERAS_BACKEND="${KERAS_BACKEND_DEFAULT}"
python -m pip install "keras>=3.0"

# CREsted with the motif extra (tfmodisco-lite + TOMTOM for contribution-score
# analysis). Pin nothing else; let crested resolve its own deps.
python -m pip install "crested[motif]"

# gReLU env gotcha (see memory: feedback_grelu_env) — prepend the env's lib dir
# so libstdc++ from the conda env wins over the system one under SLURM.
echo ""
echo "Done. Before using CREsted in a shell or SLURM script:"
echo "  conda activate ${ENV_NAME}"
echo "  export KERAS_BACKEND=${KERAS_BACKEND_DEFAULT}"
echo "  export LD_LIBRARY_PATH=\"\${CONDA_PREFIX}/lib:\${LD_LIBRARY_PATH:-}\""
echo "  export AGENTICCRE_ENABLE_CRESTED=1   # only if exercising the MCP server"
echo ""
echo "Install the AgenticCRE checkout into this env if running scripts/crested/*:"
echo "  pip install -e /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-crested --no-deps"
