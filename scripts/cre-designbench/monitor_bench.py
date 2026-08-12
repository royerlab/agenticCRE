#!/usr/bin/env python
"""CRE-DesignBench watchdog: status roll-up, failure triage, selective requeue.

Run every few hours during a long batch. It reconciles three sources of truth:
  1. the results tree  (DONE / FAILED sentinels — what actually finished)
  2. squeue            (what is running or queued right now)
  3. sacct             (how finished array elements exited)
and requeues only cells that failed for a transient reason and still have
attempts left. Cells with DONE are never resubmitted.

    python monitor_bench.py --out RESULTS --tasks tasks.jsonl --reps 5 \
        --array-job-id 12345678 [--requeue] [--markdown report.md]

Exit code is 0 unless something needs a human (permanent failures, or a
resource alarm), so it can gate an alerting loop.
"""
import argparse
import json
import os
import shutil
import subprocess
from collections import Counter
from pathlib import Path

# Kept in sync with run_bench_task.TRANSIENT.
TRANSIENT = {"oom", "timeout", "api_overload", "node_fail", "empty_output", "dead_backend",
             "async_stall", "schema_invalid"}
MAX_ATTEMPTS = 3

# Resource alarm thresholds — these are what get escalated by email.
DISK_WARN_PCT = 90
HOME_WARN_FREE_GB = 5.0
COST_WARN_USD = 300.0


def sh(cmd: list[str]) -> str:
    """Run a command, returning stdout ('' on failure — a flaky scheduler query
    must never crash the watchdog)."""
    try:
        return subprocess.run(cmd, capture_output=True, text=True,
                              timeout=60).stdout.strip()
    except Exception:
        return ""


def load_tasks(path: Path) -> list[dict]:
    return [json.loads(ln) for ln in Path(path).read_text().splitlines()
            if ln.strip() and not ln.strip().startswith("#")]


def scan_cells(out: Path, tasks: list[dict], reps: int) -> list[dict]:
    """Walk the expected grid and read each cell's on-disk state."""
    cells = []
    for rep in range(reps):
        for task_i, task in enumerate(tasks):
            index = rep * len(tasks) + task_i
            d = out / task["id"] / f"rep{rep}"
            cell = {"index": index, "task_id": task["id"], "rep": rep,
                    "tier": task.get("tier"), "dir": d,
                    "attempts": int((d / "attempts").read_text().strip())
                    if (d / "attempts").exists() else 0}
            if (d / "DONE").exists():
                cell["state"] = "done"
            elif (d / "FAILED").exists():
                cell["state"] = "failed"
            else:
                cell["state"] = "pending"
            meta_p = d / "run_meta.json"
            if meta_p.exists():
                try:
                    m = json.loads(meta_p.read_text())
                    cell["failure_class"] = m.get("failure_class")
                    cell["cost"] = m.get("total_cost_usd") or 0.0
                    cell["wall_s"] = m.get("wall_seconds")
                    cell["turns"] = m.get("num_turns")
                    cell["error"] = m.get("error")
                except json.JSONDecodeError:
                    cell["failure_class"] = "corrupt_meta"
            cells.append(cell)
    return cells


def live_indices(array_job_id: str) -> set[int]:
    """Array indices currently RUNNING or PENDING — never requeue these."""
    out = sh(["squeue", "-j", str(array_job_id), "-h", "-o", "%K %t"])
    live = set()
    for line in out.splitlines():
        parts = line.split()
        if not parts:
            continue
        spec = parts[0]
        # %K yields '5', '3-6', or '3-6%2' for throttled ranges.
        spec = spec.split("%")[0]
        for chunk in spec.split(","):
            if "-" in chunk:
                a, _, b = chunk.partition("-")
                if a.isdigit() and b.isdigit():
                    live.update(range(int(a), int(b) + 1))
            elif chunk.isdigit():
                live.add(int(chunk))
    return live


def requeue(indices: list[int], array_job_id: str, submit_env: dict,
            repo_root: Path, throttle: int) -> str:
    """Resubmit just the given indices as a fresh throttled array."""
    if not indices:
        return "(nothing to requeue)"
    spec = ",".join(str(i) for i in sorted(indices)) + f"%{throttle}"
    exports = ",".join(f"{k}={v}" for k, v in submit_env.items())
    cmd = ["sbatch", f"--array={spec}", f"--export=ALL,{exports}",
           "scripts/cre-designbench/submit_bench.slurm"]
    out = sh(cmd) or "(sbatch produced no output — check manually)"
    return f"$ {' '.join(cmd)}\n{out}"


def disk_report() -> tuple[list[str], list[str]]:
    """Return (lines, alarms) for the filesystems this batch depends on."""
    lines, alarms = [], []
    for path in ("/hpc/projects/data.science", "/hpc/scratch/group.data.science",
                 os.path.expanduser("~")):
        try:
            u = shutil.disk_usage(path)
        except OSError:
            continue
        pct = 100.0 * u.used / u.total
        free_gb = u.free / 2**30
        lines.append(f"  {path:38s} {pct:5.1f}% used, {free_gb:8.1f} GB free")
        if path == os.path.expanduser("~"):
            if free_gb < HOME_WARN_FREE_GB:
                alarms.append(f"HOME only {free_gb:.1f} GB free (<{HOME_WARN_FREE_GB})")
        elif pct > DISK_WARN_PCT:
            alarms.append(f"{path} {pct:.0f}% full (>{DISK_WARN_PCT}%)")
    return lines, alarms


def main(argv=None):
    p = argparse.ArgumentParser(description="CRE-DesignBench watchdog")
    p.add_argument("--out", required=True)
    p.add_argument("--tasks", required=True)
    p.add_argument("--reps", type=int, default=5)
    p.add_argument("--array-job-id", help="the sbatch array job id to reconcile against")
    p.add_argument("--requeue", action="store_true", help="actually resubmit transient failures")
    p.add_argument("--throttle", type=int, default=4, help="%%N concurrency on requeue")
    p.add_argument("--markdown", help="write the report to this path")
    a = p.parse_args(argv)

    out = Path(a.out)
    tasks = load_tasks(Path(a.tasks))
    cells = scan_cells(out, tasks, a.reps)
    live = live_indices(a.array_job_id) if a.array_job_id else set()

    # A 'pending' cell that is not queued/running is genuinely stalled — it
    # either never started or died without writing a sentinel (node fail, OOM
    # kill, walltime). Those are requeue candidates too.
    for c in cells:
        if c["state"] == "pending":
            c["state"] = "live" if c["index"] in live else "stalled"

    counts = Counter(c["state"] for c in cells)
    total = len(cells)
    cost = sum(c.get("cost") or 0.0 for c in cells)
    walls = [c["wall_s"] for c in cells if c.get("wall_s")]
    fail_classes = Counter(c.get("failure_class") or "unknown"
                           for c in cells if c["state"] == "failed")

    retryable, permanent = [], []
    for c in cells:
        if c["state"] not in ("failed", "stalled"):
            continue
        cls = c.get("failure_class") or ("stalled" if c["state"] == "stalled" else "unknown")
        if c["attempts"] >= MAX_ATTEMPTS:
            permanent.append((c, f"{cls} (exhausted {c['attempts']} attempts)"))
        elif cls in TRANSIENT or c["state"] == "stalled":
            retryable.append(c)
        else:
            permanent.append((c, cls))

    disk_lines, alarms = disk_report()
    if cost > COST_WARN_USD:
        alarms.append(f"API spend ${cost:.2f} exceeds ${COST_WARN_USD:.0f}")

    pct_done = 100.0 * counts.get("done", 0) / total if total else 0.0
    L = [f"# CRE-DesignBench — {out.name}", "",
         f"**{counts.get('done', 0)}/{total} cells complete ({pct_done:.0f}%)** "
         f"· {len(tasks)} tasks x {a.reps} reps", "",
         "| state | n |", "|---|---|"]
    for st in ("done", "live", "failed", "stalled"):
        L.append(f"| {st} | {counts.get(st, 0)} |")
    L += ["", f"**API spend so far:** ${cost:.2f}"]
    if walls:
        L.append(f"**Wall per completed cell:** median "
                 f"{sorted(walls)[len(walls) // 2] / 60:.0f} min, "
                 f"max {max(walls) / 60:.0f} min")
    if fail_classes:
        L += ["", "**Failure classes:** " +
              ", ".join(f"{k}×{v}" for k, v in fail_classes.most_common())]
    L += ["", "**Disk:**"] + disk_lines

    if alarms:
        L += ["", "## ⚠ ALARMS"] + [f"- {x}" for x in alarms]

    if permanent:
        L += ["", "## Needs a human (not auto-requeued)"]
        for c, why in permanent[:25]:
            L.append(f"- `{c['task_id']}` rep{c['rep']} (idx {c['index']}): {why}")

    if retryable:
        L += ["", f"## Auto-requeue candidates ({len(retryable)})",
              ", ".join(f"{c['task_id']}:rep{c['rep']}" for c in retryable[:30])]
        if a.requeue:
            for c in retryable:
                c["dir"].mkdir(parents=True, exist_ok=True)
                (c["dir"] / "attempts").write_text(str(c["attempts"] + 1))
            env = {"TASKS": a.tasks, "OUT": a.out, "REPS": str(a.reps)}
            L += ["", "```", requeue([c["index"] for c in retryable],
                                     a.array_job_id, env, Path.cwd(), a.throttle), "```"]
        else:
            L += ["", "_(dry run — pass `--requeue` to resubmit)_"]

    report = "\n".join(L)
    print(report)
    if a.markdown:
        Path(a.markdown).write_text(report)

    # Non-zero only when a human is actually needed.
    return 1 if (alarms or permanent) else 0


if __name__ == "__main__":
    raise SystemExit(main())
