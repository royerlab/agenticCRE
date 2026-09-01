#!/usr/bin/env python3.12
"""Unattended supervisor for a CRE-DesignBench array: retry, escalate, kill idle.

Does the job a human does while watching a batch, deterministically:

  * start every task at a SHORT wall, so a broken task fails in an hour, not six
  * on TIMEOUT, resubmit that task alone with the next wall on the ladder
  * on a transient failure (schema_invalid and friends), resubmit at the same size
  * kill a cell whose CPU time has not advanced across two polls -- genuinely
    parked, as opposed to quiet, which is what GPU-bound optimizer work looks like
  * stop after MAX_ATTEMPTS per task and say so rather than looping
  * email every transition into one thread

WHY A SHORT FIRST WALL. In the Phase D pilot every cell was given 6 h. One
finished in 4h20m, one failed at 5h35m, and one burned the full 6 h holding an
H200 while using six minutes of CPU. A 1 h first attempt would have surfaced all
three outcomes in a sixth of the GPU time, and only the genuinely long tasks
would ever have paid for a long wall.

WHY CPU TIME AND NOT LOG MTIME. Log mtime fooled a human observer repeatedly on
this batch: cells went silent for 30-90 minutes inside a single optimizer call
and looked hung when they were working. /proc CPU time separates the two, and
near-zero CPU over a whole poll interval is the only signal that means parked.

    python scripts/run4-triage/supervisor.py \
        --tasks scripts/cre-designbench/tasks/tasks_pilot.jsonl \
        --out /hpc/scratch/.../run4 --optimizer ledidi \
        --walls 1:00:00,2:00:00,4:00:00,8:00:00 --poll 600 \
        --email yang-joon.kim@czbiohub.org
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SEND = "/home/yang-joon-kim/.claude/plugins/cache/yangjun9095-plugins/email-report/1.0.0/scripts/send_report_email.py"
SEND = SEND.replace("yang-joon-kim", "yang-joon.kim")

# Kept deliberately in sync with monitor_bench.TRANSIENT, which already treats
# schema_invalid as retryable. Duplicated as a literal rather than imported so a
# refactor there cannot silently change what this loop retries.
TRANSIENT = {"oom", "timeout", "api_overload", "node_fail", "empty_output",
             "dead_backend", "async_stall", "schema_invalid"}


def sh(cmd: list[str]) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        return r.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def load_tasks(p: Path) -> list[str]:
    out = []
    for line in p.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            out.append(json.loads(line)["id"])
        except Exception:  # noqa: BLE001
            continue
    return out


def cell_state(out: Path, task: str) -> str:
    d = out / task / "rep0"
    if (d / "DONE").exists():
        return "DONE"
    if (d / "FAILED").exists():
        return "FAILED"
    return "none"


def failure_class(out: Path, task: str) -> str:
    """Read the runner's own verdict rather than guessing from exit codes."""
    m = out / task / "rep0" / "run_meta.json"
    if not m.exists():
        return "no_meta"
    try:
        j = json.loads(m.read_text())
    except Exception:  # noqa: BLE001
        return "unreadable_meta"
    if j.get("status") == "ok":
        return "ok"
    v = (j.get("schema_violations") or [])
    if v and any("feasibility_verdict" in str(x) for x in v):
        return "schema_invalid"
    return str(j.get("failure_class") or j.get("status") or "unknown")


def cpu_seconds(jobid: str) -> float | None:
    """Total CPU time so far, from sacct. None when sacct has nothing yet."""
    raw = sh(["sacct", "-j", jobid, "--format=TotalCPU", "-n", "-P"])
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        # formats: MM:SS.mmm | HH:MM:SS | D-HH:MM:SS
        try:
            days = 0
            if "-" in line:
                d, line = line.split("-", 1)
                days = int(d)
            parts = [float(x) for x in line.split(":")]
            while len(parts) < 3:
                parts.insert(0, 0.0)
            return days * 86400 + parts[0] * 3600 + parts[1] * 60 + parts[2]
        except ValueError:
            continue
    return None


def tool_events(out: Path, task: str) -> int:
    """Count tool_start events written by this cell, as a progress counter.

    Flat CPU alone is NOT evidence of a hang. A cell that has delegated to a
    sub-agent, or is waiting on an API round-trip, burns almost no CPU while
    making real progress -- and this is exactly what killed two healthy cells on
    2026-09-01, both of which had just logged "delegate to the ML scientist"
    moments before being cancelled. Only flat CPU *and* no new tool events
    together mean parked.
    """
    n = 0
    for f in (out / task / "rep0").glob("session_*/tool_calls.jsonl"):
        try:
            with open(f, encoding="utf-8", errors="replace") as fh:
                n += sum(1 for line in fh if '"tool_start"' in line)
        except OSError:
            continue
    return n


def submit(task_ids: list[str], tasks_file: Path, out: Path, wall: str,
           optimizer: str, mem: str, throttle: int, tag: str = "main") -> str | None:
    """Submit exactly these tasks as their own one-line task file + array."""
    sub = out / ".supervisor"
    sub.mkdir(parents=True, exist_ok=True)
    tf = sub / f"tasks_{tag}_{'_'.join(task_ids)}.jsonl"
    keep = [l for l in tasks_file.read_text().splitlines()
            if l.strip() and not l.startswith("#")
            and json.loads(l)["id"] in set(task_ids)]
    tf.write_text("\n".join(keep) + "\n")
    env = {"TASKS": str(tf), "OUT": str(out), "REPS": "1",
           "AGENTICCRE_SLURM_OUTPUT_DIR": str(out.parent),
           "AGENTICCRE_DEFAULT_OPTIMIZER": optimizer}
    cmd = ["sbatch", "--parsable", f"--array=0-{len(keep)-1}%{throttle}",
           f"--time={wall}", f"--mem={mem}",
           f"--export=ALL,{','.join(f'{k}={v}' for k, v in env.items())}",
           "scripts/cre-designbench/submit_bench.slurm"]
    jid = sh(cmd)
    print(f"[submit] {task_ids} wall={wall} mem={mem} opt={optimizer} -> job {jid or 'FAILED'}", flush=True)
    return jid or None


def mail(to: str | None, subject: str, thread: Path, stage: str, body: str) -> None:
    if not to or not Path(SEND).exists():
        return
    f = Path("/tmp") / f"sup_{int(time.time())}.txt"
    f.write_text(body)
    sh([sys.executable, SEND, "--to", to, "--subject", subject, "--stage", stage,
        "--body-file", str(f), "--thread-file", str(thread)])
    f.unlink(missing_ok=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--optimizer", default="ledidi")
    ap.add_argument("--walls", default="1:00:00,2:00:00,4:00:00,8:00:00",
                    help="escalation ladder; attempt N uses the Nth entry")
    ap.add_argument("--mem", default="16G")
    ap.add_argument("--poll", type=int, default=600)
    ap.add_argument("--throttle", type=int, default=6)
    ap.add_argument("--max-attempts", type=int, default=3)
    ap.add_argument("--email")
    ap.add_argument("--subject", default="CRE-DesignBench Run4 (Phase D)")
    ap.add_argument("--tag", default="main",
                    help="namespaces the state file so two supervisors can share one --out")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    walls = [w.strip() for w in a.walls.split(",") if w.strip()]
    tasks = load_tasks(a.tasks)
    thread = a.out.parent / ".email-report-thread"
    state_f = a.out / ".supervisor" / f"state_{a.tag}.json"
    state_f.parent.mkdir(parents=True, exist_ok=True)
    st = json.loads(state_f.read_text()) if state_f.exists() else {}
    for t in tasks:
        st.setdefault(t, {"attempts": 0, "job": None, "cpu": None, "events": None, "flat": 0, "final": None})

    print(f"[supervisor] {len(tasks)} tasks, ladder={walls}, poll={a.poll}s, "
          f"optimizer={a.optimizer}, max_attempts={a.max_attempts}", flush=True)
    if a.dry_run:
        print("[dry-run] would submit:", tasks)
        return 0

    while True:
        pending = [t for t in tasks if not st[t]["final"]]
        if not pending:
            break

        # --- submit anything not currently in flight -------------------------
        # Belt and braces against the duplicate-submission bug: ask squeue what is
        # actually in flight rather than trusting the state file alone. A restarted
        # supervisor with lost state would otherwise resubmit running cells.
        live_ids = set()
        for line in sh(["squeue", "-u", os.environ.get("USER", ""), "-h", "-r", "-o", "%i"]).splitlines():
            live_ids.add(line.strip())
        to_start = [t for t in pending if not st[t]["job"]
                    and st[t]["attempts"] < a.max_attempts
                    and not any(str(st[t].get("job") or "@none@") == j for j in live_ids)]
        already = [t for t in pending if st[t]["job"] and str(st[t]["job"]) in live_ids]
        if already:
            print(f"[skip] already in flight, not resubmitting: {' '.join(already)}", flush=True)
        if to_start:
            wall = walls[min(max(st[to_start[0]]["attempts"], 0), len(walls) - 1)]
            # Group only tasks on the same rung, so one long task cannot drag
            # a short one onto an oversized wall.
            rung = [t for t in to_start
                    if walls[min(st[t]["attempts"], len(walls) - 1)] == wall]
            jid = submit(rung, a.tasks, a.out, wall, a.optimizer, a.mem, a.throttle, a.tag)
            for i, t in enumerate(rung):
                st[t]["attempts"] += 1
                st[t]["job"] = f"{jid}_{i}" if jid else None
                st[t]["cpu"] = None
                st[t]["flat"] = 0

        # Persist BEFORE sleeping. State was previously written only at the end of
        # a poll cycle, so a supervisor restarted inside its first 600 s came up
        # with empty state and resubmitted cells already in flight. That happened
        # on 2026-09-01 and produced 52 array elements for 37 tasks, with ten cells
        # holding two concurrent runs writing the same directory.
        state_f.write_text(json.dumps(st, indent=1))

        time.sleep(a.poll)

        # --- reconcile -------------------------------------------------------
        for t in pending:
            jid = st[t]["job"]
            sentinel = cell_state(a.out, t)
            if sentinel == "DONE":
                st[t]["final"] = "DONE"
                mail(a.email, a.subject, thread, f"{t} DONE (attempt {st[t]['attempts']})",
                     f"{t} finished cleanly on attempt {st[t]['attempts']}.\n"
                     f"Artifacts: {a.out / t / 'rep0'}\n")
                continue

            state = sh(["sacct", "-j", str(jid), "--format=State", "-n", "-P"]).splitlines() if jid else []
            state = [s.strip() for s in state if s.strip()]
            head = state[0] if state else ""

            if "RUNNING" in head:
                # Parked-vs-quiet, decided on CPU time rather than log mtime.
                cur = cpu_seconds(str(jid))
                prev = st[t]["cpu"]
                ev, prev_ev = tool_events(a.out, t), st[t].get("events")
                cpu_flat = cur is not None and prev is not None and cur - prev < 1.0
                # A cell is parked only if BOTH its CPU time and its tool-event
                # count stand still. Either alone is a normal quiet phase.
                ev_flat = prev_ev is not None and ev <= prev_ev
                if cpu_flat and ev_flat:
                    st[t]["flat"] += 1
                    if st[t]["flat"] >= 2:
                        print(f"[kill] {t} job {jid}: CPU flat AND no new tool "
                              f"events over {2 * a.poll}s -> parked, cancelling", flush=True)
                        sh(["scancel", str(jid)])
                        mail(a.email, a.subject, thread, f"{t} killed (parked)",
                             f"{t} was cancelled: CPU time did not advance over "
                             f"{2 * a.poll}s, so it was parked rather than working.\n"
                             f"It will be resubmitted if attempts remain "
                             f"({st[t]['attempts']}/{a.max_attempts} used).\n")
                        st[t]["job"] = None
                else:
                    if st[t]["flat"]:
                        print(f"[alive] {t}: cpu_flat={cpu_flat} events={ev} "
                              f"(was {prev_ev}) -> not parked, counter reset", flush=True)
                    st[t]["flat"] = 0
                if cur is not None:
                    st[t]["cpu"] = cur
                st[t]["events"] = ev
                continue

            if head and any(k in head for k in ("TIMEOUT", "FAILED", "CANCELLED", "NODE_FAIL", "OUT_OF")):
                cls = failure_class(a.out, t) if sentinel == "FAILED" else "timeout"
                nxt = st[t]["attempts"]  # already incremented, so this indexes the NEXT rung
                if st[t]["attempts"] >= a.max_attempts:
                    st[t]["final"] = f"GAVE UP after {a.max_attempts} ({cls})"
                    mail(a.email, a.subject, thread, f"{t} GAVE UP ({cls})",
                         f"{t} exhausted {a.max_attempts} attempts. Last class: {cls}.\n"
                         f"This needs a human. Artifacts: {a.out / t / 'rep0'}\n")
                elif cls in TRANSIENT or cls in ("timeout", "no_meta"):
                    wall = walls[min(nxt, len(walls) - 1)]
                    print(f"[retry] {t}: {cls} -> attempt {nxt+1} at wall {wall}", flush=True)
                    mail(a.email, a.subject, thread, f"{t} retry {nxt+1} ({cls})",
                         f"{t} failed with class '{cls}' and is being retried.\n"
                         f"Attempt {nxt+1} of {a.max_attempts}, wall {wall}"
                         f"{' (escalated)' if cls == 'timeout' else ' (same size)'}.\n")
                    st[t]["job"] = None
                else:
                    st[t]["final"] = f"HELD ({cls})"
                    mail(a.email, a.subject, thread, f"{t} HELD ({cls})",
                         f"{t} failed with class '{cls}', which is NOT in the retry set, "
                         f"so it was not resubmitted.\nThis is deliberate: an unclassified "
                         f"failure repeated three times is three times the cost and no new "
                         f"information.\nArtifacts: {a.out / t / 'rep0'}\n")

        state_f.write_text(json.dumps(st, indent=1))

    print("\n[supervisor] all tasks terminal:")
    for t in tasks:
        print(f"   {t:4s} {st[t]['final']}  (attempts {st[t]['attempts']})")
    state_f.write_text(json.dumps(st, indent=1))
    done = [t for t in tasks if st[t]["final"] == "DONE"]
    mail(a.email, a.subject, thread, f"supervisor finished: {len(done)}/{len(tasks)} DONE",
         "Supervisor has stopped; every task reached a terminal state.\n\n"
         + "\n".join(f"  {t:4s} {st[t]['final']}  (attempts {st[t]['attempts']})" for t in tasks)
         + f"\n\nRun root: {a.out}\n")
    return 0 if len(done) == len(tasks) else 1


if __name__ == "__main__":
    sys.exit(main())
