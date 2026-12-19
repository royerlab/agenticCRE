"""The CLI exit code must disagree with a QC FAIL. Issue #785.

A caller that shells out reads ``$?`` and frequently reads nothing else.
Before this change ``_result_exit_code`` returned 0 for any run that reached
status ``designed``, so a design whose candidates all missed the specificity
setpoint exited 0.

The fixtures below are the two runs that measured it, 2026-12-18:

    loop 2   a sequence that fails its own QC gate   exited 0   <- the defect
    loop 3   no sequence produced at all             exited 1   <- correct

The code is 3, not 2. Click gives every usage error exit code 2, this CLI
raises ``typer.Exit(2)`` for an invalid ``--layout`` (``main.py:2088``), and
README.md documents 2 as "invalid arguments".

Every expected code is a literal. Reading one from ``EXIT_QC_FAILED`` would
make the test agree with whatever that constant becomes.

Synthetic result objects only; no LLM, model, GPU or network calls.
"""
import types

import pytest

import agenticcre.cli.main as main


class Result:
    """The three fields the exit-code rule reads, and nothing else."""

    def __init__(self, status=None, error_message=None, metadata=None):
        self.status = status
        self.error_message = error_message
        self.metadata = metadata if metadata is not None else {}


def qc(overall_status, **extra):
    report = {"overall_status": overall_status}
    report.update(extra)
    return {"qc_report": report}


# ── the two measured runs ──────────────────────────────────────────────────

LOOP_2 = Result(
    status="designed",
    error_message=None,
    metadata=qc(
        "FAIL",
        off_targets_above_50pct=5,
        off_targets_above_target=2,
        blocking_issues=[
            "2 off-target(s) exceed target activity. "
            "Designed sequence is non-specific."
        ],
    ),
)

LOOP_3 = Result(
    status="failed",
    error_message=(
        "All 1 Ledidi restart(s) failed for notochord at ['24hpf']: "
        "restart 0: Ledidi made no edits in 50 iterations"
    ),
    metadata={},
)


def test_a_design_that_fails_its_own_qc_gate_does_not_exit_zero():
    """The defect, as the run that produced it.

    loop 2 reached status 'designed' with no error_message, which was the
    entire basis of its exit code, while its own qc_report said FAIL and
    named the sequence non-specific.
    """
    assert main._result_exit_code(LOOP_2) == 3


def test_a_run_that_produced_no_sequence_still_exits_one():
    """The control. loop 3 was already correct and must stay correct.

    This is the half that distinguishes "the design missed its setpoint"
    from "the design was not attempted". They are different outcomes and a
    caller may want to retry only the second, so one non-zero code for both
    would lose the distinction this change exists to draw.
    """
    assert main._result_exit_code(LOOP_3) == 1


@pytest.mark.parametrize("status,code", [
    ("designed", 0),
    ("completed", 0),
    ("failed", 1),
    ("error", 1),
    ("incomplete", 1),
    ("unverified_sequence", 1),
    ("pending", 1),
    ("cancelled", 130),
])
def test_the_pre_existing_mapping_is_unchanged_without_a_qc_report(status, code):
    """No QC report means no QC verdict, and no verdict is not a failing one.

    Every value here is what the rule returned before #785. A run that never
    scored QC must not change its exit code because this check was added.
    """
    assert main._result_exit_code(Result(status=status)) == code


@pytest.mark.parametrize("verdict,code", [
    ("PASS", 0),
    ("WARN", 0),
    ("FAIL", 3),
])
def test_only_fail_changes_the_code(verdict, code):
    """WARN is the QC layer's word for a result worth reading, not a failed one.

    Making WARN non-zero would turn every caveat into a failed run, which is
    the opposite error and is harder to notice because it fails loudly.
    """
    assert main._result_exit_code(
        Result(status="designed", metadata=qc(verdict))
    ) == code


@pytest.mark.parametrize("verdict", ["PASS", "WARN", "FAIL"])
def test_an_error_message_outranks_every_qc_verdict(verdict):
    """Order matters, and FAIL is the case that pins it.

    A raised error is a failed run whatever QC said. The FAIL row is the
    one that catches a QC check moved ABOVE the error_message branch: with
    PASS or WARN alone that reordering is invisible, because neither returns
    early. Measured -- with only a PASS case here, hoisting the QC check
    above error_message left all 22 tests passing.
    """
    result = Result(
        status="designed",
        error_message="the optimizer raised after scoring",
        metadata=qc(verdict),
    )
    assert main._result_exit_code(result) == 1


def test_cancellation_outranks_a_qc_failure():
    """130 is the shell's convention for an interrupted process.

    A user who cancels a run has not been told their design is non-specific,
    and reporting 3 here would claim a verdict the run never reached.

    ``error_message`` carries the string both production sites set beside
    ``status = "cancelled"``: ``agent.py:3027`` and ``cli/stream.py:426``.
    Left at None the fixture is a shape nothing produces, and measured,
    swapping the cancelled and error_message branches then left all 32
    tests passing while turning every real Ctrl-C into exit 1.
    """
    result = Result(
        status="cancelled",
        error_message="Agent stopped by user",
        metadata=qc("FAIL"),
    )
    assert main._result_exit_code(result) == 130


@pytest.mark.parametrize("metadata", [
    {},
    {"qc_report": None},
    {"qc_report": "FAIL"},
    {"qc_report": {}},
    {"qc_report": {"overall_status": None}},
    {"qc_report": {"overall_status": ["FAIL"]}},
])
def test_a_malformed_qc_report_does_not_fail_a_good_run(metadata):
    """A shape this code did not expect must not invent a verdict.

    ``metadata["qc_report"]`` is whatever the QC tool returned, normalised by
    ``_parse_tool_output``. A string, a missing key or a non-string status
    all mean the same thing here: no verdict was read, so the run keeps the
    code its status earned.

    The ``["FAIL"]`` row does not pin the ``isinstance(status, str)`` guard
    in ``_qc_overall_status``: measured, removing that guard leaves every
    test passing, because ``["FAIL"] == "FAIL"`` is already False at the
    call site. The guard states the intent; this row only covers the shape.
    """
    assert main._result_exit_code(
        Result(status="designed", metadata=metadata)
    ) == 0


def test_a_result_without_metadata_is_not_an_error():
    """Older result objects and test doubles may carry no metadata at all."""
    bare = types.SimpleNamespace(status="designed", error_message=None)
    assert main._result_exit_code(bare) == 0


@pytest.mark.parametrize("status", ["incomplete", "unverified_sequence", "pending"])
def test_a_status_that_produced_no_sequence_outranks_a_qc_failure(status):
    """Code 3 claims a sequence exists. A status below 'designed' says it does not.

    Measured: moving the QC check ABOVE the status gate leaves every other
    test in this file passing, so without this row nothing stops a run that
    never reached 'designed' from reporting a QC failure it has no sequence
    to attach to.
    """
    assert main._result_exit_code(
        Result(status=status, metadata=qc("FAIL"))
    ) == 1


def test_the_qc_code_is_not_the_no_sequence_code():
    """The whole point is that a caller can tell the two apart.

    Measured: deleting the QC branch and making it return 1 fail the same
    two tests, so neither pins that the codes differ. This row does, without
    reading either value from the module.
    """
    qc_failed = main._result_exit_code(LOOP_2)
    no_sequence = main._result_exit_code(LOOP_3)
    assert qc_failed == 3
    assert no_sequence == 1
    assert qc_failed != no_sequence


@pytest.mark.parametrize("verdict", ["fail", "Fail", "FAILED", "PASS_WITH_FAILURES"])
def test_the_fail_match_is_exact(verdict):
    """Only the literal "FAIL" is a failing verdict.

    ``QCStatus`` emits PASS, WARN or FAIL and nothing else, so a lowercase
    or substring match would only widen the rule onto values the QC layer
    never produces. Measured: both loosenings survive the rest of this file.
    """
    assert main._result_exit_code(
        Result(status="designed", metadata=qc(verdict))
    ) == 0
