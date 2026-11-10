"""Offline synthetic controls for exact replay, not biological observations.

The module is imported by absolute path from this checkout. These tests exercise
the adapter in isolation and do not certify a live SDK's tool/filesystem boundary.
"""

import ast
import builtins
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import pytest


MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts/reproducibility/replay.py"
_SPEC = importlib.util.spec_from_file_location("reproducibility_replay", MODULE_PATH)
replay = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(replay)


def make_request():
    return {
        "tool": "mcp__synthetic__observe",
        "tool_version": "synthetic-v1",
        "arguments": {
            "sequence": "ACGT",
            "target": "synthetic_target",
            "stage": "synthetic_stage_a",
            "objective": "synthetic_objective_a",
            "seed": 7,
            "cassette": {"cargo": "AC", "site": "synthetic_site"},
        },
        "context": {
            "tool_schema_sha256": "1" * 64,
            "checkpoint_sha256": "2" * 64,
            "construct_sha256": "3" * 64,
            "head_map_sha256": "4" * 64,
            "data_version": "synthetic-data-v1",
            "defaults_sha256": "5" * 64,
        },
    }


def make_record():
    return {
        "schema_version": 1,
        "request": make_request(),
        "response": {
            "content": [{"type": "text", "text": '{"synthetic_values": [0.25, 0.5]}'}],
            "isError": False,
            "structuredContent": {"synthetic_values": [0.25, 0.5]},
        },
        "provenance": {
            "fixture_id": "synthetic-control-1",
            "origin": "synthetic",
            "source_sha256": hashlib.sha256(b"synthetic replay control v1").hexdigest(),
            "source_reference": "synthetic:test_reproducibility_replay",
        },
    }


def make_store():
    return replay.ReplayStore.from_records([make_record()])


def write_package(tmp_path, records=None):
    path = tmp_path / "synthetic-fixtures.json"
    path.write_text(json.dumps({"schema_version": 1,
                                "records": [make_record()] if records is None else records}),
                    encoding="utf-8")
    return path


def test_import_and_known_exact_hit_preserve_payload_and_external_provenance():
    assert Path(replay.__file__).resolve() == MODULE_PATH
    record = make_record()
    result = replay.ReplayStore.from_records([record]).lookup(record["request"])
    assert result["status"] == "hit"
    assert result["error"] is None
    assert result["response"] == record["response"]
    assert "replay" not in result["response"]
    metadata = result["replay"]
    assert metadata["origin"] == "frozen_replay"
    assert metadata["mode"] == "frozen_observations"
    assert metadata["fixture_provenance"] == record["provenance"]
    assert metadata["fixture_schema_version"] == 1
    assert metadata["request_key"] == replay.request_key(record["request"])
    expected_response = json.dumps(record["response"], sort_keys=True, separators=(",", ":"))
    assert metadata["response_sha256"] == hashlib.sha256(expected_response.encode()).hexdigest()
    assert metadata["package_sha256"] is None


def test_key_algorithm_is_stable_and_ignores_only_object_key_order():
    request = make_request()
    reordered = dict(reversed(list(request.items())))
    reordered["arguments"] = dict(reversed(list(request["arguments"].items())))
    reordered["context"] = dict(reversed(list(request["context"].items())))
    canonical = json.dumps(request, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    expected = hashlib.sha256(("agenticcre-replay-request-v1\n" + canonical).encode()).hexdigest()
    assert replay.request_key(request) == replay.request_key(reordered) == expected
    assert make_store().lookup(reordered)["status"] == "hit"


@pytest.mark.parametrize("path,value", [
    (("tool",), "mcp__synthetic__other"),
    (("tool_version",), "synthetic-v2"),
    (("arguments", "sequence"), "acgt"),
    (("arguments", "sequence"), "ACGA"),
    (("arguments", "target"), "synthetic_other_target"),
    (("arguments", "stage"), "synthetic_stage_b"),
    (("arguments", "objective"), "synthetic_objective_b"),
    (("arguments", "seed"), 8),
    (("arguments", "cassette", "cargo"), "GT"),
    (("arguments", "cassette", "site"), "synthetic_other_site"),
    (("context", "checkpoint_sha256"), "6" * 64),
    (("context", "construct_sha256"), "6" * 64),
    (("context", "head_map_sha256"), "6" * 64),
    (("context", "tool_schema_sha256"), "6" * 64),
    (("context", "defaults_sha256"), "6" * 64),
    (("context", "data_version"), "synthetic-data-v2"),
    (("context", "head_map_sha256"), None),
])
def test_identity_change_is_explicit_coverage_miss_without_substitution(path, value):
    request = make_request()
    target = request
    for field in path[:-1]:
        target = target[field]
    target[path[-1]] = value
    store = make_store()
    result = store.lookup(request)
    assert result["status"] == "cache_miss"
    assert result["error"]["code"] == "fixture_not_found"
    assert result["response"] is None
    assert result["replay"]["fixture_provenance"] is None
    assert result["replay"]["request_key"] != replay.request_key(make_request())
    assert store.audit_events()[0]["request"] == request


def test_missing_null_and_explicit_default_arguments_are_distinct():
    store = make_store()
    missing = make_request()
    del missing["arguments"]["seed"]
    explicit_null = make_request()
    explicit_null["arguments"]["seed"] = None
    added_default = make_request()
    added_default["arguments"]["batch_size"] = 1
    assert len({replay.request_key(request) for request in
                (make_request(), missing, explicit_null, added_default)}) == 4
    for request in (missing, explicit_null, added_default):
        assert store.lookup(request)["status"] == "cache_miss"


def test_array_order_context_extensions_and_numeric_types_are_identity():
    variants = []
    for value in (1, 1.0, True, "1", 0, 0.0, -0.0, False, [1, 2], [2, 1]):
        request = make_request()
        request["arguments"]["test_value"] = value
        variants.append(replay.request_key(request))
    assert len(set(variants)) == len(variants)
    request = make_request()
    request["context"]["extra_policy"] = "explicit-policy-v1"
    assert make_store().lookup(request)["status"] == "cache_miss"


@pytest.mark.parametrize("field", replay.CONTEXT_FIELDS)
def test_every_context_field_is_required_and_invalid_is_not_miss(field):
    request = make_request()
    del request["context"][field]
    store = make_store()
    with pytest.raises(replay.InvalidRequestError, match="missing fields"):
        replay.request_key(request)
    result = store.lookup(request)
    assert result["status"] == "invalid_request"
    assert result["replay"]["request_key"] is None
    assert store.coverage()["invalid_requests"] == 1
    assert store.coverage()["cache_misses"] == 0
    assert store.coverage()["valid_request_hit_fraction"] is None


def test_explicit_inapplicable_context_nulls_are_supported():
    record = make_record()
    for field in ("checkpoint_sha256", "construct_sha256", "head_map_sha256", "data_version"):
        record["request"]["context"][field] = None
    store = replay.ReplayStore.from_records([record])
    assert store.lookup(record["request"])["status"] == "hit"


@pytest.mark.parametrize("change", [
    {"context": None}, {"arguments": []}, {"tool": ""}, {"tool_version": 1},
    {"extra_top_level": "not ignored"},
])
def test_malformed_request_shape_is_invalid(change):
    request = make_request()
    request.update(change)
    assert make_store().lookup(request)["status"] == "invalid_request"


@pytest.mark.parametrize("field", ["tool_schema_sha256", "defaults_sha256"])
def test_required_policy_identities_cannot_be_null(field):
    request = make_request()
    request["context"][field] = None
    assert make_store().lookup(request)["status"] == "invalid_request"


@pytest.mark.parametrize("response", [None, [], {}, "", False, 0, {"content": []}])
def test_valid_empty_payload_is_preserved_as_a_hit(response):
    record = make_record()
    record["response"] = response
    store = replay.ReplayStore.from_records([record])
    result = store.lookup(record["request"])
    assert result["status"] == "hit"
    assert result["response"] == response
    assert type(result["response"]) is type(response)
    assert result["replay"]["response_sha256"] is not None
    assert store.coverage()["hits"] == 1


def test_nested_mcp_error_and_json_text_are_opaque_preserved_observations():
    record = make_record()
    record["response"] = {
        "isError": False,
        "content": [{"type": "text", "text": ' {"isError":true,"error":"synthetic"}\n'}],
        "structuredContent": {"result": {"isError": True, "error": "synthetic"}},
    }
    store = replay.ReplayStore.from_records([record])
    result = store.lookup(record["request"])
    assert result["status"] == "hit"
    assert result["response"] == record["response"]
    assert result["error"] is None
    assert "success" not in result


@pytest.mark.parametrize("changed_field", ["response", "provenance", "boolean_vs_number"])
def test_conflicting_duplicate_keys_rejected(changed_field):
    first = make_record()
    second = deepcopy(first)
    if changed_field == "response":
        second["response"]["structuredContent"]["synthetic_values"][0] = 0.75
    elif changed_field == "provenance":
        second["provenance"]["source_reference"] = "synthetic:another-source"
    else:
        first["response"] = False
        second["response"] = 0  # Equal under Python ==, distinct JSON observations.
    with pytest.raises(replay.FixtureValidationError, match="Conflicting fixture"):
        replay.ReplayStore.from_records([first, second])


def test_identical_duplicate_is_idempotent_but_fixture_ids_are_unique():
    record = make_record()
    store = replay.ReplayStore.from_records([record, deepcopy(record)])
    assert store.coverage()["fixture_count"] == 1
    changed = deepcopy(record)
    changed["request"]["arguments"]["seed"] = 8
    with pytest.raises(replay.FixtureValidationError, match="fixture_id reused"):
        replay.ReplayStore.from_records([record, changed])


@pytest.mark.parametrize("records", [{}, "", b"", None, 0])
def test_record_container_cannot_be_silently_treated_as_an_empty_store(records):
    with pytest.raises(replay.FixtureValidationError, match="iterable of fixture objects"):
        replay.ReplayStore.from_records(records)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf"),
                                   (1, 2), {1, 2}, b"ACGT", {1: "not a JSON key"}])
def test_non_json_payloads_and_requests_rejected(value):
    record = make_record()
    record["response"] = {"nested": [value]}
    with pytest.raises(replay.FixtureValidationError):
        replay.ReplayStore.from_records([record])
    request = make_request()
    request["arguments"]["non_json"] = value
    with pytest.raises(replay.InvalidRequestError):
        replay.request_key(request)
    assert make_store().lookup(request)["status"] == "invalid_request"


def test_cyclic_containers_and_conversion_hooks_are_not_executed():
    class Unsafe:
        def __deepcopy__(self, memo):
            pytest.fail("fixture copy hook executed")

        def __str__(self):
            pytest.fail("fixture string conversion executed")

    cyclic = []
    cyclic.append(cyclic)
    for value in (cyclic, Unsafe()):
        record = make_record()
        record["response"] = value
        with pytest.raises(replay.FixtureValidationError):
            replay.ReplayStore.from_records([record])


@pytest.mark.parametrize("field,value", [
    ("schema_version", 2), ("schema_version", True),
    ("provenance", {}), ("response", ...),
])
def test_fixture_contract_required_fields_and_versions(field, value):
    record = make_record()
    if value is ...:
        del record[field]
    else:
        record[field] = value
    with pytest.raises(replay.FixtureValidationError):
        replay.ReplayStore.from_records([record])


@pytest.mark.parametrize("field,value", [
    ("fixture_id", ""), ("origin", "live"), ("source_reference", ""),
    ("source_sha256", "not-a-digest"),
])
def test_fixture_provenance_is_explicit_and_validated(field, value):
    record = make_record()
    record["provenance"][field] = value
    with pytest.raises(replay.FixtureValidationError):
        replay.ReplayStore.from_records([record])


def test_input_outputs_audit_and_coverage_share_no_mutable_store_objects():
    record = make_record()
    expected = deepcopy(record)
    store = replay.ReplayStore.from_records([record])
    record["response"]["structuredContent"]["synthetic_values"].append(99)
    record["request"]["arguments"]["sequence"] = "TTTT"
    record["provenance"]["origin"] = "recorded"
    request = make_request()
    result = store.lookup(request)
    request["arguments"]["sequence"] = "CCCC"
    result["response"]["structuredContent"]["synthetic_values"].clear()
    result["replay"]["fixture_provenance"]["fixture_id"] = "modified"
    events = store.audit_events()
    events[0]["request"]["arguments"]["sequence"] = "GGGG"
    events[0]["replay"]["fixture_provenance"]["origin"] = "recorded"
    events.clear()
    store.coverage()["hits"] = 200
    again = store.lookup(make_request())
    assert again["response"] == expected["response"]
    assert again["replay"]["fixture_provenance"] == expected["provenance"]
    assert store.audit_events()[0]["request"] == expected["request"]
    assert store.audit_events()[0]["replay"]["fixture_provenance"] == expected["provenance"]
    assert store.coverage()["hits"] == 2


def test_full_denominator_coverage_and_repeated_calls_remain_visible():
    store = make_store()
    initial = store.coverage()
    assert initial["total_calls"] == 0
    assert initial["hit_fraction"] is None
    assert initial["valid_request_hit_fraction"] is None
    unknown = make_request()
    unknown["arguments"]["sequence"] = "AAAA"
    for request in (make_request(), unknown, unknown, {}, make_request()):
        store.lookup(request)
    assert store.coverage() == {
        "total_calls": 5, "valid_calls": 4, "hits": 2, "cache_misses": 2,
        "invalid_requests": 1, "hit_fraction": 0.4, "valid_request_hit_fraction": 0.5,
        "fixture_count": 1, "fixtures_used": 1,
        "unique_valid_requests": 2, "unique_missed_requests": 1,
    }
    events = store.audit_events()
    assert [event["replay"]["event_id"] for event in events] == [1, 2, 3, 4, 5]
    assert [event["status"] for event in events] == [
        "hit", "cache_miss", "cache_miss", "invalid_request", "hit"]
    assert events[3]["request"] is None
    assert events[3]["error"]["code"] == "invalid_request"
    assert len(store.audit_events()) == 5  # Inspecting coverage/audit is not a lookup.


def test_explicit_file_loader_preserves_origin_and_verifies_package_bytes(tmp_path):
    record = make_record()
    record["provenance"]["origin"] = "recorded"
    record["provenance"]["archived_path"] = str(tmp_path / "not-a-source-file")
    path = write_package(tmp_path, [record])
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    store = replay.ReplayStore.from_json_file(path, expected_sha256=digest)
    result = store.lookup(record["request"])
    assert result["replay"]["package_sha256"] == digest
    assert result["replay"]["fixture_provenance"] == record["provenance"]
    path.write_text(path.read_text() + "\n", encoding="utf-8")
    with pytest.raises(replay.FixtureValidationError, match="SHA-256 mismatch"):
        replay.ReplayStore.from_json_file(path, expected_sha256=digest)
    # The already loaded snapshot is unaffected by file mutation.
    assert store.lookup(record["request"])["response"] == record["response"]


@pytest.mark.parametrize("text", [
    '{"schema_version":1,"schema_version":1,"records":[]}',
    '{"schema_version":1,"records":[],"records":[]}',
    '{"schema_version":1,"records":[{"response":{"x":1,"x":2}}]}',
    '{"schema_version":1,"records":[NaN]}',
    '{"schema_version":1,"records":[Infinity]}',
    '{"schema_version":1,"records":[1e999]}',
    '{"schema_version":true,"records":[]}',
    '{"schema_version":2,"records":[]}',
    '{"schema_version":1,"records":{}}',
    '{"schema_version":1,"records":[],"unknown":true}',
    '[]', '{broken',
])
def test_strict_package_loading_rejects_ambiguous_or_invalid_json(tmp_path, text):
    path = tmp_path / "bad-fixture.json"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(replay.FixtureValidationError):
        replay.ReplayStore.from_json_file(path)


def test_loader_does_not_discover_paths_or_execute_data(tmp_path):
    with pytest.raises(replay.FixtureValidationError, match="absolute path"):
        replay.ReplayStore.from_json_file("fixtures.json")
    with pytest.raises(OSError):
        replay.ReplayStore.from_json_file(tmp_path)
    marker = tmp_path / "must-not-exist"
    record = make_record()
    record["response"] = f"__import__('pathlib').Path({str(marker)!r}).touch()"
    path = write_package(tmp_path, [record])
    store = replay.ReplayStore.from_json_file(path)
    assert store.lookup(record["request"])["response"] == record["response"]
    assert not marker.exists()


def test_lookup_has_no_io_or_backend_fallback_even_for_metadata_tools(monkeypatch):
    store = make_store()

    def forbidden(*args, **kwargs):
        pytest.fail("lookup attempted file access or an import")

    request = make_request()
    request["tool"] = "mcp__prediction__decima_list_celltypes"
    with monkeypatch.context() as patch:
        patch.setattr(builtins, "open", forbidden)
        patch.setattr(Path, "read_bytes", forbidden)
        patch.setattr(Path, "read_text", forbidden)
        patch.setattr(Path, "open", forbidden)
        patch.setattr(builtins, "__import__", forbidden)
        assert store.lookup(request)["status"] == "cache_miss"
        assert store.lookup(make_request())["status"] == "hit"
        assert store.lookup({})["status"] == "invalid_request"
    with pytest.raises(TypeError):
        replay.ReplayStore.from_records([make_record()], backend=forbidden)
    with pytest.raises(TypeError):
        store.lookup(request, fallback=forbidden)


def test_module_has_only_explicit_stdlib_imports_and_no_dynamic_execution():
    tree = ast.parse(MODULE_PATH.read_text(encoding="utf-8"))
    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name for alias in node.names)
        if isinstance(node, ast.ImportFrom):
            imports.add(node.module)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id not in {"eval", "exec", "__import__", "compile"}
    assert imports <= {"__future__", "hashlib", "json", "math", "pathlib", "typing"}


def test_module_runs_without_site_packages_or_scientific_sdk_imports():
    script = """
import builtins, importlib.util, sys
original_import = builtins.__import__
blocked = {'agenticcre', 'torch', 'grelu', 'claude_agent_sdk', 'claude_sdk',
           'anthropic', 'openai', 'socket', 'subprocess'}
def guarded(name, *args, **kwargs):
    if name.split('.')[0] in blocked:
        raise AssertionError('unexpected import: ' + name)
    return original_import(name, *args, **kwargs)
builtins.__import__ = guarded
spec = importlib.util.spec_from_file_location('isolated_replay', sys.argv[1])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
assert module.ReplayStore.from_records([]).lookup({})['status'] == 'invalid_request'
assert not (blocked & set(sys.modules))
print('isolated stdlib replay: passed')
"""
    result = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", script, str(MODULE_PATH)],
                            capture_output=True, text=True, check=False, timeout=20)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "isolated stdlib replay: passed"
