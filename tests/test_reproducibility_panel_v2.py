"""Validate deterministic projections and the finite v2 request envelope offline."""

from copy import deepcopy
import importlib.util
import json
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


v1_tests = load("v1_panel_test_fixtures", Path(__file__).with_name("test_reproducibility_panel.py"))
source = v1_tests.source
v2 = load("derive_panel_v2", ROOT / "scripts/reproducibility/derive_panel_v2.py")
runtime = load("v2_panel_runtime", ROOT / "scripts/reproducibility/run_replay.py")


@pytest.fixture
def prepared(source, tmp_path):
    attempt, snapshot, _ = source
    meta_path = attempt / "run_meta.json"
    meta = json.loads(meta_path.read_text())
    meta["selected_environment"]["AGENTICCRE_EXECUTION_MODE"] = "direct"
    meta_path.write_text(json.dumps(meta))
    sdk = snapshot / v2.SDK_SOURCE
    sdk.write_text('''def decima_predict(sequence, return_full=False, target_celltype=None, legacy_scaffold=False):
    result = {"mean": 2.0}
    if return_full:
        result["predictions"] = predictions.tolist()
    return result
''')
    mcp = snapshot / v2.MCP_SOURCE
    mcp.write_text(mcp.read_text() + '''
async def decima_predict_mcp(args):
    result = await execute_with_slurm("decima_predict", args,
        direct_handler=lambda name, payload: mod.decima_predict(**payload))
    return result
''')
    wrapper = snapshot / v2.ROUTING_SOURCES[0]
    wrapper.parent.mkdir(parents=True, exist_ok=True)
    wrapper.write_text('''async def execute_with_slurm(tool_name, tool_input, direct_handler=None):
    router = get_router()
    return await asyncio.to_thread(router.execute, tool_name, tool_input, direct_handler=direct_handler)
''')
    router = snapshot / v2.ROUTING_SOURCES[1]
    router.write_text('''class ExecutionRouter:
    def execute(self, tool_name, tool_input, direct_handler=None):
        return direct_handler(tool_name, tool_input)
''')
    docs = v1_tests.panel.build_panel(attempt, snapshot)
    directory = tmp_path / "v1"
    handoff = v1_tests.panel.write_package(docs, directory)
    yield directory, snapshot, handoff["files_sha256"]["controller/fixtures.json"], docs
    for item in (directory, directory / "agent", directory / "controller"):
        item.chmod(0o755)


def build(prepared):
    directory, snapshot, digest, _ = prepared
    return v2.build_panel_v2(directory, snapshot, expected_v1_fixtures_sha256=digest)


def test_all_19_accepted_variants_are_covered_and_original_payloads_are_unchanged(prepared):
    documents = build(prepared)
    records = documents["controller/fixtures.json"]["records"]
    original = prepared[3]["controller/fixtures.json"]["records"]
    assert len(records) == 19
    assert [r["response"] for r in records[:4]] == [r["response"] for r in original]
    assert documents["controller/original_v1_fixtures.json"] == (prepared[0] / "controller/fixtures.json").read_bytes()
    registry = {tool["name"]: tool for tool in documents["controller/tools.json"]["tools"]}
    store = runtime.ReplayStore.from_records(records)
    for tool in registry.values():
        runtime._check_schema(tool["input_schema"])
        runtime._check_schema(tool["response_schema"])
    for record in records:
        tool = registry[record["request"]["tool"]]
        assert runtime.validate_arguments(record["request"]["arguments"], tool["input_schema"])
        assert runtime.classify_response(record["response"], tool["response_schema"]) == "ok"
        assert store.lookup(record["request"])["status"] == "hit"
        if record["request"]["tool"] == "decima_predict":
            response = json.loads(record["response"][0]["text"])
            assert ("predictions" in response) is record["request"]["arguments"].get("return_full", False)
    assert len({v2.canonical(r["request"]) for r in records}) == 19


def test_summaries_remove_only_predictions_and_keep_all_numeric_values(prepared):
    documents = build(prepared)
    original_by_sequence = {r["request"]["arguments"]["sequence"]: r
                           for r in prepared[3]["controller/fixtures.json"]["records"]
                           if r["request"]["tool"] == "decima_predict"}
    for record in documents["controller/fixtures.json"]["records"][4:]:
        args = record["request"]["arguments"]
        original = original_by_sequence[args["sequence"]]
        output = json.loads(record["response"][0]["text"])
        source_output = json.loads(original["response"][0]["text"])
        if args.get("return_full", False):
            assert record["response"] == original["response"]
        else:
            assert output == {key: value for key, value in source_output.items() if key != "predictions"}
            assert "target_mean" not in output and "background_mean" not in output and "log_gap" not in output
        provenance = record["provenance"]
        assert provenance["origin"] == "synthetic"
        assert provenance["derivation"]["numeric_fields_recomputed"] is False
        assert provenance["derivation"]["new_scientific_inference"] is False
        assert provenance["derivation"]["original_response_sha256"] == v2.sha(v2.canonical(original["response"]))
        assert provenance["derivation"]["source_semantics_sha256"] == documents["controller/semantics_validation.json"]["source_proof_sha256"]
    summary = documents["controller/semantics_validation.json"]
    assert summary["summary_projection_count"] == 12
    assert summary["full_response_default_equivalence_count"] == 3
    assert summary["source_proof_sha256"] == v2.sha(v2.canonical(summary["source_proof"]))
    assert documents["controller/panel_reference.json"]["candidates"] == prepared[3]["controller/panel_reference.json"]["candidates"]


@pytest.mark.parametrize("extra", [
    {"legacy_scaffold": True}, {"cargo_seq": ""}, {"target_celltype": "paraxial mesoderm"},
    {"timepoint": "14hpf"}, {"return_full": None}, {"return_full": 0}, {"sequence": "T" * 200},
])
def test_schema_rejects_every_out_of_envelope_variant(prepared, extra):
    documents = build(prepared)
    tool = next(t for t in documents["controller/tools.json"]["tools"] if t["name"] == "decima_predict")
    sequence = prepared[3]["agent/panel.json"]["candidates"][0]["sequence"]
    assert not runtime.validate_arguments({"sequence": sequence, **extra}, tool["input_schema"])


@pytest.mark.parametrize("mutation", [
    lambda text: text.replace("return_full=False", "return_full=True"),
    lambda text: text.replace("legacy_scaffold=False", "legacy_scaffold=True"),
    lambda text: text.replace('result["predictions"] = predictions.tolist()', 'result["other"] = predictions.tolist()'),
    lambda text: text.replace('result = {"mean": 2.0}', 'result = {"mean": 2.0 if return_full else 1.0}'),
])
def test_projection_or_default_semantics_changes_fail_even_with_a_new_source_hash(prepared, mutation):
    _, snapshot, _, documents = prepared
    path = snapshot / v2.SDK_SOURCE
    path.write_text(mutation(path.read_text()))
    validation = deepcopy(documents["controller/provenance_validation.json"])
    validation["snapshot_file_sha256"][v2.SDK_SOURCE] = v2.sha(path.read_bytes())
    with pytest.raises(v2.DerivationError):
        v2.verify_source(snapshot, validation)


def test_source_or_trusted_v1_digest_mismatch_rejected(prepared):
    with pytest.raises(v2.DerivationError, match="trusted digest"):
        v2.build_panel_v2(prepared[0], prepared[1], expected_v1_fixtures_sha256="0" * 64)
    path = prepared[1] / v2.SDK_SOURCE
    path.write_text(path.read_text() + "\n# changed source\n")
    with pytest.raises(v2.DerivationError, match="source hash differs"):
        build(prepared)


def test_separate_package_does_not_modify_v1_and_refuses_overwrite(prepared, tmp_path):
    before = {p.relative_to(prepared[0]).as_posix(): p.read_bytes() for p in prepared[0].rglob("*") if p.is_file()}
    documents = build(prepared)
    destination = tmp_path / "v2"
    handoff = v2.write_package(documents, destination)
    assert handoff["recorded_calls"] == 4 and handoff["derived_fixtures"] == 15
    for name, digest in handoff["files_sha256"].items():
        assert v2.sha((destination / name).read_bytes()) == digest
    assert before == {p.relative_to(prepared[0]).as_posix(): p.read_bytes() for p in prepared[0].rglob("*") if p.is_file()}
    with pytest.raises(FileExistsError):
        v2.write_package(documents, destination)
    for directory in (destination, destination / "agent", destination / "controller"):
        directory.chmod(0o755)
