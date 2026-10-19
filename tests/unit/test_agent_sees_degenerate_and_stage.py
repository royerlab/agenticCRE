"""The agent must be told a gap is not a measurement, and must name its stages.

Two defects, both measured on this tree before the change.

A. THE REASON A SCORE IS NOT A MEASUREMENT DIED ONE HOP BEFORE THE AGENT.
   ``ZebrafishDecimaTools.optimize_sequence`` computes ``background_report``,
   ``background_degenerate``, ``per_target_gap``,
   ``per_target_background_heads``, ``floor_fired_rounds``,
   ``floor_fired_reasons`` and ``score_uses_degenerate_background``
   (zebrafish_decima_tools.py:2101-2229). ``sdk/tools/decima_tools.py``
   rebuilt the result as a dict literal and forwarded none of them: measured
   on the pre-change file, a four-bin run whose ``' 10-12'`` background mean is
   exactly zero at ``ratio_epsilon=0`` returned 43 keys, and all eight of those
   were absent. The runtime knew the group was floored, named the reason
   ``background_log_argument_zero`` and counted the floor firing in 2 of 2
   rounds. The agent was handed a score. An agent cannot caveat what it is not
   shown.

   The start score had the same hole one level deeper: both objectives return
   the guard beside the score, ``decima_optimize`` kept element ``[0]``, and
   ``start_score_error`` is set only on a ``ValueError``. A floored start score
   therefore arrived as an ordinary number -- measured pre-change,
   ``start_score = 1.334784840267073`` with ``start_score_error = None`` --
   and ``improvement`` is computed from it.

B. THE STAGE SCHEMA DEFAULTED INSTEAD OF REFUSING. ``resolve_stage()`` answers
   an omitted stage with the configured checkpoint's default, ONE bin
   (``' 14-21'`` on DanioCell). Measured pre-change, a TWO-cell-type request
   with no stage ran to completion and returned ``best_score`` with
   ``n_target_groups = 2`` and ``targets_dropped = []``: a panel scored in one
   bin, with no field in the result contradicting it. That is the same
   silent-wrong-number shape as the epsilon defect.

   The split this file pins: a SINGLE target with no stage keeps the default
   (it is a complete experiment, the bin is echoed back, and three existing
   call sites forward an absent key on purpose), a MULTI-TARGET request with no
   stage is refused with the vocabulary listed.

No GPU and no checkpoint. ``resolve_targets``, ``_compute_multitarget_objective``,
``_compute_objective``, ``background_report`` and ``optimize_sequence`` are all
the real ones; only the oracle forward pass and sequence placement are
stand-ins, so every field asserted here is one the runtime really produced.
"""

from __future__ import annotations

import asyncio
import json
import warnings

import numpy as np
import pandas as pd
import pytest

from agenticcre.sdk.tools import decima_tools
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

# The four DanioCell bins fully inside 10-48 hpf, padded as the checkpoint
# stores them, and the real per-bin background head counts of the batch panel.
FOUR_BINS = [" 10-12", " 14-21", " 24-34", " 36-46"]
TARGET = "notochord"
SECOND_TARGET = "offtarget_000"
REAL_BACKGROUND_HEADS = {" 10-12": 12, " 14-21": 73, " 24-34": 90, " 36-46": 95}
ELEMENT_LEN = 8

# A background level of exactly 0 in one bin is what makes the log argument
# non-positive at ratio_epsilon 0, which is the epsilon this batch runs.
DEGENERATE_LEVELS = {" 10-12": 0.0, " 14-21": 0.5, " 24-34": 1.0, " 36-46": 2.0}
DEGENERATE_TARGET = {" 10-12": 3.0}
CLEAN_LEVELS = {" 10-12": 0.3, " 14-21": 0.5, " 24-34": 1.0, " 36-46": 2.0}

# Every field the runtime produces to say why a score may not be a measurement.
REPORTING_FIELDS = (
    "background_report",
    "background_degenerate",
    "background_degenerate_during_run",
    "score_uses_degenerate_background",
    "per_target_gap",
    "per_target_background_heads",
    "floor_fired_rounds",
    "floor_fired_reasons",
)


def _panel(extra_target: bool = False) -> pd.DataFrame:
    rows = []
    for stage in FOUR_BINS:
        rows.append((TARGET, stage))
        for i in range(REAL_BACKGROUND_HEADS[stage]):
            rows.append((f"offtarget_{i:03d}", stage))
    del extra_target  # SECOND_TARGET is already one of the off-target labels
    return pd.DataFrame(rows, columns=["identity.super", "stage.group"])


def _predictions(df, levels, target_override=None, target_multiple=5.0):
    stage = df["stage.group"].astype(str).str.strip()
    is_target = (df["identity.super"] == TARGET).values
    preds = np.zeros(len(df), dtype=float)
    for raw_bin, level in levels.items():
        at = (stage == raw_bin.strip()).values
        preds[at] = level
        preds[at & is_target] = target_multiple * level
    for raw_bin, value in (target_override or {}).items():
        at = (stage == raw_bin.strip()).values
        preds[at & is_target] = value
    return preds


class _Probe(ZebrafishDecimaTools):
    """Real resolution, real objective, REAL ``optimize_sequence``.

    Only ``predict_activity`` and ``_place_sequence`` are stand-ins, so the
    reporting fields asserted below are the ones the shipped runtime writes.
    ``runtime_result`` keeps what ``optimize_sequence`` returned, which is what
    lets a test compare the two sides of the hop rather than trust one.
    """

    def __init__(self, df: pd.DataFrame, preds: np.ndarray):
        self.task_df = df
        self._preds = preds
        self.tss_offset = 0
        self.minimal_promoter_seq = ""
        self.device = "cpu"
        self.runtime_result = None
        self.optimize_calls = []

    def _load_model(self):
        return None

    def _place_sequence(self, seq, *a, **kw):
        return seq

    def predict_activity(self, *a, **kw):
        return self._preds

    def optimize_sequence(self, **kw):
        self.optimize_calls.append(kw)
        self.runtime_result = ZebrafishDecimaTools.optimize_sequence(self, **kw)
        return self.runtime_result


class _StubProbe(_Probe):
    """Same resolution, but ``optimize_sequence`` never runs the ISM loop.

    Used only where the test is about what reaches the runtime, not about what
    the runtime computed.
    """

    def optimize_sequence(self, **kw):
        self.optimize_calls.append(kw)
        res = self.resolve_targets(kw["target_celltype"], kw["timepoint"])
        self.runtime_result = {
            "best_sequence": kw["start_sequence"],
            "best_score": 1.0,
            "num_iterations": 1,
            "target_mean": float(self._preds[res["target_indices"]].mean()),
            "background_mean": float(
                self._preds[res["background_indices"]].mean()
            ),
            "history": None,
        }
        return self.runtime_result


def _build(monkeypatch, levels, target_override=None, cls=_Probe) -> _Probe:
    df = _panel()
    probe = cls(df, _predictions(df, levels, target_override))
    monkeypatch.setattr(
        decima_tools, "get_tools_instance", lambda *a, **k: probe
    )
    return probe


def _optimize(tmp_path, **kw):
    """The batch's call shape: DEFAULT scaffold, ratio_epsilon 0.

    ``output_csv`` is explicit so the runtime's trajectory file lands in the
    test's tmp dir instead of the repo root.
    """
    kw.setdefault("start_sequence", "A" * ELEMENT_LEN)
    kw.setdefault("max_iterations", 2)
    kw.setdefault("ratio_epsilon", 0.0)
    kw.setdefault("verbose", False)
    kw.setdefault("output_csv", str(tmp_path / "trajectory.csv"))
    with warnings.catch_warnings():
        # The single-target objective warns per round on a floored gap. The
        # point of this file is that the reason reaches the RESULT; a warning
        # is not something a JSON tool result carries to an agent.
        warnings.simplefilter("ignore", UserWarning)
        return decima_tools.decima_optimize(**kw)


@pytest.fixture
def degenerate(monkeypatch):
    return _build(monkeypatch, DEGENERATE_LEVELS, DEGENERATE_TARGET)


@pytest.fixture
def clean(monkeypatch):
    return _build(monkeypatch, CLEAN_LEVELS)


# ---------------------------------------------------------------------------
# A. The agent is told the score rests on a gap that was not measured
# ---------------------------------------------------------------------------

def test_a_floored_group_is_visible_in_the_agent_facing_result(
    degenerate, tmp_path
):
    """The central test. Every assertion below fails against the pre-change
    wrapper, which forwarded none of these keys."""
    out = _optimize(tmp_path, target_celltype=TARGET, timepoint=FOUR_BINS)

    assert out["multitarget"] is True
    assert out["n_target_groups"] == 4

    # One boolean a summary cannot contradict.
    assert out["score_uses_degenerate_background"] is True

    # WHICH group, and WHY -- at the top level, not down inside per_target.
    degenerate_groups = out["background_degenerate"]
    assert degenerate_groups, "a floored group must be named"
    assert [g["group"] for g in degenerate_groups] == ["notochord @ 10-12"]
    assert degenerate_groups[0]["reason"] == "background_log_argument_zero"
    assert degenerate_groups[0]["n_background"] == 12
    assert degenerate_groups[0]["ratio_epsilon"] == 0.0

    # HOW OFTEN the floor fired across the rounds that ran.
    assert out["floor_fired_rounds"] == out["num_iterations"] > 0
    assert out["floor_fired_reasons"] == ["background_log_argument_zero"]

    # The group's gap is a substitute, and the result says so both ways.
    assert out["per_target"]["notochord @ 10-12"]["gap_defined"] is False
    assert out["background_report"]["n_degenerate_groups"] == 1


def test_the_head_count_arrives_beside_every_gap(degenerate, tmp_path):
    """The PI's reporting rule: a thin denominator is printed beside its gap.

    ' 10-12' carries 12 background heads against 90-95 in the other bins,
    clears MIN_GROUP_BACKGROUND_HEADS (5), and raises no thin flag, so the
    count is the only thing that marks it.
    """
    out = _optimize(tmp_path, target_celltype=TARGET, timepoint=FOUR_BINS)

    heads = out["per_target_background_heads"]
    gaps = out["per_target_gap"]
    assert set(heads) == set(gaps), "every gap must carry its denominator"
    assert heads == {
        "notochord @ 10-12": 12,
        "notochord @ 14-21": 73,
        "notochord @ 24-34": 90,
        "notochord @ 36-46": 95,
    }
    assert out["background_thin"] in (None, [], {}), (
        "the thinnest bin clears the flag, which is why the count has to be "
        "reported unconditionally"
    )

    report = out["background_report"]
    assert report["heads_per_group"] == heads
    assert report["min_heads"] == 12 and report["max_heads"] == 95
    assert report["thinnest_group"] == "notochord @ 10-12"
    # Which group the soft-min followed, and over how many heads.
    assert set(report["score_set_by"]) == {
        "group", "gap", "n_background", "gap_defined"
    }
    assert report["score_set_by"]["n_background"] == heads[
        report["score_set_by"]["group"]
    ]
    assert isinstance(report["score_set_by_thinnest_background"], bool)


def test_a_clean_run_reports_the_other_way(clean, tmp_path):
    """A check that cannot read False is not evidence."""
    out = _optimize(tmp_path, target_celltype=TARGET, timepoint=FOUR_BINS)

    assert out["score_uses_degenerate_background"] is False
    assert out["background_degenerate"] is None
    assert out["background_degenerate_during_run"] is None
    assert out["floor_fired_rounds"] == 0
    assert out["floor_fired_reasons"] == []
    assert out["background_report"]["n_degenerate_groups"] == 0
    assert all(v["gap_defined"] for v in out["per_target"].values())
    # ...and the head counts are reported on a clean run too.
    assert out["per_target_background_heads"]["notochord @ 10-12"] == 12


def test_no_reporting_field_stops_at_the_wrapper(degenerate, tmp_path):
    """The hop itself: what the runtime produced, against what came out.

    Asserts the mechanism (the two dicts agree field by field) rather than a
    list of literals, so a new runtime field cannot be dropped silently by
    this test passing.
    """
    out = _optimize(tmp_path, target_celltype=TARGET, timepoint=FOUR_BINS)
    runtime = degenerate.runtime_result

    present_in_runtime = [f for f in REPORTING_FIELDS if f in runtime]
    assert len(present_in_runtime) == len(REPORTING_FIELDS), (
        "the fixture did not exercise the runtime's reporting: "
        f"missing {sorted(set(REPORTING_FIELDS) - set(present_in_runtime))}"
    )
    dropped = [f for f in present_in_runtime if f not in out]
    assert dropped == [], f"still dropped one hop before the agent: {dropped}"
    for field in present_in_runtime:
        assert out[field] == runtime[field], field


# ---------------------------------------------------------------------------
# A (continued). A floored start score does not arrive as a bare number
# ---------------------------------------------------------------------------

def test_a_floored_start_score_is_marked(degenerate, tmp_path):
    """Pre-change this returned 1.334784840267073 with nothing beside it."""
    out = _optimize(tmp_path, target_celltype=TARGET, timepoint=FOUR_BINS)

    assert isinstance(out["start_score"], float)
    assert np.isfinite(out["start_score"]), (
        "the guard keeps it finite; that is exactly why it reads as ordinary"
    )
    # start_score_error stays None: the objective ANSWERED, with a substitute.
    # So the error field cannot be the signal, and the mark has to exist.
    assert out["start_score_error"] is None
    assert out["start_score_floored"] is True
    assert out["start_score_floor_reasons"] == ["background_log_argument_zero"]

    # `improvement` is derived from start_score, so it inherits the caveat.
    assert out["improvement"] == pytest.approx(
        out["best_score"] - out["start_score"]
    )

    # The start sequence's own denominators, with the group that set its score.
    report = out["start_background_report"]
    assert report["heads_per_group"]["notochord @ 10-12"] == 12
    assert report["n_degenerate_groups"] == 1
    assert report["degenerate_groups"][0]["group"] == "notochord @ 10-12"


def test_a_clean_start_score_is_marked_false(clean, tmp_path):
    out = _optimize(tmp_path, target_celltype=TARGET, timepoint=FOUR_BINS)

    assert out["start_score_floored"] is False
    assert out["start_score_floor_reasons"] == []
    assert out["start_score_error"] is None
    assert out["start_background_report"]["n_degenerate_groups"] == 0


def test_a_single_target_floored_start_score_is_marked_too(
    monkeypatch, tmp_path
):
    """The other objective, the other hop: ``_compute_objective`` returns the
    reason only under ``return_guard=True``, and the 3-tuple form raises a
    UserWarning that no JSON tool result can carry."""
    _build(
        monkeypatch,
        {" 10-12": 0.0, " 14-21": 0.0, " 24-34": 0.0, " 36-46": 0.0},
        {" 24-34": 2.0},
    )
    out = _optimize(tmp_path, target_celltype=TARGET, timepoint=" 24-34")

    assert out["multitarget"] is False
    assert np.isfinite(out["start_score"])
    assert out["start_score_error"] is None
    assert out["start_score_floored"] is True
    assert out["start_score_floor_reasons"] == ["background_log_argument_zero"]


def test_a_single_target_clean_start_score_is_marked_false(clean, tmp_path):
    out = _optimize(tmp_path, target_celltype=TARGET, timepoint=" 24-34")

    assert out["multitarget"] is False
    assert out["start_score_floored"] is False
    assert out["start_score_floor_reasons"] == []


# ---------------------------------------------------------------------------
# A (continued). The fields survive the hop the agent actually reads
# ---------------------------------------------------------------------------

def test_the_reporting_survives_the_mcp_tool_result(degenerate, tmp_path):
    """What an agent reads is the MCP result's JSON text, not the Python dict.

    Nothing between ``decima_optimize`` and that text may drop a field, and
    nothing in it may be unserialisable -- a numpy scalar in the block would
    turn into a quoted repr under ``default=str`` and stop being a number.
    """
    from agenticcre.mcp import optimization_server

    async def _fake_slurm(tool_name, tool_input):
        assert tool_name == "decima_optimize"
        return _optimize(tmp_path, **tool_input)

    original = optimization_server.execute_with_slurm
    optimization_server.execute_with_slurm = _fake_slurm
    try:
        raw = asyncio.run(optimization_server.optimize_sequence_mcp.handler({
            "model": "decima",
            "target_celltype": TARGET,
            "timepoint": FOUR_BINS,
            "start_sequence": "A" * ELEMENT_LEN,
            "max_iterations": 2,
            "ratio_epsilon": 0.0,
        }))
    finally:
        optimization_server.execute_with_slurm = original

    payload = json.loads(raw["content"][0]["text"])
    missing = [f for f in REPORTING_FIELDS if f not in payload]
    assert missing == [], f"lost at the MCP hop: {missing}"
    assert payload["score_uses_degenerate_background"] is True
    assert payload["background_degenerate"][0]["group"] == "notochord @ 10-12"
    assert payload["per_target_background_heads"]["notochord @ 10-12"] == 12
    assert payload["start_score_floored"] is True
    # Numbers stayed numbers through json.dumps(..., default=str).
    assert isinstance(payload["floor_fired_rounds"], int)
    assert isinstance(
        payload["background_report"]["score_set_by"]["n_background"], int
    )


# ---------------------------------------------------------------------------
# B. A missing stage on a multi-target request is refused, not defaulted
# ---------------------------------------------------------------------------

def test_a_multi_target_request_with_no_stage_is_refused(
    monkeypatch, tmp_path
):
    """Pre-change this returned a score with n_target_groups=2 in one bin."""
    probe = _build(monkeypatch, CLEAN_LEVELS, cls=_StubProbe)

    with pytest.raises(decima_tools.StageOmittedError) as excinfo:
        _optimize(tmp_path, target_celltype=[TARGET, SECOND_TARGET])

    # Nothing ran: the refusal is before the optimizer, not after it.
    assert probe.optimize_calls == []

    message = str(excinfo.value)
    vocabulary = decima_tools.checkpoint_stage_vocabulary()["vocabulary"]
    assert vocabulary, "the fixture needs a determined checkpoint"
    for stage in vocabulary:
        assert repr(stage) in message, (
            f"the refusal must list the configured vocabulary; {stage!r} "
            "is missing"
        )
    # And it names the one bin it declined to substitute, so the caller can
    # ask for exactly that if that is what they meant.
    assert repr(decima_tools.default_stage()) in message
    assert "timepoint" in message


def test_the_refusal_is_a_stage_vocabulary_error(monkeypatch, tmp_path):
    """Subclassing keeps every existing ``except StageVocabularyError`` intact."""
    _build(monkeypatch, CLEAN_LEVELS, cls=_StubProbe)
    assert issubclass(
        decima_tools.StageOmittedError, decima_tools.StageVocabularyError
    )
    with pytest.raises(decima_tools.StageVocabularyError):
        _optimize(tmp_path, target_celltype=[TARGET, SECOND_TARGET])


def test_a_single_target_with_no_stage_still_takes_the_default(
    monkeypatch, tmp_path
):
    """The judged-single-stage contract, unchanged.

    Three shipped call sites depend on it: ``decima_optimize_mcp`` and
    ``optimize_sequence_mcp`` forward an absent key on purpose, and
    ``decima_optimize_seeds_mcp`` resolves one stage for every seed.
    """
    probe = _build(monkeypatch, CLEAN_LEVELS, cls=_StubProbe)

    out = _optimize(tmp_path, target_celltype=TARGET)

    assert out["timepoint"] == decima_tools.default_stage()
    assert probe.optimize_calls[0]["timepoint"] == decima_tools.default_stage()
    assert out["best_score"] == 1.0


def test_a_one_element_list_is_not_a_panel(monkeypatch, tmp_path):
    """One cell type spelled as a list is still one cell type."""
    probe = _build(monkeypatch, CLEAN_LEVELS, cls=_StubProbe)

    out = _optimize(tmp_path, target_celltype=[TARGET])

    assert out["timepoint"] == decima_tools.default_stage()
    assert probe.optimize_calls, "the run must not have been refused"


def test_an_explicit_stage_is_untouched_by_the_gate(monkeypatch, tmp_path):
    """The caller's spelling, shape and order all survive, as before."""
    probe = _build(monkeypatch, CLEAN_LEVELS, cls=_StubProbe)

    out = _optimize(
        tmp_path, target_celltype=[TARGET, SECOND_TARGET], timepoint=FOUR_BINS
    )

    assert out["timepoint"] == FOUR_BINS
    assert probe.optimize_calls[0]["timepoint"] == FOUR_BINS
    assert isinstance(out["timepoint"], list)

    # An explicit single stage on a panel is a deliberate choice, not an
    # omission, and is still accepted.
    probe.optimize_calls.clear()
    single = _optimize(
        tmp_path, target_celltype=[TARGET, SECOND_TARGET], timepoint=" 24-34"
    )
    assert single["timepoint"] == " 24-34"

    # timepoint=None means every stage and is not an omission either.
    probe.optimize_calls.clear()
    every = _optimize(
        tmp_path, target_celltype=[TARGET, SECOND_TARGET], timepoint=None
    )
    assert every["timepoint"] is None


def test_the_temporal_path_is_exempt(monkeypatch, tmp_path):
    """``temporal_pattern`` carries its stage contract in ``timepoints``.

    ``timepoint`` is unused there, so requiring it would refuse a call whose
    stages ARE named -- just in the other argument.
    """
    probe = _build(monkeypatch, CLEAN_LEVELS, cls=_StubProbe)

    # The subject here is the STAGE GATE, not the temporal objective.
    # `decima_optimize` builds the temporal objective eagerly, before it
    # delegates to the probe, and the real builder needs a loaded task table
    # and does not accept a LIST of target cell types. Stub it so a refusal by
    # the gate is distinguishable from a refusal by the collaborator; the two
    # assertions below are unchanged.
    import agenticcre.design.temporal_objective as _temporal

    _seen = {}

    class _FakeTemporal:
        """Only what `decima_optimize` reads off it before delegating."""

        def get_diagnostics(self, _pred):
            return {"total_score": 0.0, "target_means": [1.0],
                    "offtarget_means": [1.0]}

    def _fake_builder(**kwargs):
        _seen.update(kwargs)
        return _FakeTemporal()

    monkeypatch.setattr(_temporal, "build_temporal_objective", _fake_builder)

    out = _optimize(
        tmp_path,
        target_celltype=[TARGET, SECOND_TARGET],
        temporal_pattern="increasing",
        timepoints=[" 14-21", " 24-34", " 36-46"],
    )

    assert probe.optimize_calls, "the temporal call must not have been refused"
    assert out["timepoints"] == [" 14-21", " 24-34", " 36-46"]
    # Compared stripped, reported as written: the builder is handed the
    # unpadded spelling because the task table is stripped at load time, while
    # the result above echoes the caller's own padding.
    assert _seen["timepoints"] == ["14-21", "24-34", "36-46"]


def test_resolve_stage_require_explicit_only_touches_the_omitted_case():
    """The unit underneath, both ways, so the gate cannot be a no-op."""
    default = decima_tools.default_stage()
    assert decima_tools.resolve_stage() == default
    assert decima_tools.resolve_stage(require_explicit=False) == default
    with pytest.raises(decima_tools.StageOmittedError):
        decima_tools.resolve_stage(require_explicit=True)

    # An explicit value is unchanged whether the flag is set or not.
    for value in (" 24-34", FOUR_BINS, None):
        assert (
            decima_tools.resolve_stage(value, require_explicit=True) == value
        )
        assert (
            decima_tools.resolve_stage(value, require_explicit=False) == value
        )
    # A wrong stage still raises the vocabulary error, not the omission one.
    with pytest.raises(decima_tools.StageVocabularyError) as excinfo:
        decima_tools.resolve_stage("16hpf", require_explicit=True)
    assert not isinstance(excinfo.value, decima_tools.StageOmittedError)


def test_the_seeds_handler_refuses_before_submitting_anything():
    """The handler resolves the stage ITSELF, so the wrapper's gate cannot see
    an omission there: without the same condition here it would substitute the
    default bin and hand every seed an explicit stage."""
    from agenticcre.mcp import optimization_server

    submitted = []

    async def _record(tool_name, tool_input):
        submitted.append((tool_name, tool_input))
        return {"best_score": 0.0}

    original = optimization_server.execute_with_slurm
    optimization_server.execute_with_slurm = _record
    seeds = [
        {"max_iterations": 1, "start_sequence": "ACGT" * 50},
        {"max_iterations": 1},
    ]
    try:
        with pytest.raises(decima_tools.StageOmittedError):
            asyncio.run(optimization_server.decima_optimize_seeds_mcp.handler(
                {"target_celltype": [TARGET, SECOND_TARGET], "seeds": seeds}
            ))
        assert submitted == [], "no job may be submitted against a guessed bin"

        # One cell type: the default still applies and every seed shares it.
        raw = asyncio.run(
            optimization_server.decima_optimize_seeds_mcp.handler(
                {"target_celltype": TARGET, "seeds": seeds}
            )
        )
        asyncio.run(asyncio.sleep(0.05))  # let the fire-and-forget tasks run
        echoed = json.loads(raw["content"][0]["text"])
        assert echoed["timepoint"] == decima_tools.default_stage()
    finally:
        optimization_server.execute_with_slurm = original


# ---------------------------------------------------------------------------
# B (continued). The schema tells the agent the condition it cannot express
# ---------------------------------------------------------------------------

def _optimizer_stage_props():
    """Every optimizer `timepoint` property, read under the LIVE checkpoint.

    The ``@tool`` decorators bake the configured checkpoint's stage default
    into each schema at import, so a module imported earlier in the session
    carries whatever was configured then. Reload before reading, or these
    assertions compare a stale schema against the live default and fail for a
    reason that has nothing to do with the stage surface.
    """
    import importlib

    from agenticcre.mcp import optimization_server

    # decima_tools FIRST: it bakes DECIMA_TOOL_SCHEMAS at its own import, and
    # optimization_server builds its schemas from it, so reloading the server
    # alone leaves the decima_tools entry stale and the two disagree.
    importlib.reload(decima_tools)
    optimization_server = importlib.reload(optimization_server)
    props = {}
    for schema in decima_tools.DECIMA_TOOL_SCHEMAS:
        if schema["name"] == "decima_optimize":
            props["decima_tools.decima_optimize"] = (
                schema["input_schema"]["properties"]["timepoint"]
            )
    for name in ("decima_optimize_mcp", "decima_optimize_seeds_mcp",
                 "optimize_sequence_mcp"):
        obj = getattr(optimization_server, name)
        props[name] = obj.input_schema["properties"]["timepoint"]
    return props


def test_every_optimizer_stage_description_states_the_condition():
    props = _optimizer_stage_props()
    assert len(props) == 4, sorted(props)
    for where, prop in props.items():
        assert decima_tools._STAGE_REQUIRED_FOR_MULTITARGET in (
            prop["description"]
        ), f"{where} does not tell the agent a panel must name its stages"
        # The default is still advertised, because a single target still
        # resolves to it; dropping the key would tell a caller who HAS a
        # default that there is none. When NO checkpoint is configured there
        # is no defensible default, and the key is correctly absent rather
        # than carrying a guess — that is CI's state, and it is the condition
        # this tool refuses on.
        expected_default = decima_tools.default_stage()
        if expected_default is None:
            assert "default" not in prop, (
                f"{where} advertises default {prop.get('default')!r} while the "
                "checkpoint is undetermined"
            )
        else:
            assert prop["default"] == expected_default, where
        # And the stage surface is not narrowed: the batch passes a LIST.
        assert prop["type"] == ["string", "array"], where
        assert prop["items"] == {"type": "string"}, where


def test_the_note_is_opt_in_and_quotes_no_stage_literal():
    """Left off, ``stage_schema_fields`` returns what it returned before.

    The note quotes no stage string on purpose: the vocabulary sentence already
    lists the configured one, and a literal here would appear in BOTH
    checkpoints' descriptions.
    """
    plain = decima_tools.stage_schema_fields("D.")
    noted = decima_tools.stage_schema_fields("D.", multi_target_note=True)
    assert plain["description"] + decima_tools._STAGE_REQUIRED_FOR_MULTITARGET \
        == noted["description"]
    assert {k: v for k, v in plain.items() if k != "description"} == \
        {k: v for k, v in noted.items() if k != "description"}

    from agenticcre.sdk.prompts import ZEBRAHUB_DECIMA_TIMEPOINTS
    from agenticcre.sdk.tools.atlas_tools import DANIOCELL_STAGE_GROUPS

    for stage in list(DANIOCELL_STAGE_GROUPS) + list(ZEBRAHUB_DECIMA_TIMEPOINTS):
        assert repr(stage) not in decima_tools._STAGE_REQUIRED_FOR_MULTITARGET


@pytest.fixture(scope="module", autouse=True)
def _rebake_schemas_on_exit():
    """Leave both modules baked under the AMBIENT checkpoint, not ours.

    ``_optimizer_stage_props`` reloads them under this module's DanioCell pin,
    which would otherwise hand DanioCell schemas to every later test file in
    the session. Module scope runs after the function-scoped ``monkeypatch``
    has restored the environment, so these reloads bake what the operator
    really configured.
    """
    yield
    import importlib

    from agenticcre.mcp import optimization_server

    importlib.reload(decima_tools)
    importlib.reload(optimization_server)


@pytest.fixture(autouse=True)
def _declare_daniocell_checkpoint(monkeypatch):
    """Every fixture in this module is shaped like the DanioCell head table.

    The stage-vocabulary gate in `sdk.tools.decima_tools` validates a stage
    against the CONFIGURED checkpoint, which defaults to zebrahub. Without this
    the DanioCell bins below are refused as out-of-vocabulary, which is the
    gate working correctly on a request that never said which checkpoint it
    meant. Declared per module rather than in the environment: the Zebrahub
    tests in this suite need the other vocabulary and fail under a global one.
    """
    monkeypatch.setenv("AGENTICCRE_ZEBRAFISH_CHECKPOINT", "daniocell")
