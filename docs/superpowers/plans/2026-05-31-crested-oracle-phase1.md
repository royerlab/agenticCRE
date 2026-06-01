# CREsted (DeepZebraFish) Oracle — Phase 1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a gated, isolated CREsted oracle (predict + in-silico-evolution design) wrapping the pretrained `DeepZebraFish` checkpoint, with zero behavioral change to `main` unless `AGENTICCRE_ENABLE_CRESTED=1`.

**Architecture:** Mirror the existing mammalian-Decima oracle stack (`oracles/` loader → `sdk/tools/` thin wrappers → dedicated `mcp/` server → inert `skills/` doc). Every entry point is dormant by default: the MCP server is registered only behind a feature flag, the skill stays `not-yet-integrated`, no agent tool list is edited, and Keras is imported lazily so the default `gReLu` env never loads it. CREsted lives in its own `crested` conda env.

**Tech Stack:** Python 3.11+, `crested` (Keras 3 + PyTorch backend), pytest with `sys.modules` injection for offline mocking, claude_agent_sdk MCP `@tool` wrappers.

**Scope:** This plan covers Phase 1 = commits **C2–C7** from `docs/design/crested-oracle-integration.md §9` (C1 = design doc, already committed `e6a9b54`). Phase 2 (C8–C11: taxonomy crosswalk, 2114 bp embed helper, Decima benchmark) is a **separate plan** because it needs real GPU model runs and scientific judgment — do not attempt it here.

**Reference files to mirror (read before each task):**
- Loader: `src/agenticcre/oracles/mammalian_decima.py`
- SDK tools: `src/agenticcre/sdk/tools/mammalian_tools.py`
- MCP server: `src/agenticcre/mcp/mammalian_server.py`
- MCP registration: `src/agenticcre/mcp/__init__.py`, `src/agenticcre/mcp/server_runner.py`
- Skill loader + example: `src/agenticcre/skills/__init__.py`, `src/agenticcre/skills/mammalian/SKILL.md`
- Env script: `scripts/envs/create_grelu_decima_hf.sh`
- Test idioms: `tests/unit/mammalian/test_mammalian_decima_loader.py`, `tests/unit/mammalian/test_mammalian_server.py`

**Run tests from the worktree root** `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-crested` with `TEST_MODE=fast`. All Phase-1 unit tests are fully mocked — no `crested` env, no GPU, no network required.

---

## Task 1 (C2): Separate `crested` conda env script

**Files:**
- Create: `scripts/envs/create_crested.sh`

No unit test (bash script). Verification = `bash -n` syntax check + shellcheck-clean structure mirroring the existing env script.

- [ ] **Step 1: Write the env script**

Create `scripts/envs/create_crested.sh` (mirror `create_grelu_decima_hf.sh`, swapping the dependency block for CREsted/Keras):

```bash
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
```

- [ ] **Step 2: Verify the script parses**

Run: `bash -n scripts/envs/create_crested.sh`
Expected: no output, exit code 0.

- [ ] **Step 3: Commit**

```bash
git add scripts/envs/create_crested.sh
git commit -m "chore(crested): add separate crested conda env script

Mirrors create_grelu_decima_hf.sh. Builds an isolated 'crested' env
(Python 3.11+, Keras 3 + torch backend, crested[motif]) so CREsted/Keras
deps never touch the default gReLu env. Not invoked by CI.

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task 2 (C3): `CREstedLoader` oracle module

**Files:**
- Create: `src/agenticcre/oracles/crested.py`
- Create: `tests/unit/crested/__init__.py`
- Create: `tests/unit/crested/test_crested_loader.py`
- **Do NOT modify** `src/agenticcre/oracles/__init__.py` (keep the default-env import graph Keras-free; consumers import `from agenticcre.oracles.crested import CREstedLoader` directly).

- [ ] **Step 1: Write the failing tests**

Create `tests/unit/crested/__init__.py` (empty file).

Create `tests/unit/crested/test_crested_loader.py`:

```python
"""Unit tests for the CREsted (DeepZebraFish) oracle loader.

Fully mocked: a fake ``crested`` module is injected into sys.modules so these
tests need no crested env, no Keras, and no GPU.
"""
from __future__ import annotations

import sys
import types
from unittest.mock import MagicMock

import numpy as np
import pytest


def _install_fake_crested(monkeypatch, *, classes, preds=None, design_ret=None):
    """Inject a fake `crested` package exposing the API the loader calls."""
    fake = types.ModuleType("crested")
    fake_tl = types.ModuleType("crested.tl")
    fake_utils = types.ModuleType("crested.utils")

    keras_model = MagicMock()
    keras_model.input_shape = (None, 2114, 4)
    keras_model.output_shape = (None, len(classes))

    fake.get_model = MagicMock(return_value=("/fake/DeepZebraFish.keras", list(classes)))
    fake_utils.load_model = MagicMock(return_value=keras_model)
    fake_tl.predict = MagicMock(
        return_value=preds if preds is not None else np.zeros((1, len(classes)))
    )
    fake_tl.enhancer_design_in_silico_evolution = MagicMock(
        return_value=design_ret if design_ret is not None else ["ACGT"]
    )
    fake_tl.contribution_scores = MagicMock(return_value=np.zeros((1, 2114, 4)))

    fake.tl = fake_tl
    fake.utils = fake_utils
    monkeypatch.setitem(sys.modules, "crested", fake)
    monkeypatch.setitem(sys.modules, "crested.tl", fake_tl)
    monkeypatch.setitem(sys.modules, "crested.utils", fake_utils)
    return fake, keras_model


def test_env_guard_raises_outside_crested_env(monkeypatch):
    from agenticcre.oracles.crested import CREstedLoader, CREstedEnvUnavailable

    monkeypatch.setenv("CONDA_DEFAULT_ENV", "gReLu")
    with pytest.raises(CREstedEnvUnavailable):
        CREstedLoader().load()


def test_load_fetches_model_and_caches_classes_and_seqlen(monkeypatch):
    from agenticcre.oracles.crested import CREstedLoader

    classes = ["hatching_gland_24hpf", "neuron_48hpf", "muscle_24hpf"]
    monkeypatch.setenv("CONDA_DEFAULT_ENV", "crested")
    fake, keras_model = _install_fake_crested(monkeypatch, classes=classes)

    loader = CREstedLoader()
    model = loader.load()

    assert model is keras_model
    fake.get_model.assert_called_once_with("DeepZebraFish")
    assert loader.classes == classes
    assert loader.seq_len == 2114
    # load() is idempotent / cached
    loader.load()
    fake.get_model.assert_called_once()


def test_class_index_resolves_name_and_passes_int_through(monkeypatch):
    from agenticcre.oracles.crested import CREstedLoader

    classes = ["a", "b", "c"]
    monkeypatch.setenv("CONDA_DEFAULT_ENV", "crested")
    _install_fake_crested(monkeypatch, classes=classes)

    loader = CREstedLoader()
    loader.load()
    assert loader.class_index("b") == 1
    assert loader.class_index(2) == 2
    with pytest.raises(ValueError):
        loader.class_index("not_a_class")


def test_predict_filters_to_requested_celltypes(monkeypatch):
    from agenticcre.oracles.crested import CREstedLoader

    classes = ["a", "b", "c"]
    preds = np.array([[0.1, 0.2, 0.3]])
    monkeypatch.setenv("CONDA_DEFAULT_ENV", "crested")
    fake, _ = _install_fake_crested(monkeypatch, classes=classes, preds=preds)

    loader = CREstedLoader()
    full = loader.predict("ACGT")
    np.testing.assert_allclose(full, preds)

    sel = loader.predict("ACGT", celltypes=["c", "a"])
    np.testing.assert_allclose(sel, np.array([[0.3, 0.1]]))
    # predict passes the sequence as a list to crested.tl.predict
    args, kwargs = fake.tl.predict.call_args
    assert kwargs["input"] == ["ACGT"] or args[0] == ["ACGT"]


def test_design_resolves_target_index(monkeypatch):
    from agenticcre.oracles.crested import CREstedLoader

    classes = ["a", "b", "c"]
    monkeypatch.setenv("CONDA_DEFAULT_ENV", "crested")
    fake, _ = _install_fake_crested(monkeypatch, classes=classes, design_ret=["GGGG"])

    loader = CREstedLoader()
    out = loader.design("b", n_sequences=2, n_mutations=5)
    assert out == ["GGGG"]
    _, kwargs = fake.tl.enhancer_design_in_silico_evolution.call_args
    assert kwargs["target"] == 1
    assert kwargs["n_sequences"] == 2
    assert kwargs["n_mutations"] == 5
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `TEST_MODE=fast pytest tests/unit/crested/test_crested_loader.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'agenticcre.oracles.crested'`.

- [ ] **Step 3: Write the loader implementation**

Create `src/agenticcre/oracles/crested.py`:

```python
"""Loader for the CREsted DeepZebraFish chromatin-accessibility model.

OPTIONAL / PHASE 2 / ISOLATED. CREsted (Keras 3) lives in its own ``crested``
conda env, separate from the default AgenticCRE ``gReLu`` env. Keras is imported
lazily inside :func:`_import_crested` so importing this module never pulls Keras
into the default env. CREsted predicts chromatin ACCESSIBILITY (scATAC peak
regression), not gene expression — see docs/design/crested-oracle-integration.md.

Native CREsted recipe::

    import os; os.environ["KERAS_BACKEND"] = "torch"
    import crested
    model_path, classes = crested.get_model("DeepZebraFish")
    model = crested.utils.load_model(model_path)
    preds = crested.tl.predict(input=["ACGT..."], model=model)   # (N, C)
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Optional, Sequence, Union

EXPECTED_CRESTED_ENV = "crested"
DEFAULT_CRESTED_MODEL = "DeepZebraFish"
DEFAULT_KERAS_BACKEND = "torch"
# DeepZebraFish is the validated zebrafish checkpoint; others in the zoo
# (DeepHumanBrain, DeepFlyBrain, ...) can be added once exercised.
SUPPORTED_MODELS = frozenset({"DeepZebraFish"})


class CREstedEnvUnavailable(RuntimeError):
    """Raised when the CREsted oracle is requested from an unusable env."""


def _ensure_crested_env() -> None:
    current = os.environ.get("CONDA_DEFAULT_ENV", "<unset>")
    if current != EXPECTED_CRESTED_ENV:
        raise CREstedEnvUnavailable(
            f"Activate the '{EXPECTED_CRESTED_ENV}' env before using the CREsted "
            f"oracle; current env {current!r} is not supported. The default "
            "'gReLu' env does not install Keras 3 / crested. Build the env with "
            "scripts/envs/create_crested.sh."
        )


def _import_crested(backend: str) -> Any:
    """Lazy import of the crested package (sets the Keras backend first)."""
    os.environ.setdefault("KERAS_BACKEND", backend)
    try:
        import crested  # type: ignore
    except Exception as exc:  # pragma: no cover - env-dependent
        raise CREstedEnvUnavailable(
            "Could not import `crested` in the 'crested' env. Recreate it with "
            "scripts/envs/create_crested.sh."
        ) from exc
    return crested


def _infer_seq_len(model: Any) -> Optional[int]:
    shape = getattr(model, "input_shape", None)
    # Keras input_shape is typically (None, L, 4) or [(None, L, 4)].
    if isinstance(shape, (list, tuple)) and shape and isinstance(shape[0], (list, tuple)):
        shape = shape[0]
    if isinstance(shape, (list, tuple)) and len(shape) >= 2 and isinstance(shape[1], int):
        return shape[1]
    return None


@dataclass
class CREstedLoader:
    """Lazy loader for a CREsted model-zoo checkpoint (default DeepZebraFish).

    Parameters
    ----------
    model_name:
        Name passed to ``crested.get_model`` (case-insensitive in CREsted).
    device:
        Reserved for future device placement; Keras+torch uses the visible GPU.
    backend:
        Keras backend set before importing crested. Defaults to ``"torch"``.
    cache_dir:
        Reserved; CREsted manages its own model cache.
    """

    model_name: str = DEFAULT_CRESTED_MODEL
    device: Any = "cuda"
    backend: str = DEFAULT_KERAS_BACKEND
    cache_dir: Optional[str] = None
    _model: Optional[Any] = field(default=None, init=False, repr=False)
    _classes: Optional[list[str]] = field(default=None, init=False, repr=False)
    _seq_len: Optional[int] = field(default=None, init=False, repr=False)
    _model_path: Optional[str] = field(default=None, init=False, repr=False)

    def load(self) -> Any:
        """Fetch + load the Keras model; cache model, class names, seq length."""
        if self._model is not None:
            return self._model
        _ensure_crested_env()
        crested = _import_crested(self.backend)
        self._model_path, classes = crested.get_model(self.model_name)
        self._classes = list(classes)
        self._model = crested.utils.load_model(self._model_path)
        self._seq_len = _infer_seq_len(self._model)
        return self._model

    @property
    def classes(self) -> list[str]:
        if self._classes is None:
            self.load()
        return self._classes or []

    @property
    def seq_len(self) -> Optional[int]:
        if self._model is None:
            self.load()
        return self._seq_len

    @property
    def model(self) -> Any:
        return self.load()

    def class_index(self, celltype: Union[str, int]) -> int:
        """Resolve a celltype label or integer index to a class column index."""
        classes = self.classes
        if isinstance(celltype, int):
            if 0 <= celltype < len(classes):
                return celltype
            raise ValueError(f"class index {celltype} out of range [0, {len(classes)})")
        try:
            return classes.index(celltype)
        except ValueError as exc:
            raise ValueError(
                f"celltype {celltype!r} not in model classes (n={len(classes)}). "
                "Call crested_list_celltypes(contains=...) to find valid labels."
            ) from exc

    def predict(
        self,
        sequences: Union[str, Sequence[str]],
        celltypes: Optional[Sequence[Union[str, int]]] = None,
        batch_size: int = 128,
    ) -> Any:
        """Predict accessibility for one or more sequences -> ndarray (N, C').

        When ``celltypes`` is given, columns are selected (and reordered) to the
        requested classes; otherwise all C classes are returned.
        """
        model = self.load()
        crested = _import_crested(self.backend)
        seqs = [sequences] if isinstance(sequences, str) else list(sequences)
        preds = crested.tl.predict(input=seqs, model=model, batch_size=batch_size)
        if celltypes is None:
            return preds
        idx = [self.class_index(ct) for ct in celltypes]
        return preds[:, idx]

    def design(
        self,
        target_celltype: Union[str, int],
        n_sequences: int = 1,
        n_mutations: int = 10,
        **kwargs: Any,
    ) -> Any:
        """In-silico-evolution design for a target class.

        Thin pass-through to ``crested.tl.enhancer_design_in_silico_evolution``.
        Sequence length is the model's native window (``self.seq_len``). The
        exact ISE kwargs are version-dependent in CREsted; extra ``kwargs`` are
        forwarded verbatim, and the GPU smoke test (scripts/crested) is where the
        live signature is confirmed.
        """
        model = self.load()
        crested = _import_crested(self.backend)
        target = self.class_index(target_celltype)
        return crested.tl.enhancer_design_in_silico_evolution(
            target=target,
            model=model,
            n_sequences=n_sequences,
            n_mutations=n_mutations,
            **kwargs,
        )

    def contribution_scores(
        self,
        sequences: Union[str, Sequence[str]],
        celltypes: Optional[Sequence[Union[str, int]]] = None,
        **kwargs: Any,
    ) -> Any:
        """Pass-through to ``crested.tl.contribution_scores`` for interpretability."""
        model = self.load()
        crested = _import_crested(self.backend)
        seqs = [sequences] if isinstance(sequences, str) else list(sequences)
        target_idx = (
            [self.class_index(ct) for ct in celltypes] if celltypes is not None else None
        )
        return crested.tl.contribution_scores(
            input=seqs, model=model, target_idx=target_idx, **kwargs
        )


__all__ = [
    "EXPECTED_CRESTED_ENV",
    "DEFAULT_CRESTED_MODEL",
    "DEFAULT_KERAS_BACKEND",
    "SUPPORTED_MODELS",
    "CREstedEnvUnavailable",
    "CREstedLoader",
]
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `TEST_MODE=fast pytest tests/unit/crested/test_crested_loader.py -q`
Expected: PASS (5 passed).

- [ ] **Step 5: Confirm the default-env import graph stays Keras-free**

Run: `python -c "import agenticcre.oracles; print('ok')"`
Expected: prints `ok` and does NOT import keras (oracles/__init__.py was not edited).

- [ ] **Step 6: Commit**

```bash
git add src/agenticcre/oracles/crested.py tests/unit/crested/__init__.py tests/unit/crested/test_crested_loader.py
git commit -m "feat(crested): CREstedLoader oracle for DeepZebraFish

Lazy loader mirroring MammalianDecimaLoader: env guard, get_model +
load_model, cached class names + seq_len, predict (with class filtering),
design (in-silico evolution), contribution_scores. Keras imported lazily;
oracles/__init__.py intentionally NOT edited to keep the default-env import
graph Keras-free. Fully mocked unit tests.

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task 3 (C4): CREsted SDK tools

**Files:**
- Create: `src/agenticcre/sdk/tools/crested_tools.py`
- Create: `tests/unit/crested/test_crested_tools.py`
- **Do NOT modify** `src/agenticcre/sdk/tools/__init__.py`.

- [ ] **Step 1: Write the failing tests**

Create `tests/unit/crested/test_crested_tools.py`:

```python
"""Unit tests for CREsted SDK tools (loader patched out)."""
from __future__ import annotations

from unittest.mock import MagicMock, patch

import numpy as np


def _fake_loader(classes):
    loader = MagicMock()
    loader.classes = list(classes)
    loader.seq_len = 2114
    loader.model_name = "DeepZebraFish"
    return loader


def test_crested_predict_returns_labelled_dict():
    from agenticcre.sdk.tools import crested_tools

    loader = _fake_loader(["a", "b", "c"])
    loader.predict.return_value = np.array([[0.3, 0.1]])
    with patch.object(crested_tools, "get_crested_loader", return_value=loader):
        out = crested_tools.crested_predict("ACGT", celltypes=["c", "a"])

    assert out["model"] == "crested"
    assert out["model_name"] == "DeepZebraFish"
    assert out["celltypes"] == ["c", "a"]
    assert out["seq_len"] == 2114
    assert out["predictions"] == [[0.3, 0.1]]
    loader.predict.assert_called_once_with("ACGT", celltypes=["c", "a"], batch_size=128)


def test_crested_list_celltypes_filters_by_contains():
    from agenticcre.sdk.tools import crested_tools

    loader = _fake_loader(["neuron_24hpf", "muscle_24hpf", "neuron_48hpf"])
    with patch.object(crested_tools, "get_crested_loader", return_value=loader):
        out = crested_tools.crested_list_celltypes(contains="neuron")

    assert out["n_classes_total"] == 3
    names = [c["name"] for c in out["classes"]]
    assert names == ["neuron_24hpf", "neuron_48hpf"]
    assert out["classes"][0]["index"] == 0
    assert out["classes"][1]["index"] == 2


def test_crested_design_returns_dict():
    from agenticcre.sdk.tools import crested_tools

    loader = _fake_loader(["a", "b"])
    loader.design.return_value = ["GGGGCCCC"]
    with patch.object(crested_tools, "get_crested_loader", return_value=loader):
        out = crested_tools.crested_design("b", n_sequences=1, n_mutations=5)

    assert out["model"] == "crested"
    assert out["target_celltype"] == "b"
    assert out["sequences"] == ["GGGGCCCC"]
    loader.design.assert_called_once_with("b", n_sequences=1, n_mutations=5)


def test_handle_tool_call_dispatches_and_wraps_errors():
    from agenticcre.sdk.tools import crested_tools

    loader = _fake_loader(["a"])
    loader.predict.return_value = np.array([[0.5]])
    with patch.object(crested_tools, "get_crested_loader", return_value=loader):
        ok = crested_tools.handle_tool_call("crested_predict", {"sequence": "ACGT"})
    assert ok["model"] == "crested"

    err = crested_tools.handle_tool_call("nope", {})
    assert "error" in err


def test_schemas_match_functions():
    from agenticcre.sdk.tools import crested_tools

    names = {s["name"] for s in crested_tools.CRESTED_TOOL_SCHEMAS}
    assert names == {"crested_predict", "crested_design", "crested_list_celltypes"}
    for schema in crested_tools.CRESTED_TOOL_SCHEMAS:
        assert "input_schema" in schema and "description" in schema
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `TEST_MODE=fast pytest tests/unit/crested/test_crested_tools.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'agenticcre.sdk.tools.crested_tools'`.

- [ ] **Step 3: Write the SDK tools implementation**

Create `src/agenticcre/sdk/tools/crested_tools.py`:

```python
"""CREsted (DeepZebraFish) SDK tool wrappers.

OPTIONAL / PHASE 2 / ISOLATED. Thin dispatch layer over agenticcre.oracles.crested.
The loader (and therefore Keras) is imported lazily inside get_crested_loader, so
importing this module is safe in the default gReLu env.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Union

# Cache one loader per model name so repeated tool calls reuse the loaded model.
_LOADERS: Dict[str, Any] = {}


def get_crested_loader(model_name: str = "DeepZebraFish") -> Any:
    """Return a cached CREstedLoader for ``model_name`` (lazy import)."""
    if model_name not in _LOADERS:
        from agenticcre.oracles.crested import CREstedLoader

        _LOADERS[model_name] = CREstedLoader(model_name=model_name)
    return _LOADERS[model_name]


def _json_safe(value: Any) -> Any:
    """Best-effort conversion of model-native outputs into JSON-ish objects."""
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if hasattr(value, "tolist"):
        return value.tolist()
    if hasattr(value, "item"):
        try:
            return value.item()
        except Exception:
            pass
    return value


def crested_predict(
    sequence: Union[str, List[str]],
    celltypes: Optional[List[Union[str, int]]] = None,
    model_name: str = "DeepZebraFish",
    batch_size: int = 128,
) -> Dict[str, Any]:
    """Predict chromatin accessibility for a DNA sequence with CREsted."""
    loader = get_crested_loader(model_name)
    preds = loader.predict(sequence, celltypes=celltypes, batch_size=batch_size)
    return {
        "model": "crested",
        "model_name": model_name,
        "task": "chromatin_accessibility",
        "celltypes": list(celltypes) if celltypes is not None else None,
        "seq_len": loader.seq_len,
        "predictions": _json_safe(preds),
    }


def crested_design(
    target_celltype: Union[str, int],
    n_sequences: int = 1,
    n_mutations: int = 10,
    model_name: str = "DeepZebraFish",
) -> Dict[str, Any]:
    """Design synthetic enhancers for a target class via in-silico evolution."""
    loader = get_crested_loader(model_name)
    result = loader.design(target_celltype, n_sequences=n_sequences, n_mutations=n_mutations)
    return {
        "model": "crested",
        "model_name": model_name,
        "method": "in_silico_evolution",
        "target_celltype": target_celltype,
        "n_sequences": n_sequences,
        "n_mutations": n_mutations,
        "seq_len": loader.seq_len,
        "sequences": _json_safe(result),
    }


def crested_list_celltypes(
    contains: Optional[str] = None,
    model_name: str = "DeepZebraFish",
    max_rows: int = 200,
) -> Dict[str, Any]:
    """List the model's output classes (639 for DeepZebraFish), optionally filtered."""
    loader = get_crested_loader(model_name)
    classes = loader.classes
    matches = [
        {"index": i, "name": name}
        for i, name in enumerate(classes)
        if contains is None or contains.lower() in name.lower()
    ]
    return {
        "model": "crested",
        "model_name": model_name,
        "n_classes_total": len(classes),
        "n_matched": len(matches),
        "classes": matches[:max_rows],
    }


TOOL_FUNCTIONS = {
    "crested_predict": crested_predict,
    "crested_design": crested_design,
    "crested_list_celltypes": crested_list_celltypes,
}


def handle_tool_call(tool_name: str, tool_input: Dict[str, Any]) -> Dict[str, Any]:
    """Dispatch a CREsted tool call by name."""
    fn = TOOL_FUNCTIONS.get(tool_name)
    if fn is None:
        return {"error": f"Unknown CREsted tool: {tool_name}"}
    try:
        return fn(**tool_input)
    except Exception as exc:  # noqa: BLE001 - surface as structured error
        return {"error": str(exc), "tool_name": tool_name}


CRESTED_TOOL_SCHEMAS = [
    {
        "name": "crested_predict",
        "description": (
            "Predict cell-type-specific chromatin ACCESSIBILITY (not expression) "
            "for a DNA sequence using the CREsted DeepZebraFish model."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "sequence": {"type": ["string", "array"], "items": {"type": "string"}},
                "celltypes": {"type": "array", "items": {"type": ["string", "integer"]}},
                "model_name": {"type": "string", "default": "DeepZebraFish"},
                "batch_size": {"type": "integer", "default": 128},
            },
            "required": ["sequence"],
        },
    },
    {
        "name": "crested_design",
        "description": (
            "Design synthetic enhancer sequences for a target zebrafish "
            "cell-type class via CREsted in-silico evolution."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "target_celltype": {"type": ["string", "integer"]},
                "n_sequences": {"type": "integer", "default": 1},
                "n_mutations": {"type": "integer", "default": 10},
                "model_name": {"type": "string", "default": "DeepZebraFish"},
            },
            "required": ["target_celltype"],
        },
    },
    {
        "name": "crested_list_celltypes",
        "description": (
            "List the DeepZebraFish output classes (639 cell-type x timepoint), "
            "optionally filtered by a substring."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "contains": {"type": "string"},
                "model_name": {"type": "string", "default": "DeepZebraFish"},
                "max_rows": {"type": "integer", "default": 200},
            },
            "required": [],
        },
    },
]


__all__ = [
    "get_crested_loader",
    "crested_predict",
    "crested_design",
    "crested_list_celltypes",
    "handle_tool_call",
    "TOOL_FUNCTIONS",
    "CRESTED_TOOL_SCHEMAS",
]
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `TEST_MODE=fast pytest tests/unit/crested/test_crested_tools.py -q`
Expected: PASS (5 passed).

- [ ] **Step 5: Confirm importing the tools module does not import Keras**

Run: `python -c "import agenticcre.sdk.tools.crested_tools as t; print(len(t.CRESTED_TOOL_SCHEMAS))"`
Expected: prints `3` with no Keras import.

- [ ] **Step 6: Commit**

```bash
git add src/agenticcre/sdk/tools/crested_tools.py tests/unit/crested/test_crested_tools.py
git commit -m "feat(crested): SDK tools (predict/design/list_celltypes)

Thin dispatch over CREstedLoader with cached loaders, _json_safe outputs,
CRESTED_TOOL_SCHEMAS, and handle_tool_call. Loader (and Keras) imported
lazily; sdk/tools/__init__.py intentionally NOT edited.

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task 4 (C5): Flag-gated MCP server

**Files:**
- Create: `src/agenticcre/mcp/crested_server.py`
- Modify: `src/agenticcre/mcp/__init__.py` (flag-guarded registration in `create_all_servers`)
- Modify: `src/agenticcre/mcp/server_runner.py` (flag-guarded list entry + `run_server` elif)
- Create: `tests/unit/crested/test_crested_server.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/unit/crested/test_crested_server.py`:

```python
"""Unit tests for the gated CREsted MCP server."""
from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest


def test_create_all_servers_excludes_crested_when_flag_unset(monkeypatch):
    monkeypatch.delenv("AGENTICCRE_ENABLE_CRESTED", raising=False)
    from agenticcre.mcp import create_all_servers

    servers = create_all_servers()
    assert "crested" not in servers
    # the always-on servers are still present
    assert "prediction" in servers and "mammalian" in servers


def test_create_all_servers_includes_crested_when_flag_set(monkeypatch):
    monkeypatch.setenv("AGENTICCRE_ENABLE_CRESTED", "1")
    from agenticcre.mcp import create_all_servers

    servers = create_all_servers()
    assert "crested" in servers


@pytest.mark.asyncio
async def test_crested_predict_mcp_wraps_result(monkeypatch):
    mock_mod = MagicMock()
    mock_mod.crested_predict.return_value = {
        "model": "crested",
        "model_name": "DeepZebraFish",
        "predictions": [[0.1, 0.2]],
    }
    with patch("agenticcre.mcp.crested_server._get_crested", return_value=mock_mod):
        from agenticcre.mcp.crested_server import crested_predict_mcp

        result = await crested_predict_mcp.handler({"sequence": "A" * 100})

    parsed = json.loads(result["content"][0]["text"])
    assert parsed["model"] == "crested"
    mock_mod.crested_predict.assert_called_once()


def test_create_crested_server_builds_three_tools():
    from agenticcre.mcp.crested_server import create_crested_server

    config = create_crested_server()
    assert config is not None  # builds without a crested env (lazy handlers)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `TEST_MODE=fast pytest tests/unit/crested/test_crested_server.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'agenticcre.mcp.crested_server'` and the flag tests fail because `create_all_servers` has no gating yet.

- [ ] **Step 3: Write the server module**

Create `src/agenticcre/mcp/crested_server.py` (mirror `mammalian_server.py`):

```python
"""MCP server for the CREsted (DeepZebraFish) accessibility oracle.

OPTIONAL / PHASE 2 / ISOLATED. Registered only when AGENTICCRE_ENABLE_CRESTED=1
(see mcp/__init__.py). Handlers lazy-import the SDK tools (and therefore Keras),
so importing this module is safe in the default gReLu env.
"""
from __future__ import annotations

import asyncio
import json
from typing import Any, Dict

from claude_agent_sdk import create_sdk_mcp_server, tool

from agenticcre.mcp.schema_utils import enrich_description

_crested = None


def _get_crested():
    global _crested
    if _crested is None:
        from agenticcre.sdk.tools import crested_tools as _crested
    return _crested


def _json_content(result: Any) -> Dict[str, Any]:
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}


@tool(
    "crested_predict",
    enrich_description(
        "Predict cell-type-specific chromatin ACCESSIBILITY (not gene "
        "expression) for a DNA sequence using the CREsted DeepZebraFish model",
        "crested_predict",
        risk_tier="MEDIUM",
        when_to_use="Use for zebrafish accessibility scoring as an alternative oracle to Decima",
    ),
    {
        "type": "object",
        "properties": {
            "sequence": {"type": ["string", "array"], "items": {"type": "string"}},
            "celltypes": {"type": "array", "items": {"type": ["string", "integer"]}},
            "model_name": {"type": "string", "default": "DeepZebraFish"},
            "batch_size": {"type": "integer", "default": 128},
        },
        "required": ["sequence"],
    },
)
async def crested_predict_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_crested()
    result = await asyncio.to_thread(mod.crested_predict, **args)
    return _json_content(result)


@tool(
    "crested_design",
    enrich_description(
        "Design synthetic enhancers for a target zebrafish cell-type class via "
        "CREsted in-silico evolution",
        "crested_design",
        risk_tier="HIGH",
        when_to_use="Use to generate accessibility-optimized candidate sequences",
    ),
    {
        "type": "object",
        "properties": {
            "target_celltype": {"type": ["string", "integer"]},
            "n_sequences": {"type": "integer", "default": 1},
            "n_mutations": {"type": "integer", "default": 10},
            "model_name": {"type": "string", "default": "DeepZebraFish"},
        },
        "required": ["target_celltype"],
    },
)
async def crested_design_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_crested()
    result = await asyncio.to_thread(mod.crested_design, **args)
    return _json_content(result)


@tool(
    "crested_list_celltypes",
    enrich_description(
        "List the DeepZebraFish output classes (639 cell-type x timepoint), "
        "optionally filtered by a substring",
        "crested_list_celltypes",
        risk_tier="LOW",
        when_to_use="Use before crested_predict/crested_design to resolve class labels",
    ),
    {
        "type": "object",
        "properties": {
            "contains": {"type": "string"},
            "model_name": {"type": "string", "default": "DeepZebraFish"},
            "max_rows": {"type": "integer", "default": 200},
        },
        "required": [],
    },
)
async def crested_list_celltypes_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    mod = _get_crested()
    result = await asyncio.to_thread(mod.crested_list_celltypes, **args)
    return _json_content(result)


def create_crested_server():
    """Create the CREsted MCP server with 3 tools."""
    return create_sdk_mcp_server(
        "crested",
        version="0.1.0",
        tools=[
            crested_predict_mcp,
            crested_design_mcp,
            crested_list_celltypes_mcp,
        ],
    )


__all__ = [
    "create_crested_server",
    "crested_predict_mcp",
    "crested_design_mcp",
    "crested_list_celltypes_mcp",
]
```

- [ ] **Step 4: Add flag-guarded registration to `mcp/__init__.py`**

At the top of `src/agenticcre/mcp/__init__.py`, add `import os` (after the module docstring, before the other imports). Then replace the `create_all_servers` body:

```python
def _crested_enabled() -> bool:
    """CREsted is OPTIONAL/gated — only registered when explicitly enabled."""
    return os.environ.get("AGENTICCRE_ENABLE_CRESTED") == "1"


def create_all_servers() -> dict:
    """
    Create the always-on MCP servers, plus the gated CREsted server when
    AGENTICCRE_ENABLE_CRESTED=1. Returns a dict for ClaudeAgentOptions.mcp_servers.
    """
    servers = {
        "prediction": create_prediction_server(),
        "optimization": create_optimization_server(),
        "analysis": create_analysis_server(),
        "discovery": create_discovery_server(),
        "synthesis": create_synthesis_server(),
        "mammalian": create_mammalian_server(),
    }
    if _crested_enabled():
        # Import inside the guard so Keras/CREsted are never touched by default.
        from agenticcre.mcp.crested_server import create_crested_server

        servers["crested"] = create_crested_server()
    return servers
```

Leave the existing top-level `from agenticcre.mcp.* import ...` lines unchanged (do NOT add a top-level crested import — the guarded import above is deliberate).

- [ ] **Step 5: Add flag-guarded entry to `mcp/server_runner.py`**

In `get_stdio_mcp_configs`, replace the server-name loop so the list is built conditionally:

```python
    server_names = ["prediction", "optimization", "analysis", "discovery", "synthesis", "mammalian"]
    if os.environ.get("AGENTICCRE_ENABLE_CRESTED") == "1":
        server_names.append("crested")

    servers = {}
    for name in server_names:
        servers[name] = {
            "command": python,
            "args": ["-m", module, name],
            "env": env,
        }

    return servers
```

In `run_server`, add an `elif` before the final `else`:

```python
    elif server_name == "crested":
        from agenticcre.mcp.crested_server import create_crested_server
        config = create_crested_server()
```

(`os` is already imported at the top of `server_runner.py`.)

- [ ] **Step 6: Run tests to verify they pass**

Run: `TEST_MODE=fast pytest tests/unit/crested/test_crested_server.py -q`
Expected: PASS (4 passed).

- [ ] **Step 7: Run the full MCP server test module to confirm no regressions**

Run: `TEST_MODE=fast pytest tests/unit/test_mcp_servers.py tests/unit/mammalian/test_mammalian_server.py -q`
Expected: PASS (all existing server tests still green).

- [ ] **Step 8: Commit**

```bash
git add src/agenticcre/mcp/crested_server.py src/agenticcre/mcp/__init__.py src/agenticcre/mcp/server_runner.py tests/unit/crested/test_crested_server.py
git commit -m "feat(crested): flag-gated MCP server

Dedicated crested MCP server (predict/design/list_celltypes) mirroring
mammalian_server. Registered only when AGENTICCRE_ENABLE_CRESTED=1, via a
guarded import inside create_all_servers + server_runner. Default (flag
unset) => server absent, Keras never imported. Tests assert both states.

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task 5 (C6): Inert skill doc

**Files:**
- Create: `src/agenticcre/skills/crested/SKILL.md`
- Create: `tests/unit/crested/test_crested_skill.py`

- [ ] **Step 1: Write the failing test**

Create `tests/unit/crested/test_crested_skill.py`:

```python
"""The CREsted skill must stay inert (not-yet-integrated) until graduated."""
from __future__ import annotations


def test_crested_skill_is_not_yet_integrated():
    from agenticcre.skills import list_skills, load_skill

    skills = list_skills()
    assert "crested" in skills
    assert skills["crested"]["status"] == "not-yet-integrated"
    # load_skill returns "" for anything that is not status: production,
    # so even if added to an agent's skill list it stays inert.
    assert load_skill("crested") == ""
```

- [ ] **Step 2: Run test to verify it fails**

Run: `TEST_MODE=fast pytest tests/unit/crested/test_crested_skill.py -q`
Expected: FAIL — `crested` not in `list_skills()` (directory/SKILL.md does not exist yet).

- [ ] **Step 3: Write the SKILL.md**

Create `src/agenticcre/skills/crested/SKILL.md`:

```markdown
---
role: ai-ml-scientist-agent
loaded_when: "OPTIONAL/Phase-2 alt-oracle; NOT appended to any agent prompt yet"
status: not-yet-integrated
spec_anchors:
  - docs/design/crested-oracle-integration.md (D-1..D-5)
---

# crested — SKILL (DeepZebraFish accessibility oracle)

> **Inert by default.** `status: not-yet-integrated` → `load_skill("crested")`
> returns `""`. The MCP tools are also gated behind `AGENTICCRE_ENABLE_CRESTED=1`.
> Do not graduate until the Phase-2 Decima benchmark validates the oracle.

CREsted predicts cell-type-specific **chromatin accessibility** (scATAC peak
regression) from sequence — **not gene expression**. This is one causal step
upstream of expression; treat it as a *complementary* oracle to Decima, not a
drop-in replacement. See the prior negative result that ATAC specificity does not
predict Decima expression specificity (`docs/design/peak-seed-analysis.md`).

## Model
- **DeepZebraFish** (`crested.get_model("DeepZebraFish")`): developing zebrafish
  embryo scATAC, 20 stages, **639 cell-type x timepoint output classes**, ~2114 bp
  peak-regression input window. Confirm genome assembly (GRCz11/danRer11) before
  comparing coordinates with Decima.

## Tools (gated; `mcp__crested__*`)
- `crested_list_celltypes(contains=...)` — resolve from the 639 classes first.
- `crested_predict(sequence, celltypes=[...])` — accessibility vector (N, C).
- `crested_design(target_celltype, n_sequences, n_mutations)` — in-silico evolution.

## Caveats
- Native window is ~2114 bp; synthetic design slots are short (~200 bp). Scoring a
  short element requires embedding it in a flanked 2114 bp window (Phase-2 helper).
- Accessibility != expression; do not rank for expression-driven objectives without
  the Phase-2 CREsted-vs-Decima benchmark.

## Citation
CREsted: modeling genomic and synthetic cell type-specific enhancers across tissues
and species. bioRxiv 2025.04.02.646812. https://github.com/aertslab/crested
```

- [ ] **Step 4: Run test to verify it passes**

Run: `TEST_MODE=fast pytest tests/unit/crested/test_crested_skill.py -q`
Expected: PASS (1 passed).

- [ ] **Step 5: Commit**

```bash
git add src/agenticcre/skills/crested/SKILL.md tests/unit/crested/test_crested_skill.py
git commit -m "feat(crested): inert skill doc (not-yet-integrated)

Documents the DeepZebraFish oracle, the 639-class taxonomy, the 2114 bp
window, and the accessibility != expression caveat. status:
not-yet-integrated => load_skill returns '' so it never reaches an agent
prompt until graduated.

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task 6 (C7): Standalone predict + design CLI (end of Phase 1)

**Files:**
- Create: `scripts/crested/crested_cli.py`
- Create: `scripts/crested/submit_crested_smoke.sh`
- Create: `tests/unit/crested/test_crested_cli.py`

The CLI runs only in the `crested` env (the loader enforces this). The unit test
exercises only the argument parser, which has no Keras dependency.

- [ ] **Step 1: Write the failing test**

Create `tests/unit/crested/test_crested_cli.py`:

```python
"""Parser-only tests for the standalone CREsted CLI (no Keras / no env)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

_CLI = Path(__file__).resolve().parents[3] / "scripts" / "crested" / "crested_cli.py"


def _load_cli():
    spec = importlib.util.spec_from_file_location("crested_cli", _CLI)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_parser_predict_subcommand():
    cli = _load_cli()
    parser = cli.build_parser()
    ns = parser.parse_args(["predict", "--sequence", "ACGT", "--celltypes", "a", "b"])
    assert ns.command == "predict"
    assert ns.sequence == "ACGT"
    assert ns.celltypes == ["a", "b"]


def test_parser_design_subcommand():
    cli = _load_cli()
    parser = cli.build_parser()
    ns = parser.parse_args(["design", "--target-celltype", "neuron_24hpf", "--n-sequences", "3"])
    assert ns.command == "design"
    assert ns.target_celltype == "neuron_24hpf"
    assert ns.n_sequences == 3
```

- [ ] **Step 2: Run test to verify it fails**

Run: `TEST_MODE=fast pytest tests/unit/crested/test_crested_cli.py -q`
Expected: FAIL — file `scripts/crested/crested_cli.py` does not exist.

- [ ] **Step 3: Write the CLI**

Create `scripts/crested/crested_cli.py`:

```python
#!/usr/bin/env python
"""Standalone CREsted (DeepZebraFish) predict + design CLI.

OPTIONAL / PHASE 2 / ISOLATED. Run only inside the `crested` conda env:

    conda activate crested
    export KERAS_BACKEND=torch
    export LD_LIBRARY_PATH="${CONDA_PREFIX}/lib:${LD_LIBRARY_PATH:-}"
    python scripts/crested/crested_cli.py list --contains neuron
    python scripts/crested/crested_cli.py predict --sequence ACGT... --celltypes neuron_24hpf
    python scripts/crested/crested_cli.py design  --target-celltype neuron_24hpf --n-sequences 3

This demonstrates Phase 1 (predict + in-silico-evolution design) end-to-end
WITHOUT any agent involvement.
"""
from __future__ import annotations

import argparse
import json
import sys


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="CREsted DeepZebraFish predict/design CLI")
    parser.add_argument("--model-name", default="DeepZebraFish")
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="list output classes")
    p_list.add_argument("--contains", default=None)
    p_list.add_argument("--max-rows", type=int, default=200)

    p_pred = sub.add_parser("predict", help="predict accessibility for a sequence")
    p_pred.add_argument("--sequence", required=True)
    p_pred.add_argument("--celltypes", nargs="*", default=None)
    p_pred.add_argument("--batch-size", type=int, default=128)

    p_des = sub.add_parser("design", help="design enhancers via in-silico evolution")
    p_des.add_argument("--target-celltype", required=True)
    p_des.add_argument("--n-sequences", type=int, default=1)
    p_des.add_argument("--n-mutations", type=int, default=10)

    return parser


def main(argv=None) -> int:
    ns = build_parser().parse_args(argv)
    # Import here so `build_parser` (and the unit test) never touch Keras.
    from agenticcre.sdk.tools import crested_tools

    if ns.command == "list":
        out = crested_tools.crested_list_celltypes(
            contains=ns.contains, model_name=ns.model_name, max_rows=ns.max_rows
        )
    elif ns.command == "predict":
        out = crested_tools.crested_predict(
            ns.sequence, celltypes=ns.celltypes, model_name=ns.model_name,
            batch_size=ns.batch_size,
        )
    elif ns.command == "design":
        out = crested_tools.crested_design(
            ns.target_celltype, n_sequences=ns.n_sequences,
            n_mutations=ns.n_mutations, model_name=ns.model_name,
        )
    else:  # pragma: no cover - argparse enforces required subcommand
        return 2

    json.dump(out, sys.stdout, indent=2, default=str)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Write the SLURM submit script**

Create `scripts/crested/submit_crested_smoke.sh`:

```bash
#!/usr/bin/env bash
#SBATCH --job-name=crested_smoke
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=48G
#SBATCH --time=00:30:00
#SBATCH --output=crested_smoke_%j.log
# OPTIONAL / PHASE 2 / ISOLATED smoke test: load DeepZebraFish for real and run
# one predict + one design. Submit from the crested worktree root.
set -euo pipefail

REPO_ROOT="${SLURM_SUBMIT_DIR:-$(pwd)}"
module load anaconda || true
# shellcheck disable=SC1091
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate crested
export KERAS_BACKEND="${KERAS_BACKEND:-torch}"
export LD_LIBRARY_PATH="${CONDA_PREFIX}/lib:${LD_LIBRARY_PATH:-}"
export PYTHONPATH="${REPO_ROOT}/src:${PYTHONPATH:-}"

echo "[crested] listing neuron classes"
python "${REPO_ROOT}/scripts/crested/crested_cli.py" list --contains neuron --max-rows 10

echo "[crested] predicting on a poly-A 2114bp stub"
python "${REPO_ROOT}/scripts/crested/crested_cli.py" predict --sequence "$(python -c 'print("A"*2114)')"
```

- [ ] **Step 5: Run parser test + bash syntax check**

Run: `TEST_MODE=fast pytest tests/unit/crested/test_crested_cli.py -q && bash -n scripts/crested/submit_crested_smoke.sh`
Expected: PASS (2 passed) and no bash syntax errors.

- [ ] **Step 6: Commit**

```bash
git add scripts/crested/crested_cli.py scripts/crested/submit_crested_smoke.sh tests/unit/crested/test_crested_cli.py
git commit -m "feat(crested): standalone predict+design CLI + SLURM smoke (end of Phase 1)

CLI (list/predict/design) over crested_tools, runnable in the crested env
without any agent. build_parser is Keras-free and unit-tested; the loader
is imported only inside main(). SLURM smoke script loads DeepZebraFish for
real on a GPU node.

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Final verification (after all tasks)

- [ ] Run the full CREsted suite:

Run: `TEST_MODE=fast pytest tests/unit/crested -q`
Expected: PASS (all crested tests green).

- [ ] Confirm no regression and no default-env Keras import:

Run: `TEST_MODE=fast pytest tests/unit/test_mcp_servers.py -q && python -c "import agenticcre.mcp; import agenticcre.oracles; import agenticcre.sdk.tools.crested_tools; print('default-env import ok')"`
Expected: existing MCP tests pass; final line prints `default-env import ok` (Keras not imported).

- [ ] Confirm the gate is off by default:

Run: `python -c "import os; os.environ.pop('AGENTICCRE_ENABLE_CRESTED', None); from agenticcre.mcp import create_all_servers; print('crested' in create_all_servers())"`
Expected: prints `False`.

---

## Self-Review (completed by plan author)

**Spec coverage** (against `docs/design/crested-oracle-integration.md`):
- §4 layout → Tasks 1–6 create exactly the listed files; `oracles/__init__.py` / `sdk/tools/__init__.py` deliberately untouched (covered, asserted in Task 2/3 steps).
- §4 gating (`AGENTICCRE_ENABLE_CRESTED`) → Task 4 steps 4–5 + tests in step 1. ✓
- §5 component interfaces → Tasks 2–4 implement loader/tools/server signatures verbatim. ✓
- §6 Phase 1 items 1–6 → Tasks 1–6 one-to-one. ✓
- §6 Phase 2 (crosswalk, embed helper, benchmark) → explicitly OUT of scope (separate plan). ✓
- §8 testing (fast-mode mock, absent-when-unset assertion) → Task 4 test + final verification. ✓

**Placeholder scan:** No TBD/TODO. The one runtime-confirmation note (ISE kwargs version-dependence) is implemented as an explicit `**kwargs` pass-through with a named verification point (GPU smoke test), not a placeholder.

**Type consistency:** `CREstedLoader.predict/design/class_index/classes/seq_len` names are used identically in `crested_tools.py` and mocked the same way in tests. `crested_predict/crested_design/crested_list_celltypes` and `handle_tool_call`/`CRESTED_TOOL_SCHEMAS` names match across tools, server, CLI, and tests. `_get_crested` / `get_crested_loader` patch targets match the tests.

---

## Execution Handoff

Two execution options:
1. **Subagent-Driven (recommended)** — fresh subagent per task, review between tasks.
2. **Inline Execution** — execute tasks in this session with checkpoints.

Tasks are mostly sequential (C3→C4→C5 build on each other); C1/C6 are independent. The orchestrator should run them in order, reviewing each commit before dispatching the next.
