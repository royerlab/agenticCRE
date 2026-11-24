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
from typing import Optional

STDERR_TAIL_LINES = 40

# The CLI prints an API-level refusal or error as the reply TEXT and exits 0.
API_ERROR_PREFIX = "API Error:"
REFUSAL_NEEDLES = ("can't help with this", "/legal/aup")

# A prior attempt's CONTENT is moved under <out>/_superseded/, never deleted.
SUPERSEDED_ROOT = "_superseded"
ATTEMPT_ARTIFACTS = ("final_text.txt", "design_result.json", "trace.json",
                     "error.txt", "trace_error.txt")
# The cell's state files. monitor_bench.scan_cells derives a cell's state from
# these four at the cell TOP LEVEL, so quarantine must never move one and
# ATTEMPT_ARTIFACTS must never grow to include one.
CELL_STATE_FILES = ("DONE", "FAILED", "run_meta.json", "attempts")

# Failure classes drive the monitor's requeue decision. Transient -> requeue;
# permanent -> leave for a human. Order matters: first match wins.
FAILURE_PATTERNS = [
    # Both routes to the headless deadlock: a backgrounded sub-agent, and a
    # backgrounded Bash used as a wait primitive.
    ("dead_backend", ("locking protocol",)),
    ("async_stall", ("Async agent launched", '"run_in_background": true',
                     "'run_in_background': True")),
    ("oom", ("CUDA out of memory", "OutOfMemoryError", "Killed", "oom-kill")),
    ("timeout", ("TimeoutError", "DUE TO TIME LIMIT", "asyncio.TimeoutError")),
    ("api_overload", ("overloaded_error", "rate_limit", "529", "429")),
    ("api_auth", ("authentication_error", "invalid x-api-key", "401")),
    ("disk", ("No space left", "Errno 122", "Disk quota exceeded")),
    ("node_fail", ("NODE_FAIL", "Socket timed out", "srun: error")),
]
# Classes worth an automatic retry. Everything else needs eyes on it.
#
# THIS SET HAS NO READERS. The requeue decision is made by the monitor's own
# copy, monitor_bench.TRANSIENT, and the two are already out of sync:
# "empty_output" is in the monitor's set and not in this one. Treat this set as
# a statement of intent, not as a gate, and change the monitor's copy to change
# behaviour.
TRANSIENT = {"oom", "timeout", "api_overload", "node_fail", "dead_backend",
             "async_stall", "schema_invalid"}
# "api_refusal" and "api_error" are absent from monitor_bench.TRANSIENT, which
# is what stops the requeue: an API-level refusal is deterministic, so a
# requeue only re-buys it. That no-requeue property holds ONLY while FAILED and
# run_meta.json stay at the cell top level: a cell with no sentinel reads
# "stalled", and the monitor requeues a stalled cell through an arm that never
# consults failure_class.


def classify_failure(text: str) -> str:
    """Map an error blob to a failure class used by the monitor."""
    for label, needles in FAILURE_PATTERNS:
        if any(n.lower() in text.lower() for n in needles):
            return label
    return "unknown"


def classify_final_text(text: str) -> Optional[str]:
    """Classify an API-level failure that arrived as the reply TEXT.

    The CLI prints these and exits 0, so no exception is raised. The text is
    non-empty, so the empty-output guard misses it, and it carries no §2
    object, so the schema guard files it as "schema_invalid" — a class the
    monitor requeues. Returns None for a real answer.

    Matched on the leading prefix, not anywhere in the text: a real answer may
    quote an API error it recovered from, and that is not a failed run.
    """
    head = (text or "").lstrip()
    if not head.startswith(API_ERROR_PREFIX):
        return None
    low = head.lower()
    if any(n in low for n in REFUSAL_NEEDLES):
        return "api_refusal"
    # Reached only for a text already known to be an API error, because a
    # request id can contain "429" and would otherwise read as an overload.
    cls = classify_failure(head)
    return cls if cls != "unknown" else "api_error"


def superseded_dir_for(out_root: Path, task_id: str, rep: int) -> Path:
    """Where a prior attempt's content is moved to — OUTSIDE the cell subtree.

    Deliberately outside. cost_report.py uses ``cell_dir.rglob(
    "observation_log.jsonl")``, so a quarantine kept under the cell keeps
    summing a discarded attempt's per-tool and per-role wall time. cost_report
    builds cell paths from the trace list and never enumerates directories, so
    a sibling root is invisible to it. Same parent filesystem as the cell, so
    the move is always a rename.
    """
    return Path(out_root) / SUPERSEDED_ROOT / str(task_id) / f"rep{rep}"


def quarantine_prior_attempt(cell_dir: Path, out_root: Path, task_id: str,
                             rep: int) -> Optional[Path]:
    """Move a previous attempt's CONTENT out of the cell. Never a state file.

    Without this a re-run accumulates attempts in one directory, and a human
    opening the cell reconciles two attempts that make opposite claims.

    Only ``ATTEMPT_ARTIFACTS`` and ``session_*`` directories move. The four
    ``CELL_STATE_FILES`` stay where they are, for three measured reasons.
    (1) monitor_bench.scan_cells derives a cell's state from them at the cell
    top level; an emptied cell reads "stalled", and the monitor's
    ``or c["state"] == "stalled"`` arm requeues a stalled cell WITHOUT
    consulting failure_class — which would cancel the point of classifying a
    refusal as permanent. submit_bench.slurm is ``--requeue``, so the hard-kill
    path that skips the ``finally`` block below is routine, and ``attempts`` is
    incremented only by a monitor requeue, so a SLURM requeue loop over a
    sentinel-less cell never reaches MAX_ATTEMPTS. (2) ``--force``: a forced
    re-run that fails leaves an already-graded cell "done", as it does today.
    (3) A new attempt overwrites the single sentinel in place, so one cell
    contributes one DONE and one FAILED however often it is re-run —
    watchdog.slurm counts them with a recursive ``find``, and an inflated
    TERM_N can satisfy ``TERM_N -ge TOTAL`` and end monitoring, requeue and
    email for every remaining cell in the batch.

    MOVES, never deletes: a stack of discarded attempts is how this defect was
    diagnosed. Returns the destination, or None if there was nothing to move.
    Called before the agent is constructed, so it can never move a file the
    agent has open.
    """
    if not cell_dir.exists():
        return None
    stale = [p for p in sorted(cell_dir.iterdir())
             if p.name in ATTEMPT_ARTIFACTS
             or (p.is_dir() and p.name.startswith("session_"))]
    if not stale:
        return None
    base = superseded_dir_for(out_root, task_id, rep)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    dest, n = base / stamp, 1
    while dest.exists():
        n += 1
        dest = base / f"{stamp}_{n}"
    dest.mkdir(parents=True)
    for p in stale:
        p.rename(dest / p.name)
    return dest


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
                   max_turns: int, arm: str = "A",
                   out_root: Optional[Path] = None,
                   effort: str = "xhigh") -> dict:
    """Run one headless agent design. Mirrors run_matrix.run_condition, but
    keyed on (task, replicate) with a DONE/FAILED sentinel for resumability.

    Also emits the handoff's deliverables: the §2 schema object (extracted from
    the reply) and the §3 trace at ``<out>/traces/{run_id}.json``, plus one
    append-only row in ``<out>/runs.jsonl``."""
    from agenticcre.agent import AgenticCREAgent  # lazy: heavy deps
    import bench_schema as bs

    cell_dir.mkdir(parents=True, exist_ok=True)
    root = out_root or cell_dir.parent.parent
    superseded = quarantine_prior_attempt(cell_dir, root, task["id"], rep)
    run_id = bs.make_run_id(arm, task["id"], rep)
    meta = {
        "task_id": task["id"], "rep": rep, "status": "ok",
        "run_id": run_id, "arm": arm,
        "tier": task.get("tier"), "capability": task.get("capability"),
        "organism": task.get("organism", "zebrafish"), "model": model,
        "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
        "slurm_array_task_id": os.environ.get("SLURM_ARRAY_TASK_ID"),
        "node": os.environ.get("SLURMD_NODENAME"),
        "max_opt_iters": os.environ.get("AGENTICCRE_MAX_OPT_ITERS"),
        "max_opt_inits": os.environ.get("AGENTICCRE_MAX_OPT_INITS"),
        "effort": effort,
        "superseded_prior_attempt": str(superseded) if superseded else None,
    }
    agent = None
    result = None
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
            # Pinned, not inherited: the CLI resolves its own per-model effort
            # default and that default changes between CLI releases.
            effort=effort,
        )
        # Frozen item wording + the identical output contract (handoff §1/§2).
        result = await agent.run_once(bs.build_prompt(task["prompt"]))
        (cell_dir / "final_text.txt").write_text(agent.final_text or "")
        (cell_dir / "design_result.json").write_text(
            json.dumps(result.to_dict(), indent=2, default=str))
        meta["num_turns"] = result.metadata.get("num_turns")
        meta["total_cost_usd"] = result.metadata.get("total_cost_usd")
        meta["n_tool_calls"] = len(result.tool_calls)
        # Token-level usage is the only way to see WHERE the money went;
        # it cannot be reconstructed after the run. On a $23.08 P1 cell,
        # cache_creation_input_tokens alone was 621,436.
        meta["usage"] = result.metadata.get("usage")
        meta["cost_breakdown"] = result.metadata.get("cost_breakdown")
        # Pinned model/effort/thinking + the CLI build that ran them, and how
        # much of the reasoning trace is real thinking vs prose.
        meta["run_config"] = result.metadata.get("run_config")
        # An empty final answer is a silent failure — the run "succeeded" but
        # produced nothing gradeable. Treat it as a failure so it gets requeued.
        if not (agent.final_text or "").strip():
            meta["status"] = "error"
            meta["error"] = "empty final_text (agent produced no answer)"
            meta["failure_class"] = "empty_output"
        else:
            # An API-level refusal or error is the same silent failure with a
            # non-empty body: the reply IS the error string and the agent never
            # acted. It must not be graded as an instruction-following failure.
            # Settled here, in the else of the empty-output guard, so
            # meta["status"] is decided before the schema guard below can claim
            # the run. Gated on the §2 object as well, so a reply that opens by
            # quoting a recovered API error and still answers is not discarded
            # unread.
            api_class = classify_final_text(agent.final_text)
            if api_class is not None and bs.extract_schema_json(
                    agent.final_text)[0] is None:
                meta["status"] = "error"
                meta["error"] = ("API-level failure, agent never acted: "
                                 + agent.final_text.strip().splitlines()[0])
                meta["failure_class"] = api_class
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

        # §3 trace + runs.jsonl row. Written even for failures — a dead job
        # must still leave a record with status "failed" and the error.
        try:
            trace = bs.build_trace(
                run_id=run_id, item=task, rep=rep, arm=arm, meta=meta,
                result=result, final_text=(getattr(agent, "final_text", "") or ""),
                repo_root=Path(__file__).resolve().parents[2])
            meta["schema_valid"] = trace["schema_valid"]
            meta["schema_violations"] = trace["schema_violations"]
            # A run with no valid §2 object is UNGRADEABLE — the trace is the
            # deliverable, so this is a failure even though the agent replied
            # and exited 0. Without this, a stalled run banks a DONE sentinel
            # and is never retried (observed: P1 backgrounded its sub-agent,
            # ended the turn in 27s "waiting for the completion notification",
            # and was recorded as success).
            if meta["status"] == "ok" and not trace["schema_valid"]:
                meta["status"] = "error"
                meta["error"] = f"schema invalid: {trace['schema_violations']}"
                blob = json.dumps(trace["tool_calls"], default=str) + (
                    getattr(agent, "final_text", "") or "")
                stalled = ("Async agent launched" in blob
                           or '"run_in_background": true' in blob.lower())
                meta["failure_class"] = "async_stall" if stalled else "schema_invalid"

            # A verdict reached off a DEAD ORACLE is worse than no verdict: it
            # is confident, well-formed, fully-traced and wrong. Those backend
            # errors arrive as ordinary tool RESULTS (ok=True), so nothing else
            # catches them. Observed: C4 returned data_absent after every
            # prediction call failed with HDF5 "locking protocol".
            # `.get(..., 0.0)` used to turn an ABSENT ratio into a passing
            # 0.0, so a trace that never computed the field read as a clean
            # run (issue #500). An absent or null ratio is now carried as
            # None and the gate is recorded as not run, rather than as
            # silently passed.
            ratio = trace.get("infra_failure_ratio")
            meta["infra_failure_ratio"] = ratio
            meta["n_infra_unclassified"] = trace.get("n_infra_unclassified")
            verdict = bs.infra_gate_verdict(ratio)
            meta["infra_failure_gate"] = verdict
            if verdict == "not_computed":
                meta["infra_failure_note"] = (
                    trace.get("infra_failure_ratio_note")
                    or "infra_failure_ratio absent from the trace; the >=0.5 "
                       "gate did not run and this run is NOT certified healthy")
            elif verdict == "failed":
                meta["status"] = "error"
                meta["failure_class"] = "dead_backend"
                meta["error"] = (
                    f"{100 * ratio:.0f}% of MCP calls hit "
                    f"backend failures: {trace.get('infra_failures')}")

            # Persist the trace/runs row only AFTER the guard has settled
            # meta["status"], so they never record a stale "ok" for a run that
            # actually failed.
            trace["status"] = meta["status"]
            trace["error"] = meta.get("error")
            (cell_dir / "trace.json").write_text(json.dumps(trace, indent=2, default=str))
            traces_dir = root / "traces"
            traces_dir.mkdir(parents=True, exist_ok=True)
            (traces_dir / f"{run_id}.json").write_text(
                json.dumps(trace, indent=2, default=str))
            bs.append_runs_jsonl(root / "runs.jsonl", trace)
            (cell_dir / "run_meta.json").write_text(
                json.dumps(meta, indent=2, default=str))
        except Exception as exc:   # never let trace assembly lose the run
            (cell_dir / "trace_error.txt").write_text(traceback.format_exc())
            print(f"[warn] trace assembly failed: {type(exc).__name__}: {exc}")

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
    p.add_argument("--arm", default="A", help="run-matrix arm label (A/B/C/D)")
    p.add_argument("--effort", default=os.environ.get("EFFORT", "xhigh"),
                   choices=["low", "medium", "high", "xhigh", "max"],
                   help="reasoning depth (default xhigh). NOTE: the SDK's type "
                        "annotation omits 'xhigh', but the CLI supports it and "
                        "the value is forwarded verbatim — verified.")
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
          f"organism={task.get('organism', 'zebrafish')}, effort={a.effort})",
          flush=True)
    meta = asyncio.run(run_cell(task, rep, cell_dir, a.model, a.max_turns,
                                arm=a.arm, out_root=Path(a.out),
                                effort=a.effort))
    print(f"[{meta['status']}] {task['id']} rep{rep} "
          f"{meta['wall_seconds']}s turns={meta.get('num_turns')} "
          f"cost=${meta.get('total_cost_usd')} "
          f"schema_valid={meta.get('schema_valid')} "
          f"{meta.get('failure_class', '')}")
    if meta.get("schema_violations"):
        print(f"  schema violations: {meta['schema_violations']}")
    # Non-zero exit on failure so sacct/seff reflect reality.
    return 0 if meta["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
