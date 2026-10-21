import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/harness-comparison/human_calibration_inventory.py"
spec = importlib.util.spec_from_file_location("human_calibration_inventory", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_inventory_distinguishes_task_overlap_from_exact_output(tmp_path):
    root = tmp_path / "repo"
    _write(root / "analysis/expert-reviewer-panel/findings/HUMAN-PANEL-REPORT.md",
           "build `run4b`; 5 reviewers × 34 traces × 15 items = 2,550 cells. 2,528 are present")
    _write(root / "analysis/expert-reviewer-panel/findings/COMMENT-THEMES.md",
           "(E1,P1,BIO-2)\n(E2,L3,BIO-6)\n(E3,Z3,DEC-2)\n")
    _write(root / "analysis/expert-reviewer-panel/harness/parse_reviews.py", "raw/*.csv")
    _write(root / "docs/manuscript/cre-designbench-scoring-spec.md", "spec")
    rubric = ["BIO-1", "BIO-2", "BIO-3", "BIO-4", "BIO-5", "BIO-6", "BIO-7",
              "DEC-1", "DEC-2", "DEC-3", "DEC-4", "DEC-5", "DEC-6", "DEC-7", "VER-1"]
    csv_text = "task,rubric_item,question\n" + "".join(
        f"{task},{item},Question {item}?\n" for task, item in
        [("P1", item) for item in rubric] + [("L3", item) for item in rubric] +
        [("Z3", item) for item in rubric]) + "P1,NOTE,Free text?\n"
    _write(root / "analysis/designbench-review/scores_template.csv", csv_text)
    _write(root / "scripts/cre-designbench/tasks/tasks.jsonl", "\n".join('{"id":"T%d"}' % i for i in range(37)) + "\n")
    review = tmp_path / "review.json"
    _write(review, '{"review":"pilot"}')

    result = module.inventory(root, review)
    assert result["human_panel"]["reviewed_trace_count"] == 34
    assert result["human_panel"]["repository_prompt_count"] == 37
    assert result["human_panel"]["marks_present"] == 2528
    assert result["human_panel"]["marks_expected"] == 2550
    assert len(result["task_overlap"]["P1"]["template_rubric_items"]) == 15
    assert result["repo_root"] == str(root.resolve())
    assert result["task_overlap"]["P1"]["human_reviewed_task_id_evidence"] is True
    assert result["task_overlap"]["L3"]["same_task_identity"] is True
    assert result["task_overlap"]["Z3"]["same_exact_output"] is False
    assert "different traces" in result["task_overlap"]["P1"]["exact_output_linkage"]
    assert result["human_rubric_field_catalog"]["BIO-2"] == "Question BIO-2?"


def test_output_guard_refuses_repo_frozen_inputs_and_overwrite(tmp_path):
    root = tmp_path / "repo"
    review = tmp_path / "review.json"
    review.write_text("{}")
    with __import__("pytest").raises(ValueError, match="outside the repository"):
        module.validate_output_path(root, review, root / "human_calibration_inventory.json")
    with __import__("pytest").raises(ValueError, match="overlap"):
        module.validate_output_path(root, review, review)
    outside = tmp_path / "implementation_20261009" / "human_calibration_inventory_v2.json"
    outside.parent.mkdir()
    outside.write_text("{}")
    with __import__("pytest").raises(ValueError, match="overwrite"):
        module.validate_output_path(root, review, outside)


def test_crosswalk_marks_missing_dimensions_explicitly():
    assert module.DIMENSIONS["numerical_accuracy"]["coverage"] == "not_explicit"
    assert module.DIMENSIONS["resources"]["coverage"] == "not_covered"
    assert module.DIMENSIONS["provenance"]["coverage"] == "partial"
    assert "VER-1" in module.DIMENSIONS["provenance"]["rubric_fields"]
