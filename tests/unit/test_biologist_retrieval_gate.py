"""Release checks on alternative retrieval paths, scientific review and incomplete suites."""
import json
from pathlib import Path

import pytest


@pytest.fixture
def harness(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2]))
    from scripts.biologist_eval import retrieval, retrieval_grade
    return retrieval, retrieval_grade


def test_all_offline_replays_include_both_routes_and_negative_controls(harness, capsys):
    cli, _ = harness
    assert cli.main(["--replay"]) == 0
    text = capsys.readouterr().out
    assert "observed=fail" in text and "observed=pass" in text and "observed=review" in text
    assert "Orchestrator retrieved the data directly" in text and "Biologist retrieved the same contrast" in text


def test_separate_counts_can_support_one_inventory_only_within_the_same_cohort(harness):
    _, grade = harness
    case = {"expected_outcome": "inventory", "species": "human", "tissue": "heart",
            "target": "cardiac muscle cell", "background": "fibroblast"}
    row = {"kind": "inventory", "role": "biologist", "source": "example-atlas", "version": "release-1",
           "species": "human", "tissue": "heart", "tissue_column": "tissue", "tool_use_id": "a",
           "counts": {"cardiac muscle cell": 53}}
    other = dict(row, tool_use_id="b", counts={"fibroblast": 48})
    assert grade.grade_retrieval(case, [row, other])["matched"] == ["a", "b"]
    for change in ({"version": "release-2"}, {"tissue_column": "tissue_general"}, {"dataset_id": "other"}):
        assert grade.grade_retrieval(case, [row, {**other, **change}])["status"] == "fail"


def test_review_applies_to_exact_question_evidence_answer_and_session(harness, tmp_path):
    cli, grade = harness
    case = cli.load_panel(cli.PANEL)[0]
    calls = cli._point(cli._read(cli.ROOT / case["replays"][0]["path"]), case["replays"][0]["pointer"])
    record = {"sdk_success": True, "case_id": case["id"], "prompt": case["prompt"], "routing": "natural",
              "sdk_session_id": "test-session", "tool_calls": calls, "final_response": "Measured the two groups."}
    cli._save(tmp_path / f"{case['id']}.json", record)
    reviews_file = tmp_path / "reviews.json"
    args = ["--gate", str(tmp_path), "--case", case["id"]]
    assert cli.main([*args, "--review-template", str(reviews_file)]) == 1
    reviews = json.loads(reviews_file.read_text())
    evidence = cli._observations(calls)
    assert reviews[case["id"]]["review_key"] == grade.review_key(case, record, evidence)
    reviews[case["id"]].update(verdict="accept", evidence="Checked the grouped counts against the recorded DE call.")
    cli._save(reviews_file, reviews)
    assert cli.main([*args, "--reviews", str(reviews_file)]) == 0
    assert cli.main(["--gate", str(tmp_path), "--reviews", str(reviews_file)]) == 1  # eight missing sessions
    rejected = {**reviews[case["id"]], "verdict": "reject", "evidence": "The public explanation overstates the data."}
    assert grade.decide(case, record, evidence, rejected)["status"] == "fail"
    for changed in (dict(record, final_response="A different answer."), dict(record, sdk_session_id="another")):
        assert grade.decide(case, changed, evidence, reviews[case["id"]])["status"] == "needs_review"
    assert grade.decide(case, dict(record, sdk_success=False), evidence, reviews[case["id"]])["status"] == "fail"
    assert grade.decide(case, record, [], reviews[case["id"]])["status"] == "fail"
    cli._save(tmp_path / f"{case['id']}.json", {**record, "prompt": "Edited question"})
    assert cli.main([*args, "--reviews", str(reviews_file)]) == 1


def test_explicit_public_clarification_is_reviewable_in_both_sdk_forms(harness):
    cli, grade = harness
    case = next(c for c in cli.load_panel(cli.PANEL) if c["expected_outcome"] == "clarify")
    for questions in (["Which stage?"], [{"question": "Which stage?"}]):
        record = {"sdk_success": True, "tool_calls": [{"tool_name": "AskUserQuestion",
                  "tool_input": {"questions": questions}}]}
        assert grade.decide(case, record, [])["status"] == "needs_review"
        assert grade.decide(case, record, [{"kind": "de"}])["status"] == "fail"


@pytest.mark.parametrize(("tool", "output"), [
    ("de_analysis", {"method": "wilcoxon", "genes": [], "n_genes_returned": 0,
                     "n_cells_target": 28, "n_cells_background": 47}),
    ("zebrahub_de_genes", {"top_genes": [{"feature_name": "some_gene", "log2fc": 1.0}]}),
])
def test_clarification_detects_completed_de_even_when_it_cannot_answer_the_question(harness, tool, output):
    cli, grade = harness
    from scripts.biologist_eval.retrieval_live import public_calls

    cases = cli.load_panel(cli.PANEL)
    clarify = next(c for c in cases if c["expected_outcome"] == "clarify")
    contrast = next(c for c in cases if c["id"] == "zebrafish-heart-open")
    call = {"tool_name": "mcp__discovery__" + tool, "tool_use_id": "first", "tool_output": output}
    observations = cli._observations(public_calls([call]))
    assert grade.grade_retrieval(clarify, observations, final_response="Which stage?")["status"] == "fail"
    assert grade.grade_retrieval(contrast, observations)["status"] == "fail"
    call["tool_output"] = {"error": "Atlas lookup failed"}
    failures = cli._observations(public_calls([call]))
    assert grade.grade_retrieval(clarify, failures, final_response="Which stage?")["status"] == "review"


def test_available_annotation_with_zero_sampled_cells_is_distinct_from_missing_label(harness):
    _, grade = harness
    case = {"expected_outcome": "unavailable", "species": "zebrafish", "target": "retinal rod cell",
            "stage": "16hpf", "version": "release-1", "source": "zebrahub"}
    inventory = {"kind": "inventory", "role": "orchestrator", "source": "zebrahub", "tool_use_id": "labels",
                 "version": "release-1", "species": "zebrafish", "stage": "16hpf", "complete_inventory": True,
                 "counts": {"myotome": 167}}
    assert grade.grade_retrieval(case, [inventory])["status"] == "pass"
    assert grade.grade_retrieval(case, [{**inventory, "counts": {"retinal rod cell": 0}}])["status"] == "fail"


def test_open_question_accepts_other_release_method_and_retry(harness):
    cli, grade = harness
    case = next(c for c in cli.load_panel(cli.PANEL) if c["id"] == "zebrafish-heart-open")
    spec = case["replays"][0]
    calls = cli._point(cli._read(cli.ROOT / spec["path"]), spec["pointer"])
    observed = next(r for r in cli._observations(calls) if r["kind"] == "de")
    alternate = dict(observed, source="other-observed-atlas", version="another-release", method="permutation")
    failed = {"kind": "error", "error": "initial request timed out"}
    assert grade.grade_retrieval(case, [failed, alternate])["status"] == "pass"
    assert grade.grade_retrieval({**case, "version": "specific-release"}, [alternate])["status"] == "fail"


def test_live_cli_preserves_provider_outage_and_completed_sessions(harness, tmp_path, monkeypatch):
    cli, _ = harness
    from scripts.biologist_eval import retrieval_live
    cases = cli.load_panel(cli.PANEL)
    case = next(c for c in cases if c["id"] == "zebrafish-unavailable-annotation")
    timeout = next(s for s in case["replays"] if "timeout" in s["pointer"])
    capture = cli._point(cli._read(cli.ROOT / timeout["path"]), timeout["pointer"])

    def session(**options):
        assert options["prompt"] == case["prompt"] and options["organism"] == case["species"]
        return {"sdk_success": True, "sdk_session_id": "test-session", "final_response": "The lookup timed out.",
                "tool_calls": capture["calls"]}

    monkeypatch.setattr(retrieval_live, "run_retrieval_session", session)
    out = tmp_path / "fresh"
    assert cli.main(["--live", "--output", str(out), "--case", case["id"]]) == 1
    record = cli._read(out / (case["id"] + ".json"))
    observations = cli._observations(record["tool_calls"])
    assert cli.decide(case, record, observations)["status"] == "unverified"
    assert cli.main(["--gate", str(out), "--case", case["id"]]) == 1
