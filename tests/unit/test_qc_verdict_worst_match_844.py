"""The QC gate must not depend on the order two scorings were recorded in.

Issue #844, three defects in the #808 fix (PR #842).

1. The bound branch returned the LAST report that matched the shipped
   sequence, so one sequence scored FAIL and then WARN exited 0. That is
   #808's own defect, narrowed from "across sequences" to "within one
   sequence", inside the change that fixed #808.
2. ``_extract_results_from_tool_calls`` appended to ``qc_reports`` and to
   ``qc_reports.jsonl``, and assembly replays every recorded call. A second
   assembly doubled both, so the audit artifact over-reported how often QC
   ran.
3. ``_exit_for_result`` announced an unbound verdict for a cancelled run
   and for a run that failed for its own reason, where the QC verdict never
   reached the exit code at all.

Every expected status, exit code and count here is a literal. None is read
from ``_QC_SEVERITY``, from the resolver, or from the code under test.
"""

import json
from io import StringIO
from types import SimpleNamespace

import pytest
from rich.console import Console

import agenticcre.cli.main as main
from agenticcre.agent import AgenticCREAgent
from agenticcre.hooks import FileLoggingHooks
from agenticcre.sdk.qc import compute_qc

SHIPPED = "TTTTGGGGCC"
OTHER = "ACGTACGTAC"


def _result(metadata, sequence=SHIPPED, status="designed", error_message=None):
    return SimpleNamespace(
        status=status, error_message=error_message,
        designed_sequence=sequence, metadata=metadata,
    )


def _report(sequence, status):
    return {"sequence": sequence, "overall_status": status}


# --- Defect 1: the worst matching report decides, not the last ---------------

@pytest.mark.parametrize("order,recorded", [
    ("fail_then_warn", ["FAIL", "WARN"]),
    ("warn_then_fail", ["WARN", "FAIL"]),
])
def test_one_sequence_scored_twice_exits_on_the_worse_verdict(order, recorded):
    """Two scorings of the shipped sequence, in both orders, exit 3.

    Before the fix the first order exited 0 and the second exited 3, with
    basis "shipped" in both, so nothing announced that the answer had been
    decided by the order of two measurements of one string.
    """
    result = _result({"qc_reports": [_report(SHIPPED, s) for s in recorded]})
    verdict = main._qc_verdict(result)
    assert verdict.n_reports == 2
    assert verdict.basis == "shipped"
    assert verdict.status == "FAIL"
    assert main._result_exit_code(result) == 3


def test_the_two_orders_cannot_disagree():
    """Stated directly: reversing the records changes nothing.

    The parametrized test above would still pass if only one order were
    handled and the other happened to agree by accident. This one compares
    the two verdicts to each other.
    """
    forward = _result({"qc_reports": [
        _report(SHIPPED, "FAIL"), _report(SHIPPED, "WARN"),
    ]})
    reverse = _result({"qc_reports": [
        _report(SHIPPED, "WARN"), _report(SHIPPED, "FAIL"),
    ]})
    assert main._qc_verdict(forward) == main._qc_verdict(reverse)
    assert main._qc_verdict(forward).status == "FAIL"


@pytest.mark.parametrize("recorded,expected_status,expected_code", [
    (["PASS", "PASS"], "PASS", 0),
    (["PASS", "WARN"], "WARN", 0),
    (["WARN", "PASS"], "WARN", 0),
    (["WARN", "WARN"], "WARN", 0),
])
def test_the_gate_does_not_fail_a_sequence_nothing_failed(
    recorded, expected_status, expected_code,
):
    """Taking the worst must not mean reporting FAIL everywhere.

    Without these cases the fix is indistinguishable from hard-coding
    FAIL on the bound branch.
    """
    result = _result({"qc_reports": [_report(SHIPPED, s) for s in recorded]})
    verdict = main._qc_verdict(result)
    assert verdict.n_reports == 2
    assert verdict.basis == "shipped"
    assert verdict.status == expected_status
    assert main._result_exit_code(result) == expected_code


def test_a_failure_on_another_sequence_still_does_not_decide():
    """The fix must not quietly become the unbound branch.

    A FAIL recorded for a different candidate is not a verdict on the
    sequence that shipped, and the shipped sequence's own WARN exits 0.
    """
    result = _result({"qc_reports": [
        _report(OTHER, "FAIL"),
        _report(SHIPPED, "WARN"),
        _report(SHIPPED, "PASS"),
    ]})
    verdict = main._qc_verdict(result)
    assert verdict.n_reports == 3
    assert verdict.basis == "shipped"
    assert verdict.status == "WARN"
    assert main._result_exit_code(result) == 0


def test_one_sequence_really_can_score_two_ways():
    """The premise, measured rather than assumed.

    The records above are hand-built. This scores one string twice through
    the real ``compute_qc`` and shows the two verdicts differ: the call
    given the per-celltype profile can raise the off-target blocking
    issue, and the call without it cannot. So on one sequence the harsher
    verdict is the better-informed one.
    """
    with_profile = compute_qc(
        SHIPPED, target_mean=1.0, background_mean=0.4,
        background_per_celltype={"ct_a": 1.6, "ct_b": 1.3},
    ).to_dict()
    without_profile = compute_qc(
        SHIPPED, target_mean=1.0, background_mean=0.4,
    ).to_dict()
    assert with_profile["overall_status"] == "FAIL"
    assert without_profile["overall_status"] == "WARN"
    assert with_profile["sequence"] == without_profile["sequence"] == SHIPPED

    result = _result({"qc_reports": [without_profile, with_profile]})
    assert main._qc_verdict(result).status == "FAIL"
    assert main._result_exit_code(result) == 3
    reversed_result = _result({"qc_reports": [with_profile, without_profile]})
    assert main._qc_verdict(reversed_result).status == "FAIL"
    assert main._result_exit_code(reversed_result) == 3


# --- Defect 2: assembly rebuilds the history, it does not add to it ----------

@pytest.fixture
def logging_agent(tmp_path):
    agent = AgenticCREAgent(verbose=False)
    hooks = FileLoggingHooks(log_dir=str(tmp_path), session_id="qc844", goal="QC")
    hooks.start_session("qc844", "QC")
    agent._hooks = hooks
    return agent


def _record(agent, reports):
    for report in reports:
        agent._result.tool_calls.append({
            "tool_name": "mcp__analysis__compute_qc_score",
            "tool_input": {},
            "tool_output": json.dumps(report),
        })


def test_a_second_assembly_does_not_double_the_history(logging_agent):
    """Three QC calls produce three records however often assembly runs.

    ``get_design_result`` is documented re-runnable and ``__aexit__``
    calls it again, so assembly running twice is the normal path, not an
    edge case.
    """
    scored = [
        _report(OTHER, "FAIL"),
        _report(SHIPPED, "FAIL"),
        _report("ACGTTTGGCA", "WARN"),
    ]
    _record(logging_agent, scored)

    logging_agent._extract_results_from_tool_calls()
    first = list(logging_agent._result.metadata["qc_reports"])
    jsonl = logging_agent._hooks.session_dir / "qc_reports.jsonl"
    assert first == scored
    assert [json.loads(line) for line in jsonl.read_text().splitlines()] == scored

    logging_agent._extract_results_from_tool_calls()
    assert logging_agent._result.metadata["qc_reports"] == scored
    assert [json.loads(line) for line in jsonl.read_text().splitlines()] == scored

    logging_agent._extract_results_from_tool_calls()
    assert len(logging_agent._result.metadata["qc_reports"]) == 3
    assert len(jsonl.read_text().splitlines()) == 3
    assert json.loads(
        (logging_agent._hooks.session_dir / "qc_report.json").read_text()
    ) == _report("ACGTTTGGCA", "WARN")


def test_a_second_assembly_does_not_change_the_reported_count(logging_agent):
    """The count the exit line prints is the count of QC calls."""
    _record(logging_agent, [_report(SHIPPED, "FAIL"), _report(OTHER, "PASS")])
    logging_agent._extract_results_from_tool_calls()
    logging_agent._extract_results_from_tool_calls()
    logging_agent._result.designed_sequence = SHIPPED
    verdict = main._qc_verdict(logging_agent._result)
    assert verdict.n_reports == 2
    assert verdict.basis == "shipped"
    assert verdict.status == "FAIL"


def test_resetting_the_log_never_raises_into_the_run(logging_agent, capsys):
    """A side channel that cannot be cleared must not stop assembly."""
    (logging_agent._hooks.session_dir / "qc_reports.jsonl").mkdir()
    _record(logging_agent, [_report(SHIPPED, "FAIL")])
    logging_agent._extract_results_from_tool_calls()
    assert logging_agent._result.metadata["qc_reports"] == [_report(SHIPPED, "FAIL")]
    captured = capsys.readouterr().err
    assert "[logging] qc_reports reset failed:" in captured


def test_assembly_without_file_hooks_keeps_the_history(logging_agent):
    """No session directory means no log to clear, and no crash."""
    logging_agent._hooks = SimpleNamespace(session_dir=None)
    _record(logging_agent, [_report(SHIPPED, "WARN")])
    logging_agent._extract_results_from_tool_calls()
    logging_agent._extract_results_from_tool_calls()
    assert logging_agent._result.metadata["qc_reports"] == [_report(SHIPPED, "WARN")]


# --- Defect 3: the notice fires only where QC decided the code ---------------

@pytest.mark.parametrize("status,error_message,expected_code", [
    ("cancelled", None, 130),
    ("designed", "the optimizer returned no sequence", 1),
    ("failed", None, 1),
])
def test_no_qc_notice_where_qc_did_not_decide(
    monkeypatch, status, error_message, expected_code,
):
    """A run that never reached the QC check must not report a QC verdict.

    ``_result_exit_code`` returns on status and on ``error_message``
    before it consults QC, so printing a verdict there named a status the
    gate never used, for a design that was never produced.
    """
    result = _result(
        {"qc_reports": [_report(OTHER, "FAIL"), _report("ACGTTTGGCA", "PASS")]},
        status=status, error_message=error_message,
    )
    assert main._qc_verdict(result).basis == "unbound"
    stream = StringIO()
    monkeypatch.setattr(main, "console", Console(file=stream, width=200, color_system=None))
    with pytest.raises(main.typer.Exit) as exc:
        main._exit_for_result(result)
    assert exc.value.exit_code == expected_code
    assert "QC verdict could not be bound" not in stream.getvalue()


@pytest.mark.parametrize("worst,expected_code", [("FAIL", 3), ("PASS", 0)])
def test_the_notice_still_fires_where_qc_did_decide(monkeypatch, worst, expected_code):
    """The scoping must not silence the notice on the paths that need it."""
    result = _result({"qc_reports": [
        _report(OTHER, worst), _report("ACGTTTGGCA", "PASS"),
    ]})
    assert main._qc_verdict(result).basis == "unbound"
    stream = StringIO()
    monkeypatch.setattr(main, "console", Console(file=stream, width=200, color_system=None))
    if expected_code:
        with pytest.raises(main.typer.Exit) as exc:
            main._exit_for_result(result)
        assert exc.value.exit_code == expected_code
    else:
        main._exit_for_result(result)
    assert stream.getvalue().splitlines() == [
        "QC verdict could not be bound to the shipped sequence: "
        f"read 2 reports; reporting {worst}."
    ]
