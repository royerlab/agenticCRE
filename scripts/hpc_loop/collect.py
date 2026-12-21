"""Gather one round's artifacts into round.json and steps.csv.

The loop's triage step reads these two files and nothing else, so everything a
reader needs has to arrive here.

Two clocks have to be reconciled. observation_log.jsonl writes a naive local
timestamp; resource_samples.jsonl writes UTC. This module converts the
observation times to UTC using the local offset, so a step and the resource
samples taken during it can be joined.

A step's peak memory is the machine's, not the step's. Another job on the same
GPU raises the GPU figures. Both limits are recorded in round.json rather than
left for a reader to discover.
"""

import argparse
import sys

if sys.version_info < (3, 7):
    # The system python on this cluster is 3.6.8 and has no
    # datetime.fromisoformat, so a hand-run of this script dies deep in the
    # time join with an AttributeError that reads like a code defect. The
    # round driver always calls it with the round's own venv python.
    sys.exit(
        "collect.py needs python 3.7 or newer; this is "
        f"{sys.version_info.major}.{sys.version_info.minor}. "
        "Use the round's own venv python at <round_dir>/env/run/bin/python."
    )
import csv
import datetime as dt
import json
import pathlib
import re
import sys

# check_clean_install.py pins these as a literal, which is right: a count read
# from the code under test cannot fail. A merge that adds an MCP tool makes the
# gate fail anyway, so name that case rather than letting triage call it a bug.
GATE_DRIFT = re.compile(r"expected\s+(\d+)\s+tools?.*?got\s+(\d+)", re.I | re.S)


def read_json(path):
    try:
        with open(path) as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


def read_jsonl(path):
    rows = []
    try:
        with open(path) as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    continue
    except OSError:
        return []
    return rows


def to_utc(stamp):
    """Parse a timestamp to an aware UTC datetime, or return None."""
    if not stamp:
        return None
    text = str(stamp).replace("Z", "+00:00")
    try:
        parsed = dt.datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.astimezone()
    return parsed.astimezone(dt.timezone.utc)


def session_dir(round_dir):
    runs = sorted((round_dir / "run").glob("session_*"))
    return runs[-1] if runs else None


def gate_outcome(round_dir, gate_rc):
    """Separate a real gate failure from drift the loop caused itself."""
    log = round_dir / "logs" / "clean-install.log"
    text = ""
    try:
        text = log.read_text(errors="replace")
    except OSError:
        pass
    if gate_rc == 0:
        return {"rc": 0, "verdict": "pass", "detail": ""}
    hit = GATE_DRIFT.search(text)
    if hit:
        return {
            "rc": gate_rc,
            "verdict": "tool_count_drift",
            "detail": (
                f"the gate expected {hit.group(1)} tools and found {hit.group(2)}. "
                "If this round's base merged a PR that adds an MCP tool, this is "
                "expected drift and the literal in check_clean_install.py needs "
                "the new count. Otherwise it is a defect."
            ),
        }
    tail = "\n".join(text.splitlines()[-25:])
    return {"rc": gate_rc, "verdict": "fail", "detail": tail}


def build_steps(round_dir, observations, samples):
    """One row per finished tool call, with the resources seen during it."""
    marks = []
    for sample in samples:
        when = to_utc(sample.get("t"))
        if when is None:
            continue
        gpu = sample.get("gpu") or []
        marks.append(
            (
                when,
                sample.get("rss_bytes") or 0,
                max((g.get("utilization_pct") or 0) for g in gpu) if gpu else None,
                max((g.get("memory_used_mb") or 0) for g in gpu) if gpu else None,
            )
        )
    marks.sort(key=lambda row: row[0])

    steps = []
    for entry in observations:
        started = to_utc(entry.get("timestamp"))
        seconds = entry.get("duration_s")
        ended = None
        if started is not None and isinstance(seconds, (int, float)):
            ended = started + dt.timedelta(seconds=seconds)
        window = [m for m in marks if started and ended and started <= m[0] <= ended]
        steps.append(
            {
                "step": entry.get("step"),
                "tool": entry.get("tool"),
                "agent_role": entry.get("agent_role"),
                "risk_tier": entry.get("risk_tier"),
                "success": entry.get("success"),
                "duration_s": seconds,
                "started_utc": started.isoformat() if started else "",
                "samples_in_window": len(window),
                "peak_rss_bytes": max((m[1] for m in window), default=None),
                "peak_gpu_util_pct": max(
                    (m[2] for m in window if m[2] is not None), default=None
                ),
                "peak_gpu_mem_mb": max(
                    (m[3] for m in window if m[3] is not None), default=None
                ),
                "args_summary": entry.get("args_summary"),
            }
        )
    return steps


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--round-dir", required=True)
    parser.add_argument("--sha", required=True)
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--install-rc", type=int, required=True)
    parser.add_argument("--gate-rc", type=int, required=True)
    parser.add_argument("--design-rc", type=int, required=True)
    parser.add_argument("--claude-version", required=True)
    args = parser.parse_args(argv)

    root = pathlib.Path(args.round_dir).resolve()
    session = session_dir(root)

    observations = read_jsonl(session / "observation_log.jsonl") if session else []
    tool_calls = read_jsonl(session / "tool_calls.jsonl") if session else []
    samples = read_jsonl(root / "resource" / "resource_samples.jsonl")
    resources = read_json(root / "resource" / "resource_summary.json")
    metadata = read_json(session / "metadata.json") if session else None
    design = read_json(root / "run" / "design_result.json")

    # Two channels carry the cost, and which one answers is itself a finding.
    # Before #784 only ``run_once`` wrote ``cost_breakdown.json``, so every
    # run through the design CLI recorded no cost file at all while the same
    # figures sat in design_result.json's metadata. Read the file first, fall
    # back to the metadata, and name the channel that answered, so a round on
    # an older commit reports a cost instead of a null and nobody reads that
    # null as a cost of zero.
    cost = read_json(session / "cost_breakdown.json") if session else None
    cost_source = "cost_breakdown.json" if cost else None
    if not cost:
        embedded = ((design or {}).get("metadata") or {}).get("cost_breakdown")
        if isinstance(embedded, dict):
            cost = embedded
            cost_source = "design_result.json:metadata.cost_breakdown"

    steps = build_steps(root, observations, samples)
    # #866: a partial observation log is non-empty and looks exactly like a
    # complete one. Measured on a gateway run of 2026-12-21: 69 records for 128
    # completed calls. Report the comparison so a round's own numbers carry
    # whether they describe the whole run.
    starts = sum(1 for row in tool_calls if row.get("event") == "tool_start")
    ends = sum(1 for row in tool_calls if row.get("event") == "tool_end")
    complete = (ends == len(observations)) if tool_calls else None
    if not tool_calls:
        completeness_note = (
            "no tool_calls.jsonl, so completeness could not be checked"
        )
    elif complete:
        completeness_note = (
            f"{len(observations)} observations for {ends} completed calls"
        )
    else:
        completeness_note = (
            f"INCOMPLETE: {len(observations)} observations for {ends} completed "
            f"calls. Counts below describe only the observations. See #866."
        )
    # Present from 3b771bcb onward; absent on older runs, which is not a fault.
    obs_log_meta = ((design or {}).get("metadata") or {}).get("observation_log")

    failures = [s for s in steps if s["success"] is False]
    by_time = sorted(
        (s for s in steps if isinstance(s["duration_s"], (int, float))),
        key=lambda s: s["duration_s"],
        reverse=True,
    )

    roles = {}
    for step in steps:
        role = step["agent_role"] or "orchestrator"
        bucket = roles.setdefault(role, {"calls": 0, "seconds": 0.0, "failures": 0})
        bucket["calls"] += 1
        if isinstance(step["duration_s"], (int, float)):
            bucket["seconds"] += step["duration_s"]
        if step["success"] is False:
            bucket["failures"] += 1

    report = {
        "round_dir": str(root),
        "sha": args.sha,
        "slurm_job_id": args.job_id,
        "claude_version": args.claude_version,
        "stages": {
            "install_rc": args.install_rc,
            "gate": gate_outcome(root, args.gate_rc),
            "design_rc": args.design_rc,
        },
        "design": {
            "status": (design or {}).get("status"),
            "has_sequence": bool((design or {}).get("designed_sequence")),
            "sequence_length": len((design or {}).get("designed_sequence") or ""),
            "scores": (design or {}).get("scores"),
        },
        "cost": {
            "cost_breakdown_present": cost is not None,
            "cost_source": cost_source,
            "total_cost_usd": (cost or {}).get("total_cost_usd"),
            "usage": (metadata or {}).get("usage"),
            "per_role_is_an_estimate": True,
            "per_role": (cost or {}).get("per_role"),
        },
        "tool_calls": {
            "observation_rows": len(observations),
            # tool_calls.jsonl writes one row per EVENT, so a raw line count is
            # about twice the number of calls. Count the events by name.
            "tool_starts": starts,
            "tool_ends": ends,
            "log_complete": complete,
            "log_completeness_note": completeness_note,
            "observation_log_metadata": obs_log_meta,
            "failures": len(failures),
            "by_role": roles,
            "slowest": [
                {"tool": s["tool"], "role": s["agent_role"], "duration_s": s["duration_s"]}
                for s in by_time[:10]
            ],
            "failed": [
                {"step": s["step"], "tool": s["tool"], "role": s["agent_role"]}
                for s in failures
            ],
        },
        "resources": resources,
        "caveats": [
            "The Decima checkpoint is bound in read-only. The room is clean of "
            "installed software, not of data.",
            "per_role cost is an estimate: the exact total split by a chars/4 "
            "volume share with output weighted 5x. It is not billing data.",
            "GPU figures are whole-device. Another job on the same GPU raises them.",
            "A tool call still running when the job ended leaves no observation row.",
        "cost_source names where the cost came from. A null total_cost_usd "
        "means no channel carried one, never a cost of zero.",
            "A step shorter than the sampling interval contains no sample, so its "
            "resource columns are empty. Read samples_in_window before reading "
            "a peak: 0 there means not measured, not zero use.",
        ],
        "session_dir": str(session) if session else None,
    }

    with open(root / "round.json", "w") as handle:
        json.dump(report, handle, indent=2, default=str)

    if steps:
        columns = [
            "step", "tool", "agent_role", "risk_tier", "success", "duration_s",
            "started_utc", "samples_in_window", "peak_rss_bytes",
            "peak_gpu_util_pct", "peak_gpu_mem_mb", "args_summary",
        ]
        with open(root / "steps.csv", "w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns)
            writer.writeheader()
            for step in steps:
                writer.writerow(step)

    print(f"wrote {root / 'round.json'}")
    print(f"steps {len(steps)}  failures {len(failures)}  "
          f"cost {report['cost']['total_cost_usd']}")
    print(f"observation log: {completeness_note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
