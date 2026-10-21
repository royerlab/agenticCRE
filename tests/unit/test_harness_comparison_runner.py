"""No-provider tests for isolated benchmark options and durable failure artifacts."""
import asyncio
import importlib.util
import json
import signal
import subprocess
import time
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


SCRIPT = Path(__file__).resolve().parents[2] / "scripts/harness-comparison/run_task.py"
SPEC = importlib.util.spec_from_file_location("harness_comparison_runner", SCRIPT)
runner = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = runner
SPEC.loader.exec_module(runner)


class Result:
    def __init__(self):
        self.status = "pending"
        self.success = False
        self.tool_calls = []
        self.metadata = {}

    def to_dict(self):
        return vars(self).copy()


class FakeAgent:
    mode = "negative_conclusion"
    constructions = []

    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self._result = Result()
        self.final_text = ""
        self._stderr_lines = []
        type(self).constructions.append(kwargs)

    def _build_options(self, goal=""):
        type(self).observed_timeout_env = __import__("os").environ.get("CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT")
        type(self).observed_max_mcp_output_tokens = __import__("os").environ.get("MAX_MCP_OUTPUT_TOKENS")
        options = SimpleNamespace(
            cwd=None, setting_sources=None, max_budget_usd=None,
            tools=["ToolSearch"], allowed_tools=["ToolSearch", "mcp__prediction__*"],
            disallowed_tools=[], agents={} if not self.kwargs["use_harness"] else {
                "biologist": SimpleNamespace(model=self.kwargs["model"], tools=["mcp__discovery__*"],
                                              description="role", prompt="Biology prompt")},
            model=self.kwargs["model"], system_prompt="the effective prompt", cli_path=None,
            max_turns=self.kwargs["max_turns"], mcp_servers={"prediction": {
                "env": {"AUTH_TOKEN": "SECRET_DO_NOT_LOG"}}},
            env={"ANTHROPIC_API_KEY": "SECRET_DO_NOT_LOG"},
        )
        type(self).last_options = options
        return options

    def _ingest_message(self, message):
        self._result.tool_calls.append({"tool_use_id": "call1", "tool_name": "predict",
                                        "tool_input": {"sequence": "ACGT"}})
        self.final_text = "Observed evidence, provisional conclusion."

    async def run_once(self, prompt):
        self._build_options(prompt)
        self._ingest_message({"content": "partial message"})
        if self.mode == "exception":
            raise RuntimeError("SDK transport stopped")
        if self.mode == "timeout":
            await asyncio.sleep(5)
        if self.mode == "cancelled":
            raise asyncio.CancelledError()
        self._result.metadata["sdk_result"] = {"is_error": self.mode == "sdk_error"}
        self._result.status = "failed"  # A scientific limitation is not a process crash.
        self.final_text = "No design can be supported by the available model."
        return self._result


@pytest.fixture
def args(tmp_path, monkeypatch):
    tasks = tmp_path / "tasks.jsonl"
    tasks.write_text('# frozen\n' + json.dumps({"id": "P1", "organism": "zebrafish",
                                               "prompt": "  Exact prompt\nwith Unicode β.  "}) + "\n")
    monkeypatch.setattr(runner, "provenance", lambda root, path: {"tasks_sha256": runner.sha256(path.read_bytes())})
    monkeypatch.setattr(FakeAgent, "mode", "negative_conclusion")
    monkeypatch.setattr(FakeAgent, "constructions", [])
    return runner.parse_args(["--task-id", "P1", "--tasks", str(tasks), "--out", str(tmp_path / "study")])


def test_negative_scientific_result_is_completed_process_with_verbatim_prompt(args):
    meta = asyncio.run(runner.run_attempt(args, agent_base=FakeAgent))
    directory = Path(meta["run_dir"])
    assert meta["status"] == "completed"
    assert meta["task_status"] == "failed"
    assert meta["task_success"] is False
    assert meta["biological_status"] == "pending_review"
    original = "  Exact prompt\nwith Unicode β.  "
    assert (directory / "task_prompt.txt").read_text() == original
    assert (directory / "prompt.txt").read_text() == original + runner.COMMON_CONTRACT
    assert json.loads((directory / "design_result.json").read_text())["tool_calls"][0]["tool_use_id"] == "call1"
    assert (directory / "raw_messages.jsonl").read_text()


def test_effective_options_enforce_off_isolation_and_never_log_credentials(args):
    meta = asyncio.run(runner.run_attempt(args, agent_base=FakeAgent))
    directory = Path(meta["run_dir"])
    options_text = (directory / "effective_options.json").read_text()
    options = json.loads(options_text)
    assert "SECRET_DO_NOT_LOG" not in options_text
    assert options["setting_sources"] == []
    assert options["roles"] == {}
    assert options["builtin_tools"] == ["ToolSearch"]
    assert options["max_budget_usd"] == 35
    assert options["permission_mode"] == "default"
    assert options["selected_environment"]["CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT"] == "14400000"
    assert options["selected_environment"]["MCP_TOOL_TIMEOUT"] == "14400000"
    assert FakeAgent.constructions[0]  # SDK construction completed with enforced timeout overlay.
    assert set(runner.BLOCKED_BUILTINS).issubset(options["disallowed_tools"])
    assert {"Task", "Agent", "AskUserQuestion", "mcp__synthesis__*"}.issubset(options["disallowed_tools"])
    assert Path(options["cwd"]).exists() and Path(options["cwd"]).is_relative_to(directory)
    assert not FakeAgent.constructions[0]["use_harness"]


@pytest.mark.parametrize("mode,status,error_type", [
    ("exception", "failed", "RuntimeError"),
    ("timeout", "time_limit", "timeout"),
    ("cancelled", "failed", "interrupted"),
    ("sdk_error", "failed", "sdk_terminal_error"),
])
def test_all_terminal_paths_preserve_partial_artifacts(args, monkeypatch, mode, status, error_type):
    monkeypatch.setattr(FakeAgent, "mode", mode)
    args.timeout_seconds = 0.02
    meta = asyncio.run(runner.run_attempt(args, agent_base=FakeAgent))
    directory = Path(meta["run_dir"])
    assert meta["status"] == status
    assert meta["error_type"] == error_type
    if error_type == "interrupted":
        assert meta["partial"] is True
        assert meta["cost_status"] == "unknown"
        assert meta["total_cost_usd"] is None
    assert json.loads((directory / "raw_tool_calls.json").read_text())[0]["tool_use_id"] == "call1"
    assert (directory / "final_text.txt").read_text()
    assert (directory / "design_result.json").exists()
    assert json.loads((directory / "run_meta.json").read_text())["status"] == status


def test_attempt_cannot_be_overwritten(args):
    meta = asyncio.run(runner.run_attempt(args, agent_base=FakeAgent))
    before = (Path(meta["run_dir"]) / "run_meta.json").read_bytes()
    with pytest.raises(FileExistsError):
        asyncio.run(runner.run_attempt(args, agent_base=FakeAgent))
    assert (Path(meta["run_dir"]) / "run_meta.json").read_bytes() == before


def test_dry_run_does_not_consume_live_attempt_or_invoke_agent(args, monkeypatch):
    async def forbidden(*_):
        raise AssertionError("Dry run must not call run_once")
    monkeypatch.setattr(FakeAgent, "run_once", forbidden)
    args.dry_run = True
    meta = asyncio.run(runner.run_attempt(args, agent_base=FakeAgent))
    assert meta["status"] == "planned"
    assert "dry-runs" in Path(meta["run_dir"]).parts
    assert not (args.out / "P1" / "off" / "rep0").exists()
    assert (Path(meta["run_dir"]) / "effective_options.json").exists()


def test_on_arm_passes_toggle_and_records_roles(args):
    args.arm = "on"
    meta = asyncio.run(runner.run_attempt(args, agent_base=FakeAgent))
    options = json.loads((Path(meta["run_dir"]) / "effective_options.json").read_text())
    assert FakeAgent.constructions[0]["use_harness"] is True
    assert options["roles"]["biologist"]["prompt_sha256"] == runner.sha256("Biology prompt")


def test_isolation_fails_closed_on_old_sdk(tmp_path):
    with pytest.raises(RuntimeError, match="required isolation/budget option"):
        runner.configure_options(SimpleNamespace(cwd=None), clean_cwd=tmp_path, arm="off", budget=35)


def test_proxy_environment_is_scrubbed_without_logging_values():
    environ = {"ANTHROPIC_BASE_URL": "https://secret-proxy", "ANTHROPIC_MODEL": "gpt-5", "PATH": "/bin"}
    removed = runner.scrub_proxy_env(environ)
    assert environ == {"PATH": "/bin"}
    assert set(removed) == {"ANTHROPIC_BASE_URL", "ANTHROPIC_MODEL"}


def test_duplicate_task_ids_are_rejected(tmp_path):
    path = tmp_path / "tasks.jsonl"
    path.write_text('{"id":"P1","prompt":"one"}\n{"id":"P1","prompt":"two"}\n')
    with pytest.raises(ValueError, match="exactly one"):
        runner.load_task(path, "P1")


def test_only_off_removes_impossible_delegation_instruction_and_keeps_hooks(tmp_path):
    from agenticcre.sdk.headless_guard import HEADLESS_DELEGATION_INSTRUCTION
    for arm in ("off", "on"):
        fake = FakeAgent(use_harness=arm == "on", model="pinned-model", max_turns=60)
        options = fake._build_options()
        options.system_prompt = "Biological context\n\n" + HEADLESS_DELEGATION_INSTRUCTION
        hooks = {"PreToolUse": ["safety guard"]}
        options.hooks = hooks
        record = runner.configure_options(options, clean_cwd=tmp_path, arm=arm, budget=35)
        assert (HEADLESS_DELEGATION_INSTRUCTION in options.system_prompt) == (arm == "on")
        assert record["off_delegation_instruction_removed"] == (arm == "off")
        assert options.hooks is hooks
        assert "Biological context" in options.system_prompt


def test_claude_mcp_idle_timeout_reaches_sdk_and_mcp_environment(args, monkeypatch):
    import os
    monkeypatch.delenv("CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT", raising=False)
    meta = asyncio.run(runner.run_attempt(args, agent_base=FakeAgent))
    directory = Path(meta["run_dir"])
    options = json.loads((directory / "effective_options.json").read_text())
    assert options["selected_environment"]["CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT"] == "14400000"
    assert options["selected_environment"]["MCP_TOOL_TIMEOUT"] == "14400000"
    assert options["selected_environment"]["MAX_MCP_OUTPUT_TOKENS"] == "100000"
    assert options["selected_environment"]["AGENTICCRE_MCP_MAX_RESULT_SIZE_CHARS"] == "200000"
    assert options["declared_mcp_tool_metadata"] == {"anthropic/maxResultSizeChars": 200000}
    assert json.loads((directory / "run_meta.json").read_text())["selected_environment"]["MAX_MCP_OUTPUT_TOKENS"] == "100000"
    assert json.loads((directory / "run_meta.json").read_text())["selected_environment"]["AGENTICCRE_MCP_MAX_RESULT_SIZE_CHARS"] == "200000"
    # FakeAgent observes the process environment at the point where the real
    # AgenticCREAgent would construct stdio MCP configs.
    assert FakeAgent.observed_timeout_env == "14400000"
    assert FakeAgent.last_options.env["CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT"] == "14400000"
    assert FakeAgent.last_options.env["MCP_TOOL_TIMEOUT"] == "14400000"
    assert FakeAgent.last_options.env["MAX_MCP_OUTPUT_TOKENS"] == "100000"


def test_custom_output_token_cap_reaches_runner_sdk_and_record(args):
    args.max_mcp_output_tokens = 123456
    meta = asyncio.run(runner.run_attempt(args, agent_base=FakeAgent))
    directory = Path(meta["run_dir"])
    effective = json.loads((directory / "effective_options.json").read_text())
    final_meta = json.loads((directory / "run_meta.json").read_text())
    assert effective["selected_environment"]["MAX_MCP_OUTPUT_TOKENS"] == "123456"
    assert final_meta["selected_environment"]["MAX_MCP_OUTPUT_TOKENS"] == "123456"
    assert final_meta["selected_environment"]["AGENTICCRE_MCP_MAX_RESULT_SIZE_CHARS"] == "200000"
    assert __import__("os").environ["MAX_MCP_OUTPUT_TOKENS"] == "123456"
    sdk_options = SimpleNamespace(
        cwd=None, setting_sources=None, max_budget_usd=None, tools=["ToolSearch"],
        allowed_tools=["ToolSearch"], disallowed_tools=[], agents={}, model="pinned-model",
        system_prompt="prompt", cli_path=None, max_turns=60, mcp_servers={}, env={},
    )
    runner.configure_options(sdk_options, clean_cwd=directory / "sdk_cwd", arm="off",
                             budget=35, max_mcp_output_tokens=123456, mcp_max_result_size_chars=200000)
    assert sdk_options.env["MAX_MCP_OUTPUT_TOKENS"] == "123456"
    assert sdk_options.env["AGENTICCRE_MCP_MAX_RESULT_SIZE_CHARS"] == "200000"


def test_external_finalizer_preserves_partial_artifacts_and_never_rewrites_completion(tmp_path):
    spec = importlib.util.spec_from_file_location(
        "harness_comparison_finalizer", SCRIPT.with_name("finalize_attempt.py"))
    finalizer = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = finalizer
    spec.loader.exec_module(finalizer)
    directory = tmp_path / "attempt0001"
    directory.mkdir()
    (directory / "run_meta.json").write_text(json.dumps({"status": "running", "run_dir": str(directory)}))
    (directory / "raw_tool_calls.json").write_text(json.dumps([{"tool_use_id": "live-call"}]))
    (directory / "final_text.txt").write_text("last streamed text")
    result = finalizer.finalize(directory, "scheduler warning")
    saved = json.loads((directory / "design_result.json").read_text())
    assert result["partial"] is True and result["cost_status"] == "unknown"
    assert saved["tool_calls"] == [{"tool_use_id": "live-call"}]
    assert saved["metadata"]["total_cost_usd"] is None
    assert (directory / "final_text.txt").read_text() == "last streamed text"
    completed = directory / "run_meta.json"
    completed.write_text(json.dumps({"status": "completed", "finished_at": "now", "sentinel": "preserve"}))
    assert finalizer.finalize(directory, "late scheduler warning")["sentinel"] == "preserve"
    assert json.loads(completed.read_text())["status"] == "completed"
    completed.write_text(json.dumps({"status": "failed", "error_type": "sdk_terminal_error",
                                    "finished_at": "now", "total_cost_usd": 3.5,
                                    "sdk_result": {"is_error": True}}))
    preserved = finalizer.finalize(directory, "late warning")
    assert preserved["error_type"] == "sdk_terminal_error" and preserved["total_cost_usd"] == 3.5


def test_sigterm_subprocess_flushes_partial_artifacts(tmp_path):
    tasks = tmp_path / "tasks.jsonl"
    tasks.write_text(json.dumps({"id": "P1", "prompt": "signal test"}) + "\n")
    script = r'''
import asyncio, importlib.util, sys
from pathlib import Path
from types import SimpleNamespace
script, tasks, out = map(Path, sys.argv[1:])
sys.path.insert(0, str(script.parents[2] / "src"))
spec = importlib.util.spec_from_file_location("runner_subprocess", script)
runner = importlib.util.module_from_spec(spec); sys.modules[spec.name] = runner; spec.loader.exec_module(runner)
runner.provenance = lambda root, path: {"tasks_sha256": runner.sha256(path.read_bytes())}
class Result:
    status = "pending"; success = False; tool_calls = []; metadata = {}
    def to_dict(self): return {"status": self.status, "success": self.success, "tool_calls": list(self.tool_calls), "metadata": dict(self.metadata)}
class Agent:
    def __init__(self, **kwargs): self._result=Result(); self.final_text=""; self._stderr_lines=[]
    def _build_options(self, goal=""):
        return SimpleNamespace(cwd=None, setting_sources=None, max_budget_usd=None, tools=["ToolSearch"], allowed_tools=["ToolSearch"], disallowed_tools=[], agents={}, model="claude-opus-4-8", system_prompt="prompt", cli_path=None, max_turns=60, mcp_servers={}, env={}, permission_mode="default", effort="xhigh", thinking={"type":"adaptive"}, continue_conversation=False, resume=None, add_dirs=[], plugins=[])
    def _ingest_message(self, message):
        self._result.tool_calls.append({"tool_use_id":"sigterm-call","tool_name":"predict","tool_input":{}}); self.final_text="last text before TERM"
    async def run_once(self, prompt):
        self._build_options(prompt); self._ingest_message({"partial":True})
        print("READY", flush=True)
        await asyncio.sleep(60)
args=runner.parse_args(["--task-id","P1","--tasks",str(tasks),"--out",str(out)])
asyncio.run(runner._main_async(args, agent_base=Agent))
'''
    proc = subprocess.Popen([sys.executable, "-c", script, str(SCRIPT), str(tasks), str(tmp_path / "study")],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        import select
        ready_marker = False
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            ready, _, _ = select.select([proc.stdout], [], [], max(0, deadline - time.monotonic()))
            if not ready:
                break
            line = proc.stdout.readline()
            if "READY" in line:
                ready_marker = True
                break
        assert ready_marker
        proc.send_signal(signal.SIGTERM)
        stdout, stderr = proc.communicate(timeout=10)
        assert proc.returncode == 0, stderr
        run_dirs = list((tmp_path / "study" / "P1" / "off" / "rep0").glob("attempt*"))
        assert len(run_dirs) == 1
        directory = run_dirs[0]
        meta = json.loads((directory / "run_meta.json").read_text())
        assert meta["status"] == "failed" and meta["partial"] is True
        assert meta["cost_status"] == "unknown" and meta["total_cost_usd"] is None
        assert json.loads((directory / "raw_tool_calls.json").read_text())[0]["tool_use_id"] == "sigterm-call"
        assert (directory / "final_text.txt").read_text() == "last text before TERM"
    finally:
        if proc.poll() is None:
            proc.kill(); proc.wait(timeout=5)
