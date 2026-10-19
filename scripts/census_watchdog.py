#!/usr/bin/env python3
"""Bound one child process by wall time and its own /proc VmRSS measurement.

This is a per-process RSS cap, not a subprocess-tree or cgroup memory cap.
"""
from __future__ import annotations

import argparse
import math
import os
import pathlib
import signal
import subprocess
import sys
import time


def rss_bytes(pid: int):
    """Return VmRSS bytes; None only when the process exited during inspection."""
    try:
        lines = pathlib.Path(f"/proc/{pid}/status").read_text().splitlines()
    except FileNotFoundError:
        return None
    except (PermissionError, OSError) as exc:
        raise RuntimeError(f"cannot read /proc/{pid}/status: {exc}") from exc
    for line in lines:
        if line.startswith("VmRSS:"):
            return int(line.split()[1]) * 1024
    raise RuntimeError(f"/proc/{pid}/status has no VmRSS field; refusing to run unbounded")


class WatchdogSignal(Exception):
    def __init__(self, signum: int):
        self.signum = signum


def signal_watchdog(signum, _frame):
    raise WatchdogSignal(signum)


def stop_group(proc: subprocess.Popen) -> None:
    # Signal the process group even if its leader already exited: descendants
    # can outlive it. Escalate after grace even if wait() saw the leader exit.
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        pass
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    if proc.poll() is None:
        proc.wait()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--timeout", type=float, default=360)
    parser.add_argument("--max-rss-gib", type=float, default=6)
    parser.add_argument("--log", type=pathlib.Path, required=True)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error("--timeout must be finite and positive")
    if not math.isfinite(args.max_rss_gib) or args.max_rss_gib <= 0:
        parser.error("--max-rss-gib must be finite and positive")
    if not command:
        parser.error("provide command after --")

    args.log.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    for key in ("LD_LIBRARY_PATH", "PYTHONPATH", "PYTHONHOME", "CONDA_PREFIX"):
        env.pop(key, None)
    env.update({"OMP_NUM_THREADS": "2", "OPENBLAS_NUM_THREADS": "2",
                "MKL_NUM_THREADS": "2", "NUMEXPR_NUM_THREADS": "2",
                "PYTHONPATH": str(pathlib.Path(__file__).resolve().parents[1] / "src")})
    start = time.monotonic()
    max_rss = 0
    reason = None
    status = None
    signal.signal(signal.SIGTERM, signal_watchdog)
    signal.signal(signal.SIGINT, signal_watchdog)
    with args.log.open("w") as log:
        log.write(f"watchdog_started command={command!r} timeout_s={args.timeout} "
                  f"max_rss_bytes={int(args.max_rss_gib * 1024**3)} "
                  "rss_scope=child_process_only not_process_tree_or_cgroup\n")
        log.flush()
        proc = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT,
                                env=env, start_new_session=True)
        try:
            while proc.poll() is None:
                try:
                    rss = rss_bytes(proc.pid)
                except RuntimeError as exc:
                    if proc.poll() is not None:
                        break
                    reason = "rss_measurement_error"
                    log.write(f"watchdog_error {exc}\n")
                    log.flush()
                    break
                if rss is None:
                    if proc.poll() is not None:
                        continue
                    reason = "rss_measurement_error"
                    log.write("watchdog_error process is active but /proc status disappeared; refusing to run unbounded\n")
                    log.flush()
                    break
                max_rss = max(max_rss, rss)
                elapsed = time.monotonic() - start
                if rss is not None and rss > args.max_rss_gib * 1024**3:
                    reason = "rss_limit"
                    break
                if elapsed > args.timeout:
                    reason = "timeout"
                    break
                time.sleep(0.25)
        except WatchdogSignal as exc:
            reason = f"signal_{exc.signum}"
            status = 128 + exc.signum
        except BaseException:
            reason = "watchdog_exception"
            raise
        finally:
            stop_group(proc)
            child_status = proc.wait()
            if status is None:
                status = child_status
            log.write(f"watchdog_finished status={status} reason={reason} "
                      f"elapsed_s={time.monotonic()-start:.3f} max_rss_bytes={max_rss}\n")
            log.flush()
    print(f"status={status} reason={reason} elapsed_s={time.monotonic()-start:.3f} "
          f"max_rss_bytes={max_rss} rss_scope=child_process_only log={args.log}")
    if reason == "timeout":
        return 124
    if reason == "rss_limit":
        return 137
    if reason == "rss_measurement_error":
        return 125
    return status


if __name__ == "__main__":
    raise SystemExit(main())
