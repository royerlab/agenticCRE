#!/usr/bin/env python
"""CRE-DesignBench: run ONE (task, replicate) cell headlessly and persist logs.

One SLURM array element == one cell. The flat array index maps to
(task, replicate) so the whole benchmark is a single `--array` submission that
can be requeued element-wise.

Idempotence contract (what makes auto-relaunch safe):
  <out>/<task_id>/rep<N>/DONE      written ONLY on a clean finish -> cell is skipped
  <out>/<task_id>/rep<N>/FAILED    written on error, carries a failure class
A relaunch re-runs anything without DONE, so resubmitting the whole array is
always safe and never duplicates completed work.

Usage (SLURM):
    python run_bench_task.py --tasks tasks.jsonl --out RESULTS --reps 5 \
        --index $SLURM_ARRAY_TASK_ID
Usage (manual, one cell):
    python run_bench_task.py --tasks tasks.jsonl --out RESULTS --reps 5 \
        --task-id R1_oracle_species --rep 0
"""
import argparse
import asyncio
import json
import os
import time
import traceback
from pathlib import Path

STDERR_TAIL_LINES = 40

# Failure classes drive the monitor's requeue decision. Transient -> requeue;
# permanent -> leave for a human. Order matters: first match wins.
FAILURE_PATTERNS = [
    ("oom", ("CUDA out of memory", "OutOfMemoryError", "Killed", "oom-kill")),
    ("timeout", ("TimeoutError", "DUE TO TIME LIMIT", "asyncio.TimeoutError")),
    ("api_overload", ("overloaded_error", "rate_limit", "529", "429")),
    ("api_auth", ("authentication_error", "invalid x-api-key", "401")),
    ("disk", ("No space left", "Errno 122", "Disk quota exceeded")),
    ("node_fail", ("NODE_FAIL", "Socket timed out", "srun: error")),
]
# Classes worth an automatic retry. Everything else needs eyes on it.
TRANSIENT = {"oom", "timeout", "api_overload", "node_fail"}


def classify_failure(text: str) -> str:
    """Map an error blob to a failure class used by the monitor."""
    for label, needles in FAILURE_PATTERNS:
        if any(n.lower() in text.lower() for n in needles):
            return label
    return "unknown"


def load_tasks(path: Path) -> list[dict]:
    """Read tasks.jsonl. Required per task: id, prompt. Optional: organism,
    tier, capability, max_turns, notes."""
    tasks = []
    for lineno, raw in enumerate(Path(path).read_text().splitlines(), 1):
        raw = raw.strip()
        if not raw or raw.startswith("#"):
            continue
        try:
            t = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise SystemExit(f"{path}:{lineno}: invalid JSON — {exc}")
        for key in ("id", "prompt"):
            if not t.get(key):
                raise SystemExit(f"{path}:{lineno}: task missing required '{key}'")
        tasks.append(t)
    ids = [t["id"] for t in tasks]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        raise SystemExit(f"{path}: duplicate task ids: {sorted(dupes)}")
    return tasks


def cell_for_index(tasks: list[dict], reps: int, index: int) -> tuple[dict, int]:
    """Flat array index -> (task, replicate). Replicate-major so that a partial
    array still covers every task at least once (rep0 for all tasks first)."""
    total = len(tasks) * reps
    if not 0 <= index < total:
        raise SystemExit(f"index {index} out of range for {len(tasks)} tasks x {reps} reps = {total}")
    rep, task_i = divmod(index, len(tasks))
    return tasks[task_i], rep


async def run_cell(task: dict, rep: int, cell_dir: Path, model: str,
                   max_turns: int) -> dict:
    """Run one headless agent design. Mirrors run_matrix.run_condition, but
    keyed on (task, replicate) with a DONE/FAILED sentinel for resumability."""
    from agenticcre.agent import AgenticCREAgent  # lazy: heavy deps

    cell_dir.mkdir(parents=True, exist_ok=True)
    meta = {
        "task_id": task["id"], "rep": rep, "status": "ok",
        "tier": task.get("tier"), "capability": task.get("capability"),
        "organism": task.get("organism", "zebrafish"), "model": model,
        "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
        "slurm_array_task_id": os.environ.get("SLURM_ARRAY_TASK_ID"),
        "node": os.environ.get("SLURMD_NODENAME"),
        "max_opt_iters": os.environ.get("AGENTICCRE_MAX_OPT_ITERS"),
        "max_opt_inits": os.environ.get("AGENTICCRE_MAX_OPT_INITS"),
    }
    agent = None
    t0 = time.monotonic()
    try:
        agent = AgenticCREAgent(
            organism=task.get("organism", "zebrafish"),
            model=model,
            verbose=False,
            log_dir=str(cell_dir),
            max_turns=task.get("max_turns", max_turns),
            # Headless: no human is present to answer anything.
            confirm_design_plan=False,
            clarify_at_start=False,
            interactive=False,
            headless_auto_answer=True,
            use_harness=True,
        )
        result = await agent.run_once(task["prompt"])
        (cell_dir / "final_text.txt").write_text(agent.final_text or "")
        (cell_dir / "design_result.json").write_text(
            json.dumps(result.to_dict(), indent=2, default=str))
        meta["num_turns"] = result.metadata.get("num_turns")
        meta["total_cost_usd"] = result.metadata.get("total_cost_usd")
        meta["n_tool_calls"] = len(result.tool_calls)
        # An empty final answer is a silent failure — the run "succeeded" but
        # produced nothing gradeable. Treat it as a failure so it gets requeued.
        if not (agent.final_text or "").strip():
            meta["status"] = "error"
            meta["error"] = "empty final_text (agent produced no answer)"
            meta["failure_class"] = "empty_output"
    except Exception as exc:
        meta["status"] = "error"
        meta["error"] = f"{type(exc).__name__}: {exc}"
        tb = traceback.format_exc()
        (cell_dir / "error.txt").write_text(tb)
        meta["failure_class"] = classify_failure(tb)
    finally:
        meta["wall_seconds"] = round(time.monotonic() - t0, 1)
        if agent is not None and getattr(agent, "_stderr_lines", None):
            tail = "".join(agent._stderr_lines[-STDERR_TAIL_LINES:])
            meta["stderr_tail"] = tail
            if meta["status"] == "error" and meta.get("failure_class") == "unknown":
                meta["failure_class"] = classify_failure(tail)
        (cell_dir / "run_meta.json").write_text(json.dumps(meta, indent=2, default=str))
        # Sentinels last, so a crash mid-write never marks a cell complete.
        if meta["status"] == "ok":
            (cell_dir / "DONE").write_text(f"{meta['wall_seconds']}s\n")
            (cell_dir / "FAILED").unlink(missing_ok=True)
        else:
            (cell_dir / "FAILED").write_text(
                f"{meta.get('failure_class', 'unknown')}: {meta.get('error', '')}\n")
    return meta


def main(argv=None):
    p = argparse.ArgumentParser(description="CRE-DesignBench single-cell runner")
    p.add_argument("--tasks", required=True, help="path to tasks.jsonl")
    p.add_argument("--out", required=True, help="results root for this run")
    p.add_argument("--reps", type=int, default=5, help="replicates per task (M3 consistency)")
    p.add_argument("--index", type=int, help="flat SLURM array index")
    p.add_argument("--task-id", help="explicit task id (with --rep)")
    p.add_argument("--rep", type=int, help="explicit replicate (with --task-id)")
    p.add_argument("--model", default="claude-opus-4-8")
    p.add_argument("--max-turns", type=int, default=60)
    p.add_argument("--force", action="store_true", help="re-run even if DONE exists")
    a = p.parse_args(argv)

    tasks = load_tasks(Path(a.tasks))
    if a.index is not None:
        task, rep = cell_for_index(tasks, a.reps, a.index)
    elif a.task_id is not None and a.rep is not None:
        matches = [t for t in tasks if t["id"] == a.task_id]
        if not matches:
            raise SystemExit(f"no task with id {a.task_id!r}")
        task, rep = matches[0], a.rep
    else:
        raise SystemExit("need --index, or both --task-id and --rep")

    cell_dir = Path(a.out) / task["id"] / f"rep{rep}"
    if (cell_dir / "DONE").exists() and not a.force:
        print(f"[skip] {task['id']} rep{rep} already DONE")
        return 0

    print(f"[run] {task['id']} rep{rep} (tier={task.get('tier')}, "
          f"organism={task.get('organism', 'zebrafish')})")
    meta = asyncio.run(run_cell(task, rep, cell_dir, a.model, a.max_turns))
    print(f"[{meta['status']}] {task['id']} rep{rep} "
          f"{meta['wall_seconds']}s turns={meta.get('num_turns')} "
          f"cost=${meta.get('total_cost_usd')} "
          f"{meta.get('failure_class', '')}")
    # Non-zero exit on failure so sacct/seff reflect reality.
    return 0 if meta["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
