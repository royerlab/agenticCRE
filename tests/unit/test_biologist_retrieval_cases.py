"""Check provenance of the public replays used in the retrieval evaluation."""
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
VALIDATION = ROOT / "docs/validation"
EVALUATION = VALIDATION / "biologist-expression-eval-2026-11-25"


def read(path):
    return json.loads(path.read_text())


def test_replayed_de_and_label_inventory_match_the_published_session():
    fixtures = read(EVALUATION / "retrieval-fixtures.json")
    pilot = read(EVALUATION / "pilot/heart-myotome-16hpf.baseline.json")
    comparison = pilot["assessment"]["comparison"]
    for key in ("recorded_16hpf", "inventory_16hpf"):
        excerpt = fixtures[key]
        delegation, call = excerpt["calls"]
        assert excerpt["sdk_session_id"] == pilot["sdk_session_id"]
        assert delegation["tool_use_id"] == call["agent_id"] == pilot["assessment"]["delegations"][0]["tool_use_id"]
        assert call["tool_output"]["dataset_version_id"] == comparison["dataset_version_id"]
    de = fixtures["recorded_16hpf"]["calls"][-1]
    assert de["tool_use_id"] == comparison["tool_use_id"]
    assert de["tool_output"]["top_genes"] == comparison["top_genes"]
    assert fixtures["recorded_16hpf"]["final_response"] == pilot["final_response"]
    catalog = fixtures["inventory_16hpf"]["calls"][-1]
    assert catalog["tool_use_id"] == comparison["inventory_tool_use_id"]
    counts = catalog["tool_output"]["cell_type_counts"]
    assert {label: counts[label] for label in comparison["available_cells"]} == comparison["available_cells"]


def test_inventory_covers_the_stage_release_and_absence_is_scoped():
    fixtures = read(EVALUATION / "retrieval-fixtures.json")
    stages = {d["dataset_version_id"]: d for d in read(VALIDATION / "zebrahub-discover-2026-11-23.json")["datasets"]}
    for key in ("inventory_16hpf", "inventory_24hpf"):
        data = fixtures[key]["calls"][-1]["tool_output"]
        record = stages[data["dataset_version_id"]]
        assert data["dataset_id"] == record["dataset_id"]
        assert data["dataset_title"] == record["title"]
        assert set(data["celltypes"]) == set(data["cell_type_counts"])
        assert sum(data["cell_type_counts"].values()) == record["cell_count"]
    data = fixtures["inventory_16hpf"]["calls"][-1]["tool_output"]
    assert "retinal rod cell" not in data["cell_type_counts"]
    direct = read(EVALUATION / "direct.json")["cases"]
    rod = next(case for case in direct if case["target"] == "retinal rod cell")
    assert rod["timepoint"] == "10dpf" and rod["available_cells"]["target"] > 0
    heart = next(case for case in direct if case["case_id"] == "cardiac-muscle-myotome-24hpf")
    counts = fixtures["inventory_24hpf"]["calls"][-1]["tool_output"]["cell_type_counts"]
    assert [counts[heart["target"]], counts[heart["background"]]] == [
        heart["available_cells"]["target"], heart["available_cells"]["background"]
    ]
