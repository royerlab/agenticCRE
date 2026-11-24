"""
Regression tests for the gReLU wrapper's unenforced task-axis invariant, its
undisclosed objective aggregation, and its silent truncation and clamping.

Each test pins one behaviour that a cre-designbench armA run exercised.

What those runs show, stated only as far as it was verified:

- A prediction whose task count did not match the model's 204-row tasks
  DataFrame was returned as a plausible score (``total_tracks: 1``,
  ``std: 0.0``, ``success: true``), and every explicit track index then raised
  the bare ``"index 66 is out of bounds for axis 0 with size 1"``. The
  invariant ``len(pooled) == len(self._tasks_df)`` was never checked. Why the
  block was wrong in that session is not established, and these tests do not
  claim to explain it: they pin the invariant only.
- The objective aggregation (``on_aggfunc="mean"`` / ``off_aggfunc="max"``)
  was hardcoded and appeared nowhere in the result, so a reported
  ``best_score -1831.4776 = 2550.80 - 4382.28`` could not be reproduced from
  the payload.
- A list call carried ``filtered_count: 330`` with 200 rows in ``tracks``, and
  the agent read those rows as the complete set.
- Five of six celltype labels resolved and the whole forward pass was
  discarded over the sixth.
- ``batch_size=8`` was requested with ``verbose=False``, and the run's
  150-batch DataLoaders over 600 candidates show the clamp fired at 4. The
  only line that named it was suppressed.

These use a hand-built fake model, so they need neither a GPU nor a
checkpoint.
"""

from __future__ import annotations

import os

import numpy as np
import pandas as pd
import pytest

# gReLU is a heavy, conda-only dependency. The stand-in supplies the modules
# these tests reach; a gReLu env still runs against the real package.
from tests.grelu_stub import ensure_grelu

ensure_grelu()

from agenticcre.tools.grelu_tools import GReLUTools  # noqa: E402


# ---------------------------------------------------------------------------
# Helpers - inject a fake model so `_load_model` short-circuits (no checkpoint,
# no torch CUDA, no network).
# ---------------------------------------------------------------------------

class _FakeModel:
    """Minimal stand-in whose `predict_on_seqs` returns a fixed-shape block."""

    def __init__(self, block: np.ndarray):
        self._block = np.asarray(block, dtype=np.float32)
        self.transform = None

    def predict_on_seqs(self, seqs, device=0):
        n = len(seqs) if isinstance(seqs, (list, tuple)) else 1
        if self._block.shape[0] == 1 and n != 1:
            return np.repeat(self._block, n, axis=0)
        return self._block

    # `optimize_sequence` restores the model's prior transform on every exit.
    def reset_transform(self):
        self.transform = None

    def add_transform(self, transform):
        self.transform = transform


def _tools_with(tasks_df, block, model: str = "catlas") -> GReLUTools:
    tools = GReLUTools(model=model, organism="human", device="cpu")
    tools._model = _FakeModel(block)
    tools._tasks_df = tasks_df
    tools.config["seq_len"] = 200
    return tools


def _catlas_tasks(n: int = 204) -> pd.DataFrame:
    """204 CATlas-shaped rows; index 66 is the Hepatocyte track."""
    names = [f"Cell Type {i}" for i in range(n)]
    names[66] = "Hepatocyte"
    names[72] = "V Cardiomyocyte"
    names[73] = "A Cardiomyocyte"
    return pd.DataFrame({"name": names, "cell type": names})


# ===========================================================================
# The task-axis invariant is enforced instead of assumed
# ===========================================================================

def test_task_count_mismatch_raises_instead_of_returning_a_length_1_score():
    """The observed condition: pooled length 1 against a 204-row tasks_df.

    Unpatched, this call returned ``total_tracks == 1`` with ``std == 0.0`` and
    no error, a plausible score for a quantity nobody asked for. Patched, it
    must name the model and the task count and refuse.
    """
    tasks = _catlas_tasks()
    # A block the old code pooled to length 1, whose last axis is not 204.
    block = np.linspace(0.01, 0.99, 7, dtype=np.float32).reshape(1, 1, 7)
    tools = _tools_with(tasks, block)

    with pytest.raises(ValueError) as excinfo:
        tools.predict_activity("A" * 200)

    msg = str(excinfo.value)
    assert "catlas" in msg and "human" in msg
    assert "204" in msg
    assert "(1, 1, 7)" in msg


def test_task_count_mismatch_raises_before_the_bare_numpy_indexerror():
    """`celltypes=[66]` must not raise "index 66 is out of bounds ... size 1".

    Two logged steps carried exactly that string with no context. The second
    passed the string "Hepatocyte", which resolved to index 66 against the
    204-row tasks_df in the same call whose pooled vector had length 1.
    """
    tasks = _catlas_tasks()
    block = np.linspace(0.01, 0.99, 7, dtype=np.float32).reshape(1, 1, 7)
    tools = _tools_with(tasks, block)

    for query in ([66], ["Hepatocyte"]):
        with pytest.raises(ValueError) as excinfo:
            tools.predict_activity("A" * 200, celltypes=query)
        msg = str(excinfo.value)
        assert "204" in msg
        assert "out of bounds" not in msg


def test_task_axis_is_resolved_not_positional():
    """A (N, Length, Tasks) block must still yield one value per track."""
    tasks = _catlas_tasks()
    per_track = np.linspace(0.01, 0.99, len(tasks), dtype=np.float32)
    # (N=1, Length=3, Tasks=204); the length-sum must give 3x per_track.
    block = np.repeat(per_track.reshape(1, 1, len(tasks)), 3, axis=1)
    tools = _tools_with(tasks, block)

    result = tools.predict_activity("A" * 200)

    assert result["total_tracks"] == len(tasks)
    assert result["summary"]["std"] > 0.0
    assert result["summary"]["max"] == pytest.approx(3 * float(per_track.max()), rel=1e-5)


def test_two_dimensional_block_with_no_length_axis_passes_through():
    """A head that already returns (N, Tasks) must not be pooled again."""
    tasks = _catlas_tasks()
    per_track = np.linspace(0.01, 0.99, len(tasks), dtype=np.float32)
    tools = _tools_with(tasks, per_track.reshape(1, len(tasks)))

    result = tools.predict_activity("A" * 200)

    assert result["total_tracks"] == len(tasks)
    assert result["summary"]["max"] == pytest.approx(float(per_track.max()), rel=1e-5)


def test_ambiguous_axes_are_read_as_tasks_then_length():
    """Documented tie-break: axes 1 and 2 both equal the task count.

    Such a block is read as (N, Tasks, Length), matching gReLU's documented
    order, so the length axis is the last one.
    """
    tasks = pd.DataFrame({"name": ["K562", "HepG2", "SKNSH"]})
    block = np.array(
        [[[1.0, 2.0, 3.0],
          [10.0, 20.0, 30.0],
          [100.0, 200.0, 300.0]]], dtype=np.float32
    )  # (1, 3, 3)
    tools = _tools_with(tasks, block, model="mpra-gosai")

    result = tools.predict_activity("A" * 200, celltypes=[0, 1, 2])

    # Row sums (tasks-first) are 6 / 60 / 600; column sums would be 111/222/333.
    assert sorted(result["filtered"].values()) == [6.0, 60.0, 600.0]


def test_unlocatable_task_axis_raises_instead_of_guessing():
    """No axis matches the task count: refuse, do not return a wrong quantity."""
    tasks = _catlas_tasks()
    tools = _tools_with(tasks, np.ones((1, 7, 9), dtype=np.float32))

    with pytest.raises(ValueError, match="Cannot locate the task axis"):
        tools.predict_activity("A" * 200)


def test_predict_result_carries_serving_provenance():
    """A shape check alone cannot tell a right block from a wrong one.

    A block whose last axis happened to be 204 would pass the invariant and
    return 204 plausible-but-wrong numbers, so the result must name the
    checkpoint and the module that produced it.
    """
    import agenticcre.tools.grelu_tools as mod

    tasks = _catlas_tasks()
    per_track = np.linspace(0.01, 0.99, len(tasks), dtype=np.float32)
    tools = _tools_with(tasks, per_track.reshape(1, len(tasks), 1))

    result = tools.predict_activity("A" * 200)
    prov = result["provenance"]

    assert prov["repo_id"] == "Genentech/human-atac-catlas-model"
    assert prov["filename"] == "model.ckpt"
    assert prov["model_task_count"] == 204
    assert prov["module_file"] == os.path.abspath(mod.__file__)
    assert result["aggregate_length"] == "sum"


def test_aggregate_length_error_names_every_value_it_accepts():
    """An error message may not reject a value the code accepts.

    The message is derived from ``_LENGTH_AGGFUNCS`` instead of restated, so
    adding a name to the table cannot leave the message behind.
    """
    from agenticcre.tools.grelu_tools import _LENGTH_AGGFUNCS

    tasks = _catlas_tasks()
    per_track = np.linspace(0.01, 0.99, len(tasks), dtype=np.float32)
    tools = _tools_with(tasks, per_track.reshape(1, len(tasks), 1))

    # Every name in the table works...
    for name in _LENGTH_AGGFUNCS:
        assert tools.predict_activity(
            "A" * 200, aggregate_length=name
        )["total_tracks"] == 204

    # ...and the rejection message names all of them, not a stale subset.
    with pytest.raises(ValueError) as excinfo:
        tools.predict_activity("A" * 200, aggregate_length="median")
    msg = str(excinfo.value)
    for name in _LENGTH_AGGFUNCS:
        assert name in msg, name


def test_length_aggfunc_table_matches_every_published_mcp_enum():
    """The tool schema must not reject a value the code accepts, or vice versa.

    Four tool schemas publish an `aggregate_length` enum that reaches
    `GReLUTools.predict_activity`. A name added to the table without a schema
    edit would be accepted by the code and refused by the tool contract.
    """
    import json
    from pathlib import Path

    import agenticcre.mcp.mammalian_server as mammalian_server
    import agenticcre.mcp.prediction_server as prediction_server
    import agenticcre.sdk.tools.mammalian_tools as mammalian_tools
    from agenticcre.tools.grelu_tools import _LENGTH_AGGFUNCS

    modules = [prediction_server, mammalian_server, mammalian_tools]
    found = 0
    for module in modules:
        source = Path(module.__file__).read_text(encoding="utf-8")
        # Every `enum` list that sits in an `aggregate_length` property block.
        for chunk in source.split('"aggregate_length": {')[1:]:
            enum_text = chunk.split('"enum":', 1)[1].split("]", 1)[0] + "]"
            enum = json.loads(enum_text)
            assert sorted(enum) == sorted(_LENGTH_AGGFUNCS), (module.__name__, enum)
            found += 1

    # The guard must fire on something, and on every site: a parser that
    # matches nothing would pass silently.
    assert found == 4, f"expected 4 aggregate_length enums, found {found}"


# ===========================================================================
# Truncation is disclosed, and the disclosure explains itself
# ===========================================================================

def test_list_celltypes_reports_truncation():
    """The observed condition: filtered_count 330 with 200 rows returned."""
    tasks = pd.DataFrame({"name": [f"skeletal muscle track {i}" for i in range(330)]})
    tools = _tools_with(tasks, np.ones((1, 330, 1), dtype=np.float32))

    out = tools.list_celltypes(contains="muscle", max_rows=200)

    assert out["filtered_count"] == 330
    assert out["returned_count"] == 200
    assert out["max_rows"] == 200
    assert out["truncated"] is True
    assert len(out["tracks"]) == 200


def test_list_celltypes_not_truncated_when_everything_fits():
    """Negative case, so `truncated` cannot be hardcoded True."""
    tasks = _catlas_tasks(204)
    tools = _tools_with(tasks, np.ones((1, 204, 1), dtype=np.float32))

    out = tools.list_celltypes(max_rows=220)

    assert out["filtered_count"] == 204
    assert out["returned_count"] == 204
    assert out["max_rows"] == 220
    assert out["truncated"] is False


def test_truncation_note_travels_with_the_truncated_payload():
    """`truncated: true` alone was already missed once.

    A run received filtered_count 330 with 200 rows and concluded "no RNA
    skeletal-muscle tracks". A boolean nobody is told to read does not prevent
    that; a sentence sitting next to the rows does.
    """
    tasks = pd.DataFrame({"name": [f"skeletal muscle track {i}" for i in range(330)]})
    tools = _tools_with(tasks, np.ones((1, 330, 1), dtype=np.float32))

    out = tools.list_celltypes(contains="muscle", max_rows=200)

    note = out["truncation_note"]
    assert "returned_count" in note and "filtered_count" in note
    assert "max_rows" in note
    # It must say what NOT to conclude, which is the actual error.
    assert "absent" in note.lower()


def test_no_truncation_note_when_nothing_was_cut():
    """Negative case: the note may not be unconditional, or it means nothing."""
    tools = _tools_with(_catlas_tasks(204), np.ones((1, 204, 1), dtype=np.float32))

    out = tools.list_celltypes(max_rows=220)

    assert out["truncated"] is False
    assert "truncation_note" not in out


def test_list_celltypes_wrapper_docstring_names_the_truncation_keys():
    """The docstring IS the tool description the MCP server publishes.

    `grelu_list_celltypes` is what the prediction server exposes, and its
    `Returns:` block listed none of the truncation keys. A disclosure the tool
    contract never mentions is one the agent has no documented reason to read.
    """
    from agenticcre.sdk.tools.grelu_tools import grelu_list_celltypes

    doc = grelu_list_celltypes.__doc__ or ""
    for key in ("returned_count", "max_rows", "truncated", "truncation_note"):
        assert key in doc, key


# ===========================================================================
# A partial celltype resolution keeps what resolved
# ===========================================================================

_SIX_LABELS = ["muscle", "myo", "hepato", "neuron", "cardiac", "T cell"]


def _six_label_tasks() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "name": [
                "Skeletal Muscle Cell",   # muscle
                "Myotube",                # myo
                "Hepatocyte",             # hepato
                "Neuron",                 # neuron
                "Cardiac Fibroblast",     # cardiac
                "Naive B lymphocyte",     # nothing matches 'T cell'
            ]
        }
    )


def _six_label_tools() -> GReLUTools:
    tasks = _six_label_tasks()
    per_track = (np.arange(len(tasks), dtype=np.float32) + 1.0) / 10.0
    return _tools_with(tasks, per_track.reshape(1, len(tasks), 1))


def test_five_of_six_labels_resolve_and_the_miss_is_named():
    """A run asked for six labels, ran an 8.06 s forward pass, then discarded
    all five resolved index sets over the sixth."""
    tools = _six_label_tools()

    result = tools.predict_activity("A" * 200, celltypes=list(_SIX_LABELS))

    assert result["unresolved_celltypes"] == ["T cell"]
    assert result["filtered_indices"] == [0, 1, 2, 3, 4]
    # Each of the five labels resolves on its own: five index sets, not one
    # lucky match that happens to cover the union.
    for label in _SIX_LABELS[:-1]:
        idx, unresolved = tools._resolve_celltypes_partial([label])
        assert idx and not unresolved, label


def test_all_labels_unresolved_still_raises():
    tools = _six_label_tools()

    with pytest.raises(ValueError, match="No track matches any celltype query"):
        tools.predict_activity("A" * 200, celltypes=["T cell", "podocyte"])


def test_partial_panel_note_travels_with_the_partial_result():
    """A bare list of strings does not say what the caller must not conclude.

    A caller that ignores `unresolved_celltypes` reports specificity over a
    panel missing cell types it believes it checked. The note carries that
    instruction in the payload, where it is read.
    """
    tools = _six_label_tools()

    result = tools.predict_activity("A" * 200, celltypes=list(_SIX_LABELS))

    note = result["celltype_coverage_note"]
    assert "unresolved_celltypes" in note
    assert "specificity" in note.lower()
    assert "list_celltypes" in note


def test_no_partial_panel_note_when_every_label_resolves():
    """Negative case, so the note cannot be attached unconditionally."""
    tools = _six_label_tools()

    result = tools.predict_activity("A" * 200, celltypes=list(_SIX_LABELS[:-1]))

    assert "unresolved_celltypes" not in result
    assert "celltype_coverage_note" not in result


def test_caller_errors_still_raise_rather_than_becoming_unresolved():
    """An out-of-range index and an empty query are caller errors, not misses.

    Routing either into `unresolved` would turn a typo into a silently smaller
    panel.
    """
    tools = _six_label_tools()

    with pytest.raises(ValueError, match="out of range"):
        tools._resolve_celltypes_partial([99])
    with pytest.raises(ValueError, match="empty or whitespace"):
        tools._resolve_celltypes_partial(["   "])


def test_strict_resolver_keeps_its_message_and_is_what_optimize_uses():
    """The partial path must not leak into the objective.

    An unresolved target or off-target label still raises, so ISM never
    silently optimises a panel that is missing a cell type the caller asked
    for.
    """
    from unittest.mock import patch

    tools = _six_label_tools()

    with pytest.raises(ValueError, match=r"No track matches celltype query 'T cell'"):
        tools._resolve_celltypes(["hepato", "T cell"])

    def fake_evolve(**kwargs):
        raise AssertionError("evolve must not run when a label is unresolved")

    with patch("grelu.design.evolve", side_effect=fake_evolve):
        with pytest.raises(ValueError, match=r"No track matches celltype query 'T cell'"):
            tools.optimize_sequence(
                target_celltypes=["hepato", "T cell"],
                off_target_celltypes=["neuron"],
                start_sequence="A" * 200,
                max_iterations=1,
                verbose=False,
            )
        with pytest.raises(ValueError, match=r"No track matches celltype query 'T cell'"):
            tools.optimize_sequence(
                target_celltypes=["hepato"],
                off_target_celltypes=["neuron", "T cell"],
                start_sequence="A" * 200,
                max_iterations=1,
                verbose=False,
            )


def test_predict_wrapper_docstring_names_the_partial_panel_keys():
    """`grelu_predict`'s docstring is the MCP tool description the agent sees."""
    from agenticcre.sdk.tools.grelu_tools import grelu_predict

    doc = grelu_predict.__doc__ or ""
    for key in ("unresolved_celltypes", "celltype_coverage_note", "provenance"):
        assert key in doc, key


# ===========================================================================
# The objective aggregation is disclosed, and its default does not move
# ===========================================================================

def _spec_tasks() -> pd.DataFrame:
    labels = ["V Cardiomyocyte", "A Cardiomyocyte", "Hepatocyte",
              "Neuron", "Fibroblast"]
    return pd.DataFrame({"name": labels, "cell type": labels})


def _spec_tools() -> GReLUTools:
    vals = np.array([4.0, 1.0, 2.0, 3.0, 5.0], dtype=np.float32)
    # (N=1, Tasks=5, Length=2), halved so the length-sum reproduces `vals`.
    block = np.repeat((vals / 2.0).reshape(1, 5, 1), 2, axis=2)
    return _tools_with(_spec_tasks(), block, model="mpra-gosai")


def _evolve_df(seq: str = "A" * 200):
    return pd.DataFrame(
        [
            {"iter": 0, "seq": seq, "prediction_score": -0.60,
             "position": -1, "allele": None},
            {"iter": 1, "seq": ("C" + seq[1:]), "prediction_score": -0.55,
             "position": 10, "allele": "C"},
        ]
    )


def _run_optimize(tools, tmp_path, **kwargs):
    from unittest.mock import patch

    captured = {}

    def fake_evolve(**kw):
        captured.update(kw)
        return _evolve_df(kw["seqs"][0])

    with patch("grelu.design.evolve", side_effect=fake_evolve):
        result = tools.optimize_sequence(
            target_celltypes=kwargs.pop("target_celltypes", [0, 1]),
            off_target_celltypes=kwargs.pop("off_target_celltypes", [2, 3, 4]),
            start_sequence=kwargs.pop("start_sequence", "A" * 200),
            max_iterations=1,
            output_csv=str(tmp_path / "traj.csv"),
            verbose=False,
            **kwargs,
        )
    return result, captured


def test_aggfunc_default_does_not_move(tmp_path):
    """With no arguments the objective stays mean-on / max-off.

    A real CATlas target set was ["V Cardiomyocyte", "A Cardiomyocyte"], two
    distinct cell types on an unstranded 204-cell-type model, so a default
    flip to max would silently turn "both chambers must rise" into "either
    chamber suffices". The default is pinned here on purpose.
    """
    result, captured = _run_optimize(_spec_tools(), tmp_path)
    transform = captured["prediction_transform"]

    assert (transform.on_aggfunc, transform.off_aggfunc) == ("mean", "max")
    assert (result["on_aggfunc"], result["off_aggfunc"]) == ("mean", "max")
    # The reported aggregate follows the same pair: mean(4,1)=2.5, max(2,3,5)=5.
    assert result["target_mean_final"] == pytest.approx(2.5, rel=1e-5)
    assert result["background_mean_final"] == pytest.approx(5.0, rel=1e-5)


def test_the_names_match_the_callables_grelu_resolved(tmp_path):
    """Needs the real package: the stand-in does not build Aggregate transforms.

    gReLU keeps no record of the aggfunc names, so the result could name one
    pair while the transform scored another. Read the callables back out.
    """
    grelu_utils = pytest.importorskip("grelu.utils")

    _, captured = _run_optimize(_spec_tools(), tmp_path)
    transform = captured["prediction_transform"]
    if not hasattr(transform, "on_transform"):
        pytest.skip("gReLU stand-in in use; Aggregate transforms not built")
    assert transform.on_transform.task_aggfunc is grelu_utils.get_aggfunc(
        "mean", tensor=True
    )
    assert transform.off_transform.task_aggfunc is grelu_utils.get_aggfunc(
        "max", tensor=True
    )

    _, captured = _run_optimize(_spec_tools(), tmp_path, on_aggfunc="max")
    transform = captured["prediction_transform"]
    assert transform.on_transform.task_aggfunc is grelu_utils.get_aggfunc(
        "max", tensor=True
    )


def test_aggfuncs_are_caller_settable(tmp_path):
    """Passing max/max must reach the transform and the result."""
    result, captured = _run_optimize(
        _spec_tools(), tmp_path, on_aggfunc="max", off_aggfunc="max"
    )
    transform = captured["prediction_transform"]

    assert (transform.on_aggfunc, transform.off_aggfunc) == ("max", "max")
    assert (result["on_aggfunc"], result["off_aggfunc"]) == ("max", "max")
    assert result["target_mean_final"] == pytest.approx(4.0, rel=1e-5)


def test_unknown_aggfunc_fails_loudly(tmp_path):
    tools = _spec_tools()
    with pytest.raises(ValueError, match="on_aggfunc must be one of"):
        _run_optimize(tools, tmp_path, on_aggfunc="median")
    with pytest.raises(ValueError, match="off_aggfunc must be one of"):
        _run_optimize(tools, tmp_path, off_aggfunc="median")


def test_task_aggfunc_table_matches_what_grelu_accepts():
    """Neither wider nor narrower than `grelu.utils.get_aggfunc`.

    A table narrower than the library refuses a valid configuration; a wider
    one passes a name gReLU raises on.
    """
    grelu_utils = pytest.importorskip("grelu.utils")
    from agenticcre.tools.grelu_tools import _TASK_AGGFUNCS

    for name in _TASK_AGGFUNCS:
        assert callable(grelu_utils.get_aggfunc(name, tensor=True)), name
    for name in ("median", "std", ""):
        assert name not in _TASK_AGGFUNCS
        with pytest.raises(NotImplementedError):
            grelu_utils.get_aggfunc(name, tensor=True)


def test_trajectory_csv_names_its_aggfuncs(tmp_path):
    """Without this, a max reads as target_mean with nothing separating an old
    CSV from a new one."""
    import csv

    csv_path = tmp_path / "traj.csv"

    _run_optimize(_spec_tools(), tmp_path)
    with open(csv_path, newline="") as f:
        rows = list(csv.DictReader(f))
    assert rows and all(
        (r["on_aggfunc"], r["off_aggfunc"]) == ("mean", "max") for r in rows
    )

    _run_optimize(_spec_tools(), tmp_path, on_aggfunc="max")
    with open(csv_path, newline="") as f:
        rows = list(csv.DictReader(f))
    assert all(
        (r["on_aggfunc"], r["off_aggfunc"]) == ("max", "max") for r in rows
    )


def test_ism_viewer_still_parses_the_trajectory_csv(tmp_path):
    """The added columns must not break cli/ism_viewer.py's _COLUMN_MAP."""
    from agenticcre.cli.ism_viewer import ISMViewer

    csv_path = tmp_path / "traj.csv"
    _run_optimize(_spec_tools(), tmp_path)

    viewer = ISMViewer(str(csv_path), metric="log_gap")
    rounds = viewer.poll_once()

    assert len(rounds) == 2
    assert rounds[0].target_mean == pytest.approx(2.5, rel=1e-5)
    assert rounds[0].background_mean == pytest.approx(5.0, rel=1e-5)


# ===========================================================================
# The implicit background and the batch_size clamp announce themselves
# ===========================================================================

def test_implicit_off_target_set_is_recorded(tmp_path):
    """A CATlas run against all 202 non-target tracks finished with
    T=0.9999895, B=0.9999983 and best_score -8.8e-06, and no error."""
    result, _ = _run_optimize(
        _spec_tools(), tmp_path, off_target_celltypes=None
    )
    assert result["off_target_source"] == "all_other_tracks"
    assert len(result["off_target_indices"]) == 3

    result2, _ = _run_optimize(_spec_tools(), tmp_path)
    assert result2["off_target_source"] == "explicit"


def _borzoi_tools() -> GReLUTools:
    tasks = pd.DataFrame(
        {"name": [f"t{i}" for i in range(5)],
         "description": [f"t{i}" for i in range(5)]}
    )
    vals = np.arange(1, 6, dtype=np.float32)
    block = np.repeat((vals / 2.0).reshape(1, 5, 1), 2, axis=2)
    tools = GReLUTools(model="borzoi", organism="human", device="cpu")
    tools._model = _FakeModel(block)
    tools._tasks_df = tasks
    return tools


def _run_borzoi(tools, tmp_path, batch_size):
    from unittest.mock import patch

    seq = "A" * tools.config["seq_len"]
    captured = {}

    def fake_evolve(**kw):
        captured.update(kw)
        return _evolve_df(seq)

    with patch("grelu.design.evolve", side_effect=fake_evolve):
        result = tools.optimize_sequence(
            target_celltypes=[0],
            off_target_celltypes=[1, 2],
            start_sequence=seq,
            max_iterations=1,
            output_csv=str(tmp_path / "traj.csv"),
            batch_size=batch_size,
            verbose=False,
        )
    return result, captured


def test_batch_size_clamp_is_printed_and_recorded(tmp_path, capsys):
    """A driver requested batch_size=8 with verbose=False.

    The run log's 150-batch DataLoaders over 600 candidates show it ran at 4,
    and the only line that named the clamp was suppressed.
    """
    result, captured = _run_borzoi(_borzoi_tools(), tmp_path, batch_size=8)

    assert result["batch_size_requested"] == 8
    assert result["batch_size_effective"] == 4
    assert captured["batch_size"] == 4  # the value handed to grelu.design.evolve
    assert "batch_size clamped 8 -> 4" in capsys.readouterr().out


def test_no_clamp_no_print(tmp_path, capsys):
    """Negative case, so the test cannot pass by always printing."""
    result, captured = _run_borzoi(_borzoi_tools(), tmp_path, batch_size=4)

    assert result["batch_size_requested"] == 4
    assert result["batch_size_effective"] == 4
    assert captured["batch_size"] == 4
    assert "clamped" not in capsys.readouterr().out
