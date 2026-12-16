"""Unit tests for custom gReLU model registration and loading.

Five groups of tests live here.

**The four built-in entries must not change.** Their expected configurations are
written out as literals in this file. They are not read from
``MODEL_REGISTRY``, because a test that reads its expected value from the
constant under test changes its expectation whenever the constant changes and
therefore cannot fail.

**Registration and the YAML file.** Field validation, collisions with a built-in
key, and what a malformed config does to a later lookup.

**The agent-facing layer.** Every tool schema that carries a gReLU ``model``
field is discovered and checked for a closed enumeration, and the dispatchers
are shown routing a custom name.

**Loading, end to end.** No network and no GPU: a small ``nn.Module`` is
adapted, written to a checkpoint, read back, and run through ISM evolution.
Those tests need the real gReLU package and skip under ``tests/grelu_stub.py``.

**Provenance.** What a prediction records about which model produced it. A
custom model has no HuggingFace repository, so the record names its checkpoint
path, its factory path or its registry key instead. These run with a fake
forward pass and need no gReLU, because issue #610's six crashes were invisible
on a runner that skips the group above.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.grelu_stub import ensure_grelu, is_stub

ensure_grelu()

from agenticcre.tools import custom_models as cm  # noqa: E402


requires_real_grelu = pytest.mark.skipif(
    is_stub(),
    reason="needs the real gReLU package; tests/grelu_stub.py does not build models",
)


@pytest.fixture(autouse=True)
def isolated_registry(monkeypatch, tmp_path):
    """Give every test an empty custom registry and no config file.

    ``clear_custom_models`` also forgets that the YAML was read, so a test that
    does not write one sees no custom entries at all.
    """
    monkeypatch.setenv(cm.CUSTOM_MODELS_ENV, str(tmp_path / "absent.yaml"))
    monkeypatch.setattr(cm, "default_config_path", lambda: None)
    cm.clear_custom_models()
    cm._config_loaded = True
    yield
    cm.clear_custom_models()


# ---------------------------------------------------------------------------
# The four built-in entries must not change
# ---------------------------------------------------------------------------

#: Written out by hand from the registry as it stood at 8f945f87. Keep these
#: literal. Reading them from MODEL_REGISTRY would make the test unfalsifiable.
EXPECTED_BUILTIN = {
    ("borzoi", "human"): {
        "repo_id": "Genentech/borzoi-model",
        "filename": "human_rep0.ckpt",
        "genome": "hg38",
        "seq_len": 524288,
        "description": "Borzoi human (hg38) - 7,611 tracks: RNA-seq, ATAC, CAGE, ChIP, DNase",
        "needs_insertion_site": True,
    },
    ("borzoi", "mouse"): {
        "repo_id": "Genentech/borzoi-model",
        "filename": "mouse_rep0.ckpt",
        "genome": "mm10",
        "seq_len": 524288,
        "description": "Borzoi mouse (mm10) - 2,608 tracks: RNA-seq, ATAC, CAGE, ChIP, DNase",
        "needs_insertion_site": True,
    },
    ("catlas", "human"): {
        "repo_id": "Genentech/human-atac-catlas-model",
        "filename": "model.ckpt",
        "genome": "hg38",
        "seq_len": None,
        "description": "Human ATAC-CATlas - 204 cell types, binary accessibility",
        "needs_insertion_site": False,
    },
    ("mpra-gosai", "human"): {
        "repo_id": "Genentech/human-mpra-gosai-2024-model",
        "filename": "model.ckpt",
        "genome": "hg38",
        "seq_len": None,
        "description": "Human MPRA (Gosai 2024) - K562, HepG2, SKNSH log2FC",
        "needs_insertion_site": False,
    },
}


@pytest.mark.parametrize("key", sorted(EXPECTED_BUILTIN))
def test_builtin_resolves_to_its_literal_config(key):
    model, organism = key
    assert cm.resolve_model_config(model, organism) == EXPECTED_BUILTIN[key]


@pytest.mark.parametrize("key", sorted(EXPECTED_BUILTIN))
def test_builtin_reaches_grelu_tools_unchanged(key):
    from agenticcre.tools.grelu_tools import GReLUTools

    model, organism = key
    tools = GReLUTools(model=model, organism=organism, device="cpu")
    assert tools.config == EXPECTED_BUILTIN[key]


def test_builtin_registry_holds_exactly_these_four():
    from agenticcre.tools.grelu_tools import MODEL_REGISTRY

    assert set(MODEL_REGISTRY) == set(EXPECTED_BUILTIN)


def test_custom_registration_cannot_shadow_a_builtin():
    with pytest.raises(ValueError, match="built-in"):
        cm.register_custom_model(
            "mpra-gosai", "human", "huggingface", repo_id="someone/else",
        )


def test_a_custom_entry_does_not_disturb_a_builtin():
    cm.register_custom_model(
        "mpra-gosai", "zebrafish", "huggingface", repo_id="someone/else",
    )
    assert cm.resolve_model_config("mpra-gosai", "human") == EXPECTED_BUILTIN[("mpra-gosai", "human")]


# ---------------------------------------------------------------------------
# Registration and validation
# ---------------------------------------------------------------------------

def test_register_huggingface_entry():
    config = cm.register_custom_model(
        "enformer", "human", "huggingface",
        repo_id="Genentech/enformer-model", genome="hg38",
        needs_insertion_site=True, description="test entry",
    )
    assert config == {
        "source": "huggingface",
        "description": "test entry",
        "genome": "hg38",
        "seq_len": None,
        "needs_insertion_site": True,
        "repo_id": "Genentech/enformer-model",
        "filename": "model.ckpt",
    }
    assert cm.resolve_model_config("enformer", "human") == config


def test_register_rejects_a_duplicate_without_overwrite():
    cm.register_custom_model("m", "human", "huggingface", repo_id="a/b")
    with pytest.raises(ValueError, match="already registered"):
        cm.register_custom_model("m", "human", "huggingface", repo_id="c/d")
    cm.register_custom_model("m", "human", "huggingface", repo_id="c/d", overwrite=True)
    assert cm.resolve_model_config("m", "human")["repo_id"] == "c/d"


def test_register_rejects_an_unknown_source():
    with pytest.raises(ValueError, match="is not supported"):
        cm.register_custom_model("m", "human", "wandb", repo_id="a/b")


def test_register_rejects_an_unknown_field():
    with pytest.raises(ValueError, match="Unknown field"):
        cm.register_custom_model("m", "human", "huggingface", repo_id="a/b", revision="main")


def test_huggingface_needs_a_repo_id():
    with pytest.raises(ValueError, match="needs a 'repo_id'"):
        cm.register_custom_model("m", "human", "huggingface")


def test_checkpoint_needs_a_path():
    with pytest.raises(ValueError, match="needs a 'path'"):
        cm.register_custom_model("m", "human", "checkpoint")


def test_factory_needs_a_seq_len():
    with pytest.raises(ValueError, match="needs 'seq_len'"):
        cm.register_custom_model("m", "human", "factory", factory="pkg.mod:build")


def test_factory_needs_a_dotted_callable():
    with pytest.raises(ValueError, match="module.path:callable"):
        cm.register_custom_model("m", "human", "factory", factory="pkg.mod.build", seq_len=200)


def test_factory_tasks_need_a_name():
    with pytest.raises(ValueError, match="non-empty 'name'"):
        cm.register_custom_model(
            "m", "human", "factory", factory="pkg.mod:build", seq_len=200,
            tasks=[{"assay": "MPRA"}],
        )


def test_unknown_pair_names_both_registries():
    cm.register_custom_model("mine", "human", "huggingface", repo_id="a/b")
    with pytest.raises(ValueError) as excinfo:
        cm.resolve_model_config("nope", "human")
    message = str(excinfo.value)
    assert "Unsupported" in message
    assert "('borzoi', 'human')" in message
    assert "('mine', 'human')" in message


# ---------------------------------------------------------------------------
# YAML configuration
# ---------------------------------------------------------------------------

def _write_yaml(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "custom_models.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def test_load_config_registers_entries(tmp_path):
    path = _write_yaml(tmp_path, """
models:
  - name: lab-mpra
    organism: human
    source: checkpoint
    path: weights/lab.ckpt
    genome: hg38
    seq_len: 200
    description: in-house
""")
    registered = cm.load_config(path, replace=True)
    assert [entry["model"] for entry in registered] == ["lab-mpra"]
    config = cm.resolve_model_config("lab-mpra", "human")
    assert config["source"] == "checkpoint"
    assert config["seq_len"] == 200
    # A relative path resolves against the config file's own directory.
    assert config["path"] == str(tmp_path / "weights" / "lab.ckpt")


def test_load_config_reads_utf8_regardless_of_locale(tmp_path):
    """Issue #518: a text-mode open with no encoding follows the locale."""
    path = _write_yaml(tmp_path, """
models:
  - name: naive
    organism: human
    source: huggingface
    repo_id: lab/naive
    description: "Mesencéphalon reporter — café"
""")
    cm.load_config(path, replace=True)
    assert cm.resolve_model_config("naive", "human")["description"] == (
        "Mesencéphalon reporter — café"
    )


def test_load_config_accepts_an_empty_models_list(tmp_path):
    path = _write_yaml(tmp_path, "models: []\n")
    assert cm.load_config(path, replace=True) == []
    assert cm.list_custom_models() == []


def test_load_config_rejects_a_duplicate_key(tmp_path):
    path = _write_yaml(tmp_path, """
models:
  - name: dup
    organism: human
    source: huggingface
    repo_id: a/b
  - name: dup
    organism: human
    source: huggingface
    repo_id: c/d
""")
    with pytest.raises(ValueError, match="registered twice"):
        cm.load_config(path, replace=True)


def test_load_config_rejects_a_builtin_key(tmp_path):
    path = _write_yaml(tmp_path, """
models:
  - name: borzoi
    organism: human
    source: huggingface
    repo_id: someone/else
""")
    with pytest.raises(ValueError, match="built-in"):
        cm.load_config(path, replace=True)


def test_load_config_raises_when_an_explicit_path_is_missing(tmp_path):
    with pytest.raises(FileNotFoundError):
        cm.load_config(tmp_path / "nothing-here.yaml", replace=True)


def test_a_malformed_config_raises_on_every_lookup(monkeypatch, tmp_path):
    """The read is cached, but a failed read is not: repairing the file works."""
    path = _write_yaml(tmp_path, "models:\n  - name: broken\n")
    monkeypatch.setattr(cm, "default_config_path", lambda: path)
    cm.clear_custom_models()

    for _ in range(2):
        with pytest.raises(ValueError, match="needs a non-empty 'organism'"):
            cm.resolve_model_config("anything", "human")

    _write_yaml(tmp_path, """
models:
  - name: fixed
    organism: human
    source: huggingface
    repo_id: a/b
""")
    assert cm.resolve_model_config("fixed", "human")["repo_id"] == "a/b"


def test_repo_default_config_parses():
    """The file shipped in configs/ must load, since every lookup reads it."""
    repo_config = Path(__file__).resolve().parents[2] / "configs" / "custom_models.yaml"
    assert repo_config.is_file()
    assert cm.load_config(repo_config, replace=True) == []


# ---------------------------------------------------------------------------
# Dispatcher names
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "dispatcher_name,expected",
    [
        ("grelu-borzoi", "borzoi"),
        ("grelu-catlas", "catlas"),
        ("grelu-mpra-gosai", "mpra-gosai"),
        ("grelu-lab-cnn", "lab-cnn"),
        ("decima", None),
        ("daniodecima", None),
        ("grelu-", None),
        ("", None),
    ],
)
def test_grelu_name_from_dispatcher(dispatcher_name, expected):
    assert cm.grelu_name_from_dispatcher(dispatcher_name) == expected


# ---------------------------------------------------------------------------
# End to end: an arbitrary nn.Module, no network, no GPU
# ---------------------------------------------------------------------------

def build_tiny_model():
    """Two-task scorer over a 20 bp element. Named at module level so the
    factory path can import it as ``tests.unit.test_custom_models:build_tiny_model``."""
    import torch
    from torch import nn

    torch.manual_seed(0)
    return nn.Sequential(
        nn.Flatten(start_dim=1), nn.Linear(4 * 20, 8), nn.ReLU(), nn.Linear(8, 2),
    )


TINY_TASKS = [
    {"name": "cellA", "assay": "MPRA", "description": "first task"},
    {"name": "cellB", "assay": "MPRA", "description": "second task"},
]


def build_tiny_lightning_model():
    """A factory that returns a LightningModel, not a bare nn.Module."""
    return cm.adapt_torch_module(build_tiny_model(), tasks=TINY_TASKS, seq_len=20)


@requires_real_grelu
def test_adapt_torch_module_produces_grelu_shapes():
    model = cm.adapt_torch_module(build_tiny_model(), tasks=TINY_TASKS, seq_len=20)
    import numpy as np

    preds = np.asarray(model.predict_on_seqs(["ACGT" * 5, "TTTT" * 5], device="cpu"))
    assert preds.shape == (2, 2, 1)
    assert model.data_params["tasks"]["name"] == ["cellA", "cellB"]
    assert model.data_params["train"]["seq_len"] == 20


@requires_real_grelu
def test_adapt_torch_module_splits_off_a_trailing_activation():
    from torch import nn

    base = build_tiny_model()
    model = cm.adapt_torch_module(
        nn.Sequential(*list(base), nn.Sigmoid()), tasks=TINY_TASKS, seq_len=20,
    )
    assert isinstance(model.activation, nn.Sigmoid)


@requires_real_grelu
def test_adapt_torch_module_refuses_an_ambiguous_tail():
    from torch import nn

    base = build_tiny_model()
    with pytest.raises(ValueError, match="ambiguous"):
        cm.adapt_torch_module(
            nn.Sequential(*list(base), nn.Sigmoid(), nn.Dropout(0.1)),
            tasks=TINY_TASKS, seq_len=20,
        )


@requires_real_grelu
def test_factory_source_loads_through_grelu_tools():
    """A registered factory reaches GReLUTools and its task names resolve."""
    from agenticcre.tools.grelu_tools import GReLUTools

    cm.register_custom_model(
        "tiny-cnn", "human", "factory",
        factory="tests.unit.test_custom_models:build_tiny_model",
        seq_len=20, genome="hg38", tasks=TINY_TASKS,
        description="two-task test model",
    )

    tools = GReLUTools(model="tiny-cnn", organism="human", device="cpu")
    result = tools.predict_activity("ACGT" * 5, celltypes=["cellB"])

    assert result["total_tracks"] == 2
    assert tools._resolve_celltypes(["cellA"]) == [0]
    assert tools._resolve_celltypes(["cellB"]) == [1]
    assert list(result["filtered"]) == ["[1] cellB | second task | MPRA"]
    assert tools.config["seq_len"] == 20


@requires_real_grelu
def test_factory_may_return_a_lightning_model_directly():
    """The factory need not hand back a bare module; a LightningModel is used as is."""
    from agenticcre.tools.grelu_tools import GReLUTools

    cm.register_custom_model(
        "tiny-lightning", "human", "factory",
        factory="tests.unit.test_custom_models:build_tiny_lightning_model",
        seq_len=20,
    )
    tools = GReLUTools(model="tiny-lightning", organism="human", device="cpu")
    result = tools.predict_activity("ACGT" * 5, celltypes=["cellA"])

    assert result["total_tracks"] == 2
    assert list(result["filtered"]) == ["[0] cellA | first task | MPRA"]


@requires_real_grelu
def test_factory_tasks_can_come_from_a_csv(tmp_path):
    from agenticcre.tools.grelu_tools import GReLUTools

    csv_path = tmp_path / "tasks.csv"
    csv_path.write_text("name,assay\ncellA,MPRA\ncellB,MPRA\n", encoding="utf-8")

    cm.register_custom_model(
        "tiny-csv", "human", "factory",
        factory="tests.unit.test_custom_models:build_tiny_model",
        seq_len=20, tasks_csv=str(csv_path),
    )
    tools = GReLUTools(model="tiny-csv", organism="human", device="cpu")
    tools.predict_activity("ACGT" * 5)

    assert list(tools._tasks_df["name"]) == ["cellA", "cellB"]


@requires_real_grelu
def test_a_tasks_csv_without_a_name_column_is_rejected(tmp_path):
    from agenticcre.tools.grelu_tools import GReLUTools

    csv_path = tmp_path / "tasks.csv"
    csv_path.write_text("label,assay\ncellA,MPRA\n", encoding="utf-8")

    cm.register_custom_model(
        "tiny-bad-csv", "human", "factory",
        factory="tests.unit.test_custom_models:build_tiny_model",
        seq_len=20, tasks_csv=str(csv_path),
    )
    tools = GReLUTools(model="tiny-bad-csv", organism="human", device="cpu")
    with pytest.raises(ValueError, match="no 'name' column"):
        tools.predict_activity("ACGT" * 5)


@requires_real_grelu
def test_a_factory_returning_a_bare_module_without_tasks_is_rejected():
    from agenticcre.tools.grelu_tools import GReLUTools

    cm.register_custom_model(
        "tiny-no-tasks", "human", "factory",
        factory="tests.unit.test_custom_models:build_tiny_model", seq_len=20,
    )
    tools = GReLUTools(model="tiny-no-tasks", organism="human", device="cpu")
    with pytest.raises(ValueError, match="must declare 'tasks' or 'tasks_csv'"):
        tools.predict_activity("ACGT" * 5)


@requires_real_grelu
def test_a_factory_that_cannot_be_imported_names_the_module():
    # Marked like the rest: load_model_from_config resolves grelu.lightning
    # before it imports the factory, so under tests/grelu_stub.py this raises
    # ModelRuntimeUnavailable instead of reaching the import error.
    from agenticcre.tools.grelu_tools import GReLUTools

    cm.register_custom_model(
        "tiny-missing", "human", "factory",
        factory="no_such_module_here:build", seq_len=20, tasks=TINY_TASKS,
    )
    tools = GReLUTools(model="tiny-missing", organism="human", device="cpu")
    with pytest.raises(ValueError, match="no_such_module_here"):
        tools.predict_activity("ACGT" * 5)


@requires_real_grelu
def test_checkpoint_source_loads_a_local_file(tmp_path):
    """A .ckpt written here loads back through the registry, without network."""
    import torch

    from agenticcre.tools.grelu_tools import GReLUTools

    model = cm.adapt_torch_module(build_tiny_model(), tasks=TINY_TASKS, seq_len=20)
    checkpoint = {
        "state_dict": model.state_dict(),
        "hyper_parameters": dict(model.hparams),
        "pytorch-lightning_version": "2.0.0",
    }
    model.on_save_checkpoint(checkpoint)
    path = tmp_path / "tiny.ckpt"
    torch.save(checkpoint, path)

    cm.register_custom_model(
        "tiny-ckpt", "human", "checkpoint", path=str(path), genome="hg38",
    )
    tools = GReLUTools(model="tiny-ckpt", organism="human", device="cpu")
    result = tools.predict_activity("ACGT" * 5, celltypes=["cellA", "cellB"])

    assert result["total_tracks"] == 2
    assert len(result["filtered"]) == 2
    # seq_len was not declared, so it came from the checkpoint's data_params.
    assert tools.config["seq_len"] == 20


def test_checkpoint_load_asks_for_the_full_unpickler_when_lightning_allows_it(tmp_path):
    """A user-registered checkpoint is trusted, so ``weights_only`` is False.

    The test names the expected value as a literal and does not read it from
    the code under test. It needs no gReLU and no torch version.
    """
    seen = {}

    class NewLightning:
        @classmethod
        def load_from_checkpoint(cls, path, map_location=None, weights_only=None):
            seen["weights_only"] = weights_only
            return "loaded"

    ckpt = tmp_path / "m.ckpt"
    ckpt.write_bytes(b"")

    assert cm._load_local_checkpoint(NewLightning, ckpt, "cpu") == "loaded"
    assert seen == {"weights_only": False}


def test_checkpoint_load_relaxes_torch_load_for_an_older_lightning(tmp_path):
    """An older Lightning has no ``weights_only`` argument, so ``torch.load``
    is patched for the one call and restored after it, even on failure.

    The fake Lightning unpickles a whole ``nn.Sequential``. torch >= 2.6
    rejects that under its default, so the load succeeds only if the patch
    works.
    """
    torch = pytest.importorskip("torch")
    original = torch.load
    ckpt = tmp_path / "module.pt"
    torch.save(torch.nn.Sequential(torch.nn.Linear(2, 2)), ckpt)

    class OldLightning:
        @classmethod
        def load_from_checkpoint(cls, path, map_location=None):
            return torch.load(path, map_location=map_location)

    class FailingLightning:
        @classmethod
        def load_from_checkpoint(cls, path, map_location=None):
            raise RuntimeError("boom")

    loaded = cm._load_local_checkpoint(OldLightning, ckpt, "cpu")
    assert isinstance(loaded, torch.nn.Sequential)
    assert torch.load is original

    with pytest.raises(RuntimeError, match="boom"):
        cm._load_local_checkpoint(FailingLightning, ckpt, "cpu")
    assert torch.load is original


@requires_real_grelu
def test_checkpoint_source_names_a_missing_file():
    from agenticcre.tools.grelu_tools import GReLUTools

    cm.register_custom_model(
        "absent", "human", "checkpoint", path="/nonexistent/model.ckpt",
    )
    tools = GReLUTools(model="absent", organism="human", device="cpu")
    with pytest.raises(FileNotFoundError, match="/nonexistent/model.ckpt"):
        tools.predict_activity("ACGT" * 5)


# ---------------------------------------------------------------------------
# Provenance names the real origin of every source
# ---------------------------------------------------------------------------
#
# These do not carry ``requires_real_grelu``. Issue #610 was six crashes that a
# hosted runner never saw, because every test that reached the provenance block
# needed the real gReLU package and skipped there. A fake model injected into
# ``GReLUTools._model`` short-circuits ``_load_model``, so the record under test
# is reachable with no checkpoint, no network and no gReLU.


class _FixedBlockModel:
    """Stand-in whose ``predict_on_seqs`` returns a fixed per-track block."""

    def __init__(self, block):
        import numpy as np

        self._block = np.asarray(block, dtype=np.float32)
        self.transform = None

    def predict_on_seqs(self, seqs, device=None):
        return self._block


def _tools_with_fake_model(model: str, organism: str = "human", n_tasks: int = 2):
    """A ``GReLUTools`` for a registered entry, with the forward pass stubbed."""
    import numpy as np
    import pandas as pd

    from agenticcre.tools.grelu_tools import GReLUTools

    tools = GReLUTools(model=model, organism=organism, device="cpu")
    tools._tasks_df = pd.DataFrame({"name": [f"cell{i}" for i in range(n_tasks)]})
    tools._model = _FixedBlockModel(
        np.arange(n_tasks, dtype=np.float32).reshape(1, n_tasks, 1)
    )
    tools.config["seq_len"] = 20
    return tools


def test_provenance_of_a_factory_model_names_the_factory():
    """A factory model has no HuggingFace repo. Its origin is the dotted path."""
    cm.register_custom_model(
        "tiny-prov", "human", "factory",
        factory="tests.unit.test_custom_models:build_tiny_model",
        seq_len=20, tasks=TINY_TASKS,
    )
    prov = _tools_with_fake_model("tiny-prov").predict_activity("ACGT" * 5)["provenance"]

    assert prov["source"] == "factory"
    assert prov["factory"] == "tests.unit.test_custom_models:build_tiny_model"
    assert prov["registry_key"] == "tiny-prov/human"
    # Absent, not null. A null repo_id reads as "origin unknown", which is false.
    assert "repo_id" not in prov
    assert "filename" not in prov
    assert None not in prov.values()


def test_provenance_of_a_factory_model_records_a_tasks_csv(tmp_path):
    """``tasks_csv`` decides the track names, so it belongs in the record."""
    csv_path = tmp_path / "tasks.csv"
    csv_path.write_text("name,assay\ncellA,MPRA\ncellB,MPRA\n", encoding="utf-8")
    cm.register_custom_model(
        "tiny-prov-csv", "human", "factory",
        factory="tests.unit.test_custom_models:build_tiny_model",
        seq_len=20, tasks_csv=str(csv_path),
    )
    prov = _tools_with_fake_model("tiny-prov-csv").predict_activity("ACGT" * 5)[
        "provenance"
    ]

    assert prov["tasks_csv"] == str(csv_path)


def test_provenance_of_a_checkpoint_model_names_the_path():
    """A local checkpoint's origin is its path, and nothing else names it."""
    cm.register_custom_model(
        "ckpt-prov", "human", "checkpoint", path="/data/lab/tiny.ckpt",
    )
    prov = _tools_with_fake_model("ckpt-prov").predict_activity("ACGT" * 5)["provenance"]

    assert prov["source"] == "checkpoint"
    assert prov["path"] == "/data/lab/tiny.ckpt"
    assert prov["registry_key"] == "ckpt-prov/human"
    assert "repo_id" not in prov
    assert None not in prov.values()


def test_provenance_of_a_custom_huggingface_model_names_the_repo():
    cm.register_custom_model(
        "hf-prov", "human", "huggingface", repo_id="lab/cnn", filename="best.ckpt",
    )
    prov = _tools_with_fake_model("hf-prov").predict_activity("ACGT" * 5)["provenance"]

    assert prov["source"] == "huggingface"
    assert prov["repo_id"] == "lab/cnn"
    assert prov["filename"] == "best.ckpt"


def test_provenance_of_a_builtin_still_names_its_repo_and_filename():
    """The built-in record must not change. These are literals, as above."""
    import os

    import agenticcre.tools.grelu_tools as mod

    prov = _tools_with_fake_model("mpra-gosai").predict_activity("ACGT" * 5)[
        "provenance"
    ]

    assert prov["repo_id"] == "Genentech/human-mpra-gosai-2024-model"
    assert prov["filename"] == "model.ckpt"
    assert prov["source"] == "huggingface"
    assert prov["model_task_count"] == 2
    assert prov["module_file"] == os.path.abspath(mod.__file__)


def test_provenance_separates_two_models_that_share_one_factory():
    """Why ``registry_key`` is in the record and the factory path is not enough."""
    for name in ("share-a", "share-b"):
        cm.register_custom_model(
            name, "human", "factory",
            factory="tests.unit.test_custom_models:build_tiny_model",
            seq_len=20, tasks=TINY_TASKS,
        )
    first = _tools_with_fake_model("share-a").predict_activity("ACGT" * 5)["provenance"]
    second = _tools_with_fake_model("share-b").predict_activity("ACGT" * 5)["provenance"]

    assert first["factory"] == second["factory"]
    assert first["registry_key"] == "share-a/human"
    assert second["registry_key"] == "share-b/human"
    assert first != second


def test_the_unlocatable_axis_error_names_a_custom_models_origin():
    """That message asked the reader to check which checkpoint had loaded.

    It read ``repo_id`` unconditionally, so for a custom model it raised
    ``KeyError: 'repo_id'`` and the reader never saw the question.
    """
    import numpy as np
    import pandas as pd

    from agenticcre.tools.grelu_tools import GReLUTools

    cm.register_custom_model(
        "axis-prov", "human", "factory",
        factory="tests.unit.test_custom_models:build_tiny_model",
        seq_len=20, tasks=TINY_TASKS,
    )
    tools = GReLUTools(model="axis-prov", organism="human", device="cpu")
    tools._tasks_df = pd.DataFrame({"name": ["cellA", "cellB"]})
    # No axis of this block has length 2, the task count.
    tools._model = _FixedBlockModel(np.ones((1, 3, 7), dtype=np.float32))
    tools.config["seq_len"] = 20

    with pytest.raises(ValueError) as excinfo:
        tools.predict_activity("ACGT" * 5)

    message = str(excinfo.value)
    assert "Cannot locate the task axis" in message
    assert "tests.unit.test_custom_models:build_tiny_model" in message


# ---------------------------------------------------------------------------
# The agent-facing layer: a name a Python caller can pass must reach the schema
# ---------------------------------------------------------------------------

def _grelu_model_schemas():
    """Every tool schema whose ``model`` field can name a gReLU checkpoint.

    Discovered, not listed. The gReLU model field is declared across three
    modules, and a past fix to this family of schemas missed one of them, so a
    hand-written list would reproduce that failure: a tool added with an
    enumerated model field would simply not appear and nothing would fail.

    agenticcre.mcp.mammalian_server is deliberately not scanned. Its model
    vocabulary is closed by design and this change does not open it.
    """
    from agenticcre.mcp import optimization_server as opt
    from agenticcre.mcp import prediction_server as pred
    from agenticcre.sdk.tools.grelu_tools import GRELU_TOOL_SCHEMAS

    schemas = {
        schema["name"]: schema["input_schema"]
        for schema in GRELU_TOOL_SCHEMAS
        if "model" in schema["input_schema"]["properties"]
    }
    for module in (pred, opt):
        for value in vars(module).values():
            name = getattr(value, "name", None)
            schema = getattr(value, "input_schema", None)
            if not isinstance(name, str) or not isinstance(schema, dict):
                continue
            if "model" in schema.get("properties", {}):
                schemas[f"mcp:{name}"] = schema
    return schemas


def test_every_grelu_model_field_is_accounted_for():
    """Name the surface, so adding or removing a model-carrying tool shows up."""
    assert set(_grelu_model_schemas()) == {
        "grelu_predict",
        "grelu_list_celltypes",
        "grelu_optimize",
        "mcp:grelu_predict",
        "mcp:grelu_list_celltypes",
        "mcp:predict_activity",
        "mcp:filter_celltypes",
        "mcp:list_celltypes",
        "mcp:grelu_optimize",
        "mcp:optimize_sequence",
    }


@pytest.mark.parametrize("tool_name", sorted(_grelu_model_schemas()))
def test_model_field_is_not_a_closed_enum(tool_name):
    """A custom name must be passable. An enum of the built-ins forbids that."""
    field = _grelu_model_schemas()[tool_name]["properties"]["model"]
    assert "enum" not in field, (
        f"{tool_name} enumerates its model names, so a checkpoint registered in "
        f"configs/custom_models.yaml can never be passed to it."
    )
    assert "custom_models.yaml" in field["description"]


@pytest.mark.parametrize("tool_name", sorted(_grelu_model_schemas()))
def test_organism_field_is_not_a_closed_enum(tool_name):
    """A custom model declares its own organism, which may be neither of the two."""
    properties = _grelu_model_schemas()[tool_name]["properties"]
    if "organism" not in properties:
        pytest.skip(f"{tool_name} advertises no organism field")
    assert "enum" not in properties["organism"]


def test_predict_activity_routes_a_custom_name_to_grelu():
    from agenticcre.mcp import prediction_server as pred

    tool_name, payload, _ = pred._resolve_predict(
        {"sequence": "ACGT", "model": "grelu-lab-cnn", "organism": "human"}
    )
    assert tool_name == "grelu_predict"
    assert payload["model"] == "lab-cnn"


def test_list_celltypes_routes_a_custom_name_to_grelu(monkeypatch):
    from types import SimpleNamespace

    from agenticcre.mcp import prediction_server as pred

    seen = {}

    def grelu_list_celltypes(**kwargs):
        seen.update(kwargs)
        return {"total_tracks": 2}

    monkeypatch.setattr(
        pred, "_get_grelu",
        lambda: SimpleNamespace(grelu_list_celltypes=grelu_list_celltypes),
    )
    pred._dispatch_list_celltypes({"model": "grelu-lab-cnn", "organism": "human"})
    assert seen == {"model": "lab-cnn", "organism": "human"}


@pytest.mark.asyncio
async def test_optimize_sequence_routes_a_custom_name_to_grelu(monkeypatch):
    from agenticcre.mcp import optimization_server as opt

    sent = []

    async def execute(tool_name, payload, **kwargs):
        sent.append((tool_name, dict(payload)))
        return {"best_sequence": "ACGT"}

    monkeypatch.setattr(opt, "execute_with_slurm", execute)
    await opt.optimize_sequence_mcp.handler(
        {"target_celltype": "cellA", "model": "grelu-lab-cnn", "organism": "human"}
    )
    assert sent == [
        ("grelu_optimize", {"target_celltype": "cellA", "model": "lab-cnn",
                            "organism": "human"}),
    ]


@pytest.mark.asyncio
async def test_unknown_dispatcher_name_still_raises(monkeypatch):
    from agenticcre.mcp import optimization_server as opt
    from agenticcre.mcp import prediction_server as pred

    with pytest.raises(ValueError, match="Unknown model"):
        pred._resolve_predict({"sequence": "ACGT", "model": "enformer"})
    with pytest.raises(ValueError, match="Unknown model"):
        await opt.optimize_sequence_mcp.handler(
            {"target_celltype": "cellA", "model": "enformer"}
        )


def test_list_models_reports_builtin_and_custom():
    from agenticcre.sdk.tools.grelu_tools import grelu_list_models

    cm.register_custom_model(
        "lab-cnn", "human", "huggingface", repo_id="lab/cnn", description="mine",
    )
    report = grelu_list_models()

    assert report["builtin_count"] == 4
    assert report["custom_count"] == 1
    names = {(entry["model"], entry["organism"]) for entry in report["models"]}
    assert ("borzoi", "mouse") in names
    assert ("lab-cnn", "human") in names
    assert "grelu-lab-cnn" in report["dispatcher_names"]


@pytest.mark.asyncio
async def test_list_models_mcp_tool_returns_the_same_report():
    import json

    from agenticcre.mcp import prediction_server as pred

    cm.register_custom_model("lab-cnn", "human", "huggingface", repo_id="lab/cnn")
    out = await pred.list_models_mcp.handler({})
    body = json.loads(out["content"][0]["text"])

    assert body["custom_count"] == 1
    assert "grelu-lab-cnn" in body["dispatcher_names"]


@requires_real_grelu
def test_yaml_registration_reaches_the_sdk_wrapper(monkeypatch, tmp_path):
    """The whole path: a YAML file, a factory outside the package, grelu_predict."""
    from agenticcre.sdk.tools.grelu_tools import (
        grelu_list_celltypes,
        grelu_predict,
        reset_grelu_tools_instances,
    )

    (tmp_path / "labmodel.py").write_text(
        "from torch import nn\n"
        "def build():\n"
        "    return nn.Sequential(nn.Flatten(start_dim=1), nn.Linear(80, 2))\n",
        encoding="utf-8",
    )
    config = tmp_path / "custom_models.yaml"
    config.write_text("""
models:
  - name: lab-cnn
    organism: human
    source: factory
    factory: labmodel:build
    seq_len: 20
    genome: hg38
    tasks:
      - name: K562
      - name: HepG2
""", encoding="utf-8")

    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setattr(cm, "default_config_path", lambda: config)
    cm.clear_custom_models()
    reset_grelu_tools_instances()

    assert grelu_list_celltypes(model="lab-cnn", organism="human", device="cpu")[
        "total_tracks"
    ] == 2
    result = grelu_predict(
        "ACGT" * 5, model="lab-cnn", organism="human",
        celltypes=["K562"], device="cpu",
    )
    assert list(result["filtered"]) == ["[0] K562"]
    reset_grelu_tools_instances()


@requires_real_grelu
def test_ism_optimization_runs_against_a_custom_model(tmp_path):
    """grelu.design.evolve reaches a custom model. No network, no GPU."""
    from agenticcre.sdk.tools.grelu_tools import (
        grelu_optimize,
        reset_grelu_tools_instances,
    )

    cm.register_custom_model(
        "tiny-opt", "human", "factory",
        factory="tests.unit.test_custom_models:build_tiny_model",
        seq_len=20, tasks=TINY_TASKS,
    )
    reset_grelu_tools_instances()

    result = grelu_optimize(
        target_celltype="cellA", off_target_celltypes=["cellB"],
        model="tiny-opt", organism="human",
        start_sequence="ACGT" * 5, element_length=8, max_iterations=1,
        device="cpu", num_workers=0, verbose=False,
        output_csv=str(tmp_path / "trajectory.csv"),
    )

    assert result["model"] == "tiny-opt"
    assert result["target_indices"] == [0]
    assert result["off_target_indices"] == [1]
    assert len(result["best_sequence"]) == 20
    # objective='difference' is mean(target) - max(off-target).
    assert result["best_score"] == pytest.approx(
        result["target_mean_final"] - result["background_mean_final"], abs=1e-5,
    )
    assert (tmp_path / "trajectory.csv").is_file()
    reset_grelu_tools_instances()


@requires_real_grelu
def test_two_custom_models_load_in_one_process():
    """GReLUTools holds its model per instance, so two coexist."""
    from agenticcre.tools.grelu_tools import GReLUTools

    cm.register_custom_model(
        "tiny-a", "human", "factory",
        factory="tests.unit.test_custom_models:build_tiny_model",
        seq_len=20, tasks=TINY_TASKS,
    )
    cm.register_custom_model(
        "tiny-b", "human", "factory",
        factory="tests.unit.test_custom_models:build_tiny_model",
        seq_len=20, tasks=[{"name": "cellC"}, {"name": "cellD"}],
    )

    first = GReLUTools(model="tiny-a", organism="human", device="cpu")
    second = GReLUTools(model="tiny-b", organism="human", device="cpu")
    first.predict_activity("ACGT" * 5)
    second.predict_activity("ACGT" * 5)

    assert list(first._tasks_df["name"]) == ["cellA", "cellB"]
    assert list(second._tasks_df["name"]) == ["cellC", "cellD"]
    assert first._model is not second._model
