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

Dependencies: the standard library and ``ps``. Machine readings use Linux
``/proc``, macOS ``sysctl`` / ``vm_stat`` and ``nvidia-smi`` when available.
The first-example path is a clean laptop install, so no Python extras are needed.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import platform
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


def _sample_datetime(stamp: Any) -> Optional[datetime]:
    if not isinstance(stamp, str):
        return None
    try:
        # Python 3.10's fromisoformat does not yet recognize the UTC suffix Z.
        dt = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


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


def _gpu_rows(fields: str) -> List[List[str]]:
    """Query GPU fields. Callers must validate each row before counting a GPU.

    The return code is not the test. On a login node with no attached device,
    nvidia-smi prints "NVIDIA-SMI has failed because it couldn't communicate
    with the NVIDIA driver" on stdout and still exits 0.
    """
    if shutil.which("nvidia-smi") is None:
        return []
    try:
        out = subprocess.run(
            ["nvidia-smi", f"--query-gpu={fields}", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=20, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    return [[p.strip() for p in line.split(",")] for line in out.stdout.splitlines()]


def _detect_gpu_models() -> Optional[List[Dict[str, Any]]]:
    models = []
    for parts in _gpu_rows("name,memory.total"):
        if len(parts) != 2 or not parts[0]:
            continue
        try:
            memory = float(parts[1])
        except ValueError:
            continue
        if math.isfinite(memory) and memory > 0:
            models.append({"name": parts[0], "memory_total_mb": memory})
    return models or None


def _sample_gpu() -> Optional[List[Dict[str, Any]]]:
    """Per-GPU use, or None when no GPU reading was obtained."""
    gpus = []
    for parts in _gpu_rows("index,utilization.gpu,memory.used,memory.total"):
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


def _parse_vm_stat(text: str) -> Dict[str, Any]:
    """Parse macOS ``vm_stat`` output into bytes and raw counters.

    Issue #813 asks for machine-wide memory pressure during a long optimizer
    call, because a process that is starved and a process doing more work look
    identical without it. The page counters are cumulative since boot, so a
    reader takes the difference between two samples.
    """
    page_size = 4096
    first = text.splitlines()[0] if text else ""
    if "page size of" in first:
        try:
            page_size = int(first.split("page size of")[1].split("bytes")[0].strip())
        except (IndexError, ValueError):
            page_size = 4096
    wanted = {
        "Pages free": "pages_free",
        "Pages active": "pages_active",
        "Pages inactive": "pages_inactive",
        "Pages speculative": "pages_speculative",
        "Pages wired down": "pages_wired",
        "Pages occupied by compressor": "pages_compressed",
        "Pageins": "pageins_total",
        "Pageouts": "pageouts_total",
        "Swapins": "swapins_total",
        "Swapouts": "swapouts_total",
    }
    out: Dict[str, Any] = {"page_size_bytes": page_size}
    for line in text.splitlines()[1:]:
        if ":" not in line:
            continue
        label, _, value = line.partition(":")
        key = wanted.get(label.strip())
        if key is None:
            continue
        try:
            out[key] = int(value.strip().rstrip("."))
        except ValueError:
            continue
    for pages_key, bytes_key in (("pages_free", "free_bytes"),
                                 ("pages_wired", "wired_bytes"),
                                 ("pages_compressed", "compressed_bytes")):
        if pages_key in out:
            out[bytes_key] = out[pages_key] * page_size
    return out


def _parse_swapusage(text: str) -> Dict[str, Any]:
    """Parse ``sysctl -n vm.swapusage``: total, used and free in megabytes."""
    out: Dict[str, Any] = {}
    for field in ("total", "used", "free"):
        marker = field + " = "
        if marker not in text:
            continue
        piece = text.split(marker, 1)[1].split()[0]
        try:
            out["swap_" + field + "_mb"] = float(piece.rstrip("M"))
        except ValueError:
            continue
    return out


def _parse_proc_meminfo(text: str) -> Dict[str, Any]:
    """Parse /proc/meminfo. Values are kilobytes."""
    wanted = {"MemTotal": "mem_total_bytes", "MemAvailable": "mem_available_bytes",
              "SwapTotal": "swap_total_bytes", "SwapFree": "swap_free_bytes"}
    out: Dict[str, Any] = {}
    for line in text.splitlines():
        label, _, value = line.partition(":")
        key = wanted.get(label.strip())
        if key is None:
            continue
        try:
            out[key] = int(value.split()[0]) * 1024
        except (ValueError, IndexError):
            continue
    if "swap_total_bytes" in out and "swap_free_bytes" in out:
        out["swap_used_bytes"] = out["swap_total_bytes"] - out["swap_free_bytes"]
    return out


def _parse_proc_vmstat(text: str) -> Dict[str, Any]:
    """Parse the paging counters of /proc/vmstat. Cumulative since boot."""
    wanted = {"pswpin": "swapins_total", "pswpout": "swapouts_total",
              "pgmajfault": "major_faults_total", "pgpgin": "pageins_total",
              "pgpgout": "pageouts_total"}
    out: Dict[str, Any] = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) != 2:
            continue
        key = wanted.get(parts[0])
        if key is None:
            continue
        try:
            out[key] = int(parts[1])
        except ValueError:
            continue
    return out


def _sample_system() -> Dict[str, Any]:
    """Machine-wide memory and paging, so starvation is separable from work.

    A process that is paging and a process doing more work look the same in
    the process tree alone. Issue #813 lost a 7.7x slowdown for want of this.
    """
    if sys.platform == "darwin":
        out: Dict[str, Any] = {}
        try:
            text = subprocess.run(["vm_stat"], capture_output=True, text=True,
                                  timeout=20, check=False).stdout
            out.update(_parse_vm_stat(text))
        except (OSError, subprocess.SubprocessError):
            pass
        try:
            swap = subprocess.run(["sysctl", "-n", "vm.swapusage"], capture_output=True,
                                  text=True, timeout=20, check=False).stdout
            out.update(_parse_swapusage(swap))
        except (OSError, subprocess.SubprocessError):
            pass
        return out
    out = {}
    for path, parser in (("/proc/meminfo", _parse_proc_meminfo),
                         ("/proc/vmstat", _parse_proc_vmstat)):
        try:
            with open(path) as handle:
                out.update(parser(handle.read()))
        except OSError:
            continue
    return out


def _sample_all_processes(top_n: int = 5) -> Dict[str, Any]:
    """Machine-wide process count, summed RSS, and the heaviest few.

    Issue #813 asks for every process, not only the worker's tree, because the
    thing that starves a run is usually not in its own tree. An aborted MCP
    call keeps running (#772), so the orphan it leaves is outside the tree of
    whatever the agent starts next.
    """
    try:
        out = subprocess.run(["ps", "-eo", "pid=,rss=,comm="], capture_output=True,
                             text=True, timeout=25, check=False).stdout
    except (OSError, subprocess.SubprocessError):
        return {}
    rows = []
    total_kb = 0
    for line in out.splitlines():
        parts = line.split(None, 2)
        if len(parts) < 3:
            continue
        try:
            rss_kb = int(parts[1])
        except ValueError:
            continue
        total_kb += rss_kb
        rows.append((rss_kb, parts[0], parts[2].strip()))
    rows.sort(reverse=True)
    return {
        "n_processes_machine": len(rows),
        "rss_bytes_machine": total_kb * 1024,
        "top_rss": [{"pid": int(pid), "rss_bytes": kb * 1024, "comm": comm}
                    for kb, pid, comm in rows[:top_n]],
    }


def _parse_proc_cpuinfo(text: str) -> Optional[str]:
    """The first nonempty Linux CPU model name, if this architecture reports it."""
    for line in text.splitlines():
        key, _, value = line.partition(":")
        if key.strip() == "model name" and value.strip():
            return value.strip()
    return None


def _parse_proc_cpuinfo_physical_cores(text: str) -> Optional[int]:
    """Count each socket/core pair once, even when several threads share it."""
    cores = set()
    socket_id = core_id = None
    for line in text.splitlines():
        key, _, value = line.partition(":")
        key, value = key.strip(), value.strip()
        if not key or key == "processor":
            socket_id = core_id = None
        elif key == "physical id" and value.isdecimal():
            socket_id = int(value)
        elif key == "core id" and value.isdecimal():
            core_id = int(value)
        if socket_id is not None and core_id is not None:
            cores.add((socket_id, core_id))
            socket_id = core_id = None
    return len(cores) or None


def _proc_cpuinfo() -> str:
    try:
        return Path("/proc/cpuinfo").read_text(errors="replace")
    except OSError:
        return ""


def _sysctl(key: str) -> Optional[str]:
    try:
        result = subprocess.run(["sysctl", "-n", key], capture_output=True, text=True,
                                timeout=20, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout.strip() or None


def _positive_int(value: Optional[str]) -> Optional[int]:
    try:
        number = int(value or "")
    except ValueError:
        return None
    return number if number > 0 else None


def _detect_cpu_brand() -> Optional[str]:
    if sys.platform == "darwin":
        return _sysctl("machdep.cpu.brand_string")
    if sys.platform == "linux":
        return _parse_proc_cpuinfo(_proc_cpuinfo())
    return None


def _detect_physical_cpus() -> Optional[int]:
    if sys.platform == "darwin":
        return _positive_int(_sysctl("hw.physicalcpu"))
    if sys.platform == "linux":
        return _parse_proc_cpuinfo_physical_cores(_proc_cpuinfo())
    return None


def _machine() -> Dict[str, Any]:
    info: Dict[str, Any] = {
        "platform": sys.platform,
        "os_system": platform.system(),
        "os_platform": platform.platform(),
        "architecture": platform.machine(),
        "python_version": platform.python_version(),
        "cpu_count": os.cpu_count(),
        "cpu_brand": _detect_cpu_brand(),
        "physical_cpu_count": _detect_physical_cpus(),
        "gpu_models": _detect_gpu_models(),
        "slurm_partition": os.environ.get("SLURM_JOB_PARTITION"),
        "hostname": os.uname().nodename,
    }
    for name, key in (("SC_PAGE_SIZE", "SC_PAGE_SIZE"), ("SC_PHYS_PAGES", "SC_PHYS_PAGES")):
        try:
            info[name.lower()] = os.sysconf(key)
        except (ValueError, OSError):
            info[name.lower()] = None
    page, pages = info.get("sc_page_size"), info.get("sc_phys_pages")
    info["total_memory_bytes"] = page * pages if page and pages else None
    info["allocated_cpus"] = _positive_int(os.getenv("SLURM_CPUS_PER_TASK")) or info["cpu_count"]
    memory_mb = _positive_int(os.getenv("SLURM_MEM_PER_NODE"))
    info["allocated_memory_bytes"] = (
        memory_mb * 1024 * 1024 if memory_mb else info["total_memory_bytes"])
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
        # Keep hardware probes out of the command's duration and the signal handler.
        self.machine = _machine()
        self.start_wall = time.time()
        self.start_monotonic = time.monotonic()
        self._prev_sample_dt: Optional[datetime] = None
        self.max_sample_gap_seconds: Optional[float] = None
        self.peak_rss_bytes = 0
        self.peak_processes = 0
        self.peak_gpu_memory_mb = 0.0
        self.peak_gpu_utilization_pct = 0.0
        self.gpu_seen = False
        self.n_samples = 0
        self.ended_by_signal: Optional[str] = None
        self.peak_rss_bytes_machine = 0
        self.peak_swap_used_bytes = 0
        self.first_system: Dict[str, Any] = {}
        self.last_system: Dict[str, Any] = {}

    def record(self, sample: Dict[str, Any]) -> None:
        self.n_samples += 1
        sample_dt = _sample_datetime(sample.get("t"))
        if sample_dt is not None and self._prev_sample_dt is not None:
            gap = (sample_dt - self._prev_sample_dt).total_seconds()
            self.max_sample_gap_seconds = round(max(self.max_sample_gap_seconds or 0.0, gap), 2)
        # A malformed or missing timestamp breaks the consecutive pair.
        self._prev_sample_dt = sample_dt
        self.peak_rss_bytes = max(self.peak_rss_bytes, sample["rss_bytes"])
        self.peak_processes = max(self.peak_processes, sample["n_processes"])
        system = sample.get("system") or {}
        if system:
            if not self.first_system:
                self.first_system = dict(system)
            self.last_system = dict(system)
            swap_used = system.get("swap_used_bytes")
            if swap_used is None and system.get("swap_used_mb") is not None:
                swap_used = int(system["swap_used_mb"] * 1024 * 1024)
            if swap_used is not None:
                self.peak_swap_used_bytes = max(self.peak_swap_used_bytes, swap_used)
        machine = sample.get("machine_processes") or {}
        self.peak_rss_bytes_machine = max(
            self.peak_rss_bytes_machine, machine.get("rss_bytes_machine", 0))
        for gpu in sample.get("gpu") or []:
            self.gpu_seen = True
            self.peak_gpu_memory_mb = max(self.peak_gpu_memory_mb, gpu["memory_used_mb"])
            self.peak_gpu_utilization_pct = max(
                self.peak_gpu_utilization_pct, gpu["utilization_pct"])
        with open(self.samples_path, "a") as handle:
            handle.write(json.dumps(sample) + "\n")
            handle.flush()
            os.fsync(handle.fileno())

    def _paging_delta(self) -> Optional[Dict[str, int]]:
        """What paged over the run. The counters run from boot, so take the
        difference. A missing key is left out rather than reported as zero."""
        if not self.first_system or not self.last_system:
            return None
        delta = {}
        for key in ("pageins_total", "pageouts_total", "swapins_total",
                    "swapouts_total", "major_faults_total"):
            start, end = self.first_system.get(key), self.last_system.get(key)
            if start is not None and end is not None:
                delta[key.replace("_total", "")] = end - start
        return delta or None

    def write_summary(self, *, exit_code: Optional[int], ended_by: str,
                      last_cpu_seconds: float) -> None:
        """Write the summary. Call it as often as you like; the last wins.

        A signal handler calls this as soon as the signal arrives, so a
        wrapper that is then killed outright still leaves a summary. A wrapper
        that lives on keeps sampling, so its later call holds more samples and
        must overwrite the handler's copy. ``ended_by_signal`` carries the
        cause across both calls.
        """
        end_wall = time.time()
        end_monotonic = time.monotonic()
        elapsed_wall_seconds = round(max(0.0, end_wall - self.start_wall), 2)
        monotonic_seconds = round(max(0.0, end_monotonic - self.start_monotonic), 2)
        slept_seconds = round(max(0.0, elapsed_wall_seconds - monotonic_seconds), 2)
        sleep_detected = slept_seconds > max(5.0, 2.0 * self.interval)
        if self.ended_by_signal:
            ended_by = self.ended_by_signal
        rusage = resource.getrusage(resource.RUSAGE_CHILDREN)
        summary = {
            "command": self.command,
            "started_at": datetime.fromtimestamp(self.start_wall, timezone.utc).isoformat(),
            "ended_at": datetime.fromtimestamp(end_wall, timezone.utc).isoformat(),
            "wall_seconds": elapsed_wall_seconds,
            "elapsed_wall_seconds": elapsed_wall_seconds,
            "monotonic_seconds": monotonic_seconds,
            "slept_seconds": slept_seconds,
            "max_sample_gap_seconds": self.max_sample_gap_seconds,
            "sleep_detected": sleep_detected,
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
            "peak_rss_bytes_machine": self.peak_rss_bytes_machine or None,
            "peak_swap_used_bytes": self.peak_swap_used_bytes or None,
            "paging_over_the_run": self._paging_delta(),
            "gpu_present": self.gpu_seen,
            "peak_gpu_memory_mb": self.peak_gpu_memory_mb if self.gpu_seen else None,
            "peak_gpu_utilization_pct": (
                self.peak_gpu_utilization_pct if self.gpu_seen else None),
            "machine": self.machine,
            "note": (
                "wall_seconds and elapsed_wall_seconds measure UTC wall-clock time, "
                "including sleep. monotonic_seconds measures elapsed time on a clock "
                "that can freeze during sleep. slept_seconds estimates sleep from the "
                "positive difference; wall-clock adjustments can also cause a difference. "
                "peak_rss_bytes and sampled_cpu_seconds come from ps over the process "
                "tree on a fixed interval, so a spike shorter than the interval is "
                "missed. rusage_children_* come from getrusage and cover every child "
                "that was reaped. gpu figures are whole-device, not per-process: "
                "another job on the same GPU raises them. paging_over_the_run is the "
                "difference between the first and last sample of counters that run from "
                "boot, so it covers this run and anything else on the machine."
            ),
        }
        if sleep_detected:
            summary["note"] += f" Warning: detected {slept_seconds:.2f} seconds of likely sleep."
        gap = self.max_sample_gap_seconds
        if gap is not None and gap > max(15.0, 5.0 * self.interval):
            summary["note"] += f" Warning: largest UTC sample gap was {gap:.2f} seconds."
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
                "system": _sample_system(),
                "machine_processes": _sample_all_processes(),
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
