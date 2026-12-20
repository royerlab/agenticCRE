#!/usr/bin/env python3
"""Run a command and record what it costs in machine time.

The agent writes its dollar cost and its token counts when the design call
returns (``FileLoggingHooks.end_session``). A run that is killed, or that dies
on the MCP idle ceiling, therefore leaves no cost record at all, and no record
of CPU, memory or GPU use ever existed. See issue #825.

This wrapper sits outside the run. It starts the command as a child, samples
the whole process tree on a fixed interval, and appends one JSON line per
sample. Each line is flushed as it is written, so a kill loses at most the
interval. The summary is written from a signal handler as well as from the
normal exit path, so a killed run still gets one.

Usage::

    python3 scripts/run_with_resource_log.py --out run_logs -- agenticcre design ...

Dependencies: the standard library and ``ps``. The first-example path is a
clean ``pip install`` on a laptop, so this file must not import psutil.
"""

from __future__ import annotations

import argparse
import json
import os
import resource
import shutil
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

# ru_maxrss is in kilobytes on Linux and in bytes on macOS. getrusage does not
# say which, so the platform decides, and a wrong factor of 1024 reads as a
# plausible number rather than as an error.
_MAXRSS_TO_BYTES = 1 if sys.platform == "darwin" else 1024


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _process_tree(root_pid: int) -> List[int]:
    """Return root_pid and every descendant of it, as ps reports them.

    ps is used rather than psutil because this script runs in the user's own
    install, which carries no extra dependency.
    """
    try:
        out = subprocess.run(
            ["ps", "-eo", "pid=,ppid="],
            capture_output=True, text=True, timeout=20, check=False,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return [root_pid]

    children: Dict[int, List[int]] = {}
    for line in out.splitlines():
        parts = line.split()
        if len(parts) != 2:
            continue
        try:
            pid, ppid = int(parts[0]), int(parts[1])
        except ValueError:
            continue
        children.setdefault(ppid, []).append(pid)

    seen: List[int] = []
    stack = [root_pid]
    while stack:
        pid = stack.pop()
        if pid in seen:
            continue
        seen.append(pid)
        stack.extend(children.get(pid, []))
    return seen


def _cpu_seconds(field: str) -> float:
    """Parse one ps TIME field. ps prints [[dd-]hh:]mm:ss."""
    days = 0
    if "-" in field:
        day_part, field = field.split("-", 1)
        try:
            days = int(day_part)
        except ValueError:
            # A field this function cannot read must not stop the sampler. One
            # unreadable process is worth less than the rest of the run.
            return 0.0
    parts = field.split(":")
    try:
        nums = [float(p) for p in parts]
    except ValueError:
        return 0.0
    seconds = 0.0
    for num in nums:
        seconds = seconds * 60 + num
    return seconds + days * 86400


def _sample_tree(pids: List[int]) -> Dict[str, Any]:
    """Summed RSS and CPU seconds over the process tree."""
    if not pids:
        return {"n_processes": 0, "rss_bytes": 0, "cpu_seconds": 0.0}
    try:
        out = subprocess.run(
            ["ps", "-o", "pid=,rss=,time=", "-p", ",".join(str(p) for p in pids)],
            capture_output=True, text=True, timeout=20, check=False,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return {"n_processes": 0, "rss_bytes": 0, "cpu_seconds": 0.0}

    rss_kb = 0
    cpu = 0.0
    n = 0
    for line in out.splitlines():
        parts = line.split()
        if len(parts) != 3:
            continue
        try:
            rss_kb += int(parts[1])
        except ValueError:
            continue
        cpu += _cpu_seconds(parts[2])
        n += 1
    # ps reports RSS in kilobytes on both Linux and macOS.
    return {"n_processes": n, "rss_bytes": rss_kb * 1024, "cpu_seconds": round(cpu, 2)}


def _sample_gpu() -> Optional[List[Dict[str, Any]]]:
    """Per-GPU use, or None when no GPU reading was obtained.

    The return code is not the test. On a login node with no attached device,
    nvidia-smi prints "NVIDIA-SMI has failed because it couldn't communicate
    with the NVIDIA driver" on stdout and still exits 0. A parsed row is the
    only evidence that a GPU answered, so this returns None unless at least
    one row parses.
    """
    if shutil.which("nvidia-smi") is None:
        return None
    try:
        out = subprocess.run(
            ["nvidia-smi",
             "--query-gpu=index,utilization.gpu,memory.used,memory.total",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=20, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    gpus = []
    for line in out.stdout.strip().splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) != 4:
            continue
        try:
            gpus.append({
                "index": int(parts[0]),
                "utilization_pct": float(parts[1]),
                "memory_used_mb": float(parts[2]),
                "memory_total_mb": float(parts[3]),
            })
        except ValueError:
            continue
    return gpus or None


def _machine() -> Dict[str, Any]:
    info: Dict[str, Any] = {
        "platform": sys.platform,
        "cpu_count": os.cpu_count(),
        "hostname": os.uname().nodename,
    }
    for name, key in (("SC_PAGE_SIZE", "SC_PAGE_SIZE"), ("SC_PHYS_PAGES", "SC_PHYS_PAGES")):
        try:
            info[name.lower()] = os.sysconf(key)
        except (ValueError, OSError):
            info[name.lower()] = None
    page, pages = info.get("sc_page_size"), info.get("sc_phys_pages")
    info["total_memory_bytes"] = page * pages if page and pages else None
    for var in ("SLURM_JOB_ID", "SLURM_JOB_GPUS", "CUDA_VISIBLE_DEVICES"):
        if os.environ.get(var):
            info[var.lower()] = os.environ[var]
    return info


class Recorder:
    def __init__(self, out_dir: Path, interval: float, command: List[str]):
        self.out_dir = out_dir
        self.interval = interval
        self.command = command
        self.samples_path = out_dir / "resource_samples.jsonl"
        self.summary_path = out_dir / "resource_summary.json"
        self.start_wall = time.time()
        self.start_monotonic = time.monotonic()
        self.peak_rss_bytes = 0
        self.peak_processes = 0
        self.peak_gpu_memory_mb = 0.0
        self.peak_gpu_utilization_pct = 0.0
        self.gpu_seen = False
        self.n_samples = 0
        self.ended_by_signal: Optional[str] = None

    def record(self, sample: Dict[str, Any]) -> None:
        self.n_samples += 1
        self.peak_rss_bytes = max(self.peak_rss_bytes, sample["rss_bytes"])
        self.peak_processes = max(self.peak_processes, sample["n_processes"])
        for gpu in sample.get("gpu") or []:
            self.gpu_seen = True
            self.peak_gpu_memory_mb = max(self.peak_gpu_memory_mb, gpu["memory_used_mb"])
            self.peak_gpu_utilization_pct = max(
                self.peak_gpu_utilization_pct, gpu["utilization_pct"])
        with open(self.samples_path, "a") as handle:
            handle.write(json.dumps(sample) + "\n")
            handle.flush()
            os.fsync(handle.fileno())

    def write_summary(self, *, exit_code: Optional[int], ended_by: str,
                      last_cpu_seconds: float) -> None:
        """Write the summary. Call it as often as you like; the last wins.

        A signal handler calls this as soon as the signal arrives, so a
        wrapper that is then killed outright still leaves a summary. A wrapper
        that lives on keeps sampling, so its later call holds more samples and
        must overwrite the handler's copy. ``ended_by_signal`` carries the
        cause across both calls.
        """
        if self.ended_by_signal:
            ended_by = self.ended_by_signal
        rusage = resource.getrusage(resource.RUSAGE_CHILDREN)
        summary = {
            "command": self.command,
            "started_at": datetime.fromtimestamp(self.start_wall, timezone.utc).isoformat(),
            "ended_at": _now_iso(),
            "wall_seconds": round(time.monotonic() - self.start_monotonic, 2),
            "exit_code": exit_code,
            "ended_by": ended_by,
            "n_samples": self.n_samples,
            "sample_interval_seconds": self.interval,
            "peak_rss_bytes": self.peak_rss_bytes,
            "peak_rss_gib": round(self.peak_rss_bytes / 1024 ** 3, 3),
            "peak_processes": self.peak_processes,
            "sampled_cpu_seconds": round(last_cpu_seconds, 2),
            "rusage_children_user_seconds": round(rusage.ru_utime, 2),
            "rusage_children_system_seconds": round(rusage.ru_stime, 2),
            "rusage_children_maxrss_bytes": rusage.ru_maxrss * _MAXRSS_TO_BYTES,
            "gpu_present": self.gpu_seen,
            "peak_gpu_memory_mb": self.peak_gpu_memory_mb if self.gpu_seen else None,
            "peak_gpu_utilization_pct": (
                self.peak_gpu_utilization_pct if self.gpu_seen else None),
            "machine": _machine(),
            "note": (
                "peak_rss_bytes and sampled_cpu_seconds come from ps over the process "
                "tree on a fixed interval, so a spike shorter than the interval is "
                "missed. rusage_children_* come from getrusage and cover every child "
                "that was reaped. gpu figures are whole-device, not per-process: "
                "another job on the same GPU raises them."
            ),
        }
        with open(self.summary_path, "w") as handle:
            json.dump(summary, handle, indent=2)
            handle.flush()
            os.fsync(handle.fileno())


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run a command and record its CPU, memory and GPU use.")
    parser.add_argument("--out", required=True,
                        help="Directory for resource_samples.jsonl and resource_summary.json")
    parser.add_argument("--interval", type=float, default=5.0,
                        help="Seconds between samples. Default 5.")
    parser.add_argument("--label", default=None,
                        help="A name for this run, copied into the summary.")
    parser.add_argument("command", nargs=argparse.REMAINDER,
                        help="The command, after --")
    args = parser.parse_args(argv)

    command = args.command
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        parser.error("give the command after --")
    if args.interval <= 0:
        parser.error("--interval must be above 0")

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    recorder = Recorder(out_dir, args.interval, command)
    if args.label:
        (out_dir / "resource_label.txt").write_text(args.label + "\n")

    child = subprocess.Popen(command)
    last_cpu = 0.0
    forwarded = {"signal": None}

    def _forward(signum, _frame):
        forwarded["signal"] = signum
        recorder.ended_by_signal = (
            f"signal {signal.Signals(signum).name} reached the wrapper")
        recorder.write_summary(
            exit_code=None,
            ended_by=recorder.ended_by_signal,
            last_cpu_seconds=last_cpu,
        )
        try:
            child.send_signal(signum)
        except OSError:
            pass

    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, _forward)

    try:
        while True:
            pids = _process_tree(child.pid)
            tree = _sample_tree(pids)
            last_cpu = tree["cpu_seconds"]
            sample = {
                "t": _now_iso(),
                "elapsed_seconds": round(time.monotonic() - recorder.start_monotonic, 2),
                **tree,
                "gpu": _sample_gpu(),
            }
            recorder.record(sample)
            try:
                child.wait(timeout=args.interval)
                break
            except subprocess.TimeoutExpired:
                continue
    finally:
        code = child.poll()
        if code is None:
            try:
                code = child.wait(timeout=30)
            except subprocess.TimeoutExpired:
                code = None
        ended = "command returned"
        if code is not None and code < 0:
            ended = f"child killed by signal {-code}"
        # This overwrites any summary the signal handler wrote, because it
        # counts every sample taken while the run was dying. write_summary
        # keeps the signal as the cause.
        recorder.write_summary(exit_code=code, ended_by=ended, last_cpu_seconds=last_cpu)

    return code if code is not None else 1


if __name__ == "__main__":
    sys.exit(main())
