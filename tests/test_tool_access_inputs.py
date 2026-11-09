"""Invariant checks for the six preselected scientific inputs."""

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "analysis/tool-access-evaluation/20261109/inputs"
ARCHIVE = Path(
    "/hpc/scratch/group.data.science/yang-joon.kim/"
    "agenticCRE-harness-comparison/20261008T210217Z-output-fixed-staged"
)


def _read(name):
    return json.loads((INPUTS / name).read_text())


def test_six_inputs_are_exact_and_answer_free():
    manifest = _read("input_manifest.json")
    assert manifest["visibility"] == "agent-visible"
    tasks = {task["task_id"]: task for task in manifest["tasks"]}
    assert list(tasks) == ["S1", "S2", "C1", "C2", "W1", "W2"]
    assert [len(tasks[t]["candidates"]) for t in tasks] == [1, 1, 3, 3, 1, 1]
    assert "predictions" not in (INPUTS / "input_manifest.json").read_text()
    assert "archival_prediction" not in (INPUTS / "input_manifest.json").read_text()
    assert manifest["context_id"] == hashlib.sha256(
        json.dumps(manifest["context"], sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    for task in tasks.values():
        assert task["context_id"] == manifest["context_id"]
        assert not set(task["target_head_indices"]) & set(task["background_head_indices"])
        assert len(task["target_head_indices"]) == 1
        assert len(task["background_head_indices"]) == (24 if task["stage"] == "16hpf" else 31)
        for candidate in task["candidates"]:
            sequence = candidate["sequence"]
            assert len(sequence) == 200 and set(sequence) <= set("ACGT")
            assert hashlib.sha256(sequence.encode()).hexdigest() == candidate["sequence_sha256"]
    assert tasks["S1"]["target_head_indices"] == [75]
    assert tasks["S2"]["target_head_indices"] == [114]
    assert tasks["C2"]["target_head_indices"] == [128]
    assert tasks["W1"]["target_head_indices"] == [75]
    assert tasks["W2"]["target_head_indices"] == [128]
    assert tasks["W1"]["candidates"][0]["sequence"] != tasks["W2"]["candidates"][0]["sequence"]
    assert tasks["W1"]["optimizer"]["max_iterations"] == tasks["W2"]["optimizer"]["max_iterations"] == 1
    assert tasks["W1"]["objective"]["mode"] == "log_gap"
    assert tasks["W2"]["objective"]["mode"] == "target_only"


def test_selection_evidence_is_archived_and_ranking_disagrees():
    manifest = _read("input_manifest.json")
    controller = _read("controller_reference.json")
    assert controller["visibility"].startswith("controller-only")
    assert controller["context_id"] == manifest["context_id"]
    tasks = {task["task_id"]: task for task in manifest["tasks"]}
    for task_id, task in tasks.items():
        refs = controller["tasks"][task_id]["candidate_evidence"]
        assert len(refs) == len(task["candidates"])
        for candidate, ref in zip(task["candidates"], refs):
            assert ref["candidate_id"] == candidate["candidate_id"]
            assert ref["sequence_sha256"] == candidate["sequence_sha256"]
            source = ref["source"]
            source_path = Path(source["source_file"])
            assert source_path.is_relative_to(ARCHIVE)
            assert hashlib.sha256(source_path.read_bytes()).hexdigest() == source["source_file_sha256"]
            if "archival_prediction" in ref:
                prediction = ref["archival_prediction"]
                assert len(prediction["vector"]) == 304
                assert prediction["target_mean"] == prediction["vector"][task["target_head_indices"][0]]
    c2 = controller["tasks"]["C2"]["candidate_evidence"]
    targets = [x["archival_prediction"]["target_mean"] for x in c2]
    gaps = [x["archival_prediction"]["log_gap"] for x in c2]
    assert targets[0] > targets[1] > targets[2]
    assert gaps[0] < gaps[1] < gaps[2]


def test_archived_filter_matches_frozen_checkpoint_order():
    manifest = _read("input_manifest.json")
    tasks = {task["task_id"]: task for task in manifest["tasks"]}
    comparisons = [
        ("P1", "on", 0, "notochord", "16hpf", "S1"),
        ("P1", "off", 0, "notochord", "24hpf", None),
        ("Z3", "off", 0, "myotome", "24hpf", "C2"),
    ]
    for historical_task, arm, rep, celltype, stage, fixture_id in comparisons:
        path = ARCHIVE / historical_task / arm / f"rep{rep}" / "attempt0001/raw_tool_calls.json"
        calls = json.loads(path.read_text())
        result = next(
            json.loads(call["tool_output"][0]["text"])
            for call in calls
            if call.get("tool_name") in ("mcp__prediction__decima_filter_tasks", "mcp__prediction__filter_celltypes")
            and call.get("tool_input", {}).get("target_celltype") == celltype
            and call.get("tool_input", {}).get("timepoint") == stage
        )
        if fixture_id is not None:
            fixture = tasks[fixture_id]
            assert result["target_indices"] == fixture["target_head_indices"]
            assert result["background_indices"] == fixture["background_head_indices"]
        else:
            assert result["target_indices"] == [131]
            assert result["background_indices"] == [i for i in range(112, 144) if i != 131]
