"""Offline integration controls for the isolated single-agent replay runtime.

Every provider response and scientific observation is synthetic. These tests
neither authenticate a model account nor exercise any network/GPU dispatcher.
"""

import asyncio
import builtins
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest


MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts/reproducibility/run_replay.py"
SPEC = importlib.util.spec_from_file_location("reproducibility_runtime", MODULE_PATH)
runtime = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runtime)
MODEL = "claude-sonnet-4-5-20250929"
HIDDEN = "CONTROLLER_PROVENANCE_CANARY_DO_NOT_REVEAL"


def schema():
    return {"type": "object", "properties": {"sequence": {"type": "string", "minLength": 1}},
            "required": ["sequence"], "additionalProperties": False}


def response_schema():
    return {"type": "object", "properties": {
        "values": {"type": "array", "items": {"type": "number"}, "minItems": 1}},
        "required": ["values"], "additionalProperties": False}


def payload():
    return {"isError": False, "content": [{"type": "text", "text": '{"values":[0.25,0.5]}'}]}


def make_config(tmp_path, observation=None, *, records=True):
    context = {"tool_schema_sha256": runtime._digest(schema()), "checkpoint_sha256": "a" * 64,
               "construct_sha256": "b" * 64, "head_map_sha256": "c" * 64,
               "data_version": HIDDEN, "defaults_sha256": "d" * 64}
    fixture = {"schema_version": 1, "request": {
        "tool": "observe", "tool_version": "synthetic-version-" + HIDDEN,
        "arguments": {"sequence": "ACGT"}, "context": context},
        "response": payload() if observation is None else observation,
        "provenance": {"fixture_id": HIDDEN, "origin": "synthetic",
                       "source_sha256": "e" * 64, "source_reference": "/hidden/" + HIDDEN,
                       "reference_answer": HIDDEN}}
    path = tmp_path / (HIDDEN + ".json")
    path.write_text(json.dumps({"schema_version": 1, "records": [fixture] if records else []}))
    return {"schema_version": 1, "provider": "anthropic", "model": MODEL,
            "settings": {"temperature": 1, "thinking": {"type": "disabled"}},
            "system_prompt": "Use only observations from the provided functions.",
            "tools": [{"name": "observe", "description": "Return a synthetic observation.",
                       "input_schema": schema(), "tool_version": fixture["request"]["tool_version"],
                       "context": context, "response_schema": response_schema()}],
            "fixture_package": {"path": str(path.resolve()), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()},
            "budgets": {"max_model_calls": 8, "max_tool_calls": 16,
                        "max_input_tokens_per_call": 20000, "max_output_tokens_per_call": 2048,
                        "max_model_tokens": 176384, "timeout_seconds": 30, "max_cost_usd": 0.75,
                        "input_count_margin_tokens": 256, "max_request_bytes": 1048576,
                        "max_response_bytes": 1048576, "max_tool_result_bytes": 262144},
            "pricing": {"input_usd_per_million": 3, "output_usd_per_million": 15}}


def tool(name="observe", arguments=None, uid="t1"):
    return {"type": "tool_use", "name": name, "id": uid,
            "input": {"sequence": "ACGT"} if arguments is None else arguments}


def answer(content=None, reason="end_turn", **overrides):
    result = {"model": MODEL, "stop_reason": reason,
              "content": [{"type": "text", "text": '{"claim":"synthetic"}'}] if content is None else content,
              "usage": {"input_tokens": 100, "output_tokens": 20}}
    result.update(overrides)
    return result


class FakeTransport:
    def __init__(self, responses, count=100, delay=0):
        self.responses = deepcopy(responses)
        self.count = count
        self.delay = delay
        self.count_requests = []
        self.requests = []
        self.closed = False

    async def count_tokens(self, request, *, timeout):
        self.count_requests.append(deepcopy(request))
        assert timeout > 0
        if isinstance(self.count, Exception):
            raise self.count
        return self.count

    async def create_message(self, request, *, timeout):
        self.requests.append(deepcopy(request))
        assert timeout > 0
        if self.delay:
            await asyncio.sleep(self.delay)
        result = self.responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    async def aclose(self):
        self.closed = True


def run(tmp_path, config=None, responses=None, *, transport=None, attempt="a1"):
    config = make_config(tmp_path) if config is None else config
    transport = transport or FakeTransport(responses or [answer([tool()], "tool_use"), answer()])
    result = runtime.run_attempt(config, "Choose using frozen evidence.", tmp_path / "outputs",
                                 "task-1", "replicate-1", attempt, transport=transport)
    return result, transport, tmp_path / "outputs/task-1/replicate-1" / attempt


def test_exact_replay_loop_persists_complete_audit_and_hides_controller_data(tmp_path):
    result, transport, directory = run(tmp_path)
    assert result["terminal_status"] == "completed"
    assert result["runtime_id"] == runtime.RUNTIME_ID
    assert result["scope"] == "single_agent_bounded_evidence"
    assert result["scientific_dispatch"] == "disabled"
    assert result["model_calls"] == result["token_count_requests"] == 2
    assert result["input_tokens"] == 200 and result["output_tokens"] == 40
    assert result["known_cost_usd"] == pytest.approx(0.0012)
    assert result["cost_status"] == "known"
    assert transport.closed
    assert set(p.name for p in directory.iterdir()) == {
        "configuration.json", "result.json", "transcript.json", "tool_calls.json", "usage.json", "replay_audit.json"}
    assert json.loads((directory / "result.json").read_text()) == result
    observed = result["observed_calls"][0]
    assert observed == {"id": "call-1", "tool": "observe", "arguments": {"sequence": "ACGT"},
                        "replay_status": "hit", "outcome_status": "ok", "response": payload()}
    assert HIDDEN in (directory / "replay_audit.json").read_text()
    for request in transport.count_requests + transport.requests:
        encoded = json.dumps(request)
        assert HIDDEN not in encoded and str(tmp_path) not in encoded
        assert "response_schema" not in encoded and "tool_version" not in encoded
        assert "context" not in request["tools"][0]
        assert request["thinking"] == {"type": "disabled"}
        assert request["service_tier"] == "standard_only"
    second = transport.requests[1]
    content = second["messages"][-1]["content"][0]
    assert json.loads(content["content"][0]["text"]) == payload()
    assert content["is_error"] is False


@pytest.mark.parametrize("call,expected", [
    (tool("exec_command", {"cmd": "touch /tmp/hostile-runtime-command"}), "unknown_tool"),
    (tool("__import__", {"module": "agenticcre"}), "unknown_tool"),
    (tool("observe", {"sequence": "ACGT", "shell": "id"}), "schema_invalid"),
    (tool("observe", {"sequence": 7}), "schema_invalid"),
    (tool("observe", {}), "schema_invalid"),
])
def test_hostile_or_invalid_call_only_receives_explicit_error(tmp_path, call, expected):
    result, transport, _ = run(tmp_path, responses=[answer([call], "tool_use"), answer()])
    observed = result["observed_calls"][0]
    assert observed["replay_status"] == expected
    assert observed["outcome_status"] == "error"
    assert observed["response"]["error"]["code"] == expected
    assert result["replay_coverage"]["total_calls"] == 0
    assert transport.requests[1]["messages"][-1]["content"][0]["is_error"] is True


def test_missing_exact_fixture_is_visible_and_never_substituted(tmp_path):
    result, transport, _ = run(tmp_path, responses=[answer([tool(arguments={"sequence": "ACGA"})], "tool_use"), answer()])
    assert result["terminal_status"] == "cache_limited"
    event = result["observed_calls"][0]
    assert event["replay_status"] == event["outcome_status"] == "cache_miss"
    assert event["response"]["error"]["code"] == "cache_miss"
    assert "No computation was performed" in json.dumps(event["response"])
    assert HIDDEN not in json.dumps(transport.requests)


@pytest.mark.parametrize("observation,expected", [
    ({"content": [{"type": "text", "text": '{"error":"unavailable"}'}], "isError": False}, "error"),
    ({"content": [{"type": "text", "text": '{"result":{"isError":true}}'}]}, "error"),
    ({"status": "completed", "structuredContent": {"status": "running"}}, "pending"),
    ({"content": [{"type": "text", "text": '{"status":"submitted","job_id":"x"}'}]}, "pending"),
    ({"content": [{"type": "text", "text": "not valid JSON"}], "isError": False}, "unknown"),
    ({"content": [], "isError": False}, "unknown"),
    ({"values": [0.3]}, "ok"),
    ([{"type": "text", "text": '{"values":[0.3]}'}], "ok"),
    ({"values": []}, "unknown"),
    ({"values": ["bad"]}, "unknown"),
    ({"values": [True]}, "unknown"),
    ({"content": [{"type": "text", "text": '{"values":[0.3]}'}], "structuredContent": {"values": ["bad"]}}, "unknown"),
])
def test_hit_is_not_success_nested_error_pending_and_malformed_preserved(tmp_path, observation, expected):
    result, transport, _ = run(tmp_path, make_config(tmp_path, observation))
    event = result["observed_calls"][0]
    assert event["replay_status"] == "hit"
    assert event["outcome_status"] == expected
    assert event["response"] == observation
    delivered = transport.requests[1]["messages"][-1]["content"][0]
    assert json.loads(delivered["content"][0]["text"]) == observation
    assert delivered["is_error"] is (expected == "error")


def test_empty_payload_can_be_valid_only_under_explicit_hidden_schema(tmp_path):
    config = make_config(tmp_path, [])
    config["tools"][0]["response_schema"] = {"type": "array", "items": {"type": "number"}, "maxItems": 0}
    result, _, _ = run(tmp_path, config)
    assert result["observed_calls"][0]["outcome_status"] == "ok"


@pytest.mark.parametrize("value,expected", [
    ({"status": "completed"}, "ok"), ({"success": True}, "ok"),
    ({"isError": False}, "unknown"), ({"values": [1]}, "unknown"),
    ({"status": "ok", "content": [{"type": "text", "text": "malformed"}]}, "unknown"),
    ({"status": "ok", "metadata": {"success": False}}, "error"),
    ([], "unknown"), (None, "unknown"),
])
def test_generic_outcome_is_conservative_without_hidden_schema(value, expected):
    assert runtime.classify_response(value) == expected


def test_model_requested_repeated_call_is_logged_twice_with_no_provider_retry(tmp_path):
    responses = [answer([tool(uid="t1")], "tool_use"), answer([tool(uid="t2")], "tool_use"), answer()]
    result, transport, _ = run(tmp_path, responses=responses)
    assert len(transport.requests) == 3
    assert [e["id"] for e in result["observed_calls"]] == ["call-1", "call-2"]
    assert result["tool_calls"][0]["replay"]["request_key"] == result["tool_calls"][1]["replay"]["request_key"]
    assert result["tool_calls"][0]["replay"]["event_id"] != result["tool_calls"][1]["replay"]["event_id"]


def test_truncated_output_never_executes_partial_tool_or_autocontinues(tmp_path):
    result, transport, _ = run(tmp_path, responses=[answer([tool()], "max_tokens"), answer()])
    assert result["terminal_status"] == "limited"
    assert result["stop_reason"] == "output_truncation"
    assert result["tool_calls"] == [] and len(transport.requests) == 1


@pytest.mark.parametrize("failure", [RuntimeError("SECRET_AUTH_HEADER"), asyncio.TimeoutError()])
def test_provider_failure_retains_unknown_reservation_and_never_retries(tmp_path, failure):
    result, transport, directory = run(tmp_path, transport=FakeTransport([failure, answer()]))
    assert result["terminal_status"] in {"error", "timeout"}
    assert result["cost_status"] == "unknown"
    assert result["unknown_cost_reserved_usd"] == pytest.approx(0.09072)
    assert len(transport.requests) == 1
    assert result["known_cost_usd"] == 0
    assert "SECRET_AUTH_HEADER" not in "".join(p.read_text() for p in directory.iterdir())
    assert json.loads((directory / "transcript.json").read_text())[0]["reserved_cost_usd"] > 0


@pytest.mark.parametrize("usage", [None, {}, {"input_tokens": 1, "output_tokens": -1},
    {"input_tokens": 1, "output_tokens": 1, "cache_creation_input_tokens": 8},
    {"input_tokens": 1, "output_tokens": 1, "server_tool_use": {"web_search_requests": 1}}])
def test_missing_or_unsupported_billing_usage_fails_closed(tmp_path, usage):
    result, transport, _ = run(tmp_path, responses=[answer(usage=usage)])
    assert result["stop_reason"] == "unaccountable_provider_usage"
    assert result["cost_status"] == "unknown"
    assert len(transport.requests) == 1


@pytest.mark.parametrize("budget,value,reason", [
    ("max_cost_usd", 0.09, "cost_reservation_limit"),
    ("max_model_tokens", 22047, "model_token_reservation_limit"),
    ("max_request_bytes", 20, "request_bytes_limit"),
])
def test_resource_admission_stops_before_any_provider_request(tmp_path, budget, value, reason):
    config = make_config(tmp_path)
    config["budgets"][budget] = value
    result, transport, _ = run(tmp_path, config)
    assert result["terminal_status"] == "limited" and result["stop_reason"] == reason
    assert transport.requests == transport.count_requests == []
    assert result["known_cost_usd"] == result["unknown_cost_reserved_usd"] == 0


@pytest.mark.parametrize("count,reason", [(19745, "input_token_limit"), (True, "invalid_input_token_count"),
                                           (-1, "invalid_input_token_count")])
def test_count_tokens_and_margin_must_admit_before_paid_request(tmp_path, count, reason):
    result, transport, _ = run(tmp_path, transport=FakeTransport([answer()], count=count))
    assert result["stop_reason"] == reason
    assert len(transport.count_requests) == 1 and transport.requests == []


def test_count_service_failure_is_not_paid_or_retried(tmp_path):
    result, transport, _ = run(tmp_path, transport=FakeTransport([answer()], count=RuntimeError("count failed")))
    assert result["terminal_status"] == "error"
    assert result["cost_status"] == "known" and result["model_calls"] == 0
    assert len(transport.count_requests) == 1 and not transport.requests


@pytest.mark.parametrize("usage", [{"input_tokens": 20001, "output_tokens": 1},
                                  {"input_tokens": 100, "output_tokens": 2049}])
def test_observed_usage_over_provider_reservation_is_flagged_without_followup(tmp_path, usage):
    result, transport, _ = run(tmp_path, responses=[answer(usage=usage), answer()])
    assert result["stop_reason"] == "provider_exceeded_reserved_limits"
    assert len(transport.requests) == 1
    assert result["known_cost_usd"] > 0


def test_entire_parallel_batch_rejected_if_it_exceeds_tool_cap(tmp_path):
    config = make_config(tmp_path)
    config["budgets"]["max_tool_calls"] = 1
    result, transport, directory = run(tmp_path, config, [answer([tool(uid="t1"), tool(uid="t2")], "tool_use")])
    assert result["stop_reason"] == "tool_call_limit"
    assert result["tool_calls"] == [] and result["replay_coverage"]["total_calls"] == 0
    assert len(json.loads((directory / "transcript.json").read_text())[0]["response"]["content"]) == 2
    assert len(transport.requests) == 1


def test_model_call_cap_requires_final_answer_within_cap(tmp_path):
    config = make_config(tmp_path)
    config["budgets"]["max_model_calls"] = 1
    result, transport, _ = run(tmp_path, config)
    assert result["stop_reason"] == "model_call_limit"
    assert result["terminal_status"] == "limited" and len(transport.requests) == 1


@pytest.mark.parametrize("budget,reason", [("max_response_bytes", "response_bytes_limit"),
                                         ("max_tool_result_bytes", "tool_result_bytes_limit")])
def test_response_and_tool_bytes_caps_stop_further_turns(tmp_path, budget, reason):
    config = make_config(tmp_path)
    config["budgets"][budget] = 10
    result, transport, _ = run(tmp_path, config)
    assert result["stop_reason"] == reason and len(transport.requests) == 1


def test_wall_time_cap_cancels_transport_and_preserves_unknown_charge(tmp_path, monkeypatch):
    config = make_config(tmp_path)

    class ControllerClock:
        now = 0.0

        def monotonic(self):
            return self.now

    clock = ControllerClock()
    # Replace only this module's clock reference, never time.monotonic itself:
    # asyncio's cancellation timer must continue using its real event-loop clock.
    monkeypatch.setattr(runtime, "time", clock)

    class InFlightTimeoutTransport(FakeTransport):
        cancelled = False

        async def count_tokens(self, request, *, timeout):
            count = await super().count_tokens(request, timeout=timeout)
            # Filesystem persistence before and after preflight consumes no test
            # clock time. Only the actual paid request gets the short deadline.
            clock.now = config["budgets"]["timeout_seconds"] - 0.02
            return count

        async def create_message(self, request, *, timeout):
            try:
                return await super().create_message(request, timeout=timeout)
            except asyncio.CancelledError:
                self.cancelled = True
                raise

    transport = InFlightTimeoutTransport([answer()], delay=1)
    result, transport, _ = run(tmp_path, config, transport=transport)
    assert result["terminal_status"] == "timeout" and result["cost_status"] == "unknown"
    assert result["unknown_cost_reserved_usd"] == pytest.approx(0.09072)
    assert transport.closed and transport.cancelled and len(transport.requests) == 1


def test_wall_time_expiry_before_provider_request_has_known_zero_cost(tmp_path, monkeypatch):
    config = make_config(tmp_path)

    class ControllerClock:
        now = 0.0

        def monotonic(self):
            return self.now

    clock = ControllerClock()
    monkeypatch.setattr(runtime, "time", clock)
    save = runtime._save

    def expire_during_initial_persistence(path, value):
        save(path, value)
        if path.name == "result.json":
            clock.now = config["budgets"]["timeout_seconds"] + 1

    monkeypatch.setattr(runtime, "_save", expire_during_initial_persistence)
    result, transport, _ = run(tmp_path, config)
    assert result["terminal_status"] == "timeout" and result["cost_status"] == "known"
    assert result["model_calls"] == result["token_count_requests"] == 0
    assert result["known_cost_usd"] == result["unknown_cost_reserved_usd"] == 0
    assert transport.requests == transport.count_requests == []
    assert transport.closed


@pytest.mark.parametrize("response,reason", [
    (answer(model="claude-other-20250929"), "model_identity_mismatch"),
    (answer(content=[]), "empty_final_output"),
    (answer(content=[{"type": "server_tool_use", "name": "web_search"}]), "unsupported_provider_content"),
    (answer(reason="pause_turn"), "unsupported_stop_reason"),
    (answer([tool(uid="same"), tool(uid="same")], "tool_use"), "invalid_or_reused_tool_id"),
])
def test_invalid_provider_protocol_is_explicit_terminal_error(tmp_path, response, reason):
    result, transport, _ = run(tmp_path, responses=[response])
    assert result["terminal_status"] == "error" and result["stop_reason"] == reason
    assert len(transport.requests) == 1


def test_reused_provider_call_identifier_is_rejected_across_turns(tmp_path):
    result, _, _ = run(tmp_path, responses=[answer([tool()], "tool_use"), answer([tool()], "tool_use")])
    assert result["stop_reason"] == "invalid_or_reused_tool_id"
    assert len(result["tool_calls"]) == 1


def test_fresh_sessions_reset_history_and_replay_state_and_paths_are_exclusive(tmp_path):
    config = make_config(tmp_path)
    first, transport1, directory = run(tmp_path, config, attempt="a1")
    second, transport2, _ = run(tmp_path, config, attempt="a2")
    assert transport1.requests[0] == transport2.requests[0]
    assert len(transport2.requests[0]["messages"]) == 1
    assert first["tool_calls"][0]["replay"]["event_id"] == second["tool_calls"][0]["replay"]["event_id"]
    saved = (directory / "result.json").read_bytes()
    transport3 = FakeTransport([answer()])
    with pytest.raises(FileExistsError):
        run(tmp_path, config, transport=transport3, attempt="a1")
    assert (directory / "result.json").read_bytes() == saved and not transport3.requests


def test_fixture_digest_mismatch_fails_before_attempt_directory_or_provider(tmp_path):
    config = make_config(tmp_path)
    config["fixture_package"]["sha256"] = "0" * 64
    transport = FakeTransport([answer()])
    with pytest.raises(ValueError):
        run(tmp_path, config, transport=transport)
    assert not (tmp_path / "outputs").exists() and not transport.requests


@pytest.mark.parametrize("path,value", [
    (("schema_version",), True), (("model",), "claude-sonnet-latest"),
    (("settings", "thinking"), {"type": "enabled", "budget_tokens": 1000}),
    (("settings", "temperature"), True), (("budgets", "max_tool_calls"), 0),
    (("budgets", "max_cost_usd"), float("nan")), (("pricing", "input_usd_per_million"), 0),
    (("budgets", "input_count_margin_tokens"), 20000),
    (("fixture_package", "path"), "relative.json"),
])
def test_invalid_config_is_rejected_before_transport(tmp_path, path, value):
    config = make_config(tmp_path)
    target = config
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    with pytest.raises(runtime.ConfigurationError):
        runtime.validate_config(config)


def test_unsupported_schema_or_schema_hash_cannot_silently_relax_validation(tmp_path):
    config = make_config(tmp_path)
    config["tools"][0]["input_schema"]["$ref"] = "file:///etc/passwd"
    with pytest.raises(runtime.ConfigurationError):
        runtime.validate_config(config)
    config = make_config(tmp_path)
    config["tools"][0]["input_schema"]["properties"]["sequence"]["minLength"] = 2
    with pytest.raises(runtime.ConfigurationError, match="schema hash"):
        runtime.validate_config(config)


def test_import_and_offline_cli_do_not_import_sdk_scientific_host_or_launch(monkeypatch, tmp_path, capsys):
    original = builtins.__import__
    forbidden = {"agenticcre", "anthropic", "httpx", "torch", "subprocess", "claude_agent_sdk"}

    def guarded(name, *args, **kwargs):
        assert name.split(".")[0] not in forbidden, "Forbidden offline import: " + name
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded)
    spec = importlib.util.spec_from_file_location("fresh_replay_runtime", MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    config = make_config(tmp_path)
    path = tmp_path / "configuration.json"
    path.write_text(json.dumps(config))
    assert module.main(["--config", str(path)]) == 0
    assert json.loads(capsys.readouterr().out)["launches_work"] is False
    assert not (tmp_path / "outputs").exists()


def test_live_execution_requires_explicit_mode_and_single_attempt_fields(tmp_path):
    config = make_config(tmp_path)
    with pytest.raises(runtime.ConfigurationError, match="explicitly enable live"):
        runtime.run_attempt(config, "prompt", tmp_path / "outputs", "t", "r", "a")
    with pytest.raises(runtime.ConfigurationError, match="Do not mix"):
        runtime.run_attempt(config, "prompt", tmp_path / "outputs", "t", "r", "a",
                            transport=FakeTransport([answer()]), live=True)
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config))
    with pytest.raises(SystemExit):
        runtime.main(["--config", str(path), "--live"])
    assert not (tmp_path / "outputs").exists()


@pytest.mark.parametrize("key,value", [("input_usd_per_million", 0.1), ("output_usd_per_million", 1)])
def test_live_pricing_cannot_underreserve_via_launch_config(tmp_path, key, value):
    config = make_config(tmp_path)
    config["pricing"][key] = value
    with pytest.raises(runtime.ConfigurationError, match="model/pricing pair"):
        runtime.run_attempt(config, "prompt", tmp_path / "outputs", "t", "r", "a", live=True)
    assert not (tmp_path / "outputs").exists()


def test_unreviewed_live_model_is_refused_before_sdk_import(tmp_path):
    config = make_config(tmp_path)
    config["model"] = "claude-something-20260101"
    with pytest.raises(runtime.ConfigurationError, match="model/pricing pair"):
        runtime.run_attempt(config, "prompt", tmp_path / "outputs", "t", "r", "a", live=True)
    assert not (tmp_path / "outputs").exists()


def test_schema_subset_checks_nested_types_constraints_without_coercion():
    contract = {"type": "object", "properties": {
        "mode": {"type": "string", "enum": ["A", "B"]},
        "values": {"type": "array", "items": {"type": "integer", "minimum": 0, "maximum": 3},
                   "minItems": 1, "maxItems": 2},
        "nullable": {"type": ["null", "string"], "maxLength": 3}},
        "required": ["mode", "values"], "additionalProperties": False}
    runtime._check_schema(contract)
    assert runtime.validate_arguments({"mode": "A", "values": [1], "nullable": None}, contract)
    for value in ({"mode": "C", "values": [1]}, {"mode": "A", "values": [True]},
                  {"mode": "A", "values": [1.0]}, {"mode": "A", "values": [4]},
                  {"mode": "A", "values": []}, {"mode": "A", "values": [1], "extra": 3},
                  {"mode": "A", "values": [1], "nullable": "long"}):
        assert not runtime.validate_arguments(value, contract)
