#!/usr/bin/env python3
"""Live status monitor for an AgenticCRE environment benchmark matrix.

Reads each hardware row directory under an output root and reports:
  - SLURM job state, node, and elapsed time (when running on SLURM)
  - Current tier / stage (Tier 1 install, Tier 2 microbench, Tier 3 demo, or DONE)
  - Live agent tool-call counts and active tool/role from ``tool_calls.jsonl``
  - Live optimizer trajectory progress (latest round & score from CSVs)
  - Live and peak RSS, CPU time, swap, and GPU util/VRAM from ``resource_samples.jsonl``
  - Final receipt verdict, wall time, and LLM cost once finished

Usage::

    python scripts/env_benchmark/monitor_matrix.py /path/to/matrix_out_root
    python scripts/env_benchmark/monitor_matrix.py /path/to/matrix_out_root --watch 10
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional, Tuple


def _read_json(path: Path) -> Optional[Dict[str, Any]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def _tail_jsonl(path: Path) -> Tuple[int, Optional[Dict[str, Any]], float]:
    """Return (line_count, last_dict, peak_rss_gib) from a JSONL file."""
    count = 0
    last: Optional[Dict[str, Any]] = None
    peak_rss_bytes = 0
    try:
        with path.open("r", encoding="utf-8", errors="replace") as handle:
            for raw in handle:
                raw = raw.strip()
                if not raw:
                    continue
                try:
                    obj = json.loads(raw)
                except ValueError:
                    continue
                if isinstance(obj, dict):
                    count += 1
                    last = obj
                    rss = obj.get("rss_bytes")
                    if isinstance(rss, (int, float)) and rss > peak_rss_bytes:
                        peak_rss_bytes = int(rss)
    except OSError:
        return 0, None, 0.0
    return count, last, round(peak_rss_bytes / (1024 ** 3), 2)


def _discover_rows(root: Path) -> List[Path]:
    """Return row directories under root (or [root] if root itself is a row)."""
    if (
        (root / "env_benchmark_receipt.json").is_file()
        or (root / "run_config.json").is_file()
        or (root / "tier1").is_dir()
        or (root / "logs" / "hpc_row.log").is_file()
    ):
        return [root]
    rows = []
    if root.is_dir():
        for child in sorted(root.iterdir()):
            if child.is_dir() and not child.name.startswith("."):
                if (
                    (child / "env_benchmark_receipt.json").is_file()
                    or (child / "run_config.json").is_file()
                    or (child / "tier1").is_dir()
                    or (child / "logs").is_dir()
                ):
                    rows.append(child)
    return rows


def _extract_job_id(row_dir: Path) -> Optional[str]:
    cfg = _read_json(row_dir / "run_config.json")
    if isinstance(cfg, dict):
        inner = cfg.get("config") if isinstance(cfg.get("config"), dict) else cfg
        hw = inner.get("hardware") if isinstance(inner, dict) else None
        if isinstance(hw, dict) and hw.get("slurm_job_id"):
            return str(hw["slurm_job_id"])
    log = row_dir / "logs" / "hpc_row.log"
    if log.is_file():
        try:
            text = log.read_text(encoding="utf-8", errors="replace")
            hit = re.search(r"^job_id\s+(\d+)", text, re.M)
            if hit:
                return hit.group(1)
        except OSError:
            pass
    for p in (row_dir / "logs").glob("slurm_*.out"):
        hit = re.search(r"slurm_(\d+)\.out$", p.name)
        if hit:
            return hit.group(1)
    return None


def _query_slurm(job_ids: List[str]) -> Dict[str, Dict[str, str]]:
    """Query squeue + sacct for known job IDs. Never fails on non-SLURM hosts."""
    info: Dict[str, Dict[str, str]] = {}
    if not job_ids:
        return info
    jlist = ",".join(job_ids)
    if shutil.which("sacct"):
        try:
            proc = subprocess.run(
                [
                    "sacct",
                    "-j",
                    jlist,
                    "-X",
                    "-n",
                    "-P",
                    "--format=JobID,State,Elapsed,NodeList,ExitCode",
                ],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            for line in proc.stdout.splitlines():
                parts = line.split("|")
                if len(parts) >= 5 and parts[0].strip():
                    jid = parts[0].strip().split(".")[0]
                    info[jid] = {
                        "state": parts[1].strip(),
                        "elapsed": parts[2].strip(),
                        "node": parts[3].strip(),
                        "exit_code": parts[4].strip(),
                    }
        except (OSError, subprocess.SubprocessError):
            pass
    if shutil.which("squeue"):
        try:
            proc = subprocess.run(
                ["squeue", "-j", jlist, "-h", "-o", "%i|%T|%M|%N|%R"],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            for line in proc.stdout.splitlines():
                parts = line.split("|")
                if len(parts) >= 5 and parts[0].strip():
                    jid = parts[0].strip()
                    info[jid] = {
                        "state": parts[1].strip(),
                        "elapsed": parts[2].strip(),
                        "node": parts[3].strip() or parts[4].strip(),
                        "exit_code": "",
                    }
        except (OSError, subprocess.SubprocessError):
            pass
    return info


def _latest_session(row_dir: Path) -> Optional[Path]:
    run_dir = row_dir / "tier3" / "run"
    if not run_dir.is_dir():
        return None
    sessions = sorted(p for p in run_dir.glob("session_*") if p.is_dir())
    return sessions[-1] if sessions else None


def _summarize_tool_calls(session: Optional[Path]) -> Dict[str, Any]:
    if session is None:
        return {}
    path = session / "tool_calls.jsonl"
    if not path.is_file():
        return {}
    starts = 0
    ends = 0
    last_start: Optional[Dict[str, Any]] = None
    last_event: Optional[Dict[str, Any]] = None
    active: Dict[str, Dict[str, Any]] = {}
    try:
        with path.open("r", encoding="utf-8", errors="replace") as handle:
            for raw in handle:
                raw = raw.strip()
                if not raw:
                    continue
                try:
                    ev = json.loads(raw)
                except ValueError:
                    continue
                if not isinstance(ev, dict):
                    continue
                kind = ev.get("event")
                last_event = ev
                tid = str(ev.get("tool_use_id") or "")
                if kind == "tool_start":
                    starts += 1
                    last_start = ev
                    if tid:
                        active[tid] = ev
                elif kind == "tool_end":
                    ends += 1
                    if tid:
                        active.pop(tid, None)
    except OSError:
        return {}
    in_flight = list(active.values())[-1] if active else None
    focus = in_flight or last_start or last_event or {}
    tool = str(focus.get("tool_name") or focus.get("tool") or "")
    if "__" in tool:
        tool = tool.split("__")[-1]
    role = str(focus.get("agent_role") or "")
    ts = str(focus.get("timestamp") or "")
    return {
        "starts": starts,
        "ends": ends,
        "in_flight": bool(in_flight),
        "tool": tool,
        "role": role,
        "timestamp": ts,
    }


def _latest_trajectory_csv(row_dir: Path) -> Optional[Dict[str, Any]]:
    run_dir = row_dir / "tier3" / "run"
    if not run_dir.is_dir():
        return None
    csvs = sorted(
        (p for p in run_dir.rglob("*.csv") if p.is_file()),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for path in csvs:
        try:
            with path.open("r", encoding="utf-8", errors="replace", newline="") as handle:
                rows = list(csv.DictReader(handle))
        except (OSError, csv.Error):
            continue
        if not rows:
            continue
        last = rows[-1]
        round_num = (
            last.get("round")
            or last.get("iteration")
            or last.get("iter")
            or last.get("step")
            or str(len(rows) - 1)
        )
        score = (
            last.get("score")
            or last.get("best_score")
            or last.get("log_gap")
            or last.get("specificity")
            or last.get("loss")
        )
        return {
            "path": path,
            "name": path.name,
            "n_rows": len(rows),
            "round": str(round_num),
            "score": str(score) if score is not None else "",
        }
    return None


def _active_resource_dir(row_dir: Path) -> Optional[Tuple[str, Path]]:
    candidates = [
        ("tier3", row_dir / "tier3" / "resource"),
        ("tier2:ism", row_dir / "tier2" / "resource_ism"),
        ("tier2:ledidi", row_dir / "tier2" / "resource_ledidi"),
        ("tier2:load_predict", row_dir / "tier2" / "resource_load_predict"),
    ]
    for label, path in candidates:
        if (path / "resource_samples.jsonl").is_file() or (path / "resource_summary.json").is_file():
            return label, path
    return None


def _detect_stage(row_dir: Path, receipt: Optional[Dict[str, Any]]) -> str:
    if receipt is not None:
        req = receipt.get("tiers_requested") or []
        done = receipt.get("tiers_completed") or []
        return f"DONE ({len(done)}/{len(req)} tiers)"
    if (row_dir / "tier3").is_dir():
        if (row_dir / "tier3" / "stage_state.json").is_file():
            return "Tier 3 finalizing"
        return "Tier 3 live demo"
    if (row_dir / "tier2").is_dir():
        if (row_dir / "tier2" / "resource_ism").is_dir():
            return "Tier 2 ISM"
        if (row_dir / "tier2" / "resource_ledidi").is_dir():
            return "Tier 2 Ledidi"
        return "Tier 2 load/predict"
    if (row_dir / "tier1").is_dir():
        logs = row_dir / "tier1" / "logs"
        if (logs / "clean-install.log").is_file():
            return "Tier 1 install gate"
        if (logs / "install.log").is_file():
            return "Tier 1 venv install"
        return "Tier 1 wheel build"
    return "Starting"


def _fmt_dur(seconds: Any) -> str:
    if not isinstance(seconds, (int, float)):
        return "-"
    s = int(round(seconds))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    if h:
        return f"{h}h{m:02d}m"
    if m:
        return f"{m}m{sec:02d}s"
    return f"{sec}s"


def render_snapshot(root: Path) -> Tuple[str, bool]:
    """Return (formatted_text, all_done)."""
    rows = _discover_rows(root)
    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines = [f"AgenticCRE Benchmark Matrix Monitor  [{now}]", f"Root: {root}", ""]
    if not rows:
        lines.append("No benchmark row directories found under root.")
        return "\n".join(lines), False

    job_map = {r: _extract_job_id(r) for r in rows}
    slurm = _query_slurm([j for j in job_map.values() if j])

    done_count = 0
    for row_dir in rows:
        receipt = _read_json(row_dir / "env_benchmark_receipt.json")
        if receipt is not None:
            done_count += 1
        jid = job_map.get(row_dir)
        sinfo = slurm.get(jid, {}) if jid else {}
        stage = _detect_stage(row_dir, receipt)

        slurm_str = ""
        if jid:
            st = sinfo.get("state") or "?"
            el = sinfo.get("elapsed") or "?"
            nd = sinfo.get("node") or "?"
            slurm_str = f"job={jid} {st} ({el} on {nd})"
        else:
            slurm_str = "local"

        lines.append(f"[{row_dir.name}]  {stage}  |  {slurm_str}")

        if receipt is not None:
            t1 = receipt.get("tier1_install") or {}
            t2 = receipt.get("tier2_microbench") or {}
            t3 = receipt.get("tier3_demo") or {}
            led = t2.get("ledidi") or {}
            ism = t2.get("ism") or {}
            pred = t2.get("predict") or {}
            cost = t3.get("cost_usd")
            if cost is None:
                cost = t3.get("llm_cost_usd")
            cost_s = f"${cost:.2f}" if isinstance(cost, (int, float)) else "-"
            wall_s = _fmt_dur(t3.get("elapsed_wall_seconds") or t3.get("wall_seconds"))
            acc = t3.get("acceptance")
            if acc is None:
                acc = t3.get("acceptance_passed")
            led_s = (
                "OOM/killed"
                if led.get("status") == "killed" or led.get("exit_code") == -9
                else (
                    f"{led['seconds_per_iter']:.2f}s/it"
                    if isinstance(led.get("seconds_per_iter"), (int, float))
                    else "-"
                )
            )
            ism_s = (
                f"{ism['seconds_per_round']:.1f}s/rd"
                + ("(extrap)" if ism.get("extrapolated") else "")
                if isinstance(ism.get("seconds_per_round"), (int, float))
                else "-"
            )
            pred_s = (
                f"{pred['median_seconds']:.3g}s"
                if isinstance(pred.get("median_seconds"), (int, float))
                else "-"
            )
            lines.append(
                f"  T1={t1.get('status')} ({_fmt_dur(t1.get('install_seconds'))}, "
                f"{t1.get('venv_disk_gib', '-')} GiB)  |  "
                f"T2: pred={pred_s}, ledidi={led_s}, ism={ism_s}"
            )
            lines.append(
                f"  T3={t3.get('status')} (exit={t3.get('exit_code')}, "
                f"wall={wall_s}, cost={cost_s}, acceptance={acc}, "
                f"peak_rss={t3.get('peak_rss_gib', '-')} GiB)"
            )
            lines.append("")
            continue

        # Live telemetry for an in-progress row.
        tc = _summarize_tool_calls(_latest_session(row_dir))
        if tc:
            arrow = "RUNNING" if tc["in_flight"] else "last"
            role = f" ({tc['role']})" if tc["role"] else ""
            lines.append(
                f"  Tools: {tc['starts']} started / {tc['ends']} finished  |  "
                f"{arrow}: {tc['tool'] or '-'}{role} @ {tc['timestamp'][-15:]}"
            )

        traj = _latest_trajectory_csv(row_dir)
        if traj:
            sc = f" score={traj['score'][:8]}" if traj["score"] else ""
            lines.append(
                f"  Optimizer CSV: {traj['name']}  (round {traj['round']},{sc})"
            )

        res_loc = _active_resource_dir(row_dir)
        if res_loc:
            rlabel, rdir = res_loc
            n_samp, last, peak_rss = _tail_jsonl(rdir / "resource_samples.jsonl")
            if last:
                cur_rss = round((last.get("rss_bytes") or 0) / (1024 ** 3), 2)
                cpu_s = last.get("cpu_seconds")
                el_s = _fmt_dur(last.get("elapsed_seconds"))
                sys_m = last.get("system") or {}
                swap_b = sys_m.get("swap_used_bytes")
                if swap_b is None and sys_m.get("swap_used_mb") is not None:
                    swap_b = float(sys_m["swap_used_mb"]) * 1024 * 1024
                swap_s = f"{swap_b / (1024 ** 3):.2f} GiB" if isinstance(swap_b, (int, float)) else "-"
                gpus = last.get("gpu") or []
                if gpus:
                    g0 = gpus[0]
                    gpu_s = (
                        f"GPU {g0.get('utilization_pct', '-')}% "
                        f"({(g0.get('memory_used_mb') or 0) / 1024:.1f}/"
                        f"{(g0.get('memory_total_mb') or 0) / 1024:.0f} GiB)"
                    )
                else:
                    gpu_s = "CPU-only"
                lines.append(
                    f"  Telemetry [{rlabel}, {n_samp} samples, {el_s}]: "
                    f"RSS={cur_rss:.2f} GiB (peak {peak_rss:.2f} GiB) | "
                    f"CPU={cpu_s}s | host_swap={swap_s} | {gpu_s}"
                )
        lines.append("")

    all_done = done_count == len(rows) and len(rows) > 0
    lines.append(f"Completed rows: {done_count}/{len(rows)}")
    return "\n".join(lines), all_done


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "root",
        type=Path,
        help="Matrix output root directory (or a single row directory)",
    )
    parser.add_argument(
        "--watch",
        type=float,
        default=0.0,
        help="Refresh interval in seconds (0 = print once and exit)",
    )
    parser.add_argument(
        "--exit-when-done",
        action="store_true",
        help="With --watch, exit 0 automatically once all rows have receipts",
    )
    args = parser.parse_args(argv)

    root = args.root.expanduser().resolve()
    if args.watch <= 0:
        text, _ = render_snapshot(root)
        print(text)
        return 0

    try:
        while True:
            text, all_done = render_snapshot(root)
            if sys.stdout.isatty():
                os.system("clear")
            print(text, flush=True)
            if args.exit_when_done and all_done:
                return 0
            time.sleep(args.watch)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
