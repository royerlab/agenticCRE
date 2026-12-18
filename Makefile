# ===========================================================================
# AgenticCRE — developer & environment Makefile
#
#   make help     →  list every target (default)
#   make doctor   →  detect conda or venv/uv and check the environment
#
# The conda targets support three named environments:
#
#   ENV name          where        what it covers
#   ---------------   ----------   --------------------------------------------
#   gReLu             HPC (GPU)    zebrafish Decima + gReLU human/mouse
#                                  (Borzoi / ATAC-CATlas / MPRA-Gosai), agent
#                                  orchestration, SLURM-routed optimization
#   agenticcre-local  laptop/CPU   agent orchestration + Census discovery +
#                                  motif analysis + dry-runs + tests
#                                  (NO GPU forward passes / no SLURM)
#   gReLu-decima-hf   HPC (GPU)    isolated env for the mammalian (human) HF
#                                  Decima checkpoint loader only
#
# IMPORTANT — Makefiles cannot `conda activate` / `source` into your shell.
# Each recipe line is a throwaway subshell. Env-bound targets run via
# `conda run -n <env>` ONLY when that env exists; otherwise (CI, or an already-
# activated shell) they run with the tools already on your PATH. For diagnostics,
# doctor can also probe a local .venv before activation. The `activate` target
# only PRINTS the command for you to source yourself.
# ===========================================================================

PACKAGE_NAME   := agenticcre

# --- environment selection (override on the CLI, e.g. `make test ENV=gReLu`) -
LAPTOP_ENV     ?= agenticcre-local
DECIMA_HF_ENV  ?= gReLu-decima-hf
PYVER          ?= 3.10

# --- detect HPC (module system / SLURM) vs laptop to pick a sane default ENV -
HPC := $(shell { [ -n "$$MODULESHOME" ] || command -v sbatch >/dev/null 2>&1 ; } && echo 1)
GPU := $(shell command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi -L >/dev/null 2>&1 && echo 1)

ifeq ($(HPC),1)
ENV ?= gReLu
else
ENV ?= $(LAPTOP_ENV)
endif

# Run env-bound recipes inside ENV via `conda run` — but ONLY when that conda
# env actually exists. In CI (and in any already-activated shell) the tools are
# on PATH after `pip install -e .[dev]`, so CONDA_RUN resolves to EMPTY and
# commands run directly. This is what keeps `make lint` / `make test` working in
# CI, which has no `agenticcre-local` conda env.
CONDA_RUN := $(shell command -v conda >/dev/null 2>&1 && conda env list 2>/dev/null | awk '{print $$1}' | grep -qx "$(ENV)" && echo "conda run --no-capture-output -n $(ENV)")

# Prefer the same named env as the other targets, even inside an active venv.
DOCTOR_VENV := $(if $(VIRTUAL_ENV),$(VIRTUAL_ENV),$(if $(wildcard .venv/.),$(CURDIR)/.venv))
ifneq ($(CONDA_RUN),)
DOCTOR_ROUTE  := conda (env '$(ENV)')
DOCTOR_PYTHON := $(CONDA_RUN) python
DOCTOR_IMPORT_HINT := run 'make install ENV=$(ENV)' (add the ledidi extra for a design run)
else ifneq ($(DOCTOR_VENV),)
DOCTOR_ROUTE  := venv/uv ($(DOCTOR_VENV))
DOCTOR_PYTHON := "$(DOCTOR_VENV)/bin/python"
DOCTOR_IMPORT_HINT := activate the venv and run uv pip install -e '.[dev,ledidi]'
else
DOCTOR_ROUTE  := none detected (no active venv, no conda env '$(ENV)')
DOCTOR_PYTHON := $(shell command -v python >/dev/null 2>&1 && echo python || echo python3)
DOCTOR_IMPORT_HINT := see the setup instructions above
endif

.DEFAULT_GOAL := help

# ===========================================================================
# Help & diagnostics
# ===========================================================================
.PHONY: help
help:  ## Show this help (default target)
	@echo "AgenticCRE Makefile  —  detected: HPC=$(if $(HPC),yes,no)  GPU=$(if $(GPU),yes,no)  ENV=$(ENV)"
	@echo ""
	@echo "Usage:  make <target> [ENV=<conda-env>]"
	@echo ""
	@grep -E '^[a-zA-Z0-9_.-]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'
	@echo ""
	@echo "New here?  Run 'make doctor' to check your setup, then 'make env-hpc' or 'make env-laptop'."

.PHONY: doctor
doctor:  ## Detect conda or venv/uv and check environment, SDK CLI and import (never aborts)
	@echo "── AgenticCRE environment check (ENV=$(ENV)) ──────────────────────────"
	@echo "  install route : $(DOCTOR_ROUTE)"
	@printf "  module system : "; [ -n "$$MODULESHOME" ] && echo "PASS (HPC, MODULESHOME=$$MODULESHOME)" || echo "absent (laptop / not loaded)"
ifneq ($(CONDA_RUN),)
	@printf "  conda         : "; version=$$(conda --version 2>/dev/null) && echo "PASS ($$version)" || echo "FAIL  → on HPC run 'module load anaconda'; on laptop install miniconda"
	@printf "  env '$(ENV)'   : "; conda env list 2>/dev/null | awk '{print $$1}' | grep -qx '$(ENV)' && echo "PASS" || echo "MISSING → run 'make env-hpc' or 'make env-laptop'"
else ifeq ($(DOCTOR_VENV),)
	@echo "  setup         : HPC: module load anaconda && make env-hpc | laptop: uv venv && uv pip install -e '.[dev,ledidi]' or make env-laptop"
endif
	@printf "  GPU           : "; command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi -L >/dev/null 2>&1 && echo "PASS ($$(nvidia-smi -L 2>/dev/null | head -1))" || echo "none (CPU-only; GPU tools must run on HPC/SLURM)"
	@printf "  SLURM (sbatch): "; command -v sbatch >/dev/null 2>&1 && echo "PASS" || echo "absent (no SLURM offload)"
	@printf "  ANTHROPIC key : "; [ -n "$$ANTHROPIC_API_KEY" ] && echo "set" || echo "unset (optional for browser login and offline demos)"
	@echo "  credentials   : run 'agenticcre auth status' to see which credential a live run would use"
	@$(DOCTOR_PYTHON) -c 'from pathlib import Path; import claude_agent_sdk; p = Path(claude_agent_sdk.__file__).parent / "_bundled" / "claude"; print("  SDK CLI       : " + ("PASS (bundled)" if p.is_file() else "MISSING (reinstall claude-agent-sdk)"))' 2>/dev/null || echo "  SDK CLI       : unavailable (install the package environment)"
	@printf "  agenticcre    : "; $(DOCTOR_PYTHON) -c 'import agenticcre; print("PASS", agenticcre.__file__)' 2>/dev/null || echo "FAIL  → $(DOCTOR_IMPORT_HINT)"
	@echo "──────────────────────────────────────────────────────────────────────"

.PHONY: activate
activate:  ## Print the shell command to activate the env (cannot be done from make)
	@echo "# A Makefile cannot activate into your shell — run ONE of these yourself:"
	@echo ""
	@echo "  # HPC (zebrafish + gReLU human/mouse), one-step helper:"
	@echo "  source scripts/activate_grelu.sh"
	@echo ""
	@echo "  # Laptop (CPU):"
	@echo "  conda activate $(LAPTOP_ENV)"
	@echo ""
	@echo "  # Mammalian HF Decima (human), isolated env:"
	@echo "  module load anaconda && conda activate $(DECIMA_HF_ENV)"

.PHONY: api-key-check
api-key-check:  ## Check ANTHROPIC_API_KEY for runs that explicitly require an API key
	@[ -n "$$ANTHROPIC_API_KEY" ] || { echo "ERROR: ANTHROPIC_API_KEY is not set.  export ANTHROPIC_API_KEY=sk-ant-..."; exit 1; }
	@echo "ANTHROPIC_API_KEY is set."

# ===========================================================================
# Environment setup
# ===========================================================================
.PHONY: env-hpc
env-hpc:  ## HPC: verify the shared 'gReLu' env, refresh the editable install, print activate cmd
	@command -v module >/dev/null 2>&1 || [ -n "$$MODULESHOME" ] || { echo "env-hpc needs the HPC module system (run 'module load anaconda' first)"; exit 1; }
	@conda env list 2>/dev/null | awk '{print $$1}' | grep -qx 'gReLu' || { echo "'gReLu' env not found — it is the shared project env on HPC; ask the maintainer to provision it."; exit 1; }
	@conda run -n gReLu python -c 'import torch; print("torch", torch.__version__, "cuda", torch.cuda.is_available())' || true
	@$(MAKE) install ENV=gReLu
	@echo ""
	@echo "Done. Activate with:  source scripts/activate_grelu.sh"

.PHONY: env-laptop
env-laptop:  ## Laptop: create a CPU conda env (agenticcre-local) and install with dev extras (no ledidi)
	@command -v conda >/dev/null 2>&1 || { echo "conda not found — install miniconda first."; exit 1; }
	conda create -y -n $(LAPTOP_ENV) python=$(PYVER) pip
	conda run -n $(LAPTOP_ENV) pip install -e .'[dev]'
	conda run -n $(LAPTOP_ENV) pre-commit install
	@echo ""
	@echo "Activate with:  conda activate $(LAPTOP_ENV)"
	@echo "Live SDK runs use the bundled Claude CLI and require Claude authentication."
	@echo "Model execution needs its optional runtime and weights. CPU/device support is qualified per model."

.PHONY: env-decima-hf
env-decima-hf:  ## HPC: create/update the isolated mammalian HF Decima env (gReLu-decima-hf)
	@[ -f scripts/envs/create_grelu_decima_hf.sh ] || { echo "scripts/envs/create_grelu_decima_hf.sh not found"; exit 1; }
	bash scripts/envs/create_grelu_decima_hf.sh
	@echo ""
	@echo "Activate with:  module load anaconda && conda activate $(DECIMA_HF_ENV)"
	@echo "  (see docs/envs/grelu-decima-hf.md for the LD_LIBRARY_PATH JVM-path caveat)"

.PHONY: install
install:  ## Editable install + dev extras + pre-commit hooks into ENV (alias: setup-develop)
	$(CONDA_RUN) pip install -e .'[dev]'
	$(CONDA_RUN) pre-commit install

.PHONY: setup-develop
setup-develop: install  ## (kept for back-compat) same as `make install`

.PHONY: uninstall
uninstall:  ## Uninstall the agenticcre package from ENV
	$(CONDA_RUN) pip uninstall -y $(PACKAGE_NAME)

# ===========================================================================
# Run
# ===========================================================================
.PHONY: dry-run
dry-run:  ## Use mock tools with live, billed language model calls. For offline playback use agenticcre ism-demo
	$(CONDA_RUN) agenticcre design --dry-run "Design an eye-specific enhancer at 24hpf"

# ===========================================================================
# Quality: tests / lint / build
# ===========================================================================
.PHONY: test-fast
test-fast:  ## Fast unit tests with test-specific mocks (<1 min on reviewed HPC)
	$(CONDA_RUN) env TEST_MODE=fast pytest tests/unit -x -q

.PHONY: test
test:  ## Pre-commit test sweep (excludes e2e + slow)
	$(CONDA_RUN) pytest tests/ -m 'not e2e and not slow' -v

.PHONY: test-e2e
test-e2e:  ## Full GPU E2E suite — submitted as a SLURM job (HPC only)
	@command -v sbatch >/dev/null 2>&1 || { echo "sbatch not found — e2e tests require HPC/SLURM."; exit 1; }
	sbatch tests/run_e2e_slurm.sh

# --- mammalian celltype-resolution eval ------------------------------------
LOG_BASE ?= logs/mammalian_eval_powered

.PHONY: eval-resolution
eval-resolution:  ## Run substring + fetch_all resolution eval (HPC/GPU) then score (override LOG_BASE=...)
	source scripts/activate_grelu.sh && \
	AGENTICCRE_CELLTYPE_RESOLUTION=substring python scripts/e2e-tests/mammalian_resolution_eval.py --log-base $(LOG_BASE) && \
	AGENTICCRE_CELLTYPE_RESOLUTION=fetch_all  python scripts/e2e-tests/mammalian_resolution_eval.py --log-base $(LOG_BASE)
	$(MAKE) score-resolution LOG_BASE=$(LOG_BASE)

.PHONY: score-resolution
score-resolution:  ## Score an existing resolution-eval log tree (deterministic, no GPU)
	$(CONDA_RUN) python scripts/eval/score_mammalian_resolution.py \
		--log-base $(LOG_BASE) \
		--gt scripts/e2e-tests/mammalian_resolution_ground_truth.json \
		--modes substring,fetch_all

.PHONY: lint
lint:  ## flake8 (blocking) + black --check & pylint (advisory, non-fatal)
	$(CONDA_RUN) flake8 src/agenticcre/ tests/ --count --statistics --max-line-length 120
	$(CONDA_RUN) black --check . || true
	$(CONDA_RUN) python -m pylint $(PACKAGE_NAME) || true

.PHONY: pre-commit
pre-commit:  ## Run all pre-commit hooks against the whole tree
	$(CONDA_RUN) pre-commit run --all-files

.PHONY: setup-build
setup-build:  ## Install release tools only, using the active Python
	python -m pip install -r requirements/release.txt

.PHONY: build
build:  ## Build the wheel/sdist using the active Python
	python -m build

.PHONY: release-check
release-check:  ## Build and check a fresh pair, or check an existing pair with DIST=/path/to/dist
	python scripts/check_release.py $(if $(DIST),--dist "$(DIST)",--build)

.PHONY: publish
publish:
	@echo "Local uploads disabled. See docs/reference/pypi-release.md for the owner checklist (#706)." >&2
	@exit 1
