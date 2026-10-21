#!/usr/bin/env python3
"""Run one isolated, immutable harness comparison attempt.

Runtime completion and biological success are deliberately separate. This
runner never decides whether a negative scientific conclusion is correct.
"""
from __future__ import annotations

import argparse
import asyncio
import dataclasses
import hashlib
import importlib.metadata
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import signal
import subprocess
import sys
import time
import traceback
from datetime import datetime, timezone


REPO_ROOT = Path(__file__).resolve().parents[2]
COMMON_CONTRACT = (
    "\n\nWork autonomously; no human is available. State any assumptions. "
    "Complete the requested work using the available tools, or explain the "
    "specific limitation supported by the evidence. Finish with the designed "
    "sequence(s), if any, and a concise rationale. For any completed design, "
    "identify the target, model, objective, and evidence supporting the result. "
    "Do not claim unperformed work."
)
PROXY_ENV_KEYS = (
    "ANTHROPIC_BASE_URL", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_MODEL",
    "ANTHROPIC_SMALL_FAST_MODEL", "ANTHROPIC_DEFAULT_OPUS_MODEL",
    "ANTHROPIC_DEFAULT_SONNET_MODEL", "ANTHROPIC_DEFAULT_HAIKU_MODEL",
)
CLAUDE_MCP_IDLE_TIMEOUT_MS = "14400000"
BLOCKED_BUILTINS = (
    "Bash", "Read", "Write", "Edit", "MultiEdit", "NotebookEdit",
    "Glob", "Grep", "WebFetch", "WebSearch", "Skill",
)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def capture_referenced_outputs(directory: Path, calls) -> dict:
    capture_path = Path(__file__).with_name("artifact_capture.py")
    spec = importlib.util.spec_from_file_location("harness_comparison_artifact_capture", capture_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module.capture_artifacts(directory, calls)


def sha256(value: bytes | str) -> str:
    return hashlib.sha256(value.encode() if isinstance(value, str) else value).hexdigest()


def serializable(value):
    if dataclasses.is_dataclass(value):
        return {k: serializable(v) for k, v in dataclasses.asdict(value).items()}
    if isinstance(value, dict):
        return {str(k): serializable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serializable(v) for v in value]
    if isinstance(value, Path):
        return str(value)
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if hasattr(value, "model_dump"):
        return serializable(value.model_dump())
    if hasattr(value, "__dict__"):
        return {k: serializable(v) for k, v in vars(value).items() if not k.startswith("_")}
    return str(value)


def atomic_json(path: Path, value) -> None:
    path = Path(path)
    # A same-directory rename is atomic on the shared filesystem.
    temp = path.with_name(path.name + ".tmp")
    with temp.open("w") as handle:
        json.dump(serializable(value), handle, indent=2, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    temp.replace(path)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_task(path: Path, task_id: str) -> dict:
    tasks = []
    for line in path.read_text().splitlines():
        if line.strip() and not line.lstrip().startswith("#"):
            tasks.append(json.loads(line))
    matches = [t for t in tasks if t.get("id") == task_id]
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one task {task_id!r}; found {len(matches)}")
    task = matches[0]
    if not isinstance(task.get("prompt"), str) or not task["prompt"].strip():
        raise ValueError("Task prompt must be a nonempty string")
    if Path(task_id).name != task_id or task_id in (".", ".."):
        raise ValueError("Task ID must be a single path component")
    return task


def create_attempt(out: Path, task_id: str, arm: str, rep: int, attempt: int,
                   dry_run: bool = False) -> Path:
    root = out / "dry-runs" if dry_run else out
    result = root / task_id / arm / f"rep{rep}" / f"attempt{attempt:04d}"
    result.parent.mkdir(parents=True, exist_ok=True)
    result.mkdir(exist_ok=False)  # Never overwrite or implicitly retry an attempt.
    return result.resolve()


def scrub_proxy_env(environ):
    removed = []
    for key in PROXY_ENV_KEYS:
        if key in environ:
            environ.pop(key)
            removed.append(key)
    return removed


def provenance(root: Path, tasks: Path) -> dict:
    def git(*args):
        result = subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                                text=True, check=False)
        return result.stdout.strip() if result.returncode == 0 else None

    files = {}
    for directory, pattern in (("src", "*.py"), ("configs", "*"),
                               ("scripts/harness-comparison", "*.py")):
        for path in sorted((root / directory).rglob(pattern)):
            if path.is_file() and "__pycache__" not in path.parts:
                files[str(path.relative_to(root))] = sha256(path.read_bytes())
    versions = {"python": platform.python_version()}
    for name in ("claude-agent-sdk", "agenticcre", "numpy", "torch"):
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = None
    return {
        "repo_root": str(root), "git_head": git("rev-parse", "HEAD"),
        "git_status": git("status", "--porcelain"),
        "source_sha256": sha256(json.dumps(files, sort_keys=True)),
        "source_files": files, "tasks_path": str(tasks),
        "tasks_sha256": sha256(tasks.read_bytes()), "versions": versions,
    }


def configure_options(options, *, clean_cwd: Path, arm: str, budget: float,
                      mcp_timeout_ms: int = int(CLAUDE_MCP_IDLE_TIMEOUT_MS),
                      max_mcp_output_tokens: int = 100000,
                      mcp_max_result_size_chars: int = 200000) -> dict:
    """Enforce isolation on actual SDK options, then return a credential-free record."""
    for name in ("cwd", "setting_sources", "max_budget_usd", "tools", "disallowed_tools"):
        if not hasattr(options, name):
            raise RuntimeError(f"Installed SDK lacks required isolation/budget option: {name}")
    options.cwd = str(clean_cwd)
    options.setting_sources = []
    options.max_budget_usd = budget
    options.add_dirs = []
    options.plugins = []
    options.continue_conversation = False
    options.resume = None
    options.permission_mode = "default"
    # Pin Claude Code's actual MCP idle timeout (milliseconds) in both the
    # CLI client overlay and, below, the inherited MCP subprocess environment.
    options.env = dict(getattr(options, "env", None) or {})
    options.env["CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT"] = str(mcp_timeout_ms)
    options.env["MCP_TOOL_TIMEOUT"] = str(mcp_timeout_ms)
    options.env["MAX_MCP_OUTPUT_TOKENS"] = str(max_mcp_output_tokens)
    options.env["AGENTICCRE_MCP_MAX_RESULT_SIZE_CHARS"] = str(mcp_max_result_size_chars)
    options.disallowed_tools = sorted(set(options.disallowed_tools or []) | set(BLOCKED_BUILTINS))
    delegation_instruction_removed = False
    if arm == "off":
        from agenticcre.sdk.headless_guard import HEADLESS_DELEGATION_INSTRUCTION
        if isinstance(options.system_prompt, str):
            delegation_instruction_removed = HEADLESS_DELEGATION_INSTRUCTION in options.system_prompt
            options.system_prompt = options.system_prompt.replace(HEADLESS_DELEGATION_INSTRUCTION, "").rstrip()
        if options.agents:
            raise RuntimeError("Harness-off unexpectedly includes role agents")
        forbidden = {"Task", "Agent", "AskUserQuestion", "mcp__synthesis__*"}
        options.disallowed_tools = sorted(set(options.disallowed_tools) | forbidden)
        options.tools = ["ToolSearch"]
        options.allowed_tools = [t for t in options.allowed_tools
                                 if t not in forbidden and not t.startswith("mcp__synthesis__")]
    if any(t in BLOCKED_BUILTINS for t in options.allowed_tools):
        raise RuntimeError("Tool-only inventory unexpectedly allows shell/file tools")
    # Never serialize options.env, auth data, callbacks, or arbitrary MCP env values.
    roles = {}
    for name, role in (options.agents or {}).items():
        roles[name] = {"model": getattr(role, "model", None),
                       "tools": getattr(role, "tools", None),
                       "description": getattr(role, "description", None),
                       "prompt": getattr(role, "prompt", ""),
                       "prompt_sha256": sha256(getattr(role, "prompt", ""))}
    return {
        "model": options.model, "system_prompt": options.system_prompt,
        "off_delegation_instruction_removed": delegation_instruction_removed,
        "system_prompt_sha256": sha256(str(options.system_prompt)),
        "allowed_tools": list(options.allowed_tools),
        "disallowed_tools": list(options.disallowed_tools), "builtin_tools": options.tools,
        "roles": roles, "cwd": str(clean_cwd), "setting_sources": [],
        "plugins": [], "add_dirs": [], "permission_mode": options.permission_mode,
        "mcp_server_names": sorted(options.mcp_servers),
        "max_turns": options.max_turns, "max_budget_usd": budget,
        "selected_environment": {"CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT": str(mcp_timeout_ms),
                               "MCP_TOOL_TIMEOUT": str(mcp_timeout_ms),
                               "MAX_MCP_OUTPUT_TOKENS": str(max_mcp_output_tokens),
                               "AGENTICCRE_MCP_MAX_RESULT_SIZE_CHARS": str(mcp_max_result_size_chars)},
        "effort": getattr(options, "effort", None), "thinking": getattr(options, "thinking", None),
        "cli_path": getattr(options, "cli_path", None),
        "declared_mcp_tool_metadata": {"anthropic/maxResultSizeChars": mcp_max_result_size_chars},
    }


def instrumented_agent_class(base, mcp_timeout_ms: int, max_mcp_output_tokens: int = 100000,
                             mcp_max_result_size_chars: int = 200000):
    class RecordedAgent(base):
        def __init__(self, *args, record_dir, clean_cwd, arm, budget, **kwargs):
            self._comparison_dir = Path(record_dir)
            self._comparison_cwd = Path(clean_cwd)
            self._comparison_arm = arm
            self._comparison_budget = budget
            self._comparison_mcp_timeout_ms = mcp_timeout_ms
            self._comparison_max_mcp_output_tokens = max_mcp_output_tokens
            self._comparison_mcp_max_result_size_chars = mcp_max_result_size_chars
            super().__init__(*args, **kwargs)

        def _build_options(self, goal=""):
            options = super()._build_options(goal)
            record = configure_options(options, clean_cwd=self._comparison_cwd,
                                       arm=self._comparison_arm, budget=self._comparison_budget,
                                       mcp_timeout_ms=self._comparison_mcp_timeout_ms,
                                       max_mcp_output_tokens=self._comparison_max_mcp_output_tokens,
                                       mcp_max_result_size_chars=self._comparison_mcp_max_result_size_chars)
            if options.cli_path:
                version = subprocess.run([str(options.cli_path), "--version"], capture_output=True,
                                         text=True, timeout=20, check=False)
                record["cli_version"] = version.stdout.strip() if version.returncode == 0 else None
                binary = Path(options.cli_path).resolve()
                stat = binary.stat()
                record["cli_executable"] = {
                    "path": str(binary), "size_bytes": stat.st_size, "mtime_ns": stat.st_mtime_ns,
                    "sha256": sha256_file(binary),
                    "hash_omitted_reason": None,
                }
            atomic_json(self._comparison_dir / "effective_options.json", record)
            (self._comparison_dir / "system_prompt.txt").write_text(str(options.system_prompt))
            return options

        def _ingest_message(self, message):
            with (self._comparison_dir / "raw_messages.jsonl").open("a") as handle:
                handle.write(json.dumps({"timestamp": utc_now(), "type": type(message).__name__,
                                         "message": serializable(message)}, default=str) + "\n")
                handle.flush()
            super()._ingest_message(message)
            atomic_json(self._comparison_dir / "raw_tool_calls.json", self._result.tool_calls)
            (self._comparison_dir / "final_text.txt").write_text(self.final_text or "")
            capture_referenced_outputs(self._comparison_dir, self._result.tool_calls)

    return RecordedAgent


def persist_result(directory: Path, agent, result=None) -> dict:
    result = result if result is not None else getattr(agent, "_result", None)
    data = result.to_dict() if result is not None else {"status": "pending", "tool_calls": [], "metadata": {}}
    atomic_json(directory / "design_result.json", data)
    atomic_json(directory / "raw_tool_calls.json", data.get("tool_calls", []))
    (directory / "final_text.txt").write_text(getattr(agent, "final_text", "") or "")
    (directory / "stderr.txt").write_text("".join(getattr(agent, "_stderr_lines", []) or []))
    return data


async def run_attempt(args, *, agent_base=None) -> dict:
    task = load_task(args.tasks, args.task_id)
    directory = create_attempt(args.out, task["id"], args.arm, args.rep, args.attempt, args.dry_run)
    prompt = task["prompt"] + COMMON_CONTRACT
    (directory / "task_prompt.txt").write_text(task["prompt"])
    (directory / "common_contract.txt").write_text(COMMON_CONTRACT)
    (directory / "prompt.txt").write_text(prompt)
    (directory / "raw_messages.jsonl").touch(exist_ok=False)
    meta = {
        "schema_version": 1, "status": "running", "biological_status": "pending_review",
        "task_id": task["id"], "organism": task.get("organism", "zebrafish"),
        "run_id": f"{args.out.name}_{task['id']}_{args.arm}_rep{args.rep}_attempt{args.attempt:04d}",
        "arm": args.arm, "use_harness": args.arm == "on", "rep": args.rep,
        "attempt": args.attempt, "run_dir": str(directory), "started_at": utc_now(),
        "model": args.model, "effort": args.effort, "execution_profile": "tool-only",
        "max_turns": args.max_turns, "timeout_seconds": args.timeout_seconds,
        "max_budget_usd": args.max_budget_usd,
        "task_prompt_sha256": sha256(task["prompt"]), "prompt_sha256": sha256(prompt),
        "common_contract_sha256": sha256(COMMON_CONTRACT),
        "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
        "optimizer_limits": {key: os.environ.get(key) for key in
                             ("AGENTICCRE_MAX_OPT_ITERS", "AGENTICCRE_MAX_OPT_INITS")},
        "proxy_env_keys_removed": scrub_proxy_env(os.environ),
        "selected_environment": {key: os.environ.get(key) for key in (
            "AGENTICCRE_PATHS_FILE", "AGENTICCRE_EXECUTION_MODE", "AGENTICCRE_REPO_ROOT",
            "AGENTICCRE_CENSUS_VERSION", "AGENTICCRE_DATA_DIR", "HDF5_USE_FILE_LOCKING",
            "PYTHONPATH", "CUDA_VISIBLE_DEVICES",
        )} | {"CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT": str(args.mcp_timeout_ms),
             "MCP_TOOL_TIMEOUT": str(args.mcp_timeout_ms),
             "MAX_MCP_OUTPUT_TOKENS": str(args.max_mcp_output_tokens),
             "AGENTICCRE_MCP_MAX_RESULT_SIZE_CHARS": str(args.mcp_max_result_size_chars)},
        "retained_support": [
            "matched structured organism facts, including available timepoint names",
            "scientific MCP tool descriptions, schemas, defaults and internal validation",
            "shared discovery-data preflight constraints",
            "shared asynchronous ISM collection and completion guards",
            "identical minimal autonomous-run/output contract",
        ],
    }
    atomic_json(directory / "run_meta.json", meta)
    print(json.dumps({"run_dir": str(directory), "status": "running"}), flush=True)
    agent = result = None
    start = time.monotonic()
    try:
        # MCP stdio configs snapshot os.environ during agent construction.
        os.environ["CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT"] = str(args.mcp_timeout_ms)
        os.environ["MCP_TOOL_TIMEOUT"] = str(args.mcp_timeout_ms)
        os.environ["MAX_MCP_OUTPUT_TOKENS"] = str(args.max_mcp_output_tokens)
        os.environ["AGENTICCRE_MCP_MAX_RESULT_SIZE_CHARS"] = str(args.mcp_max_result_size_chars)
        origin = provenance(REPO_ROOT, args.tasks)
        atomic_json(directory / "provenance.json", origin)
        meta["provenance_sha256"] = sha256((directory / "provenance.json").read_bytes())
        if agent_base is None:
            from agenticcre.agent import AgenticCREAgent
            agent_base = AgenticCREAgent
        recorded = instrumented_agent_class(agent_base, args.mcp_timeout_ms, args.max_mcp_output_tokens,
                                         args.mcp_max_result_size_chars)
        clean_cwd = directory / "sdk_cwd"
        clean_cwd.mkdir(exist_ok=False)
        meta["sdk_cwd"] = str(clean_cwd)
        agent = recorded(
            organism=task.get("organism", "zebrafish"), model=args.model,
            cli_path=str(args.cli_path) if args.cli_path else None,
            verbose=False, log_dir=str(directory), max_turns=args.max_turns,
            confirm_design_plan=False, clarify_at_start=False,
            use_harness=args.arm == "on", role_agent_model=args.model,
            interactive=False, headless_auto_answer=True, effort=args.effort,
            thinking={"type": "adaptive"}, execution_profile="tool-only",
            record_dir=directory, clean_cwd=clean_cwd, arm=args.arm, budget=args.max_budget_usd,
        )
        atomic_json(directory / "run_meta.json", meta)
        if args.dry_run:
            agent._build_options(prompt)
            meta["status"] = "planned"
        else:
            result = await asyncio.wait_for(agent.run_once(prompt), timeout=args.timeout_seconds)
            sdk_result = result.metadata.get("sdk_result", {})
            if sdk_result.get("is_error") is True:
                meta.update(status="failed", error_type="sdk_terminal_error", sdk_result=sdk_result)
            else:
                meta["status"] = "completed"
    except asyncio.TimeoutError:
        meta.update(status="time_limit", error_type="timeout", error="Runner wall-time limit reached",
                    partial=True, cost_status="unknown", total_cost_usd=None)
    except asyncio.CancelledError:
        meta.update(status="failed", error_type="interrupted", error="Run cancelled or process signalled",
                    partial=True, cost_status="unknown", total_cost_usd=None)
    except Exception as exc:
        meta.update(status="failed", error_type=type(exc).__name__, error=str(exc))
        (directory / "error.txt").write_text(traceback.format_exc())
    finally:
        try:
            data = persist_result(directory, agent, result)
            metadata = data.get("metadata") or {}
            if meta.get("partial"):
                data.setdefault("metadata", {})["partial"] = True
                data["metadata"]["total_cost_usd"] = None
                data["final_text"] = getattr(agent, "final_text", "") or ""
                atomic_json(directory / "design_result.json", data)
            run_config = metadata.get("run_config")
            if not run_config:
                run_config = {
                    "model": args.model,
                    "role_agent_model": args.model if args.arm == "on" else None,
                    "effort": args.effort,
                    "thinking": {"type": "adaptive"},
                    "source": "requested_configuration; runtime did not finalize run_config",
                }
            meta.update(task_status=data.get("status"), task_success=data.get("success"),
                        n_tool_calls=len(data.get("tool_calls", [])),
                        total_cost_usd=metadata.get("total_cost_usd"),
                        num_turns=metadata.get("num_turns"), usage=metadata.get("usage"),
                        run_config=run_config, sdk_result=metadata.get("sdk_result"))
            if meta.get("partial"):
                meta.update(cost_status="unknown", total_cost_usd=None)
        except Exception as exc:
            meta.update(status="failed", artifact_error=f"{type(exc).__name__}: {exc}")
        meta.update(finished_at=utc_now(), wall_seconds=round(time.monotonic() - start, 3))
        atomic_json(directory / "run_meta.json", meta)
    # Optional scorer runs only after the authoritative execution artifacts are durable.
    scorer = Path(__file__).with_name("score_run.py")
    if scorer.exists() and not args.dry_run:
        try:
            spec = importlib.util.spec_from_file_location("harness_comparison_score", scorer)
            module = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = module
            spec.loader.exec_module(module)
            atomic_json(directory / "evaluation.json", module.score_run(directory))
        except Exception as exc:
            meta["scoring_error"] = f"{type(exc).__name__}: {exc}"
            atomic_json(directory / "run_meta.json", meta)
    print(json.dumps({"run_dir": str(directory), "status": meta["status"]}), flush=True)
    return meta


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task-id", required=True)
    parser.add_argument("--tasks", type=Path, default=REPO_ROOT / "scripts/cre-designbench/tasks/tasks.jsonl")
    parser.add_argument("--arm", choices=("on", "off"), default="off")
    parser.add_argument("--rep", type=int, default=0)
    parser.add_argument("--attempt", type=int, default=1)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--model", default="claude-opus-4-8")
    parser.add_argument("--cli-path", type=Path)
    parser.add_argument("--mcp-timeout-ms", type=int, default=int(CLAUDE_MCP_IDLE_TIMEOUT_MS))
    parser.add_argument("--max-mcp-output-tokens", type=int, default=100000)
    parser.add_argument("--mcp-max-result-size-chars", type=int, default=200000)
    parser.add_argument("--effort", default="xhigh", choices=("low", "medium", "high", "xhigh", "max"))
    parser.add_argument("--max-turns", type=int, default=60)
    parser.add_argument("--timeout-seconds", type=float, default=21000)
    parser.add_argument("--max-budget-usd", type=float, default=35)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if (args.rep < 0 or args.attempt < 1 or args.mcp_timeout_ms < 1000 or args.max_mcp_output_tokens < 1000
            or args.mcp_max_result_size_chars <= 0 or args.mcp_max_result_size_chars > 500000
            or any(not math.isfinite(v) or v <= 0 for v in
                   (args.max_turns, args.timeout_seconds, args.max_budget_usd))):
        parser.error("rep must be nonnegative; attempt and resource limits must be positive")
    args.tasks = args.tasks.resolve()
    args.out = args.out.resolve()
    return args


async def _main_async(args, *, agent_base=None):
    task = asyncio.current_task()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, task.cancel)
    return await run_attempt(args, agent_base=agent_base)


def main(argv=None):
    args = parse_args(argv)
    result = asyncio.run(_main_async(args))
    return 0 if result["status"] in ("completed", "planned") else 1


if __name__ == "__main__":
    raise SystemExit(main())
