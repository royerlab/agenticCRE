"""QC must judge the shipped sequence, even when another candidate scores last.

Issue #808. Expected statuses, exit codes and sequence hashes are literals;
no expectation is derived from the verdict resolver or its severity map.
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


def _result(metadata, sequence="TTTTGGGGCC"):
    return SimpleNamespace(
        status="designed", error_message=None,
        designed_sequence=sequence, metadata=metadata,
    )


@pytest.fixture
def loop_6_reports():
    return [
        {"sequence": "ACGTACGTAC", "overall_status": "FAIL"},
        {"sequence": "TTTTGGGGCC", "overall_status": "FAIL"},
        {"sequence": "ACGTTTGGCA", "overall_status": "WARN"},
    ]


@pytest.mark.parametrize("sequence,expected_sequence,expected_hash", [
    ("ACGTACGTAC", "ACGTACGTAC",
     "6612c0e673bc5b6636f9147556b461347642dcde65d5bc6b39e209d2b6b95af1"),
    ("TTTTGGGGCC", "TTTTGGGGCC",
     "e8ff5b98ab68aa260e92f38aa31c990f6bae9e5549e62bfea5013c9be4e928ec"),
    ("ACGTTTGGCA", "ACGTTTGGCA",
     "b9858ff12e1bcd5e47420d3c47979bd360d3234d2cd944d271de1da53754a27b"),
    ("acgtacgtac", "ACGTACGTAC",
     "6612c0e673bc5b6636f9147556b461347642dcde65d5bc6b39e209d2b6b95af1"),
])
def test_computed_report_serializes_sequence_and_hash(
    sequence, expected_sequence, expected_hash,
):
    report = compute_qc(sequence).to_dict()
    assert report["sequence"] == expected_sequence
    assert report["sequence_sha256"] == expected_hash


def test_the_two_new_keys_keep_the_record_case_invariant():
    """A lower-case input must not produce a second, different record.

    ``test_qc.py::test_lowercase_dna_keeps_existing_scores`` compares the
    whole dict, so storing the sequence verbatim broke it. The record
    carries the canonical form instead, which is also the form the exit
    gate keys on.
    """
    lower = compute_qc("acgtacgtac").to_dict()
    upper = compute_qc("ACGTACGTAC").to_dict()
    assert lower["sequence"] == "ACGTACGTAC"
    assert lower == upper


@pytest.mark.parametrize("sequence", [None, "", " \n", 123, b"ACGT"])
def test_report_without_usable_sequence_carries_neither_key(sequence):
    report = compute_qc("ACGTACGTAC")
    report.sequence = sequence
    stored = report.to_dict()
    assert stored["sequence"] is None
    assert stored["sequence_sha256"] is None


def test_a_lowercase_scored_record_binds_to_an_uppercase_shipped_sequence():
    """The whole point of the canonical form: one record, one key.

    The record comes from ``compute_qc``, not from a literal, so this
    fails if the serializer and the resolver ever disagree about the key.
    """
    scored = compute_qc("acgtacgtac").to_dict()
    scored["overall_status"] = "FAIL"
    other = compute_qc("TTTTGGGGCC").to_dict()
    other["overall_status"] = "PASS"
    result = _result({"qc_reports": [scored, other]}, "ACGTACGTAC")
    verdict = main._qc_verdict(result)
    assert verdict.n_reports == 2
    assert verdict.basis == "shipped"
    assert verdict.status == "FAIL"
    assert main._result_exit_code(result) == 3


def test_loop_6_shipped_failure_survives_later_warning(loop_6_reports):
    result = _result({
        "qc_reports": loop_6_reports,
        "qc_report": loop_6_reports[-1],
    })
    verdict = main._qc_verdict(result)
    assert verdict.n_reports == 3
    assert loop_6_reports[-1]["overall_status"] == "WARN"
    assert verdict.status == "FAIL"
    assert verdict.basis == "shipped"
    assert main._qc_overall_status(result) == "FAIL"
    assert main._result_exit_code(result) == 3


@pytest.mark.parametrize("shipped", ["GGCCAATTAA", None, "", " \n", 123])
def test_unbound_reports_use_worst_status(loop_6_reports, shipped):
    result = _result({"qc_reports": loop_6_reports}, shipped)
    verdict = main._qc_verdict(result)
    assert verdict.n_reports == 3
    assert verdict.status == "FAIL"
    assert verdict.basis == "unbound"
    assert main._result_exit_code(result) == 3


@pytest.mark.parametrize("statuses,expected_status,expected_code", [
    (["PASS", "PASS"], "PASS", 0),
    (["WARN", "PASS"], "WARN", 0),
])
def test_unbound_reports_preserve_pass_and_warn(statuses, expected_status, expected_code):
    result = _result({"qc_reports": [
        {"sequence": "ACGTACGTAC", "overall_status": statuses[0]},
        {"sequence": "ACGTTTGGCA", "overall_status": statuses[1]},
    ]})
    verdict = main._qc_verdict(result)
    assert verdict.n_reports == 2
    assert verdict.status == expected_status
    assert verdict.basis == "unbound"
    assert main._result_exit_code(result) == expected_code


def test_matching_ignores_case_and_surrounding_whitespace():
    result = _result({"qc_reports": [
        {"sequence": " \tTtttGgggCc\n", "overall_status": "WARN"},
        {"sequence": "ACGTACGTAC", "overall_status": "FAIL"},
    ]}, "\nttttggggcc  ")
    verdict = main._qc_verdict(result)
    assert verdict.n_reports == 2
    assert verdict.status == "WARN"
    assert verdict.basis == "shipped"
    assert main._result_exit_code(result) == 0


@pytest.mark.parametrize("sequence_fields", [
    {}, {"sequence": None}, {"sequence": ""}, {"sequence": " \n"}, {"sequence": 123},
])
def test_hash_matches_when_sequence_is_unusable(sequence_fields):
    result = _result({"qc_reports": [
        {
            **sequence_fields,
            "sequence_sha256": "e8ff5b98ab68aa260e92f38aa31c990f6bae9e5549e62bfea5013c9be4e928ec",
            "overall_status": "WARN",
        },
        {"sequence": "ACGTACGTAC", "overall_status": "FAIL"},
    ]}, "  ttttggggcc\n")
    verdict = main._qc_verdict(result)
    assert verdict.n_reports == 2
    assert verdict.status == "WARN"
    assert verdict.basis == "shipped"
    assert main._result_exit_code(result) == 0


def test_hash_cannot_override_a_usable_different_sequence():
    result = _result({"qc_reports": [
        {
            "sequence": "ACGTACGTAC",
            "sequence_sha256": "e8ff5b98ab68aa260e92f38aa31c990f6bae9e5549e62bfea5013c9be4e928ec",
            "overall_status": "PASS",
        },
        {"sequence": "ACGTTTGGCA", "overall_status": "FAIL"},
    ]})
    verdict = main._qc_verdict(result)
    assert verdict.n_reports == 2
    assert verdict.status == "FAIL"
    assert verdict.basis == "unbound"
    assert main._result_exit_code(result) == 3


def test_the_worst_matching_report_wins_not_the_last():
    """Two scorings of the shipped sequence: the harsher one decides.

    This test asserted "WARN, exit 0" when it was written, which made
    #808's own defect the expectation one sequence further in. See
    ``test_qc_verdict_worst_match_844.py`` for the full case.
    """
    result = _result({"qc_reports": [
        {"sequence": "TTTTGGGGCC", "overall_status": "FAIL"},
        {"sequence": "TTTTGGGGCC", "overall_status": "WARN"},
        {"sequence": "ACGTACGTAC", "overall_status": "FAIL"},
    ]})
    verdict = main._qc_verdict(result)
    assert verdict.n_reports == 3
    assert verdict.status == "FAIL"
    assert verdict.basis == "shipped"
    assert main._result_exit_code(result) == 3


def test_malformed_history_entries_are_not_counted_or_selected():
    result = _result({"qc_reports": [
        None, "FAIL", {}, {"overall_status": ["FAIL"]},
        {"sequence": "TTTTGGGGCC", "overall_status": "WARN"},
        {"sequence": "TTTTGGGGCC", "overall_status": "fail"},
    ], "qc_report": {"overall_status": "FAIL"}})
    verdict = main._qc_verdict(result)
    assert verdict.n_reports == 1
    assert verdict.status == "WARN"
    assert verdict.basis == "shipped"
    assert main._result_exit_code(result) == 0


@pytest.mark.parametrize("status,code", [
    ("PASS", 0), ("WARN", 0), ("FAIL", 3), ("fail", 0), ("", 0),
])
def test_legacy_single_report_keeps_existing_semantics(status, code):
    result = _result({"qc_report": {"overall_status": status}})
    verdict = main._qc_verdict(result)
    assert verdict.n_reports == 1
    assert verdict.status == status
    assert verdict.basis == "legacy"
    assert main._qc_overall_status(result) == status
    assert main._result_exit_code(result) == code


@pytest.mark.parametrize("reports", [
    None, {}, "FAIL", [],
    [None, "FAIL", {}, {"overall_status": ["FAIL"]}, {"overall_status": "fail"}],
])
def test_history_without_valid_entries_falls_back_to_legacy(reports):
    result = _result({"qc_reports": reports, "qc_report": {"overall_status": "FAIL"}})
    verdict = main._qc_verdict(result)
    assert verdict.n_reports == 1
    assert verdict.status == "FAIL"
    assert verdict.basis == "legacy"
    assert main._result_exit_code(result) == 3


@pytest.mark.parametrize("metadata", [
    {}, None, [], "FAIL", {"qc_report": {}},
    {"qc_reports": [], "qc_report": {"overall_status": ["FAIL"]}},
])
def test_no_report_means_no_verdict(metadata):
    result = _result(metadata)
    verdict = main._qc_verdict(result)
    assert verdict.n_reports == 0
    assert verdict.status is None
    assert verdict.basis == "none"
    assert main._result_exit_code(result) == 0


@pytest.mark.parametrize("status,code", [("FAIL", 3), ("PASS", 0)])
def test_exit_announces_unbound_verdict_even_when_successful(monkeypatch, status, code):
    result = _result({"qc_reports": [
        {"sequence": "ACGTACGTAC", "overall_status": status},
        {"sequence": "ACGTTTGGCA", "overall_status": "PASS"},
    ]})
    verdict = main._qc_verdict(result)
    assert verdict.n_reports == 2
    assert verdict.status == status
    assert verdict.basis == "unbound"
    stream = StringIO()
    monkeypatch.setattr(main, "console", Console(file=stream, width=200, color_system=None))
    if code:
        with pytest.raises(main.typer.Exit) as exc:
            main._exit_for_result(result)
        assert exc.value.exit_code == 3
    else:
        main._exit_for_result(result)
    assert stream.getvalue().splitlines() == [
        "QC verdict could not be bound to the shipped sequence: "
        f"read 2 reports; reporting {status}."
    ]


@pytest.fixture
def logging_agent(tmp_path):
    # Same construction and recorded-tool extraction path as test_agent.py;
    # start the real file hooks as in test_design_checkpoint_812.py.
    agent = AgenticCREAgent(verbose=False)
    hooks = FileLoggingHooks(log_dir=str(tmp_path), session_id="qc808", goal="QC")
    hooks.start_session("qc808", "QC")
    agent._hooks = hooks
    return agent


def _record_qc_outputs(agent, reports):
    for report in reports:
        agent._result.tool_calls.append({
            "tool_name": "mcp__analysis__compute_qc_score",
            "tool_input": {},
            "tool_output": json.dumps(report),
        })
    agent._extract_results_from_tool_calls()


def test_agent_keeps_all_reports_and_legacy_last_report(logging_agent, loop_6_reports):
    _record_qc_outputs(logging_agent, loop_6_reports)
    reports = logging_agent._result.metadata["qc_reports"]
    assert len(reports) == 3
    assert reports == [
        {"sequence": "ACGTACGTAC", "overall_status": "FAIL"},
        {"sequence": "TTTTGGGGCC", "overall_status": "FAIL"},
        {"sequence": "ACGTTTGGCA", "overall_status": "WARN"},
    ]
    session_dir = logging_agent._hooks.session_dir
    lines = (session_dir / "qc_reports.jsonl").read_text().splitlines()
    assert len(lines) == 3
    assert [json.loads(line) for line in lines] == [
        {"sequence": "ACGTACGTAC", "overall_status": "FAIL"},
        {"sequence": "TTTTGGGGCC", "overall_status": "FAIL"},
        {"sequence": "ACGTTTGGCA", "overall_status": "WARN"},
    ]
    assert logging_agent._result.metadata["qc_report"] == {
        "sequence": "ACGTTTGGCA", "overall_status": "WARN",
    }
    assert json.loads((session_dir / "qc_report.json").read_text()) == {
        "sequence": "ACGTTTGGCA", "overall_status": "WARN",
    }


def test_agent_retains_repeated_calls_for_the_same_sequence(logging_agent):
    _record_qc_outputs(logging_agent, [
        {"sequence": "TTTTGGGGCC", "overall_status": "FAIL"},
        {"sequence": "TTTTGGGGCC", "overall_status": "WARN"},
        {"sequence": "TTTTGGGGCC", "overall_status": "WARN"},
    ])
    reports = logging_agent._result.metadata["qc_reports"]
    assert len(reports) == 3
    assert [r["overall_status"] for r in reports] == ["FAIL", "WARN", "WARN"]
    lines = (logging_agent._hooks.session_dir / "qc_reports.jsonl").read_text().splitlines()
    assert len(lines) == 3
    assert [json.loads(line) for line in lines] == [
        {"sequence": "TTTTGGGGCC", "overall_status": "FAIL"},
        {"sequence": "TTTTGGGGCC", "overall_status": "WARN"},
        {"sequence": "TTTTGGGGCC", "overall_status": "WARN"},
    ]


@pytest.mark.parametrize("filename,error_prefix", [
    ("qc_report.json", "[logging] qc_report write failed:"),
    ("qc_reports.jsonl", "[logging] qc_reports write failed:"),
])
def test_logging_failure_does_not_lose_metadata_or_raise(
    logging_agent, loop_6_reports, capsys, filename, error_prefix,
):
    session_dir = logging_agent._hooks.session_dir
    (session_dir / filename).mkdir()
    _record_qc_outputs(logging_agent, loop_6_reports)
    reports = logging_agent._result.metadata["qc_reports"]
    assert len(reports) == 3
    assert [r["overall_status"] for r in reports] == ["FAIL", "FAIL", "WARN"]
    assert logging_agent._result.metadata["qc_report"] == {
        "sequence": "ACGTTTGGCA", "overall_status": "WARN",
    }
    assert capsys.readouterr().err.count(error_prefix) == 3
    if filename == "qc_report.json":
        assert len((session_dir / "qc_reports.jsonl").read_text().splitlines()) == 3
    else:
        assert json.loads((session_dir / "qc_report.json").read_text()) == {
            "sequence": "ACGTTTGGCA", "overall_status": "WARN",
        }
