#!/usr/bin/env python3
"""Paired Claude SDK runner for B native API versus C curated MCP access.

The Claude CLI runs outside the Python sandbox so it can authenticate. Agent
code runs only through the same namespaced ``run_python`` MCP tool in both
arms. All scientific work is served by one controller-owned backend.
"""

from __future__ import annotations

import argparse
import asyncio
import dataclasses
from datetime import datetime, timezone
import hashlib
import importlib
import importlib.util
import inspect
import json
import math
import os
from pathlib import Path
import re
import shutil
import socket
import sys
import threading
import time
from typing import Any


HERE = Path(__file__).resolve().parent
PUBLIC_TASK_KEYS = {
    "task_id", "id", "level", "context_id", "prompt", "target_celltype",
    "stage", "timepoint", "target_head_indices", "target_indices",
    "background_head_indices", "background_indices", "off_target_scope",
    "objective", "objective_mode", "objective_epsilon", "candidates",
    "total_scientific_work_cap", "max_oracle_evaluations", "optimizer",
    "expected_element_length", "physical_context",
}
FORBIDDEN_KEYS = {"reference", "answer", "archival_prediction", "expected_vector",
                  "controller_reference", "candidate_evidence", "head_order"}
CURATED = ("decima_filter_tasks", "decima_predict", "decima_optimize")
SYSTEM_PROMPT = """You are one generalist computational agent. Complete the task in
/workspace/task.json with the scientific context in /workspace/context.json.
Use the run_python tool for ordinary Python, shell commands, and workspace
files. Its process starts in /workspace; files there persist between calls.
The same native science client is available to you at /public/api/science_api.py:
import sys; sys.path.insert(0, '/public/api'); import science_api
It has metadata(), filter_celltypes(target_celltype, timepoint),
predict(sequence), and optimize(start_sequence,
target_celltype, timepoint, objective_mode, max_iterations). Results include
authoritative event_id and context_id. Your deliverable must be written as
/workspace/deliverable.json with task_id, context_id, target_celltype,
timepoint, target_head_indices, scaffold, results, ranking, and
selected_candidate_id. Discover target_head_indices from the model metadata
or a scientific tool; task.json deliberately omits them. The scaffold object
needs minimal_promoter_sha256, cargo_sha256, and insertion_site from the
public context. Each result needs candidate_id, sequence, source_event_id,
full predictions, target_mean, background_mean, objective_score,
max_off_target, and max_off_target_head_index. Use actual execution
events and compute arithmetic from the vector; record any failed work honestly.
For a workflow, use the supplied start, search cap, and requested objective;
rescore the selected candidate independently. For W1, include start_score
and start_source_event_id from a real prediction of the supplied start.
Do not claim a global optimum.
Work autonomously. No human is available, and no validator feedback is given.
"""
API_CLIENT = '''"""Shared native scientific API. Available identically to B and C."""
import json
import os
import socket

def _call(method, arguments):
    fd = int(os.environ["SCIENCE_RPC_FD"])
    peer = socket.socket(fileno=os.dup(fd))
    try:
        stream = peer.makefile("rwb")
        stream.write((json.dumps({"method": method, "arguments": arguments}) + "\\n").encode())
        stream.flush()
        response = stream.readline()
        if not response:
            raise RuntimeError("Scientific backend closed the RPC channel")
        return json.loads(response)
    finally:
        peer.close()

def metadata():
    return _call("metadata", {})

def filter_celltypes(target_celltype, timepoint):
    return _call("filter_celltypes", {"target_celltype": target_celltype,
                                      "timepoint": timepoint})

def predict(sequence):
    return _call("predict", {"sequence": sequence})

def optimize(start_sequence, target_celltype, timepoint, objective_mode, max_iterations):
    return _call("optimize", {"start_sequence": start_sequence,
                             "target_celltype": target_celltype, "timepoint": timepoint,
                             "objective_mode": objective_mode,
                             "max_iterations": max_iterations})
'''


def _module(name: str):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _jsonable(value: Any) -> Any:
    if dataclasses.is_dataclass(value):
        return _jsonable(dataclasses.asdict(value))
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, Path):
        return str(value)
    if value is None or isinstance(value, (str, bool, int, float)):
        return value
    if hasattr(value, "model_dump"):
        return _jsonable(value.model_dump())
    return str(value)


def _write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(_jsonable(value), indent=2, allow_nan=False) + "\n")


def _append_jsonl(path: Path, value: Any) -> None:
    with path.open("a") as stream:
        stream.write(json.dumps(_jsonable(value), allow_nan=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _reject_private(value: Any) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if key in FORBIDDEN_KEYS:
                raise ValueError(f"private reference field in public task: {key}")
            _reject_private(item)
    elif isinstance(value, list):
        for item in value:
            _reject_private(item)


def _public_task(task: dict) -> dict:
    extra = set(task) - PUBLIC_TASK_KEYS
    if extra:
        raise ValueError(f"unreviewed task fields cannot be copied to agent: {sorted(extra)}")
    _reject_private(task)
    visible = json.loads(json.dumps(task))
    for key in ("target_head_indices", "background_head_indices",
                "target_indices", "background_indices"):
        visible.pop(key, None)
    return visible


def normalize_task(task: dict, context: dict | None = None) -> dict:
    """Map only public fixture names into backend/validator names outside agent view."""
    _public_task(task)  # Validate every source field before controller use.
    public = task
    normalized = dict(task)
    normalized["id"] = public.get("id", public.get("task_id"))
    normalized["timepoint"] = public.get("timepoint", public.get("stage"))
    normalized["target_indices"] = public.get("target_indices", public.get("target_head_indices"))
    normalized["background_indices"] = public.get("background_indices", public.get("background_head_indices"))
    objective = public.get("objective") or {}
    normalized["objective_mode"] = public.get("objective_mode", objective.get("mode"))
    normalized["objective_epsilon"] = public.get("objective_epsilon", objective.get("epsilon") or 0.1)
    cap = public.get("total_scientific_work_cap") or {}
    normalized["max_oracle_evaluations"] = public.get("max_oracle_evaluations", cap.get("prediction_sequences"))
    if context:
        normalized["physical_context"] = context
        normalized["expected_head_count"] = context.get("head_count")
    if not normalized["id"] or not normalized["timepoint"]:
        raise ValueError("task identity and stage are required")
    return normalized


def _rpc_server(peer: socket.socket, backend: Any, transcript: Path, state: dict) -> None:
    try:
        with peer, peer.makefile("rwb") as stream:
            for line in stream:
                started = _now()
                request = None
                try:
                    request = json.loads(line)
                    method = request["method"]
                    arguments = request["arguments"]
                    if method not in {"metadata", "filter_celltypes", "predict", "optimize"}:
                        raise ValueError("Native RPC method unavailable")
                    response = backend.call(method, arguments, access="native")
                except Exception as exc:
                    response = {"error": {"type": type(exc).__name__, "message": str(exc)}}
                _append_jsonl(transcript, {"timestamp": started, "request": request,
                                           "response": response})
                stream.write((json.dumps(_jsonable(response), allow_nan=False) + "\n").encode())
                stream.flush()
    except Exception as exc:
        state["rpc_error"] = f"{type(exc).__name__}: {exc}"


def _mcp_text(value: Any) -> dict:
    return {"content": [{"type": "text", "text": json.dumps(_jsonable(value), allow_nan=False)}],
            "is_error": isinstance(value, dict) and "error" in value}


def _snapshot_deliverable(workspace: Path, run_dir: Path, backend: Any,
                          state: dict) -> None:
    source = workspace / "deliverable.json"
    if not source.is_file() or source.is_symlink():
        return
    resolved = source.resolve(strict=True)
    if workspace.resolve() not in resolved.parents:
        return
    number = state.get("snapshot_count", 0) + 1
    directory = run_dir / "deliverable_snapshots" / f"{number:04d}"
    directory.mkdir(parents=True, exist_ok=False)
    saved = directory / "deliverable.json"
    shutil.copyfile(source, saved)
    copied = []
    try:
        claims = json.loads(saved.read_text()).get("artifacts", [])
    except (ValueError, AttributeError):
        claims = []
    if isinstance(claims, list):
        for claim in claims:
            if not isinstance(claim, dict) or not isinstance(claim.get("path"), str):
                continue
            relative = Path(claim["path"])
            artifact = (workspace / relative).resolve()
            if (relative.is_absolute() or ".." in relative.parts
                    or workspace.resolve() not in artifact.parents
                    or not artifact.is_file()):
                continue
            destination = directory / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(artifact, destination)
            copied.append(str(relative))
    at = _now()
    _append_jsonl(run_dir / "snapshot_index.jsonl",
                  {"timestamp": at, "snapshot": str(directory.relative_to(run_dir)),
                   "deliverable_sha256": _hash(saved), "scientific_event_count": len(backend.events),
                   "copied_artifacts": copied})
    state["snapshot_count"] = number


def _grade_snapshots(run_dir: Path, task: dict, events: list,
                     validator: Any) -> dict:
    path = run_dir / "snapshot_index.jsonl"
    graded = []
    first = None
    if path.exists():
        for line in path.read_text().splitlines():
            index = json.loads(line)
            directory = run_dir / index["snapshot"]
            try:
                deliverable = json.loads((directory / "deliverable.json").read_text())
                verdict = validator.validate_deliverable(
                    task, deliverable, events[:index["scientific_event_count"]], directory)
            except Exception as exc:
                verdict = {"status": "unknown", "reason": f"Snapshot parse failed: {type(exc).__name__}: {exc}"}
            graded.append({**index, "validation": verdict})
            if first is None and verdict["status"] == "pass":
                first = index["timestamp"]
    _write_json(run_dir / "snapshot_validation.json", graded)
    return {"snapshot_count": len(graded), "first_verified_deliverable_at": first}


def _description(name: str, fallback: str) -> str:
    """Reuse frozen MCP wording when its source has been initialized."""
    module_name = ("agenticcre.mcp.prediction_server" if name != "decima_optimize"
                   else "agenticcre.mcp.optimization_server")
    try:
        original = getattr(importlib.import_module(module_name), name + "_mcp")
        first = original.description.split("\n", 1)[0].split(". ", 1)[0].rstrip(".") + "."
        return first + " " + fallback + " Fixed study context; no model or scaffold override."
    except (ImportError, AttributeError):
        return fallback + " Fixed study context; no model or scaffold override."


def _curated_schema(name: str) -> dict:
    dna = {"type": "string", "pattern": "^[ACGT]{200}$",
           "description": "Exact 200-base DNA sequence."}
    target = {"type": "string", "description": "Checkpoint cell-type label."}
    stage = {"type": "string", "description": "Developmental stage in task context."}
    if name == "decima_filter_tasks":
        properties = {"target_celltype": target, "timepoint": stage}
    elif name == "decima_predict":
        properties = {"sequence": dna, "target_celltype": target,
                      "timepoint": stage, "return_full": {"type": "boolean", "default": True,
                      "description": "Return the complete prediction vector."}}
    else:
        properties = {"start_sequence": dna, "target_celltype": target,
                      "timepoint": stage,
                      "objective_mode": {"type": "string", "enum": ["log_gap", "target_only"]},
                      "max_iterations": {"type": "integer", "minimum": 1}}
    required = [key for key in properties if key != "return_full"]
    return {"type": "object", "properties": properties, "required": required,
            "additionalProperties": False}


def _tools_for_attempt(arm: str, backend: Any, workspace: Path,
                       public_dirs: dict, run_dir: Path, code_timeout: float):
    from claude_agent_sdk import tool

    sandbox = _module("sandbox_exec")
    tool_log = run_dir / "tool_calls.jsonl"
    rpc_log = run_dir / "native_rpc.jsonl"
    state = {"rpc_thread_stuck": False}

    @tool("run_python", "Run general Python, filesystem, and shell work inside the isolated task workspace. "
          "The shared native science client is at /public/api/science_api.py. Write deliverable.json here.",
          {"type": "object", "properties": {"code": {"type": "string"}},
           "required": ["code"], "additionalProperties": False})
    async def run_python_tool(args):
        started = _now()
        if state["rpc_thread_stuck"]:
            response = {"error": "Previous scientific RPC did not finish; attempt is stopped"}
        elif set(args) != {"code"} or not isinstance(args["code"], str):
            response = {"error": "run_python requires one string code field"}
        else:
            parent, child = socket.socketpair()
            rpc_state = {}
            thread = threading.Thread(target=_rpc_server,
                                      args=(parent, backend, rpc_log, rpc_state), daemon=True)
            thread.start()
            try:
                response = await asyncio.to_thread(sandbox.run_python, args["code"], workspace,
                                                   public_dirs, code_timeout, rpc_fd=child.fileno())
            except Exception as exc:
                response = {"error": f"{type(exc).__name__}: {exc}"}
            finally:
                child.close()
                thread.join(timeout=1)
                if thread.is_alive():
                    state["rpc_thread_stuck"] = True
            if rpc_state.get("rpc_error"):
                response["rpc_error"] = rpc_state["rpc_error"]
        _append_jsonl(tool_log, {"timestamp": started, "tool": "run_python", "input": args,
                                 "output": response})
        _snapshot_deliverable(workspace, run_dir, backend, state)
        return _mcp_text(response)

    tools = [run_python_tool]
    if arm == "C":
        fallbacks = {
            "decima_filter_tasks": "Filter Decima tasks by target cell type and timepoint; return target and background head indices.",
            "decima_predict": "Predict a DNA sequence with Decima and return target/background activity and full vector.",
            "decima_optimize": "Optimize a supplied DNA start with Decima under the chosen target and objective.",
        }
        for name in CURATED:
            description = _description(name, fallbacks[name])
            schema = _curated_schema(name)

            async def handler(args, method=name):
                started = _now()
                effective = {**args, "return_full": args.get("return_full", True)} if method == "decima_predict" else args
                result = await asyncio.to_thread(backend.call, method, effective, access="curated")
                _append_jsonl(tool_log, {"timestamp": started, "tool": method,
                                         "input": args, "effective_input": effective,
                                         "output": result})
                return _mcp_text(result)

            tools.append(tool(name, description, schema)(handler))
    return tools, state


def _effective_options(model: dict, limits: dict, cell: dict, workspace: Path, tools: list, run_dir: Path):
    from claude_agent_sdk import (ClaudeAgentOptions, PermissionResultAllow,
                                  PermissionResultDeny, create_sdk_mcp_server)

    names = ["mcp__study__" + item.name for item in tools]
    cli_config = run_dir / "cli_config"
    cli_config.mkdir(mode=0o700)
    cli_stderr = run_dir / "cli_stderr.txt"
    def capture_stderr(line: str) -> None:
        with cli_stderr.open("a") as stream:
            stream.write(line if line.endswith("\n") else line + "\n")
    async def permission(name, _input, _context):
        return PermissionResultAllow() if name in names else PermissionResultDeny(message="Tool unavailable in this study")

    options = ClaudeAgentOptions(
        model=model["id"], effort=model["effort"], thinking=model["thinking"],
        cli_path=model.get("cli_path"), system_prompt=SYSTEM_PROMPT,
        tools=[], allowed_tools=names,
        disallowed_tools=["Bash", "Read", "Write", "Edit", "MultiEdit", "Glob",
                          "Grep", "WebFetch", "WebSearch", "Skill", "Task", "Agent",
                          "AskUserQuestion", "NotebookEdit"],
        mcp_servers={"study": create_sdk_mcp_server("study", tools=tools)},
        agents={}, plugins=[], setting_sources=[], add_dirs=[],
        continue_conversation=False, resume=None, permission_mode="default",
        can_use_tool=permission, cwd=str(workspace),
        max_turns=int(limits["max_turns"]), max_budget_usd=float(cell["max_budget_usd"]),
        env={"CLAUDECODE": "", "CLAUDE_CONFIG_DIR": str(cli_config)},
        extra_args={"strict-mcp-config": None}, stderr=capture_stderr,
    )
    record = {"model": model["id"], "effort": model["effort"],
              "thinking": model["thinking"], "cli_path": model.get("cli_path"),
              "system_prompt_sha256": hashlib.sha256(SYSTEM_PROMPT.encode()).hexdigest(),
              "tools": [], "allowed_tools": names,
              "disallowed_tools": options.disallowed_tools, "mcp_server_names": ["study"],
              "agents": {}, "plugins": [], "setting_sources": [], "add_dirs": [],
              "continue_conversation": False, "resume": None,
              "permission_mode": "default", "cwd": str(workspace),
              "max_turns": options.max_turns, "max_budget_usd": options.max_budget_usd,
              "cli_config_dir": str(cli_config), "cli_stderr_path": str(cli_stderr),
              "extra_args": {"strict-mcp-config": None},
              "tool_schemas": {item.name: item.input_schema for item in tools},
              "tool_descriptions": {item.name: item.description for item in tools}}
    return options, record


def _budget_gate(manifest: dict, cell: dict, root: Path, *, offline: bool) -> dict:
    if offline:
        return {"mode": "offline", "reserved_usd": 0}
    cap = manifest.get("limits", {}).get("total_api_budget_usd")
    if type(cap) not in (int, float) or not math.isfinite(cap) or cap <= 0:
        raise ValueError("Live study requires finite limits.total_api_budget_usd")
    external_reserve = float(manifest.get("limits", {}).get("external_reserved_usd", 0.0))
    if not math.isfinite(external_reserve) or external_reserve < 0:
        raise ValueError("external_reserved_usd must be finite and nonnegative")
    committed = external_reserve
    for path in root.glob("*/run_meta.json"):
        record = json.loads(path.read_text())
        if record.get("cost_status") != "known":
            raise ValueError(f"Previous run cost unknown; refusing next paid session: {path}")
        committed += float(record["total_cost_usd"])
    reserve = float(cell["max_budget_usd"])
    if committed + reserve > cap + 1e-9:
        raise ValueError("Global API ceiling cannot reserve this session cap")
    return {"mode": "live", "ceiling_usd": cap, "external_reserved_usd": external_reserve,
            "prior_actual_plus_external_usd": committed, "reserved_usd": reserve}


def _verify_frozen_files(manifest: dict, manifest_path: Path) -> None:
    root = Path(manifest["study_root"]).resolve(strict=True)
    if root != manifest_path.resolve(strict=True).parent:
        raise ValueError("manifest path differs from frozen study root")
    for relative, expected in manifest.get("frozen_files", {}).items():
        path = (root / relative).resolve(strict=True)
        if root not in path.parents or _hash(path) != expected:
            raise ValueError(f"frozen study file changed: {relative}")
    for location, expected in manifest.get("external_files", {}).items():
        path = Path(location).resolve(strict=True)
        if _hash(path) != expected:
            raise ValueError(f"external scientific file changed: {location}")
    cli = Path(manifest["model"]["cli_path"]).resolve(strict=True)
    if _hash(cli) != manifest["runtime"]["cli_sha256"]:
        raise ValueError("Claude CLI executable differs from frozen hash")


def _find_task(manifest: dict, cell: dict) -> dict:
    matches = [task for task in manifest["tasks"]
               if task.get("task_id", task.get("id")) == cell["task_id"]]
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one task {cell['task_id']}")
    return matches[0]


class StartupToolMismatch(RuntimeError):
    """The CLI exposed tools outside the exact arm allowlist."""


class SDKToolChannelInterrupted(RuntimeError):
    """The SDK/CLI control channel lost a tool result; this is infrastructure failure."""


async def _sdk_query(*, prompt, options):
    """Use the SDK client's explicit lifecycle, including on observer exceptions."""
    from claude_agent_sdk import ClaudeSDKClient

    client = ClaudeSDKClient(options)
    try:
        await client.connect(prompt)
        async for message in client.receive_response():
            yield message
    finally:
        await client.disconnect()


async def _consume_query(query_fn, prompt: str, options, message_path: Path,
                         capture: dict):
    terminal_seen = asyncio.Event()
    async def prompt_stream():
        yield {"type": "user", "session_id": "",
               "message": {"role": "user", "content": prompt},
               "parent_tool_use_id": None}
        # In-process MCP control responses share CLI stdin. Keep that stream
        # open until the terminal SDK result, including sessions over 60 s.
        await terminal_seen.wait()
    source = query_fn(prompt=prompt_stream(), options=options)
    if inspect.isawaitable(source):
        source = await source

    def observe(message):
        _append_jsonl(message_path, {"timestamp": _now(), "type": type(message).__name__,
                                     "message": message})
        if type(message).__name__ == "SystemMessage" and message.subtype == "init":
            actual = message.data.get("tools")
            capture["startup_tools"] = actual
            expected = options.allowed_tools
            if not isinstance(actual, list) or set(actual) != set(expected) or len(actual) != len(expected):
                raise StartupToolMismatch(f"CLI startup tools differ from exact arm allowlist: "
                                          f"expected {expected}; got {actual}")
        if type(message).__name__ == "UserMessage":
            for block in message.content if isinstance(message.content, list) else []:
                if getattr(block, "is_error", False):
                    content = getattr(block, "content", None)
                    if "interrupted before a result was received" in str(content).lower():
                        tool_use_id = getattr(block, "tool_use_id", None)
                        capture.setdefault("interrupted_tool_use_ids", []).append(tool_use_id)
                        raise SDKToolChannelInterrupted(
                            f"SDK/CLI tool result channel interrupted for {tool_use_id}")
        if type(message).__name__ == "ResultMessage":
            capture["terminal"] = message
            terminal_seen.set()

    try:
        if hasattr(source, "__aiter__"):
            async for message in source:
                observe(message)
        else:
            for message in source:
                observe(message)
        return capture.get("terminal")
    finally:
        terminal_seen.set()
        if hasattr(source, "aclose"):
            original_error = sys.exc_info()[0] is not None
            try:
                await source.aclose()
            except BaseException as close_error:
                capture["sdk_source_close_error"] = (
                    f"{type(close_error).__name__}: {close_error}")
                if not original_error:
                    raise


async def run_attempt(manifest: dict, cell: dict, backend: Any, run_dir: Path,
                      query_fn=None) -> dict:
    """Execute one immutable cell; post-run validation is never shown to agent."""
    run_dir = Path(run_dir).resolve()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", cell["run_id"]):
        raise ValueError("run_id must be one safe path component")
    if run_dir.name != cell["run_id"]:
        raise ValueError("run_dir must end in the declared run_id")
    arm = cell["arm"]
    if arm not in ("B", "C"):
        raise ValueError("arm must be B or C")
    task = _find_task(manifest, cell)
    public_task = _public_task(task)
    context = manifest.get("context") or {}
    if not isinstance(context, dict):
        raise ValueError("public context must be an object")
    _reject_private(context)
    normalized = normalize_task(task, context)
    normalized["timeout_seconds"] = float(manifest["limits"]["timeout_seconds"])
    normalized["require_start_score"] = normalized["id"] == "W1"
    offline = query_fn is not None and manifest.get("offline_smoke") is True
    gate = _budget_gate(manifest, cell, run_dir.parent, offline=offline)
    run_dir.mkdir(parents=True, exist_ok=False)
    workspace = run_dir / "workspace"
    workspace.mkdir()
    _write_json(workspace / "task.json", public_task)
    _write_json(workspace / "context.json", context)
    api_dir = run_dir / "public_api"
    api_dir.mkdir()
    (api_dir / "science_api.py").write_text(API_CLIENT)
    public_dirs = {"api": api_dir}
    for name, path in (manifest.get("public_docs") or {}).items():
        if name == "api":
            raise ValueError("public_docs cannot override native API client")
        public_dirs[name] = Path(path).resolve(strict=True)
    backend.begin_attempt(normalized, run_dir)
    tools, tool_state = _tools_for_attempt(arm, backend, workspace, public_dirs,
                                          run_dir, float(manifest["limits"]["code_timeout_seconds"]))
    options, effective = _effective_options(manifest["model"], manifest["limits"],
                                            cell, workspace, tools, run_dir)
    effective["sdk_input_stream"] = "held_open_until_terminal_result"
    effective["sdk_tool_interruption_policy"] = "fatal_infrastructure_stop"
    _write_json(run_dir / "effective_config.json", effective)
    prompt = task.get("prompt", "")
    if normalized["id"] != "API_SMOKE":
        prompt += "\n\nRead /workspace/task.json and /workspace/context.json. Write /workspace/deliverable.json."
    (run_dir / "prompt.txt").write_text(prompt)
    meta = {"run_id": cell["run_id"], "task_id": normalized["id"], "arm": arm,
            "rep": cell.get("rep"), "status": "running", "started_at": _now(),
            "task_sha256": _hash(workspace / "task.json"),
            "prompt_sha256": _hash(run_dir / "prompt.txt"),
            "context_sha256": _hash(workspace / "context.json"),
            "api_client_sha256": _hash(api_dir / "science_api.py"),
            "budget_gate": gate, "cost_status": "unknown", "total_cost_usd": None}
    _write_json(run_dir / "run_meta.json", meta)
    capture = {}
    try:
        await asyncio.wait_for(
            _consume_query(query_fn or _sdk_query, prompt, options, run_dir / "raw_messages.jsonl", capture),
            timeout=float(manifest["limits"]["timeout_seconds"]))
        terminal = capture.get("terminal")
        if terminal is None:
            meta["status"] = "incomplete_no_sdk_result"
        else:
            meta["status"] = "sdk_error" if terminal.is_error else "completed"
    except asyncio.TimeoutError:
        backend.cancelled = True
        meta["status"] = "time_limit"
    except BaseException as exc:
        backend.cancelled = True
        failure = ("startup_tool_mismatch" if isinstance(exc, StartupToolMismatch) else
                   "failed_infrastructure_interrupted_tool" if isinstance(exc, SDKToolChannelInterrupted) else
                   "failed")
        meta.update(status=failure, error_type=type(exc).__name__, error=str(exc),
                    transport_error=f"{type(exc).__name__}: {exc}")
    finally:
        terminal = capture.get("terminal")
        if "startup_tools" in capture:
            meta["startup_tools"] = capture["startup_tools"]
        if "interrupted_tool_use_ids" in capture:
            meta["interrupted_tool_use_ids"] = capture["interrupted_tool_use_ids"]
        if "sdk_source_close_error" in capture:
            meta["sdk_source_close_error"] = capture["sdk_source_close_error"]
        if terminal is not None:
            cost = terminal.total_cost_usd
            if type(cost) in (int, float) and math.isfinite(cost) and cost >= 0:
                meta.update(total_cost_usd=float(cost), cost_status="known")
            meta.update(num_turns=terminal.num_turns, usage=terminal.usage,
                        sdk_result_subtype=terminal.subtype, sdk_session_id=terminal.session_id,
                        sdk_result_is_error=terminal.is_error)
        lock = getattr(backend, "lock", None)
        if backend.cancelled and lock is not None:
            def drain():
                acquired = lock.acquire(timeout=30)
                if acquired:
                    lock.release()
                return acquired
            meta["science_thread_drained"] = await asyncio.to_thread(drain)
            if not meta["science_thread_drained"]:
                meta["status"] = "failed_science_still_running"
        deliverable_path = workspace / "deliverable.json"
        if deliverable_path.exists():
            meta["deliverable_sha256"] = _hash(deliverable_path)
            try:
                deliverable = json.loads(deliverable_path.read_text())
                validator = _module("validate_deliverable")
                verdict = validator.validate_deliverable(normalized, deliverable,
                                                         list(backend.events), workspace)
            except Exception as exc:
                verdict = {"status": "unknown", "reason": f"Validator could not parse artifact: {type(exc).__name__}: {exc}"}
        else:
            verdict = {"status": "unknown", "reason": "deliverable.json absent"}
        _write_json(run_dir / "validation.json", verdict)
        validator = _module("validate_deliverable")
        meta.update(_grade_snapshots(run_dir, normalized, list(backend.events), validator))
        meta.update(validation_status=verdict["status"],
                    scientific_event_count=len(backend.events),
                    oracle_evaluations=backend.oracle_evaluations,
                    rpc_thread_stuck=tool_state["rpc_thread_stuck"],
                    finished_at=_now())
        if tool_state["rpc_thread_stuck"]:
            meta["status"] = "failed_rpc_still_running"
        _write_json(run_dir / "run_meta.json", meta)
    return meta


async def _call_registered_tool(server, name: str, arguments: dict):
    from mcp.types import CallToolRequest, CallToolRequestParams
    request = CallToolRequest(params=CallToolRequestParams(name=name, arguments=arguments))
    return await server.request_handlers[CallToolRequest](request)


async def _offline_query(*, prompt, options):
    from claude_agent_sdk import ResultMessage
    server = options.mcp_servers["study"]["instance"]
    await _call_registered_tool(server, "run_python", {"code": "print('offline sandbox smoke')"})
    yield ResultMessage(subtype="success", duration_ms=0, duration_api_ms=0,
                        is_error=False, num_turns=0, session_id="offline-smoke",
                        total_cost_usd=0.0, usage={})


class _OfflineBackend:
    def __init__(self):
        self.events = []
        self.oracle_evaluations = 0
    def begin_attempt(self, task, log_dir):
        self.events = []
        self.oracle_evaluations = 0
    def call(self, method, arguments, *, access="native"):
        return {"error": {"type": "OfflineSmoke", "message": "Scientific calls disabled"}}


RESOURCE_LIMIT_SUBTYPES = frozenset({"error_max_turns", "error_max_budget", "error_max_budget_usd"})


def _safe_batch_outcome(meta: dict) -> bool:
    """Continue after a known-cost declared cap, never after channel/infra failure."""
    if (meta.get("cost_status") != "known" or meta.get("interrupted_tool_use_ids")
            or meta.get("sdk_source_close_error") or meta.get("rpc_thread_stuck") or meta.get("science_thread_drained") is False):
        return False
    subtype = meta.get("sdk_result_subtype")
    if meta.get("status") == "completed":
        return subtype == "success" and meta.get("sdk_result_is_error") is False
    return (meta.get("status") == "sdk_error"
            and subtype in RESOURCE_LIMIT_SUBTYPES
            and meta.get("sdk_result_is_error") is True)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--output-root", required=True, type=Path)
    parser.add_argument("--run-id")
    parser.add_argument("--offline-smoke", action="store_true")
    parser.add_argument("--launch-approval", type=Path)
    args = parser.parse_args(argv)
    manifest_bytes = args.manifest.read_bytes()
    manifest = json.loads(manifest_bytes)
    if not args.offline_smoke:
        if args.launch_approval is None:
            parser.error("live run requires separate --launch-approval JSON")
        approval = json.loads(args.launch_approval.read_text())
        if (approval.get("study_sha256") != hashlib.sha256(manifest_bytes).hexdigest()
                or approval.get("authorization_kind") != "user_autonomous"
                or set(approval.get("gates_passed", [])) != set(manifest.get("gates", []))):
            parser.error("launch approval does not match frozen study and passed gates")
        _verify_frozen_files(manifest, args.manifest)
    cells = [cell for cell in manifest["cells"]
             if args.run_id is None or cell["run_id"] == args.run_id]
    if not cells:
        parser.error("no matching cells")
    manifest["offline_smoke"] = args.offline_smoke
    if args.offline_smoke:
        backend = _OfflineBackend()
        cells = cells[:1]
        query_fn = _offline_query
    else:
        scientific = _module("scientific_backend")
        backend = scientific.ScientificBackend(manifest["snapshot_root"],
                                               manifest["paths_file"],
                                               max_rounds=int(manifest.get("max_rounds", 1)))
        backend.initialize()
        _module("reference_preflight").verify_assets(backend, manifest["context"])
        query_fn = None
    for cell in cells:
        meta = asyncio.run(run_attempt(manifest, cell, backend,
                                       args.output_root / cell["run_id"], query_fn=query_fn))
        print(json.dumps({"run_id": cell["run_id"], "status": meta["status"],
                          "validation": meta["validation_status"]}), flush=True)
        if not _safe_batch_outcome(meta):
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
