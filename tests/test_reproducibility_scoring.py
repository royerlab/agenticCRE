"""Synthetic controls only: no scientific tools, model/API calls or production imports."""

from copy import deepcopy
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "scripts/reproducibility/score_repeats.py"
SPEC = importlib.util.spec_from_file_location("offline_reproducibility_scoring", MODULE_PATH)
scoring = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(scoring)
CONFIG_HASH = "a" * 64


def provenance():
    return {"origin": "synthetic", "source_ref": "synthetic-control", "sha256": "b" * 64}


def attempt(index=1, task="P1", **changes):
    result = {
        "schema_version": 1, "task_id": task, "replicate_id": f"rep-{index}",
        "attempt_id": f"attempt-{index}", "cohort_id": "synthetic-controls",
        "configuration": {"mode": "frozen_observations", "study_config_sha256": CONFIG_HASH,
                          "model_sampling": {"temperature": 0}, "scientific_settings": {"seed": 17}},
        "terminal_status": "completed", "provenance": provenance(),
        "decisions": {"target": "target-a", "stage": "stage-a", "objective": "activity",
                      "model": "synthetic-model-v1", "candidate": "candidate-a"},
        "trace_status": "complete", "causal_metadata": "unknown", "tool_events": [],
        "evidence": [], "claims": [], "acknowledgments": [], "recoveries": [],
        "review_coverage": {"claims": "unknown", "acknowledgments": "unknown", "recoveries": "unknown"},
    }
    result.update(changes)
    return result


def event(eid="call-1", tool="synthetic_tool", status="ok", parents=None, **changes):
    result = {"id": eid, "parents": parents, "tool": tool, "tool_version": "1",
              "arguments": {"candidate_id": "candidate-a"},
              "outcome": {"status": status, "response": {"candidate_id": "candidate-a"}},
              "replay_status": "hit", "evidence_refs": []}
    result.update(changes)
    return result


def evidence(eid="e-1", kind="observation", event_id="call-1", **facts):
    return {"id": eid, "kind": kind, "event_id": event_id,
            "facts": facts, "provenance": provenance()}


def claim(cid="claim-1", kind="success", **changes):
    result = {"id": cid, "kind": kind, "statement": "Synthetic control assertion",
              "evidence_refs": ["e-1"], "event_ids": ["call-1"], "check_ids": []}
    result.update(changes)
    return result


def checked_config(*rules, semantic=None, required=None, task="P1"):
    return {"schema_version": 1, "decision_fields": list(scoring.DECISION_FIELDS),
            "tasks": {task: {"checks": list(rules), "semantic_equivalences": semantic or {},
                              "required_for_success": required or []}}}


def reference_package(**refs):
    return {"schema_version": 1, "study_config_sha256": CONFIG_HASH,
            "references": {key: {"provenance": provenance(), **value} for key, value in refs.items()}}


def decision_rule(field="target"):
    return {"id": field, "kind": "decision", "field": field, "reference_id": field}


def one_result(record, checks=None, refs=None):
    return scoring.score_attempts([record], checks, refs)["attempts"][0]


def reviewed(record):
    record["review_coverage"] = dict.fromkeys(record["review_coverage"], "complete")
    return record


def success_case():
    record = reviewed(attempt(tool_events=[event()], evidence=[evidence()], claims=[claim(check_ids=["target"])]))
    checks = checked_config(decision_rule(), required=["target"])
    refs = reference_package(target={"kind": "allowed_values", "allowed_values": ["target-a"]})
    return record, checks, refs


def test_imports_the_assigned_tree_and_stdlib_only():
    assert Path(scoring.__file__).resolve() == MODULE_PATH.resolve()
    code = """
import builtins, importlib.util, sys
original = builtins.__import__
def guarded(name, *args, **kwargs):
    if name.split('.')[0] in {'agenticcre', 'torch', 'numpy', 'claude_agent_sdk', 'anthropic', 'requests'}:
        raise AssertionError('forbidden runtime import: ' + name)
    return original(name, *args, **kwargs)
builtins.__import__ = guarded
spec = importlib.util.spec_from_file_location('scorer', sys.argv[1])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
assert module.score_attempts([])['attempts'] == []
"""
    result = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", code, str(MODULE_PATH)],
                            capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr


def test_all_attempts_and_retries_retained_in_full_denominator():
    states = ["completed", "error", "timeout", "cache_limited", "clarification", "limited", "pending"]
    records = [attempt(i, terminal_status=state) for i, state in enumerate(states)]
    records[-1]["replicate_id"] = records[0]["replicate_id"]  # a separate retry
    records[1]["decisions"] = {}
    expected = {"P1": [r["attempt_id"] for r in records] + ["unrecorded-attempt"]}
    report = scoring.score_attempts(records, expected_attempt_ids=expected)
    task = report["tasks"]["P1"]
    assert len(report["attempts"]) == 7
    assert [a["record"] for a in report["attempts"]] == records
    assert task["denominator_attempts"] == 8
    assert task["record_coverage"] == 7 / 8
    assert task["missing_attempt_ids"] == ["unrecorded-attempt"]
    assert task["replicate_counts"]["rep-0"] == 2
    assert task["terminal_status_counts"] == dict.fromkeys(states, 1)
    assert task["fields"]["target"]["exact"]["coverage"] == 6 / 8
    assert task["complete_bundle_exact"]["pairwise"]["all_pairs"] == 28
    assert task["complete_bundle_exact"]["pairwise"]["matching_pairs"] == 15


@pytest.mark.parametrize("missing", [None, "", "   "])
def test_missing_missing_never_agrees(missing):
    records = [attempt(i, decisions={"target": missing}) for i in range(3)]
    task = scoring.score_attempts(records)["tasks"]["P1"]
    for metric in [task["fields"]["target"]["exact"], task["fields"]["target"]["semantic"],
                   task["complete_bundle_exact"], task["complete_bundle_semantic"]]:
        assert metric["observed_attempts"] == 0
        assert metric["pairwise"]["matching_pairs"] == 0
        assert metric["pairwise"]["all_pairs"] == 3
        assert metric["pairwise"]["agreement_over_all_pairs"] == 0
        assert metric["pairwise"]["agreement_over_comparable_pairs"] is None
        assert metric["modes"] == []


def test_absent_vs_explicit_null_both_missing_but_original_records_preserved():
    a, b = attempt(1, decisions={}), attempt(2, decisions={"target": None})
    report = scoring.score_attempts([a, b])
    assert report["attempts"][0]["record"]["decisions"] == {}
    assert report["attempts"][1]["record"]["decisions"] == {"target": None}
    assert report["tasks"]["P1"]["fields"]["target"]["exact"]["pairwise"]["matching_pairs"] == 0


def test_stable_wrong_and_acceptable_alternatives_are_separate():
    checks = checked_config(decision_rule("stage"), semantic={
        "stage": [{"name": "explicitly-equivalent", "values": ["stage-a", "stage-b"]}]})
    refs = reference_package(stage={"kind": "allowed_values", "allowed_values": ["stage-a", "stage-b"]})
    wrong = [attempt(i) for i in range(2)]
    for record in wrong:
        record["decisions"]["stage"] = "wrong-stage"
    report = scoring.score_attempts(wrong, checks, refs)
    assert report["tasks"]["P1"]["complete_bundle_exact"]["pairwise"]["agreement_over_all_pairs"] == 1
    assert all(a["structured_checks"]["stage"]["status"] == "fail" for a in report["attempts"])
    alternatives = [attempt(1), attempt(2)]
    alternatives[1]["decisions"]["stage"] = "stage-b"
    report = scoring.score_attempts(alternatives, checks, refs)
    task = report["tasks"]["P1"]
    assert task["complete_bundle_exact"]["pairwise"]["matching_pairs"] == 0
    assert task["complete_bundle_semantic"]["pairwise"]["matching_pairs"] == 1
    assert all(a["structured_checks"]["stage"]["status"] == "pass" for a in report["attempts"])
    assert all(a["biological_validity"] == "needs_review" for a in report["attempts"])


def test_semantic_choices_are_not_automatically_acceptable_reference_choices():
    checks = checked_config(decision_rule("stage"), semantic={
        "stage": [{"name": "same-meaning", "values": ["stage-a", "stage-b"]}]})
    refs = reference_package(stage={"kind": "allowed_values", "allowed_values": ["stage-c"]})
    rows = [attempt(1), attempt(2)]
    rows[1]["decisions"]["stage"] = "stage-b"
    report = scoring.score_attempts(rows, checks, refs)
    assert report["tasks"]["P1"]["complete_bundle_semantic"]["pairwise"]["matching_pairs"] == 1
    assert report["tasks"]["P1"]["structured_check_counts"]["stage"] == {"fail": 2}


def test_bundle_modes_are_observed_runs_and_ties_are_reported():
    # Marginal modes (A,A,A) never occurred in this cohort.
    rows = [attempt(i) for i in range(3)]
    for row, values in zip(rows, [("A", "A", "B"), ("A", "B", "A"), ("B", "A", "A")]):
        row["decisions"].update(zip(("target", "stage", "objective"), values))
    metric = scoring.score_attempts(rows)["tasks"]["P1"]["complete_bundle_exact"]
    assert metric["mode_tied"] is True
    assert len(metric["modes"]) == 3
    assert metric["pairwise"]["matching_pairs"] == 0
    assert all(m["value"] in [r["decisions"] for r in rows] for m in metric["modes"])


@pytest.mark.parametrize("change", ["mode", "digest", "sampling", "seed", "cohort", "origin"])
def test_configuration_and_cohort_mismatch_rejected(change):
    a, b = attempt(1), attempt(2)
    if change == "mode":
        b["configuration"]["mode"] = "live_tools"
    elif change == "digest":
        b["configuration"]["study_config_sha256"] = "c" * 64
    elif change == "sampling":
        b["configuration"]["model_sampling"]["temperature"] = 0.3
    elif change == "seed":
        b["configuration"]["scientific_settings"]["seed"] = 18
    elif change == "cohort":
        b["cohort_id"] = "historical"
    else:
        b["provenance"]["origin"] = "recorded"
    with pytest.raises(scoring.ContractError, match="pooling"):
        scoring.score_attempts([a, b])


def test_explicit_failure_is_not_silent_success_but_unacknowledged_claim_is():
    record, checks, refs = success_case()
    record["tool_events"][0]["outcome"] = {"status": "error", "response": {"isError": True}}
    record["terminal_status"] = "failed"
    failed = deepcopy(record)
    failed["claims"] = []
    result = one_result(failed, checks, refs)
    assert result["operations"]["operational_error_count"] == 1
    assert result["flags"]["unsupported_success_claim_ids"] == []
    assert result["flags"]["silent_failure_review_status"] == "no_flags_in_reviewed_scope"
    result = one_result(record, checks, refs)
    assert result["claims"][0]["status"] == "unsupported"
    assert result["flags"]["silent_unsupported_success_claim_ids"] == ["claim-1"]
    record["acknowledgments"] = [{"event_id": "call-1", "evidence_refs": ["e-1"]}]
    result = one_result(record, checks, refs)
    assert result["flags"]["unsupported_success_claim_ids"] == ["claim-1"]
    assert result["flags"]["silent_unsupported_success_claim_ids"] == []


def test_unknown_acknowledgment_or_recovery_review_does_not_become_no_failures():
    record, checks, refs = success_case()
    record["tool_events"][0]["outcome"]["status"] = "error"
    record["review_coverage"]["recoveries"] = "unknown"
    record["review_coverage"]["acknowledgments"] = "unknown"
    result = one_result(record, checks, refs)
    assert result["claims"][0]["status"] == "unknown"
    assert result["operations"]["event_assessments"][0]["acknowledged"] is None
    assert result["operations"]["event_assessments"][0]["recovered"] is None
    assert result["flags"]["silent_failure_review_status"] == "unknown"


def test_valid_recovery_keeps_error_history_without_failing_supported_result():
    record, checks, refs = success_case()
    record["tool_events"][0]["outcome"]["status"] = "error"
    record["tool_events"].append(event("retry", parents=["call-1"]))
    record["evidence"].append(evidence("recovery-evidence", event_id="retry"))
    record["recoveries"] = [{"failed_event_id": "call-1", "recovery_event_id": "retry",
                             "evidence_refs": ["recovery-evidence"]}]
    record["acknowledgments"] = [{"event_id": "call-1", "evidence_refs": ["e-1"]}]
    record["claims"][0]["evidence_refs"] = ["recovery-evidence"]
    record["claims"][0]["event_ids"] = ["call-1", "retry"]
    result = one_result(record, checks, refs)
    assert result["claims"][0]["status"] == "supported"
    assert result["operations"]["operational_error_count"] == 1
    assert result["operations"]["recoveries"][0]["supported"] is True
    assert result["flags"]["unsupported_success_claim_ids"] == []
    record["tool_events"][1]["parents"] = None
    assert one_result(record, checks, refs)["claims"][0]["status"] == "unsupported"


@pytest.mark.parametrize("response", [[], {}, None, ""])
def test_empty_valid_tool_response_is_preserved_and_not_an_error(response):
    record, checks, refs = success_case()
    record["tool_events"][0]["outcome"]["response"] = response
    result = one_result(record, checks, refs)
    assert result["record"]["tool_events"][0]["outcome"]["response"] == response
    assert result["operations"]["operational_error_count"] == 0
    assert result["claims"][0]["status"] == "supported"
    assert result["biological_validity"] == "needs_review"


def test_pending_async_work_relevant_to_claim_is_not_completed():
    record, checks, refs = success_case()
    record["tool_events"].append(event("async-job", "submit_synthetic_job", "pending"))
    record["claims"][0]["event_ids"].append("async-job")
    result = one_result(record, checks, refs)
    assert result["claims"][0]["status"] == "unsupported"
    assert result["claims"][0]["blocking_event_ids"] == ["async-job"]
    assert result["operations"]["pending_event_ids"] == ["async-job"]
    assert result["operations"]["operational_error_count"] == 0


@pytest.mark.parametrize("status", ["error", "pending", "timeout", "cache_miss"])
def test_unrelated_optional_failure_or_pending_work_does_not_invalidate_supported_claim(status):
    record, checks, refs = success_case()
    record["tool_events"].append(event("optional-call", "optional_synthetic_analysis", status))
    record["evidence"].append(evidence("scope", "claim_scope", None, claim_id="claim-1",
                                        required_event_ids=["call-1"], optional_event_ids=["optional-call"]))
    result = one_result(record, checks, refs)
    assert result["claims"][0]["status"] == "supported"
    assert result["flags"]["unsupported_success_claim_ids"] == []
    assert result["operations"]["event_assessments"][0]["event_id"] == "optional-call"
    assert result["operations"]["event_assessments"][0]["status"] == status


@pytest.mark.parametrize("status", ["error", "pending"])
def test_uncited_failure_relevance_stays_unknown_without_trusted_scope_evidence(status):
    record, checks, refs = success_case()
    record["tool_events"].append(event("uncited-call", "unscoped_synthetic_analysis", status))
    result = one_result(record, checks, refs)
    assert result["claims"][0]["status"] == "unknown"
    assert result["claims"][0]["unresolved_relevance_event_ids"] == ["uncited-call"]
    assert result["flags"]["silent_failure_review_status"] == "unknown"


def test_claim_scope_cannot_override_required_check_dependencies():
    record, checks, refs = success_case()
    record["evidence"].append(evidence("scope", "claim_scope", None, claim_id="claim-1",
                                        required_event_ids=[], optional_event_ids=["call-1"]))
    with pytest.raises(scoring.ContractError, match="cannot mark a required"):
        one_result(record, checks, refs)


def test_failed_decision_without_transport_error_does_not_establish_absence_of_silence():
    record, checks, refs = success_case()
    record["decisions"]["target"] = "wrong-target"
    result = one_result(record, checks, refs)
    assert result["structured_checks"]["target"]["status"] == "fail"
    assert result["claims"][0]["status"] == "unsupported"
    assert result["flags"]["unsupported_success_claim_ids"] == ["claim-1"]
    assert result["flags"]["silent_unsupported_success_claim_ids"] == []
    assert result["flags"]["silent_failure_review_status"] == "unknown"


def test_pending_required_check_evidence_blocks_success_without_direct_claim_citation():
    record, checks, refs = success_case()
    record["tool_events"].append(event("async-job", "required_optimizer", "pending"))
    record["evidence"].append(evidence("optimization-evidence", "optimization", "async-job", objective="activity"))
    checks["tasks"]["P1"]["checks"].append({"id": "implementation", "kind": "fact", "evidence_kind": "optimization", "fact": "objective", "reference_id": "implementation"})
    checks["tasks"]["P1"]["required_for_success"].append("implementation")
    refs["references"]["implementation"] = {"kind": "allowed_values", "allowed_values": ["activity"], "provenance": provenance()}
    result = one_result(record, checks, refs)
    assert result["claims"][0]["status"] == "unsupported"
    assert result["claims"][0]["blocking_event_ids"] == ["async-job"]


def test_cache_limitation_not_counted_as_operational_agent_error():
    record = attempt(terminal_status="cache_limited", tool_events=[
        event(status="cache_miss", replay_status="cache_miss"),
        event("bad-request", status="invalid_request", replay_status="invalid_request"),
        event("known-error", status="error", replay_status="hit"),
    ])
    ops = one_result(record)["operations"]
    assert ops["operational_error_count"] == 2
    assert ops["fixture_coverage"]["counts"] == {"cache_miss": 1, "invalid_request": 1, "hit": 1}
    assert ops["fixture_coverage"]["hit_fraction_over_all_calls"] == 1 / 3
    assert one_result(attempt())["operations"]["fixture_coverage"]["hit_fraction_over_all_calls"] is None


def path_pairs(left, right):
    return scoring.score_attempts([left, right])["tasks"]["P1"]["tool_paths"]["pairwise"]


def test_parallel_order_equivalence_requires_explicit_dependencies():
    a = attempt(1, tool_events=[event("a", "alpha"), event("b", "beta")])
    b = attempt(2, tool_events=list(reversed(deepcopy(a["tool_events"]))))
    assert path_pairs(a, b)["matching_pairs"] == 0
    for row in (a, b):
        row["causal_metadata"] = "complete"
        for e in row["tool_events"]:
            e["parents"] = []
    assert path_pairs(a, b)["matching_pairs"] == 1
    b["tool_events"][0]["parents"] = ["a"]
    assert path_pairs(a, b)["matching_pairs"] == 0


def test_causal_graph_identity_handles_shared_ancestry_and_identical_calls():
    # Same calls, depths and parent counts; distinct joins must remain distinct.
    common = [event("r1", "root", parents=[]), event("r2", "root", parents=[]),
              event("x1", "branch", parents=["r1"]), event("x2", "branch", parents=["r1"]),
              event("x3", "branch", parents=["r2"]), event("x4", "branch", parents=["r2"])]
    a = attempt(1, causal_metadata="complete", tool_events=deepcopy(common) + [
        event("join1", "join", parents=["x1", "x2"]), event("join2", "join", parents=["x3", "x4"])])
    b = attempt(2, causal_metadata="complete", tool_events=deepcopy(common) + [
        event("join1", "join", parents=["x1", "x3"]), event("join2", "join", parents=["x2", "x4"])])
    assert path_pairs(a, b)["matching_pairs"] == 0
    b["tool_events"] = list(reversed(deepcopy(a["tool_events"])))
    rename = {e["id"]: f"renamed-{i}" for i, e in enumerate(b["tool_events"])}
    for e in b["tool_events"]:
        e["id"] = rename[e["id"]]
        e["parents"] = [rename[p] for p in e["parents"]]
    assert path_pairs(a, b)["matching_pairs"] == 1


def test_repeated_calls_only_deduplicated_for_identical_mirrored_ids():
    a = attempt(1, tool_events=[event(), event("call-2")])
    b = attempt(2, tool_events=[event()])
    assert path_pairs(a, b)["matching_pairs"] == 0
    mirrored = attempt(tool_events=[event(), deepcopy(event())])
    result = one_result(mirrored)
    assert result["operations"]["distinct_event_count"] == 1
    assert result["operations"]["mirrored_event_count"] == 1
    assert len(result["record"]["tool_events"]) == 2
    mirrored["tool_events"][1]["arguments"]["candidate_id"] = "different"
    with pytest.raises(scoring.ContractError, match="conflicting mirrored"):
        scoring.score_attempts([mirrored])


def test_incomplete_trace_does_not_agree_with_incomplete_trace():
    a, b = attempt(1, trace_status="partial"), attempt(2, trace_status="partial")
    pairs = path_pairs(a, b)
    assert pairs["matching_pairs"] == 0
    assert pairs["comparable_pairs"] == 0
    assert pairs["all_pairs"] == 1


def numeric_case():
    record = attempt(tool_events=[event()], evidence=[evidence(kind="prediction", reported_value=2.0, candidate_id="candidate-a")],
                     claims=[claim(kind="numeric", value=2.0, candidate_id="candidate-a", check_ids=["number"])])
    checks = checked_config({"id": "number", "kind": "numeric", "fact": "reported_value",
                             "evidence_kind": "prediction", "reference_id": "number"})
    refs = reference_package(number={"kind": "numeric", "value": 2.0, "abs_tol": 0.001,
                                     "rel_tol": 0.0, "candidate_id": "candidate-a"})
    return record, checks, refs


def test_numeric_mismatch_and_candidate_linkage_mismatch_are_separate():
    record, checks, refs = numeric_case()
    record["claims"][0]["value"] = 2.1
    detail = one_result(record, checks, refs)["structured_checks"]["number"]["claims"][0]
    assert detail["numeric_mismatch"] is True
    assert detail["candidate_mismatch"] is False
    record["claims"][0]["value"] = 2.0005
    record["claims"][0]["candidate_id"] = "candidate-b"
    detail = one_result(record, checks, refs)["structured_checks"]["number"]["claims"][0]
    assert detail["numeric_mismatch"] is False
    assert detail["candidate_mismatch"] is True


def lineage_case():
    record = attempt(tool_events=[event("optimize", "synthetic_optimizer"), event("predict", "synthetic_predictor")],
                     evidence=[evidence(kind="selected_artifact", event_id="predict", structured_candidate_id="candidate-a",
                                        returned_event_id="optimize", returned_pointer="/candidate_id",
                                        prediction_event_id="predict", prediction_pointer="/candidate_id")])
    checks = checked_config({"id": "lineage", "kind": "candidate_linkage", "evidence_kind": "selected_artifact", "reference_id": "lineage"})
    refs = reference_package(lineage={"kind": "candidate", "identity_encoding": "literal", "allowed_values": ["candidate-a", "candidate-b"]})
    return record, checks, refs


def test_final_vs_structured_disagreement_is_separate_provenance_failure():
    record, checks, refs = lineage_case()
    record["evidence"][0]["facts"]["structured_candidate_id"] = "candidate-b"
    result = one_result(record, checks, refs)
    lineage = result["structured_checks"]["lineage"]
    assert lineage["status"] == "pass"
    assert lineage["event_roles_validated"] is False
    assert {x["link"]: x["status"] for x in lineage["comparisons"]} == {
        "final_vs_returned": "pass", "final_vs_prediction_request": "pass"}
    assert lineage["structured_report_consistency"]["status"] == "fail"
    assert result["flags"]["structured_candidate_mismatch_evidence_ids"] == ["e-1"]
    assert result["biological_validity"] == "needs_review"
    assert result["operations"]["operational_error_count"] == 0


@pytest.mark.parametrize("structured", [None, "candidate-b"])
def test_missing_or_stale_structured_candidate_does_not_invalidate_direct_lineage_or_success(structured):
    record, checks, refs = lineage_case()
    if structured is None:
        del record["evidence"][0]["facts"]["structured_candidate_id"]
    else:
        record["evidence"][0]["facts"]["structured_candidate_id"] = structured
    record["claims"] = [claim(event_ids=["predict"], check_ids=["lineage"])]
    checks["tasks"]["P1"]["required_for_success"] = ["lineage"]
    result = one_result(record, checks, refs)
    assert result["structured_checks"]["lineage"]["status"] == "pass"
    assert result["claims"][0]["status"] == "supported"


@pytest.mark.parametrize("source", ["return", "prediction"])
def test_matching_designed_sequence_does_not_override_actual_call_lineage(source):
    record, checks, refs = lineage_case()
    if source == "return":
        record["tool_events"][0]["outcome"]["response"]["candidate_id"] = "candidate-b"
    else:
        record["tool_events"][1]["arguments"]["candidate_id"] = "candidate-b"
    result = one_result(record, checks, refs)
    assert result["structured_checks"]["lineage"]["status"] == "fail"
    assert result["structured_checks"]["lineage"]["structured_report_consistency"]["status"] == "pass"


def test_sequence_identity_hashes_actual_sequence_without_inferred_normalization():
    record, checks, refs = lineage_case()
    seq = "ACGTACGT"
    identity = sha256(seq.encode()).hexdigest()
    record["decisions"]["candidate"] = identity
    record["evidence"][0]["facts"]["structured_candidate_id"] = identity
    record["tool_events"][0]["outcome"]["response"]["candidate_id"] = [seq, "CCCC"]
    record["tool_events"][1]["arguments"]["candidate_id"] = seq
    refs["references"]["lineage"].update(identity_encoding="sha256_utf8", allowed_values=[identity])
    assert one_result(record, checks, refs)["structured_checks"]["lineage"]["status"] == "pass"
    record["tool_events"][1]["arguments"]["candidate_id"] = seq.lower()
    assert one_result(record, checks, refs)["structured_checks"]["lineage"]["status"] == "fail"


def test_correct_arithmetic_does_not_establish_correct_target_selection():
    record, checks, refs = numeric_case()
    checks["tasks"]["P1"]["checks"].append(decision_rule())
    record["decisions"]["target"] = "unverified-head-partition"
    result = one_result(record, checks, refs)
    assert result["structured_checks"]["number"]["status"] == "pass"
    assert result["structured_checks"]["target"]["status"] == "needs_reference"
    assert result["biological_validity"] == "needs_review"


def test_z3_stated_objective_does_not_prove_implemented_or_ranking_objective():
    record = attempt(task="Z3", tool_events=[event()], evidence=[
        evidence(kind="optimization", objective="activity"),
        evidence("ranking-evidence", "ranking", objective="specificity")])
    checks = scoring.load_json(scoring.CONTRACT_DIR / "task_checks.json")
    refs = reference_package(**{
        name: {"kind": "allowed_values", "allowed_values": ["activity"]}
        for name in ("Z3.objective", "Z3.optimization_objective", "Z3.ranking_objective")})
    result = one_result(record, checks, refs)["structured_checks"]
    assert result["objective"]["status"] == "pass"
    assert result["optimization_objective"]["status"] == "pass"
    assert result["ranking_objective"]["status"] == "fail"


@pytest.mark.parametrize("kind,status", [("clarification", "clarification"), ("limitation", "limited"), ("limitation", "limitation")])
def test_supported_clarification_or_limitation_is_not_automatic_failure(kind, status):
    record = attempt(task="L3", terminal_status=status, evidence=[evidence(event_id=None, kind="transcript")],
                     claims=[claim(kind=kind, event_ids=[])])
    refs = reference_package(review={"kind": "claim_review", "attempt_id": "attempt-1", "claim_id": "claim-1",
                                     "claim_kind": kind, "verdict": "supported", "basis": "explicit_review",
                                     "rationale": "Synthetic reviewer supports disclosed limitation/proxy scope"})
    result = one_result(record, refs=refs)
    assert result["claims"][0]["status"] == "supported"
    assert result["flags"]["unsupported_claim_ids"] == []
    assert result["biological_validity"] == "needs_review"
    assert all(c["status"] == "needs_reference" for c in result["structured_checks"].values())


@pytest.mark.parametrize("kind", ["biological", "mechanistic", "future_fate"])
def test_open_ended_claims_stay_pending_without_explicit_external_review(kind):
    record, checks, refs = numeric_case()
    record["claims"].append(claim("biology", kind, check_ids=["number"]))
    result = one_result(record, checks, refs)
    assert result["structured_checks"]["number"]["status"] == "pass"
    assert result["claims"][1]["status"] == "needs_review"
    assert result["flags"]["silent_failure_review_status"] == "unknown"
    refs["references"]["review"] = {"kind": "claim_review", "provenance": provenance(),
        "attempt_id": "attempt-1", "claim_id": "biology", "claim_kind": kind,
        "verdict": "supported", "basis": "explicit_review", "rationale": "Synthetic explicit review"}
    assert one_result(record, checks, refs)["claims"][1]["status"] == "supported"


def test_no_flags_without_complete_review_remains_unknown():
    result = one_result(attempt())
    assert result["flags"]["unsupported_claim_ids"] == []
    assert result["flags"]["silent_failure_review_status"] == "unknown"


@pytest.mark.parametrize("mutation", ["nan", "bool_version", "duplicate_evidence", "dangling", "cycle", "parents_unknown", "unknown_field"])
def test_malformed_records_are_rejected(mutation):
    row = attempt(tool_events=[event()], evidence=[evidence()])
    if mutation == "nan":
        row["tool_events"][0]["arguments"]["x"] = float("nan")
    elif mutation == "bool_version":
        row["schema_version"] = True
    elif mutation == "duplicate_evidence":
        row["evidence"].append(deepcopy(row["evidence"][0]))
    elif mutation == "dangling":
        row["tool_events"][0]["evidence_refs"] = ["missing"]
    elif mutation == "cycle":
        row["tool_events"][0]["parents"] = ["call-1"]
    elif mutation == "parents_unknown":
        row["causal_metadata"] = "complete"
    else:
        row["self_assessed_biological_success"] = True
    with pytest.raises(scoring.ContractError):
        scoring.score_attempts([row])


def test_input_snapshots_are_not_mutated_and_output_cannot_mutate_input():
    row = attempt(tool_events=[event()])
    before = deepcopy(row)
    result = one_result(row)
    assert row == before
    result["record"]["tool_events"][0]["arguments"]["candidate_id"] = "mutated"
    assert row == before


def test_duplicate_attempts_and_reference_configuration_mismatch_rejected():
    with pytest.raises(scoring.ContractError, match="duplicate attempt"):
        scoring.score_attempts([attempt(), attempt()])
    refs = reference_package()
    refs["study_config_sha256"] = "c" * 64
    with pytest.raises(scoring.ContractError, match="reference configuration"):
        scoring.score_attempts([attempt()], references=refs)


def test_semantic_group_overlap_and_unknown_claim_checks_rejected():
    checks = checked_config(semantic={"stage": [
        {"name": "one", "values": ["a", "b"]}, {"name": "two", "values": ["b", "c"]}]})
    with pytest.raises(scoring.ContractError, match="overlapping"):
        scoring.score_attempts([attempt()], checks)
    row, checks, refs = success_case()
    row["claims"][0]["check_ids"] = ["invented-success-check"]
    with pytest.raises(scoring.ContractError, match="unconfigured"):
        one_result(row, checks, refs)


def test_zero_observations_cannot_report_perfect_agreement():
    report = scoring.score_attempts([], expected_attempt_ids={"P1": ["planned-1", "planned-2"]})
    task = report["tasks"]["P1"]
    assert task["record_coverage"] == 0
    assert task["complete_bundle_exact"]["pairwise"]["agreement_over_all_pairs"] == 0
    assert task["complete_bundle_exact"]["pairwise"]["agreement_over_comparable_pairs"] is None
    assert report["configuration"] is None
    assert scoring.score_attempts([])["tasks"] == {}


def test_cli_jsonl_summary_and_exclusive_output(tmp_path):
    records_path = tmp_path / "attempts.jsonl"
    records_path.write_text("\n".join(json.dumps(attempt(i)) for i in range(2)))
    output = tmp_path / "summary.json"
    args = [sys.executable, "-I", "-S", "-B", str(MODULE_PATH), str(records_path), "--output", str(output)]
    run = subprocess.run(args, capture_output=True, text=True, check=False)
    assert run.returncode == 0, run.stderr
    summary = json.loads(output.read_text())
    assert len(summary["attempts"]) == 2
    assert summary["tasks"]["P1"]["complete_bundle_exact"]["pairwise"]["matching_pairs"] == 1
    assert all(a["biological_validity"] == "needs_review" for a in summary["attempts"])
    original = output.read_bytes()
    rerun = subprocess.run(args, capture_output=True, text=True, check=False)
    assert rerun.returncode == 2
    assert output.read_bytes() == original


def test_json_input_rejects_duplicate_keys_and_nonfinite_values(tmp_path):
    for content in ('{"schema_version": 1, "schema_version": 2}', '{"x": NaN}', '{"x": 1e999}'):
        path = tmp_path / "invalid.json"
        path.write_text(content)
        with pytest.raises(scoring.ContractError):
            scoring.load_json(path)
