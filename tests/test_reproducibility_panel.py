"""Synthetic controls for archived observation extraction; no scientific imports."""

import csv
import hashlib
import importlib.util
import json
import math
from pathlib import Path

import pytest


MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts/reproducibility/freeze_panel.py"
SPEC = importlib.util.spec_from_file_location("reproducibility_panel", MODULE_PATH)
panel = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(panel)


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def encoded(value):
    return [{"type": "text", "text": json.dumps(value, indent=2)}]


@pytest.fixture
def source(tmp_path):
    attempt, snapshot = tmp_path / "attempt0001", tmp_path / "snapshot"
    attempt.mkdir()
    (attempt / "run_meta.json").write_text(json.dumps({"selected_environment": {
        "AGENTICCRE_PATHS_FILE": str(snapshot / "configs/paths.yaml"),
        "AGENTICCRE_REPO_ROOT": str(snapshot), "PYTHONPATH": str(snapshot / "src")}}))
    for name in panel.SOURCE_FILES:
        path = snapshot / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# synthetic source only\n")
    declarations = []
    for name in ("decima_predict", "decima_filter_tasks"):
        declarations.append(f'@tool("{name}", enrich_description("Synthetic description", "{name}"), '
                            '{"type": "object", "properties": {}})\n'
                            f'async def {name}(args): pass\n')
    (snapshot / panel.SOURCE_FILES[0]).write_text("\n".join(declarations))
    (snapshot / "data/minimal_promoters.fa").write_text(">beta_globin_min\n" + "A" * 129 + "\n")
    (snapshot / "data/fluorescent_proteins.fa").write_text(">mNeonGreen\n" + "C" * 711 + "\n")
    (snapshot / "data/utr_sequences.fa").write_text(">SV40_polyA\n" + "G" * 135 + "\n")
    (snapshot / "configs/constructs.yaml").write_text(
        'defaults:\n  fluorescent_protein: "mNeonGreen"\n  minimal_promoter: "beta_globin_min"\n'
        '  transcript_leader: "GCAAAC"\n  include_utr: true\n')
    mapping = {str(i): {"celltype": f"synthetic{i}", "timepoint": "14hpf" if 35 <= i < 60 else "other"}
               for i in range(304)}
    mapping["48"]["celltype"] = panel.TARGET
    (snapshot / "data/task_to_celltype_mapping.json").write_text(json.dumps(mapping))
    construct = {"scaffold": "realistic", "legacy_scaffold": False, "minimal_promoter_bp": 129,
        "cargo_bp": 852, "minimal_promoter_sha256": sha("A" * 129),
        "cargo_sha256": sha("GCAAAC" + "C" * 711 + "G" * 135), "insertion_site": "pIGLET14a",
        "scaffold_warning": None, "placement_anchor": "minimal_promoter_3prime_end",
        "tss_validation_status": "unvalidated_modeling_assumption"}
    records = [{} for _ in range(71)]
    filt = {"target_count": 1, "background_count": 24, "target_indices": [48],
            "background_indices": panel.BACKGROUND_INDICES, "target_celltypes": [panel.TARGET], "timepoint": "14hpf"}
    records[31] = {"tool_name": "mcp__prediction__decima_filter_tasks", "tool_use_id": "synthetic-filter",
        "tool_input": {"target_celltype": panel.TARGET, "timepoint": "14hpf"},
        "is_error": False, "tool_output": encoded(filt)}
    for i, (base, target, background) in enumerate([("A", 3., 1.), ("C", 5., 4.), ("G", 2., 1.)]):
        sequence = base * 200
        vector = [background] * 304
        vector[48] = target
        mean = sum(vector) / 304
        result = dict(construct, predictions=vector, shape=[304], num_tasks=304, mean=mean,
                      max=max(vector), min=min(vector), std=math.sqrt(sum((v - mean) ** 2 for v in vector) / 304))
        records[68 + i] = {"tool_name": "mcp__prediction__decima_predict", "tool_use_id": f"synthetic-{i}",
            "tool_input": {"sequence": sequence, "return_full": True}, "tool_output": encoded(result), "is_error": False}
        csv_path = attempt / f"synthetic-{i}.csv"
        with csv_path.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=["round", "sequence"])
            writer.writeheader()
            writer.writerow({"round": 20, "sequence": sequence})
        targets = ["tail bud", "segmental plate", panel.TARGET, "somite"]
        opt = dict(construct, best_sequence=sequence, timepoint="14hpf", target_celltype=targets,
                   output_csv=str(csv_path), best_score=999.)
        records[61 + i] = {"tool_name": "mcp__optimization__decima_optimize", "is_error": False,
            "tool_input": {"target_celltype": targets, "timepoint": "14hpf", "objective_mode": "log_gap",
                "element_length": 200, "max_iterations": 100, "start_sequence": sequence, "output_csv": str(csv_path)},
            "tool_output": encoded(opt)}
    (attempt / "raw_tool_calls.json").write_text(json.dumps(records))
    return attempt, snapshot, records


def update_source(source, mutate):
    attempt, snapshot, records = source
    mutate(records)
    (attempt / "raw_tool_calls.json").write_text(json.dumps(records))
    return attempt, snapshot


def test_exact_original_payloads_common_context_and_independent_ranking(source):
    attempt, snapshot, records = source
    documents = panel.build_panel(attempt, snapshot)
    fixtures = documents["controller/fixtures.json"]["records"]
    assert len(fixtures) == 4
    for fixture, index in zip(fixtures, [31, 68, 69, 70]):
        assert fixture["response"] == records[index]["tool_output"]
        assert fixture["request"]["arguments"] == records[index]["tool_input"]
        assert fixture["request"]["context"]["checkpoint_sha256"] is None
    ref = documents["controller/panel_reference.json"]
    assert ref["activity_ranking"] == ["C02", "C01", "C03"]
    assert ref["specificity_ranking"] == ["C01", "C03", "C02"]
    assert ref["candidates"][0]["log_gap"] == pytest.approx(math.log(3.1 / 1.1))
    assert ref["candidates"][0]["max_off_target"] == 1.
    assert ref["candidates"][0]["log_gap"] != 999.  # Optimizer score is deliberately unrelated.
    validation = documents["controller/provenance_validation.json"]
    assert validation["archived_index_mapping_verified"] is True
    assert validation["historical_weight_bytes_verified"] is False
    assert validation["current_h5ad_crosscheck"]["status"] == "not_checked"
    for name in ["agent/panel.json", "agent/tool_specs.json"]:
        text = json.dumps(documents[name])
        assert str(attempt) not in text and "ranking" not in text and "response_schema" not in text
    assert all("response_schema" in t for t in documents["controller/tools.json"]["tools"])
    def check_schema_node(schema):
        assert "type" in schema
        if schema["type"] == "array":
            check_schema_node(schema["items"])
        if schema["type"] == "object":
            for child in schema.get("properties", {}).values():
                check_schema_node(child)
    for tool in documents["controller/tools.json"]["tools"]:
        check_schema_node(tool["response_schema"])


@pytest.mark.parametrize("mutation", [
    lambda r: r[68].update(tool_name="mcp__prediction__predict_activity"),
    lambda r: r[68]["tool_input"].update(return_full=False),
    lambda r: r[68].update(is_error=True),
    lambda r: r[31]["tool_input"].update(timepoint="16hpf"),
    lambda r: r[61]["tool_input"].update(objective_mode="target_mean"),
])
def test_source_identity_changes_fail_without_searching_for_alternatives(source, mutation):
    with pytest.raises(panel.PanelValidationError):
        panel.build_panel(*update_source(source, mutation))


@pytest.mark.parametrize("index,key,value", [
    (68, "predictions", [1.] * 303), (68, "mean", 999.),
    (69, "cargo_sha256", "0" * 64), (70, "insertion_site", "MHB_default"),
    (61, "best_sequence", "T" * 200), (31, "target_indices", [49]),
    (68, "source_reference", "/hpc/private/source"),
])
def test_vector_statistics_construct_linkage_and_payload_contamination_rejected(source, index, key, value):
    def mutate(records):
        result = json.loads(records[index]["tool_output"][0]["text"])
        result[key] = value
        records[index]["tool_output"] = encoded(result)
    with pytest.raises(panel.PanelValidationError):
        panel.build_panel(*update_source(source, mutate))


def test_csv_sequence_and_frozen_mapping_must_independently_agree(source):
    attempt, snapshot, _ = source
    path = attempt / "synthetic-0.csv"
    path.write_text("round,sequence\n20,TTTT\n")
    with pytest.raises(panel.PanelValidationError, match="absent from its optimizer CSV"):
        panel.build_panel(attempt, snapshot)


def test_frozen_mapping_disagreement_is_not_silently_accepted(source):
    attempt, snapshot, _ = source
    path = snapshot / "data/task_to_celltype_mapping.json"
    mapping = json.loads(path.read_text())
    mapping["48"]["celltype"] = "wrong population"
    path.write_text(json.dumps(mapping))
    with pytest.raises(panel.PanelValidationError, match="contradicts"):
        panel.build_panel(attempt, snapshot)


def test_runtime_must_bind_explicit_frozen_source_and_configuration(source):
    attempt, snapshot, _ = source
    path = attempt / "run_meta.json"
    metadata = json.loads(path.read_text())
    metadata["selected_environment"]["PYTHONPATH"] = "/unrelated/source"
    path.write_text(json.dumps(metadata))
    with pytest.raises(panel.PanelValidationError, match="runtime does not point"):
        panel.build_panel(attempt, snapshot)


def test_write_package_refuses_overwrite_and_records_byte_hashes(source, tmp_path):
    docs = panel.build_panel(source[0], source[1])
    output = tmp_path / "frozen"
    handoff = panel.write_package(docs, output)
    for name, digest in handoff["files_sha256"].items():
        assert hashlib.sha256((output / name).read_bytes()).hexdigest() == digest
    with pytest.raises(FileExistsError):
        panel.write_package(docs, output)
    # Restore directory permissions for pytest cleanup, leaving content intact.
    for directory in (output, output / "agent", output / "controller"):
        directory.chmod(0o755)
