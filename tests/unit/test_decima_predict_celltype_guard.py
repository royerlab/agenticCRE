"""``decima_predict`` must refuse an unresolvable request, not return NaN.

TWO refusals live on this path, and they are different failures.

1. A stage OUTSIDE the configured checkpoint's vocabulary. The two zebrafish
   Decima checkpoints share no stage strings: Zebrahub spells single hours
   (``"16hpf"``), DanioCell spells hpf RANGES (``' 14-21'``). A Zebrahub string
   against the DanioCell checkpoint matched zero rows, and the call came back
   as a green zero-target/zero-background result. ``resolve_stage`` now raises
   ``StageVocabularyError`` first, before any model is built.

2. A stage that IS in the vocabulary, for a (cell type, stage) pair that has no
   head. ``filter_celltypes`` matches by exact equality against a sparse panel,
   so an absent pair is ordinary rather than exotic. Every optimizer guarded
   ``len(target_tasks) == 0`` and raised; ``decima_predict`` did not, and numpy
   makes that silent:

       predictions[empty].mean() = nan   (RuntimeWarning only)
       np.argmax([nan, 0.5, 0.2]) = 0    (the NaN wins)

   So an agent naming an absent pair received a normal-looking dict with NaN in
   ``target_mean`` and ``log_gap``, and any downstream ranking over those values
   selected the NaN.

``decima_predict`` is agent-facing, which is what makes both worth a hard error.
The fixtures below take their stage from the CONFIGURED checkpoint's own
vocabulary; the earlier literals ``"14hpf"`` / ``"16hpf"`` now exercise refusal
1 and so could never reach refusal 2.
"""
from __future__ import annotations

from unittest.mock import patch

import numpy as np
import pytest

from tests.grelu_stub import ensure_grelu

pytest.importorskip("torch")
# gReLU is conda-only and pulls a GPU stack, so it is not a dependency of this
# package. A module-level importorskip here hid this file from every CI run.
# The stand-in supplies the few pure helpers the code path reaches; a gReLu env
# still gets the real package.
ensure_grelu()

from agenticcre.sdk.tools import decima_tools  # noqa: E402

CELLTYPE = "midbrain-hindbrain boundary"


def _pin(monkeypatch, checkpoint: str):
    """Pin the CONFIGURED checkpoint. ``_detect_checkpoint`` is the documented
    seam for this (``decima_tools.py:226-236``); no checkpoint file is read."""
    monkeypatch.setattr(
        decima_tools,
        "_detect_checkpoint",
        lambda: {"checkpoint": checkpoint, "reason": "pinned by test", "path": None},
    )
    info = decima_tools.checkpoint_stage_vocabulary()
    assert info["checkpoint"] == checkpoint, "the pin did not take"
    assert info["vocabulary"], "pinned checkpoint published no vocabulary"
    return info


@pytest.fixture
def daniocell(monkeypatch):
    """The checkpoint this batch drives."""
    return _pin(monkeypatch, "daniocell")


# ── the numpy behaviour the zero-head guard exists to prevent ─────────────

def test_empty_index_mean_is_a_silent_nan():
    """Documents why an empty task set cannot be allowed to reach the mean."""
    predictions = np.array([1.0, 2.0, 3.0, 4.0])
    with np.errstate(invalid="ignore"), pytest.warns(RuntimeWarning):
        value = predictions[np.array([], dtype=int)].mean()
    assert np.isnan(value)
    # and a NaN then wins any downstream selection
    assert int(np.argmax(np.array([np.nan, 0.5, 0.2]))) == 0


# ── refusal 1: a stage the configured checkpoint does not carry ───────────

def _other_checkpoint_stage(info) -> str:
    """A stage string from the OTHER checkpoint's vocabulary.

    Derived, not hardcoded, so this file says "the other checkpoint's
    spelling" rather than "16hpf is bad".
    """
    from agenticcre.sdk.prompts import ZEBRAHUB_DECIMA_TIMEPOINTS
    from agenticcre.sdk.tools.atlas_tools import DANIOCELL_STAGE_GROUPS

    other = (list(ZEBRAHUB_DECIMA_TIMEPOINTS)
             if info["checkpoint"] == "daniocell"
             else list(DANIOCELL_STAGE_GROUPS))
    allowed = {s.strip() for s in info["vocabulary"]}
    for stage in other:
        if stage.strip() not in allowed:
            return stage
    raise AssertionError("the two vocabularies overlap; this test is void")


@pytest.mark.parametrize("checkpoint", ["daniocell", "zebrahub"])
def test_a_stage_from_the_other_checkpoint_is_refused(monkeypatch, checkpoint):
    """The rule is "not in the CONFIGURED vocabulary", in both directions.

    Parametrised over both checkpoints on purpose: a one-sided test would pass
    just as well against a hardcoded ban on ``"16hpf"``, which is not the
    behaviour. What is pinned is that the stage is checked against whichever
    vocabulary is configured.
    """
    info = _pin(monkeypatch, checkpoint)
    stage = _other_checkpoint_stage(info)

    with pytest.raises(decima_tools.StageVocabularyError) as exc:
        decima_tools.decima_predict(
            sequence="ACGT" * 50, target_celltype=CELLTYPE, timepoint=stage,
        )
    message = str(exc.value)
    assert repr(stage) in message, "the error does not name the stage it refused"
    # Every label of the configured vocabulary is listed verbatim, so the caller
    # can fix the call from the error alone. Asserted over the vocabulary list
    # itself rather than over a phrase, which any rewording would satisfy.
    for label in info["vocabulary"]:
        assert repr(label) in message, f"vocabulary label {label!r} not listed"


def test_the_stage_is_refused_before_any_model_is_built(monkeypatch):
    """Refusal 1 fires ahead of the expensive work, and ahead of refusal 2.

    ``get_tools_instance`` loads the checkpoint. If a wrong stage got past it,
    the cost would be paid for an answer that is thrown away, and the failure
    would surface as the zero-head error, which names a different cause.
    """
    info = _pin(monkeypatch, "daniocell")
    stage = _other_checkpoint_stage(info)

    with patch.object(decima_tools, "get_tools_instance") as gd:
        with pytest.raises(decima_tools.StageVocabularyError):
            decima_tools.decima_predict(
                sequence="ACGT" * 50, target_celltype=CELLTYPE, timepoint=stage,
            )
    gd.assert_not_called()


def test_a_stage_vocabulary_error_is_still_a_value_error(monkeypatch):
    """Callers that catch ValueError keep catching it; the subclass only adds
    the ability to tell the two refusals apart.

    The caught exception has to be the VOCABULARY error. Catching a bare
    ValueError would also be satisfied by the zero-head refusal further down
    the function, which is a different cause with a different fix, so a test
    that stopped at ValueError would pass with the vocabulary check removed.
    """
    info = _pin(monkeypatch, "daniocell")
    assert issubclass(decima_tools.StageVocabularyError, ValueError)

    with patch.object(decima_tools, "get_tools_instance"):
        with pytest.raises(ValueError) as exc:
            decima_tools.decima_predict(
                sequence="ACGT" * 50, target_celltype=CELLTYPE,
                timepoint=_other_checkpoint_stage(info),
            )
    assert isinstance(exc.value, decima_tools.StageVocabularyError)


# ── refusal 2: a valid stage, but no head for the pair ────────────────────

def _fake_tasks(index):
    """Stand-in for the DataFrames ``filter_celltypes`` returns.

    A real pandas frame, so ``.index.values`` behaves exactly as in production.
    An earlier version of this fixture used a bare ndarray, which made the tests
    fail on ``AttributeError`` rather than on the NaN they are meant to catch --
    a red for the wrong reason proves nothing.
    """
    import pandas as pd

    return pd.DataFrame({"cell_type": ["x"] * len(index)},
                        index=pd.Index(list(index), dtype=int))


class _FakeTools:
    """Returns an empty target set, as an absent (celltype, stage) does."""

    def __init__(self, n_tasks=6, target_index=()):
        self.n_tasks = n_tasks
        self._target_index = target_index
        self.minimal_promoter_seq = ""

    def filter_celltypes(self, target_celltype=None, timepoint=None):
        target = _fake_tasks(self._target_index)
        background = _fake_tasks([i for i in range(self.n_tasks)
                                  if i not in set(self._target_index)])
        return target, background

    def predict_activity(self, *a, **kw):
        return np.linspace(0.1, 1.0, self.n_tasks)


def _patch_tools(monkeypatch, tools):
    monkeypatch.setattr(decima_tools, "get_tools_instance", lambda *a, **kw: tools)


def test_absent_celltype_raises_instead_of_returning_nan(monkeypatch, daniocell):
    _patch_tools(monkeypatch, _FakeTools(target_index=()))
    with pytest.raises(ValueError, match="No tasks found"):
        decima_tools.decima_predict(
            sequence="ACGT" * 50,
            target_celltype="midbrain",
            timepoint=daniocell["default"],
        )


def test_the_error_names_the_pair_that_failed(monkeypatch, daniocell):
    stage = daniocell["default"]
    _patch_tools(monkeypatch, _FakeTools(target_index=()))
    with pytest.raises(ValueError) as exc:
        decima_tools.decima_predict(
            sequence="ACGT" * 50, target_celltype="midbrain", timepoint=stage,
        )
    message = str(exc.value)
    assert "midbrain" in message and stage.strip() in message
    # Not the vocabulary refusal: this pair is spelled correctly and still has
    # no head, which is a different thing to tell the caller.
    assert not isinstance(exc.value, decima_tools.StageVocabularyError)


def test_a_resolvable_celltype_still_reports_finite_numbers(
    monkeypatch, daniocell,
):
    _patch_tools(monkeypatch, _FakeTools(target_index=(0, 1)))
    result = decima_tools.decima_predict(
        sequence="ACGT" * 50,
        target_celltype=CELLTYPE,
        timepoint=daniocell["default"],
    )
    for key in ("target_mean", "background_mean", "log_gap"):
        assert key in result
        assert np.isfinite(result[key]), f"{key} was not finite"
    assert result["target_count"] == 2
    assert result["background_count"] == 4


def test_no_celltype_requested_skips_the_summary_entirely(monkeypatch, daniocell):
    """Back-compatible: ``target_celltype=None`` must not start raising."""
    _patch_tools(monkeypatch, _FakeTools(target_index=()))
    result = decima_tools.decima_predict(sequence="ACGT" * 50)
    assert "target_mean" not in result
    assert "mean" in result
