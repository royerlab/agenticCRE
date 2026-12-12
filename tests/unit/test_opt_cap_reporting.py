"""The two ISM cost ceilings must REPORT what they did, not just do it.

Why this file exists, and what it is not.

`tests/unit/test_opt_cap.py` already pins the arithmetic: the clamps return
`min(requested, ceiling)`. That is the part that was never broken. What was
broken is that the arithmetic happened in silence.

Measured on this tree before the reporting API landed, with
AGENTICCRE_MAX_OPT_ITERS=20:

    clamp_opt_iterations(100) -> 20
    stdout ''   stderr ''   logging records []

The agent asks for 100 iterations, 20 run, and the number the agent reports
afterwards is the number it ASKED for. Nothing in the returned value, in the
process output or in the log distinguishes that run from a genuine 20-iteration
one. `run_meta.json` therefore cannot echo what actually ran.

The start ceiling fails in the mirror-image way. Both of its call sites warn
only inside `if _kept < len(...)` (`mcp/optimization_server.py`,
`sdk/tools/multi_init_tools.py`, the latter additionally behind `verbose`), so
a request BELOW the ceiling says nothing at all. This batch asks for four
starts per task; a cell that quietly ran two looks exactly like a compliant
one.

So every test here asserts on the RECORD, never on the returned integer alone.
The three facts a caller needs are the requested value, the effective value,
and whether a clip occurred -- present on every call, clipped or not.
"""
import json
import logging
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import numpy as np
import pytest

import agenticcre.sdk.tools._opt_cap as opt_cap
from agenticcre.sdk.tools import decima_tools, ledidi_tools


ITERS_ENV = "AGENTICCRE_MAX_OPT_ITERS"
INITS_ENV = "AGENTICCRE_MAX_OPT_INITS"


@pytest.fixture(autouse=True)
def _clean_env_and_records(monkeypatch):
    """Each test starts with both ceilings unset and no recorded decisions.

    The record log is module-level state (it has to be: the point of it is that
    the existing call sites populate it WITHOUT being edited). Leaking it
    between tests would let one test pass on another's evidence.
    """
    monkeypatch.delenv(ITERS_ENV, raising=False)
    monkeypatch.delenv(INITS_ENV, raising=False)
    # Tolerant of the symbol's absence ON PURPOSE. When the reporting API is
    # missing, the tests below must fail as assertions that name the missing
    # symbol, not as fixture errors -- a wall of errors spanning every test in
    # a file is the signature of a broken environment, and this is not one.
    _reset()
    yield
    _reset()


def _reset():
    fn = getattr(opt_cap, "reset_opt_cap_records", None)
    if fn is not None:
        fn()


def _attr(name):
    """Fetch a reporting symbol, failing as an assertion, not a collection error.

    A missing symbol here is the pre-change state of the module, and the point
    of this file is to make that state a legible test failure rather than an
    import crash that reads like an environment artifact.
    """
    fn = getattr(opt_cap, name, None)
    assert fn is not None, (
        f"agenticcre.sdk.tools._opt_cap has no {name!r}. The clamp still "
        f"returns a bare int, so a clipped value reaches the caller "
        f"indistinguishable from an unclipped one."
    )
    return fn


def _call(name, *args, **kwargs):
    return _attr(name)(*args, **kwargs)


# --- the central case: a clip must be visible in the caller's hands --------

def test_clipped_iterations_report_requested_effective_and_flag(monkeypatch):
    """THE test. 100 requested, 20 allowed: all three facts must come back."""
    monkeypatch.setenv(ITERS_ENV, "20")
    rec = _call("clamp_opt_iterations_report", 100)

    assert rec.requested == 100
    assert rec.effective == 20
    assert rec.clipped is True
    assert rec.ceiling == 20
    assert rec.env_var == ITERS_ENV
    # The record has to survive a trip through run_meta.json.
    assert json.loads(json.dumps(rec.as_dict()))["effective"] == 20


def test_unclipped_iterations_report_no_clip(monkeypatch):
    """A genuine 20-iteration run must be distinguishable from a clipped one."""
    monkeypatch.setenv(ITERS_ENV, "20")
    rec = _call("clamp_opt_iterations_report", 20)

    assert rec.requested == 20
    assert rec.effective == 20
    assert rec.clipped is False


def test_no_ceiling_set_reports_no_ceiling():
    """Production default: no env, no clamp, and the record says so."""
    rec = _call("clamp_opt_iterations_report", 100)

    assert (rec.requested, rec.effective, rec.clipped) == (100, 100, False)
    assert rec.ceiling is None
    assert rec.shortfall is False   # no ceiling means nothing to fall short of


# --- the start ceiling's own failure: silence BELOW the ceiling ------------

def test_start_request_below_the_ceiling_is_reported_not_silent(monkeypatch):
    """Two starts under a ceiling of four is the shortfall the batch must catch.

    `min(2, 4) == 2`, so the clamp is inert and both production call sites,
    which print only when `_kept < len(seeds)`, stay quiet. The record is the
    only place this can surface.
    """
    monkeypatch.setenv(INITS_ENV, "4")
    rec = _call("clamp_opt_inits_report", 2)

    assert rec.requested == 2
    assert rec.effective == 2
    assert rec.clipped is False      # the clamp did not bite ...
    assert rec.shortfall is True     # ... and that is exactly the problem
    assert rec.ceiling == 4


def test_start_request_at_the_ceiling_is_not_a_shortfall(monkeypatch):
    """Four of four: the compliant case must not raise a false alarm."""
    monkeypatch.setenv(INITS_ENV, "4")
    rec = _call("clamp_opt_inits_report", 4)

    assert (rec.clipped, rec.shortfall) == (False, False)


def test_clipped_starts_report_requested_effective_and_flag(monkeypatch):
    monkeypatch.setenv(INITS_ENV, "4")
    rec = _call("clamp_opt_inits_report", 6)

    assert (rec.requested, rec.effective, rec.clipped) == (6, 4, True)
    assert rec.shortfall is False


# --- the existing call sites get this for free -----------------------------

def test_plain_clamp_still_returns_an_int_and_still_records(monkeypatch):
    """The four optimizer entry points are owned elsewhere and were not edited.

    `max_iterations = clamp_opt_iterations(max_iterations)` must keep returning
    an int, and must leave a record behind, or the reporting API would only
    cover call sites nobody uses.
    """
    monkeypatch.setenv(ITERS_ENV, "20")
    got = opt_cap.clamp_opt_iterations(100)

    assert got == 20
    assert isinstance(got, int)
    records = _call("opt_cap_records")
    assert len(records) == 1
    assert records[0]["requested"] == 100
    assert records[0]["effective"] == 20
    assert records[0]["clipped"] is True


def test_plain_inits_clamp_still_returns_an_int_and_still_records(monkeypatch):
    monkeypatch.setenv(INITS_ENV, "4")
    got = opt_cap.clamp_opt_inits(6)

    assert got == 4
    assert _call("opt_cap_records")[0]["clipped"] is True


# --- what run_meta.json reads ----------------------------------------------

def test_summary_names_both_ceilings_even_when_neither_fired():
    """A summary that omits a quiet cap cannot be read as evidence of anything.

    Ask what this would print if everything were fine: with the keys always
    present and `n_decisions` at 0, "the agent never called an optimizer" and
    "the optimizer ran uncapped" stop looking alike.
    """
    summary = _call("opt_cap_summary")

    assert set(summary) >= {"any_clipped", "n_decisions",
                            "max_opt_iters", "max_opt_inits"}
    assert summary["any_clipped"] is False
    assert summary["n_decisions"] == 0
    assert summary["max_opt_iters"] is None
    assert summary["max_opt_inits"] is None


def test_summary_carries_the_last_decision_per_cap(monkeypatch):
    monkeypatch.setenv(ITERS_ENV, "20")
    monkeypatch.setenv(INITS_ENV, "4")
    _call("clamp_opt_iterations_report", 100)   # clipped
    _call("clamp_opt_iterations_report", 5)     # not clipped, and it is later
    _call("clamp_opt_inits_report", 3)          # shortfall

    summary = _call("opt_cap_summary")

    assert summary["n_decisions"] == 3
    # any_clipped is a run-level fact: one clip anywhere makes the run's
    # iteration counts unreliable, even though the LAST call did not clip.
    assert summary["any_clipped"] is True
    assert summary["max_opt_iters"]["requested"] == 5
    assert summary["max_opt_iters"]["clipped"] is False
    assert summary["max_opt_inits"]["shortfall"] is True
    json.dumps(summary)   # must survive run_meta.json


def test_records_are_json_serializable(monkeypatch):
    monkeypatch.setenv(ITERS_ENV, "20")
    _call("clamp_opt_iterations_report", 100)
    _call("clamp_opt_inits_report", 1)

    round_tripped = json.loads(json.dumps(_call("opt_cap_records")))
    assert [r["name"] for r in round_tripped] == ["max_opt_iters",
                                                  "max_opt_inits"]


# --- the operator-facing half ----------------------------------------------

def test_a_clip_warns_with_both_numbers(monkeypatch, caplog):
    """Printing is not enough, but silence is worse: the .out must show it too."""
    monkeypatch.setenv(ITERS_ENV, "20")
    with caplog.at_level(logging.WARNING, logger=opt_cap.__name__):
        _call("clamp_opt_iterations_report", 100)

    messages = [r.getMessage() for r in caplog.records
                if r.levelno >= logging.WARNING]
    assert messages, "a clip produced no WARNING record"
    assert any("100" in m and "20" in m for m in messages), messages


def test_a_shortfall_warns_too(monkeypatch, caplog):
    monkeypatch.setenv(INITS_ENV, "4")
    with caplog.at_level(logging.WARNING, logger=opt_cap.__name__):
        _call("clamp_opt_inits_report", 2)

    messages = [r.getMessage() for r in caplog.records
                if r.levelno >= logging.WARNING]
    assert messages, "a below-ceiling start count produced no WARNING record"


def test_an_uncapped_call_does_not_warn(caplog):
    """A check that fires on every input is not evidence."""
    with caplog.at_level(logging.WARNING, logger=opt_cap.__name__):
        _call("clamp_opt_iterations_report", 100)

    assert [r for r in caplog.records if r.levelno >= logging.WARNING] == []


# --- malformed env --------------------------------------------------------

def test_blank_ceiling_is_treated_as_unset(monkeypatch):
    monkeypatch.setenv(ITERS_ENV, "   ")
    rec = _call("clamp_opt_iterations_report", 100)

    assert rec.ceiling is None
    assert rec.effective == 100


@pytest.fixture
def ledidi_calls(monkeypatch):
    # Exercise both wrappers up to the optimizer call without loading a model.
    class Module:
        register_buffer = Mock()

        def to(self, device):
            return self

    torch = MagicMock()
    torch.nn.Module = Module
    torch.cuda.is_available.return_value = False
    monkeypatch.setitem(sys.modules, "torch", torch)
    monkeypatch.setitem(sys.modules, "grelu.sequence.format", MagicMock(
        STANDARD_BASES="ACGT", BASE_TO_INDEX_HASH=dict(zip("ACGT", range(4))),
    ))
    monkeypatch.setitem(sys.modules, "agenticcre.tools.zebrafish_decima_tools", SimpleNamespace(
        assemble_scaffolded_window=lambda *args: ("AAAA", [1, 1, 1, 1]),
    ))
    tasks = MagicMock()
    tasks.__len__.return_value = 1
    tasks.index.values = [0]
    tools = Mock(tss_offset=0, window_size=4, minimal_promoter_seq="")
    tools.filter_celltypes.return_value = (tasks, tasks)
    tools.predict_activity.return_value = np.array([0.0])
    monkeypatch.setattr(decima_tools, "_get_scoring_instance", lambda *args: tools)
    monkeypatch.setattr(decima_tools, "generate_random_sequence", lambda length, seed: "AAAA")
    monkeypatch.setattr(ledidi_tools, "_build_position_lock", Mock())
    monkeypatch.setattr(ledidi_tools, "_ledidi_available", True)
    monkeypatch.delenv("AGENTICCRE_REPORTER_CASSETTE", raising=False)
    calls = []

    def run(*args, max_iter, **kwargs):
        calls.append(max_iter)
        return np.eye(4), {"total_loss": [0.0] * max_iter}

    monkeypatch.setitem(sys.modules, "ledidi", SimpleNamespace(ledidi=run, Ledidi=object))
    return calls


@pytest.mark.parametrize("cap,expected", [("3", 3), (None, 10)])
def test_ledidi_edit_iteration_budget(monkeypatch, ledidi_calls, cap, expected):
    if cap is not None:
        monkeypatch.setenv(ITERS_ENV, cap)
    result = ledidi_tools.ledidi_edit("AAAA", "target", max_iter=10, cargo_seq="", verbose=False)
    assert ledidi_calls == [expected]
    assert result["iterations"] == result["max_iter"] == expected
    assert result["max_iter_requested"] == 10


@pytest.mark.parametrize("capped,iters,starts", [(True, 3, 2), (False, 10, 4)])
def test_ledidi_optimize_budget(monkeypatch, ledidi_calls, capped, iters, starts):
    if capped:
        monkeypatch.setenv(ITERS_ENV, "3")
        monkeypatch.setenv(INITS_ENV, "2")
    result = ledidi_tools.ledidi_optimize(
        "target", start_sequence="AAAA", max_iter=10, n_restarts=4, cargo_seq="", verbose=False,
    )
    assert ledidi_calls == [iters] * starts
    assert (result["max_iter"], result["max_iter_requested"]) == (iters, 10)
    assert (result["n_restarts"], result["n_restarts_requested"]) == (starts, 4)
    assert all(run["max_iter_requested"] == iters for run in result["all_results"])


def test_ledidi_optimize_rejects_zero_starts(monkeypatch, ledidi_calls):
    monkeypatch.setenv(INITS_ENV, "0")
    with pytest.raises(ValueError, match=INITS_ENV):
        ledidi_tools.ledidi_optimize("target", start_sequence="AAAA", cargo_seq="", verbose=False)
    assert ledidi_calls == []


def test_ledidi_cassette_validates_requested_starts(monkeypatch):
    monkeypatch.setenv(INITS_ENV, "1")
    monkeypatch.setattr(ledidi_tools, "reporter_cassette_from_env", lambda _: object())
    with pytest.raises(ValueError, match="The imported reporter requires one Ledidi start"):
        ledidi_tools.ledidi_optimize("target", n_restarts=4)
