"""Invariant checks for the six preselected scientific inputs."""

import hashlib
import io
import json
from functools import lru_cache
from pathlib import Path
import tarfile


ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "analysis/tool-access-evaluation/20261109/inputs"
ARCHIVE = Path(
    "/hpc/scratch/group.data.science/yang-joon.kim/"
    "agenticCRE-harness-comparison/20261008T210217Z-output-fixed-staged"
)


SOURCE_EVIDENCE = INPUTS / "source_evidence"
SOURCE_NAMES = frozenset({
    "P1/off/rep0/attempt0001/raw_tool_calls.json",
    "P1/on/rep0/attempt0001/raw_tool_calls.json",
    "Z3/off/rep0/attempt0001/raw_tool_calls.json",
    "Z3/on/rep0/attempt0001/raw_tool_calls.json",
})
MAX_SOURCE_BYTES = 2 * 1024 * 1024
MAX_TOTAL_SOURCE_BYTES = 4 * 1024 * 1024


def _bounded_read(path, maximum):
    assert path.is_file() and not path.is_symlink()
    with path.open("rb") as handle:
        data = handle.read(maximum + 1)
    assert len(data) <= maximum
    return data


@lru_cache(maxsize=1)
def _archived_sources():
    """Read only whitelisted regular members; never extract to the filesystem."""
    manifest = json.loads(_bounded_read(SOURCE_EVIDENCE / "evidence_manifest.json", 65536))
    assert manifest["archive_name"] == "source_evidence.tar.gz"
    packed = _bounded_read(SOURCE_EVIDENCE / "source_evidence.tar.gz", 2 * 1024 * 1024)
    assert len(packed) == manifest["archive_bytes"]
    assert hashlib.sha256(packed).hexdigest() == manifest["archive_sha256"]
    evidence = manifest["evidence"]
    assert evidence["schema_version"] == "tool-access-input-source-evidence-v1"
    assert evidence["source_archive_root"] == str(ARCHIVE)
    controller_hash = hashlib.sha256((INPUTS / "controller_reference.json").read_bytes()).hexdigest()
    assert controller_hash == evidence["controller_reference_sha256"]
    records = evidence["files"]
    assert len(records) == len(SOURCE_NAMES)
    by_name = {record["path"]: record for record in records}
    assert set(by_name) == SOURCE_NAMES
    members = {}
    total = 0
    with tarfile.open(fileobj=io.BytesIO(packed), mode="r|gz") as archive:
        for member in archive:
            assert member.name in SOURCE_NAMES | {"EVIDENCE_MANIFEST.json"}
            assert member.name not in members and member.isfile()
            limit = 65536 if member.name == "EVIDENCE_MANIFEST.json" else MAX_SOURCE_BYTES
            assert 0 <= member.size <= limit
            total += member.size
            assert total <= MAX_TOTAL_SOURCE_BYTES
            handle = archive.extractfile(member)
            assert handle is not None
            with handle:
                data = handle.read(limit + 1)
            assert len(data) == member.size
            members[member.name] = data
    assert set(members) == SOURCE_NAMES | {"EVIDENCE_MANIFEST.json"}
    assert json.loads(members.pop("EVIDENCE_MANIFEST.json")) == evidence
    for name, data in members.items():
        assert len(data) == by_name[name]["bytes"]
        assert hashlib.sha256(data).hexdigest() == by_name[name]["sha256"]
    return members


def _source_bytes(source_path):
    # ARCHIVE is a provenance identifier only; no historical HPC path is opened.
    relative = str(source_path.relative_to(ARCHIVE))
    assert relative in SOURCE_NAMES
    return _archived_sources()[relative]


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
            assert hashlib.sha256(_source_bytes(source_path)).hexdigest() == source["source_file_sha256"]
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
        calls = json.loads(_source_bytes(path))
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
