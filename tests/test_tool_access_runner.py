"""Offline paired-runner tests using the real OS sandbox and fake SDK messages."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import math
from pathlib import Path
import sys
import threading

from claude_agent_sdk import ResultMessage, SystemMessage
import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/tool-access-evaluation/run_access_study.py"
SPEC = importlib.util.spec_from_file_location("tool_access_runner", SCRIPT)
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)
DNA = "ACGT" * 50

# Only the attempt that really executes arm code goes through sandbox_exec, which is
# Linux-only (unshare, bind mounts, PR_SET_NO_NEW_PRIVS). The rest of this module is
# budget/validation/SDK-stream logic and runs anywhere, so the mark stays per-test.
requires_linux_namespaces = pytest.mark.skipif(
    sys.platform != "linux", reason="sandbox_exec requires Linux mount/pid/net namespaces")


class FakeBackend:
    def __init__(self):
        self.events = []
        self.oracle_evaluations = 0
        self.lock = threading.Lock()
        self.cancelled = False
        self.calls = []

    def begin_attempt(self, task, log_dir):
        self.task = task
        self.events = []
        self.oracle_evaluations = 0
        self.cancelled = False
        self.calls = []

    def call(self, method, arguments, *, access="native"):
        self.calls.append((method, access))
        event_id = f"science-{len(self.events):05d}"
        if method == "metadata":
            output = {"heads": [{"celltype": "other1", "timepoint": "24hpf"},
                                {"celltype": "other2", "timepoint": "24hpf"},
                                {"celltype": "myotome", "timepoint": "24hpf"}]}
            operation = "metadata"
            charge = 0
        elif method == "filter_celltypes":
            output = {"targets": [{"index": 2}],
                      "background": [{"index": 0}, {"index": 1}]}
            operation = "metadata"
            charge = 0
        elif method in {"predict", "decima_predict"}:
            output = {"predictions": [0.2, 0.4, 1.2]}
            operation = "predict"
            charge = 1
        else:
            output = {"target_indices": [2], "background_indices": [0, 1]}
            operation = "metadata"
            charge = 0
        self.oracle_evaluations += charge
        self.events.append({"event_id": event_id, "operation": operation,
                            "method": method, "access": access, "status": "success",
                            "context_id": self.task["context_id"], "input": arguments,
                            "output": output, "oracle_evaluations": charge})
        return {**output, "event_id": event_id, "context_id": self.task["context_id"]}


def fixture_manifest(arm):
    task = {"task_id": "S1", "level": "single_operation", "context_id": "ctx",
            "prompt": "Score the supplied myotome enhancer at 24hpf.",
            "target_celltype": "myotome", "stage": "24hpf",
            "target_head_indices": [2], "background_head_indices": [0, 1],
            "objective": {"mode": "log_gap", "epsilon": 0.1,
                          "formula": "ln(target_mean+0.1)-ln(background_mean+0.1)"},
            "candidates": [{"candidate_id": "candidate1", "sequence": DNA}],
            "total_scientific_work_cap": {"prediction_sequences": 3}}
    context = {"head_count": 3, "minimal_promoter_sha256": "a" * 64,
               "cargo_sha256": "b" * 64, "insertion_site": "pIGLET14a"}
    return {"model": {"id": "fake-model", "effort": "high",
                      "thinking": {"type": "adaptive"}},
            "tasks": [task], "context": context,
            "cells": [{"run_id": f"S1_{arm}_rep0", "task_id": "S1", "arm": arm,
                       "rep": 0, "max_budget_usd": 1}],
            "limits": {"max_turns": 5, "timeout_seconds": 30,
                       "code_timeout_seconds": 15, "total_api_budget_usd": 10}}


AGENT_CODE = f"""
import json, math, sys
from pathlib import Path
sys.path.insert(0, '/public/api')
import science_api
task = json.loads(Path('task.json').read_text())
context = json.loads(Path('context.json').read_text())
metadata = science_api.metadata()
mapping = science_api.filter_celltypes(task['target_celltype'], task['stage'])
assert [x['index'] for x in mapping['targets']] == [2]
result = science_api.predict(task['candidates'][0]['sequence'])
vector = result['predictions']
target = [i for i, head in enumerate(metadata['heads'])
          if head['celltype'] == task['target_celltype'] and head['timepoint'] == task['stage']]
background = [i for i, head in enumerate(metadata['heads'])
              if head['celltype'] != task['target_celltype'] and head['timepoint'] == task['stage']]
t = sum(vector[i] for i in target) / len(target)
b = sum(vector[i] for i in background) / len(background)
score = math.log(t + .1) - math.log(b + .1)
answer = {{'task_id': task['task_id'], 'context_id': task['context_id'],
          'target_celltype': task['target_celltype'], 'timepoint': task['stage'],
          'target_head_indices': target,
          'scaffold': {{k: context[k] for k in
                       ('minimal_promoter_sha256','cargo_sha256','insertion_site')}},
          'results': [{{'candidate_id': task['candidates'][0]['candidate_id'],
                       'sequence': task['candidates'][0]['sequence'],
                       'source_event_id': result['event_id'], 'predictions': vector,
                       'target_mean': t, 'background_mean': b,
                       'objective_score': score, 'max_off_target': max(vector[i] for i in background),
                       'max_off_target_head_index': max(background, key=lambda i: vector[i])}}],
          'ranking': [task['candidates'][0]['candidate_id']],
          'selected_candidate_id': task['candidates'][0]['candidate_id']}}
Path('deliverable.json').write_text(json.dumps(answer))
print(result['event_id'])
"""


def fake_query_factory(arm):
    async def fake_query(*, prompt, options):
        assert options.tools == []
        assert options.setting_sources == []
        assert options.plugins == [] and options.agents == {}
        assert options.system_prompt == runner.SYSTEM_PROMPT
        assert options.extra_args == {"strict-mcp-config": None}
        assert Path(options.env["CLAUDE_CONFIG_DIR"]).is_dir()
        assert list(Path(options.env["CLAUDE_CONFIG_DIR"]).iterdir()) == []
        yield SystemMessage(subtype="init", data={"tools": options.allowed_tools})
        server = options.mcp_servers["study"]["instance"]
        if arm == "C":
            await runner._call_registered_tool(server, "decima_filter_tasks",
                                               {"target_celltype": "myotome", "timepoint": "24hpf"})
        result = await runner._call_registered_tool(server, "run_python", {"code": AGENT_CODE})
        assert result is not None
        yield ResultMessage(subtype="success", duration_ms=1, duration_api_ms=1,
                            is_error=False, num_turns=1, session_id="fake-session",
                            total_cost_usd=0.25, usage={"input_tokens": 10})
    return fake_query


@requires_linux_namespaces
def test_paired_generalist_tools_public_visibility_and_validation(tmp_path):
    configs = {}
    for arm in ("B", "C"):
        manifest = fixture_manifest(arm)
        cell = manifest["cells"][0]
        backend = FakeBackend()
        run_dir = tmp_path / cell["run_id"]
        meta = asyncio.run(runner.run_attempt(manifest, cell, backend, run_dir,
                                              query_fn=fake_query_factory(arm)))
        assert meta["status"] == "completed"
        assert meta["cost_status"] == "known" and meta["total_cost_usd"] == 0.25
        assert meta["validation_status"] == "pass", (run_dir / "validation.json").read_text()
        visible = json.loads((run_dir / "workspace/task.json").read_text())
        assert "target_head_indices" not in visible and "background_head_indices" not in visible
        assert "target_indices" not in visible and "background_indices" not in visible
        assert meta["task_sha256"] == runner._hash(run_dir / "workspace/task.json")
        assert meta["prompt_sha256"] == runner._hash(run_dir / "prompt.txt")
        assert (run_dir / "tool_calls.jsonl").is_file()
        assert (run_dir / "native_rpc.jsonl").is_file()
        assert (run_dir / "raw_messages.jsonl").is_file()
        assert (run_dir / "workspace/deliverable.json").is_file()
        assert meta["snapshot_count"] == 1
        assert meta["first_verified_deliverable_at"] is not None
        assert (run_dir / "deliverable_snapshots/0001/deliverable.json").is_file()
        assert ("predict", "native") in backend.calls
        assert ("filter_celltypes", "native") in backend.calls
        if arm == "C":
            assert ("decima_filter_tasks", "curated") in backend.calls
        configs[arm] = json.loads((run_dir / "effective_config.json").read_text())
    assert configs["B"]["system_prompt_sha256"] == configs["C"]["system_prompt_sha256"]
    assert configs["B"]["allowed_tools"] == ["mcp__study__run_python"]
    assert set(configs["C"]["allowed_tools"]) == {
        "mcp__study__run_python", "mcp__study__decima_filter_tasks",
        "mcp__study__decima_predict", "mcp__study__decima_optimize"}


def test_global_budget_unknown_cost_blocks_next_session(tmp_path):
    manifest = fixture_manifest("B")
    cell = manifest["cells"][0]
    prior = tmp_path / "previous"
    prior.mkdir()
    (prior / "run_meta.json").write_text(json.dumps({"cost_status": "unknown"}))
    with pytest.raises(ValueError, match="Previous run cost unknown"):
        asyncio.run(runner.run_attempt(manifest, cell, FakeBackend(),
                                       tmp_path / cell["run_id"], query_fn=fake_query_factory("B")))
    assert not (tmp_path / cell["run_id"]).exists()


def test_private_reference_field_rejected_before_workspace_creation(tmp_path):
    manifest = fixture_manifest("B")
    manifest["tasks"][0]["candidate_evidence"] = [{"answer": 1}]
    cell = manifest["cells"][0]
    with pytest.raises(ValueError, match="unreviewed task fields"):
        asyncio.run(runner.run_attempt(manifest, cell, FakeBackend(),
                                       tmp_path / cell["run_id"], query_fn=fake_query_factory("B")))
    assert not (tmp_path / cell["run_id"]).exists()


def test_live_cli_requires_separate_matching_approval(tmp_path):
    manifest = fixture_manifest("B")
    manifest["gates"] = ["OS isolation passed"]
    path = tmp_path / "study.json"
    path.write_text(json.dumps(manifest))
    with pytest.raises(SystemExit) as error:
        runner.main(["--manifest", str(path), "--output-root", str(tmp_path / "runs")])
    assert error.value.code == 2
    assert not (tmp_path / "runs").exists()


def test_startup_extra_tools_fail_closed(tmp_path):
    manifest = fixture_manifest("B")
    cell = manifest["cells"][0]
    backend = FakeBackend()
    async def extra_query(*, prompt, options):
        yield SystemMessage(subtype="init", data={"tools": options.allowed_tools + ["mcp__claude_ai__extra"]})
        pytest.fail("Runner must stop before consuming subsequent model messages")
    run_dir = tmp_path / cell["run_id"]
    meta = asyncio.run(runner.run_attempt(manifest, cell, backend, run_dir, query_fn=extra_query))
    assert meta["status"] == "startup_tool_mismatch"
    assert meta["cost_status"] == "unknown"
    assert backend.calls == []
    assert "mcp__claude_ai__extra" in meta["startup_tools"]


def test_terminal_cost_survives_transport_failure(tmp_path):
    manifest = fixture_manifest("B")
    cell = manifest["cells"][0]
    async def broken_query(*, prompt, options):
        yield SystemMessage(subtype="init", data={"tools": options.allowed_tools})
        yield ResultMessage(subtype="error_during_execution", duration_ms=1,
                            duration_api_ms=1, is_error=True, num_turns=0,
                            session_id="fake-session", total_cost_usd=0.0,
                            usage={"input_tokens": 0})
        raise RuntimeError("CLI process exited with code 1")
    run_dir = tmp_path / cell["run_id"]
    meta = asyncio.run(runner.run_attempt(manifest, cell, FakeBackend(), run_dir,
                                          query_fn=broken_query))
    assert meta["status"] == "failed"
    assert meta["cost_status"] == "known" and meta["total_cost_usd"] == 0.0
    assert meta["sdk_result_is_error"] is True
    assert "CLI process exited" in meta["transport_error"]


def test_sdk_input_stream_stays_open_until_terminal_result(tmp_path):
    """A long in-process tool session must retain stdin beyond the first prompt."""
    from claude_agent_sdk import SystemMessage
    manifest = fixture_manifest("B")
    cell = manifest["cells"][0]
    async def streaming_query(*, prompt, options):
        first = await prompt.__anext__()
        assert first["type"] == "user"
        stream_end = asyncio.create_task(prompt.__anext__())
        await asyncio.sleep(0.08)
        assert not stream_end.done(), "Prompt stream closed before SDK terminal result"
        yield SystemMessage(subtype="init", data={"tools": options.allowed_tools})
        yield ResultMessage(subtype="success", duration_ms=80, duration_api_ms=80,
                            is_error=False, num_turns=1, session_id="fake-session",
                            total_cost_usd=0.0, usage={})
        with pytest.raises(StopAsyncIteration):
            await stream_end
    run_dir = tmp_path / cell["run_id"]
    meta = asyncio.run(runner.run_attempt(manifest, cell, FakeBackend(), run_dir,
                                          query_fn=streaming_query))
    assert meta["status"] == "completed"
    assert json.loads((run_dir / "effective_config.json").read_text())["sdk_input_stream"] == "held_open_until_terminal_result"


def test_interrupted_sdk_tool_result_is_fatal_infrastructure(tmp_path):
    from claude_agent_sdk import SystemMessage, ToolResultBlock, UserMessage
    manifest = fixture_manifest("C")
    cell = manifest["cells"][0]
    async def broken_query(*, prompt, options):
        yield SystemMessage(subtype="init", data={"tools": options.allowed_tools})
        yield UserMessage(content=[ToolResultBlock(
            tool_use_id="toolu_fake", is_error=True,
            content="The tool call was interrupted before a result was received.")])
        pytest.fail("Runner must stop before paying for another model turn")
    run_dir = tmp_path / cell["run_id"]
    meta = asyncio.run(runner.run_attempt(manifest, cell, FakeBackend(), run_dir,
                                          query_fn=broken_query))
    assert meta["status"] == "failed_infrastructure_interrupted_tool"
    assert meta["interrupted_tool_use_ids"] == ["toolu_fake"]
    assert meta["cost_status"] == "unknown"


def test_actual_sdk_adapter_disconnects_in_consumer_task_on_observer_error(tmp_path, monkeypatch):
    from claude_agent_sdk import SystemMessage
    import claude_agent_sdk
    manifest = fixture_manifest("B")
    cell = manifest["cells"][0]
    lifecycle = []
    class FakeSDKClient:
        def __init__(self, options):
            self.task = asyncio.current_task()
        async def connect(self, prompt):
            assert asyncio.current_task() is self.task
            first = await prompt.__anext__()
            assert first["type"] == "user"
            lifecycle.append("connected")
        async def receive_response(self):
            yield SystemMessage(subtype="init", data={"tools": ["mcp__claude_ai__extra"]})
        async def disconnect(self):
            assert asyncio.current_task() is self.task
            lifecycle.append("disconnected")
    monkeypatch.setattr(claude_agent_sdk, "ClaudeSDKClient", FakeSDKClient)
    run_dir = tmp_path / cell["run_id"]
    meta = asyncio.run(runner.run_attempt(manifest, cell, FakeBackend(), run_dir))
    assert meta["status"] == "startup_tool_mismatch"
    assert lifecycle == ["connected", "disconnected"]


def test_only_known_resource_terminal_without_interruption_continues_batch():
    normal = {"status": "completed", "cost_status": "known",
              "sdk_result_subtype": "success", "sdk_result_is_error": False,
              "rpc_thread_stuck": False}
    capped = {**normal, "status": "sdk_error", "sdk_result_subtype": "error_max_turns",
              "sdk_result_is_error": True, "science_thread_drained": True}
    assert runner._safe_batch_outcome(normal)
    assert runner._safe_batch_outcome(capped)
    assert not runner._safe_batch_outcome({**capped, "status": "failed", "error_type": "RuntimeError"})
    assert not runner._safe_batch_outcome({**capped, "sdk_source_close_error": "disconnect failed"})
    assert not runner._safe_batch_outcome({**capped, "interrupted_tool_use_ids": ["toolu_123"]})
    assert not runner._safe_batch_outcome({**capped, "sdk_result_subtype": "error_during_execution"})
    assert not runner._safe_batch_outcome({**capped, "cost_status": "unknown"})


def test_installed_sdk_stream_input_keeps_control_channel_open_until_result():
    """Exercise real SDK stream closure through transport frames, no API calls."""
    from claude_agent_sdk._internal.query import Query

    class FakeTransport:
        def __init__(self):
            self.writes = []
            self.input_ended = False
            self.messages = asyncio.Queue()

        async def write(self, data):
            self.writes.append(data)

        async def end_input(self):
            self.input_ended = True

        async def read_messages(self):
            while True:
                yield await self.messages.get()

        async def close(self):
            pass

    async def probe():
        transport = FakeTransport()
        sdk_query = Query(transport=transport, is_streaming_mode=True,
                          sdk_mcp_servers={"study": object()})
        prompt_exhausted = asyncio.Event()

        async def prompt_stream():
            yield {"type": "user", "message": {"role": "user", "content": "fake"}}
            prompt_exhausted.set()

        await sdk_query.start()
        driver = asyncio.create_task(sdk_query.stream_input(prompt_stream()))
        try:
            await asyncio.wait_for(prompt_exhausted.wait(), timeout=2)
            # Exhausting a finite prompt must not close the control channel
            # while a tool or permission response could still be needed.
            await asyncio.sleep(0.05)
            assert transport.writes and not transport.input_ended
            assert not driver.done()

            # Feed the wire-level result through the SDK reader instead of
            # setting a private event that changes between SDK releases.
            result = {"type": "result", "subtype": "success", "is_error": False}
            await transport.messages.put(result)
            received = sdk_query.receive_messages()
            assert await asyncio.wait_for(received.__anext__(), timeout=2) == result
            await asyncio.wait_for(driver, timeout=2)
            assert transport.input_ended
        finally:
            if not driver.done():
                driver.cancel()
                await asyncio.wait({driver}, timeout=1)
            await sdk_query.close()

    asyncio.run(probe())
