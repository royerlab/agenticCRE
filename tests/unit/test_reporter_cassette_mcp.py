"""Exercise the same MCP request boundary used by role agents."""
import json

import pytest
from mcp.types import CallToolRequest, CallToolRequestParams

from agenticcre.mcp import optimization_server, prediction_server, reporter_cassette, slurm_wrapper
from agenticcre.construct import build_scaffold
from agenticcre.construct.reporter_import import (
    CASSETTE_LEDIDI_OBJECTIVE_ENV, REPORTER_CASSETTE_ENV, load_reporter_cassette,
)


async def _call(server, name, args):
    request = CallToolRequest(params=CallToolRequestParams(name=name, arguments=args))
    if hasattr(server, "request_handlers"):
        response = await server.request_handlers[CallToolRequest](request)
    else:
        response = await server.get_request_handler("tools/call").handler(None, request.params)
    return response.model_dump(by_alias=True)


@pytest.fixture
def imported(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENTICCRE_DEFAULT_OPTIMIZER", "ism")
    scaffold = build_scaffold()
    fasta = tmp_path / "reporter.fa"
    fasta.write_text(f">reporter\nACGTAC{scaffold.minimal_promoter_seq}{scaffold.transcript_body}\n")
    cassette = load_reporter_cassette(fasta, "1-6", "pIGLET24b")
    monkeypatch.setenv(REPORTER_CASSETTE_ENV, cassette.to_env())
    return cassette


@pytest.mark.asyncio
async def test_batch_and_rescore_share_scheduler_payload(imported, monkeypatch, tmp_path):
    calls = []

    class RecordingRouter:
        def execute(self, name, payload, direct_handler=None):
            calls.append((name, payload))
            return {"best_sequence": imported.element, "best_score": 1.0}

    monkeypatch.setattr(slurm_wrapper, "get_router", RecordingRouter)
    monkeypatch.setenv("AGENTICCRE_SLURM_OUTPUT_DIR", str(tmp_path))
    monkeypatch.setattr(optimization_server, "resolve_stage", lambda stage, **kwargs: stage)
    optimizer = optimization_server.create_optimization_server()["instance"]
    predictor = prediction_server.create_prediction_server()["instance"]

    submitted = await _call(optimizer, "decima_optimize_seeds", {
        "seeds": [{"objective_mode": "simple"}, {"objective_mode": "target_only"}],
        "target_celltype": "notochord",
        "timepoint": "16hpf",
    })
    assert not submitted["isError"], submitted
    run = json.loads(submitted["content"][0]["text"])
    waited = await _call(optimizer, "decima_optimize_seeds_wait", {"run_id": run["run_id"]})
    assert not waited["isError"], waited
    assert len(calls) == 2
    for name, payload in calls:
        assert name == "decima_optimize"
        assert payload["start_sequence"] == imported.element
        assert payload["element_length"] == len(imported.element)

    rescored = await _call(predictor, "predict_activity", {"sequence": imported.element})
    assert not rescored["isError"], rescored
    assert calls[-1][0] == "decima_predict"
    assert all(p["_reporter_cassette"] == imported.to_env() for _, p in calls)


@pytest.mark.asyncio
@pytest.mark.parametrize(("tool", "kwargs", "message"), [
    ("decima_optimize_seeds", {"seeds": [{}, {"start_sequence": "TTTTTT"}]}, "Every optimizer start"),
    ("decima_optimize_seeds", {"seeds": [{}], "element_length": 200}, "editable interval"),
    ("decima_optimize_seeds", {"seeds": [{}], "cargo_seq": ""}, "promoter and cargo"),
    ("ledidi_optimize", {}, "cannot model"),
    ("optimize_sequence", {"model": "grelu-catlas"}, "cannot model"),
])
async def test_conflicts_fail_before_scheduling(imported, monkeypatch, tool, kwargs, message):
    def unexpected_router():
        pytest.fail("An incompatible run reached the compute router")

    monkeypatch.setattr(slurm_wrapper, "get_router", unexpected_router)
    server = optimization_server.create_optimization_server()["instance"]
    response = await _call(server, tool, {"target_celltype": "notochord", **kwargs})
    assert response["isError"], response
    assert message in response["content"][0]["text"]


def test_session_snapshot_is_not_an_agent_argument(monkeypatch):
    monkeypatch.delenv(REPORTER_CASSETTE_ENV, raising=False)
    with pytest.raises(ValueError, match="design session"):
        reporter_cassette.prepare_cassette_call(
            "prediction", "predict_activity", {"_reporter_cassette": "injected"},
        )


def test_ledidi_session_pins_import_and_excludes_ism(imported, monkeypatch):
    monkeypatch.setenv("AGENTICCRE_DEFAULT_OPTIMIZER", "ledidi")
    args = {"target_celltype": "notochord"}
    reporter_cassette.prepare_cassette_call("optimization", "ledidi_optimize", args)
    assert args["start_sequence"] == imported.element
    assert args["element_length"] == len(imported.element)
    for tool, kwargs in [("ledidi_optimize", {"n_restarts": 2}), ("decima_optimize", {})]:
        with pytest.raises(ValueError):
            reporter_cassette.prepare_cassette_call("optimization", tool, kwargs)


def test_run_without_cassette_can_clear_stale_inherited_context(monkeypatch):
    monkeypatch.setenv(REPORTER_CASSETTE_ENV, "")
    args = {"target_celltype": "notochord"}
    reporter_cassette.prepare_cassette_call("optimization", "ledidi_optimize", args)
    assert args == {"target_celltype": "notochord"}


@pytest.mark.asyncio
@pytest.mark.parametrize(("pinned", "requested", "expected"), [
    (None, {}, "simple"),
    ("log_gap", {}, "log_gap"),
    ("log_gap", {"objective_mode": "log_gap", "ratio_epsilon": 0.1}, "log_gap"),
])
async def test_ledidi_carries_approved_objective_into_worker_payload(
        imported, monkeypatch, pinned, requested, expected):
    monkeypatch.setenv("AGENTICCRE_DEFAULT_OPTIMIZER", "ledidi")
    if pinned is None:
        monkeypatch.delenv(CASSETTE_LEDIDI_OBJECTIVE_ENV, raising=False)
    else:
        monkeypatch.setenv(CASSETTE_LEDIDI_OBJECTIVE_ENV, pinned)

    class RecordingRouter:
        def execute(self, name, payload):
            assert name == "ledidi_optimize"
            assert payload["objective_mode"] == expected
            assert payload["_reporter_cassette"] == imported.to_env()
            assert payload["start_sequence"] == imported.element
            return {"num_edits": 1}

    monkeypatch.setattr(slurm_wrapper, "get_router", RecordingRouter)
    monkeypatch.setattr(optimization_server, "resolve_stage", lambda stage, **kwargs: stage)
    server = optimization_server.create_optimization_server()["instance"]
    response = await _call(server, "ledidi_optimize", {
        "target_celltype": "notochord", "timepoint": "16hpf", **requested,
    })
    assert not response["isError"], response


@pytest.mark.asyncio
async def test_ledidi_objective_conflict_fails_before_scheduling(imported, monkeypatch):
    monkeypatch.setenv("AGENTICCRE_DEFAULT_OPTIMIZER", "ledidi")
    monkeypatch.setenv(CASSETTE_LEDIDI_OBJECTIVE_ENV, "log_gap")
    monkeypatch.setattr(slurm_wrapper, "get_router", lambda: pytest.fail("unexpected dispatch"))
    server = optimization_server.create_optimization_server()["instance"]
    response = await _call(server, "ledidi_optimize", {
        "target_celltype": "notochord", "objective_mode": "simple",
    })
    assert response["isError"]
    assert "pins the Ledidi objective to log_gap" in response["content"][0]["text"]


def test_ordinary_ledidi_rejects_a_cassette_objective(monkeypatch):
    monkeypatch.delenv(REPORTER_CASSETTE_ENV, raising=False)
    with pytest.raises(ValueError, match="requires an imported reporter"):
        reporter_cassette.prepare_cassette_call("optimization", "ledidi_optimize", {"objective_mode": "log_gap"})
