#!/usr/bin/env python3
"""Build Markdown, CSV, and JSON hardware reports from benchmark receipts."""

from __future__ import annotations

import argparse
import csv
import html
import json
import sys
from pathlib import Path

if __package__:
    from . import schema
else:
    import schema

_CLASS_RANK = {
    name: rank for rank, aliases in enumerate(schema.ENVIRONMENT_ORDER) for name in aliases
}
_DEVICE_RANK = {"cpu": 0, "cuda": 1}
_NA = "—"
_PENDING = "Pending measurements. Run the benchmark and add receipts to populate this table."
_IDENTITY_FIELDS = (
    "run_id",
    "label",
    "environment_class",
    "recorded_at_utc",
    "git_sha",
    "data_mode",
)
_HARDWARE_FIELDS = (
    "os",
    "architecture",
    "cpu_model",
    "allocated_cpus",
    "ram_gib",
    "gpu_model",
    "gpu_vram_gib",
    "device",
    "mps_used",
)
_CSV_FIELDS = (
    *_IDENTITY_FIELDS,
    *_HARDWARE_FIELDS,
    "default_optimizer",
    "tier1_status",
    "tier1_wall_seconds",
    "venv_disk_gib",
    "peak_rss_gib",
    "peak_swap_gib",
    "peak_gpu_memory_gib",
    "peak_gpu_utilization_pct",
    "tier2_status",
    "checkpoint_load_seconds",
    "predict_median_seconds",
    "ledidi_s_per_iter",
    "ledidi_projected_50_iter_minutes",
    "ism_s_per_round",
    "ism_projected_20_round_minutes",
    "ism_projected_100_round_minutes",
    "tier2_peak_swap_gib",
    "swapins",
    "swapouts",
    "pageins",
    "pageouts",
    "major_faults",
    "tier3_status",
    "tier3_wall_seconds",
    "tier3_cost_usd",
    "sleep_detected",
    "slept_seconds",
    "verdict",
)


def _sort_key(receipt):
    return (
        _CLASS_RANK.get(receipt["environment_class"].lower(), len(schema.ENVIRONMENT_ORDER)),
        _DEVICE_RANK.get(receipt["hardware"]["device"].lower(), len(_DEVICE_RANK)),
        receipt["label"].casefold(),
        receipt["run_id"],
    )


def load_receipts(inputs, *, exclude=()):
    """Return sorted valid receipts and diagnostics for invalid candidates."""
    candidates = {}
    errors = []
    for path in inputs:
        if path.is_file():
            candidates[path.resolve()] = True
        elif path.is_dir():
            for entry in path.rglob("*.json"):
                if entry.is_file():
                    canonical = entry.name == "env_benchmark_receipt.json"
                    key = entry.resolve()
                    candidates[key] = (
                        candidates.get(key, False)
                        or canonical
                        or entry.name.endswith(".receipt.json")
                    )
        else:
            errors.append(f"{path}: input does not exist or is not a regular file/directory")
    excluded = {path.resolve() for path in exclude}
    receipts = []
    for path, explicit in sorted(candidates.items()):
        if path in excluded:
            continue
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            if explicit:
                errors.append(f"{path}: {exc}")
            continue
        looks_like_receipt = isinstance(record, dict) and (
            (
                record.get("schema_version") == schema.SCHEMA_VERSION
                and "receipts" not in record
            )
            or (
                "hardware" in record
                and bool(record.keys() & {"tiers_requested", "tiers_completed"})
            )
        )
        if not explicit and not looks_like_receipt:
            continue
        problems = schema.validate_receipt(record)
        if problems:
            errors.append(f"{path}: {'; '.join(problems)}")
        else:
            receipts.append(record)
    return sorted(receipts, key=_sort_key), errors


def _row(receipt):
    """Flatten the measurements used by both the human and machine reports."""
    hardware = receipt["hardware"]
    install, micro, demo = (schema.mapping(receipt.get(k)) for k in schema.TIER_KEYS)
    predict, ledidi, ism = (schema.mapping(micro.get(k)) for k in ("predict", "ledidi", "ism"))
    micro_sources = list(schema.tier2_sources(micro))
    sources = [*micro_sources, *schema.resource_sources(demo)]
    num = schema.measurement
    peak = schema.resource_peak
    vram = peak(sources, "peak_gpu_memory_gib")
    vram_mib = peak(sources, "peak_gpu_memory_mb")
    if vram_mib is not None:
        vram = max(vram or 0, vram_mib / 1024)
    estimate = schema.projected_minutes
    device = hardware["device"].lower()
    sleep_sources = [receipt, *schema.resource_sources(install), *sources]
    sleep_flags = [
        source["sleep_detected"] for source in sleep_sources if "sleep_detected" in source
    ]
    sleeping = [source for source in sleep_sources if source.get("sleep_detected") is True]
    return {
        **{key: receipt.get(key) for key in _IDENTITY_FIELDS},
        **{key: hardware.get(key) for key in _HARDWARE_FIELDS},
        "default_optimizer": receipt.get("default_optimizer")
        or hardware.get("default_optimizer")
        or {"cpu": "Ledidi", "cuda": "ISM"}.get(device),
        "tier1_status": install.get("status"),
        "tier1_wall_seconds": schema.wall_seconds(install),
        "venv_disk_gib": num(install, "venv_disk_gib"),
        "peak_rss_gib": peak(sources, "peak_rss_gib"),
        "peak_swap_gib": schema.peak_swap_gib(sources),
        "peak_gpu_memory_gib": vram if device != "cpu" else None,
        "peak_gpu_utilization_pct": peak(sources, "peak_gpu_utilization_pct")
        if device != "cpu"
        else None,
        "tier2_status": micro.get("status"),
        "checkpoint_load_seconds": num(micro, "checkpoint_load_seconds"),
        "predict_median_seconds": num(predict, "median_seconds"),
        "ledidi_s_per_iter": num(ledidi, "seconds_per_iter"),
        "ledidi_projected_50_iter_minutes": estimate(
            ledidi, "projected_50_iter_minutes", "seconds_per_iter", 50
        ),
        "ism_s_per_round": num(ism, "seconds_per_round"),
        "ism_projected_20_round_minutes": estimate(
            ism, "projected_20_round_minutes", "seconds_per_round", 20
        ),
        "ism_projected_100_round_minutes": estimate(
            ism, "projected_100_round_minutes", "seconds_per_round", 100
        ),
        "tier2_peak_swap_gib": schema.peak_swap_gib(micro_sources),
        **{
            key: schema.resource_delta(micro_sources, key)
            for key in ("swapins", "swapouts", "pageins", "pageouts", "major_faults")
        },
        "tier3_status": demo.get("status"),
        "tier3_wall_seconds": schema.wall_seconds(demo),
        "tier3_cost_usd": num(demo, "cost_usd"),
        "sleep_detected": bool(sleeping) if sleep_flags else None,
        "slept_seconds": peak(sleeping, "slept_seconds"),
        "verdict": schema.verdict_for_receipt(receipt),
    }


def _plain(value):
    return html.escape(" ".join(str(value).split()), quote=False).replace("|", "&#124;")


def _num(value, unit=""):
    return f"{value:.4g}{unit}" if value is not None else _NA


def _wall(value):
    return _num(value / 60, " min") if value is not None else _NA


def _status(tier, *, completed=False):
    state = schema.tier_state(tier)
    if state == "failed":
        reason = " ".join(
            str(tier.get("reason") or tier.get("error") or tier.get("status") or "").split()
        )
        if len(reason) > 85:
            reason = reason[:84] + "…"
        return f"FAIL ({reason})" if reason else "FAIL"
    if state == "unrun":
        return _NA
    if state == "passed" or (completed and not tier.get("status")):
        return "PASS"
    return str(tier.get("status") or _NA)


def _append_status(values, status):
    details = " / ".join(values) if any(value != _NA for value in values) else _NA
    if status.startswith("FAIL"):
        return status if details == _NA else f"{details} / {status}"
    return details


def _sleep_badge(row):
    if not row["sleep_detected"]:
        return ""
    duration = row["slept_seconds"]
    return f"⚠ sleep +{duration / 60:.3g}m" if duration else "⚠ sleep"


def _table(headers, rows, *, pending=False):
    def line(values):
        return "| " + " | ".join(_plain(value) for value in values) + " |"

    body = ["| " + " | ".join(headers) + " |", line(["---"] * len(headers))]
    if pending:
        rows = [("Pending measurements", *([_NA] * (len(headers) - 1)))]
    body.extend(line(row) for row in rows)
    return "\n".join(body)


def _headline(receipt, row, *, compact=False):
    hardware = (
        f"{row['allocated_cpus']} CPUs"
        + (f" ({row['cpu_model']})" if row["cpu_model"] else "")
        + f" / {_num(row['ram_gib'], ' GiB')}"
    )
    device_name = row["device"].upper()
    if row["gpu_model"]:
        hardware += f" / {row['gpu_model']} ({_num(row['gpu_vram_gib'], ' GiB')})"
    device = f"{device_name} / {row['default_optimizer'] or _NA}"
    install, micro, demo = (schema.mapping(receipt.get(k)) for k in schema.TIER_KEYS)
    install_status, micro_status, demo_status = (
        _status(tier, completed=n in receipt["tiers_completed"])
        for n, tier in enumerate((install, micro, demo), start=1)
    )
    install_values = (_wall(row["tier1_wall_seconds"]), _num(row["venv_disk_gib"], " GiB"))
    install_cell = _append_status(install_values, install_status)
    if install_cell == _NA and install_status == "PASS":
        install_cell = "PASS"
    ram = _num(row["peak_rss_gib"], " GiB RAM")
    swap = _num(row["peak_swap_gib"], " GiB swap")
    ram_swap = f"{ram} / {swap}" if ram != _NA or swap != _NA else _NA
    gpu_values = (
        _num(row["peak_gpu_memory_gib"], " GiB"),
        _num(row["peak_gpu_utilization_pct"], "%"),
    )
    gpu = (
        "N/A (CPU)"
        if device_name == "CPU"
        else (" / ".join(gpu_values) if any(value != _NA for value in gpu_values) else _NA)
    )
    ledidi_obj = schema.mapping(micro.get("ledidi"))
    ledidi_cell = _num(row["ledidi_s_per_iter"], " s/iter")
    if ledidi_cell == _NA and (
        ledidi_obj.get("exit_code") == -9
        or str(ledidi_obj.get("status", "")).strip().lower() == "killed"
    ):
        ledidi_cell = "OOM/killed"
    rate = _append_status(
        (
            _num(row["predict_median_seconds"], " s"),
            ledidi_cell,
            _num(row["ism_s_per_round"], " s/round"),
        ),
        micro_status,
    )
    cost = row["tier3_cost_usd"]
    demo_values = (
        _wall(row["tier3_wall_seconds"]),
        f"${cost:.4g}" if cost is not None else _NA,
        demo_status,
    )
    demo_cell = " / ".join(demo_values) if any(value != _NA for value in demo_values) else _NA
    if badge := _sleep_badge(row):
        demo_cell += f" · {badge}"
    if compact:
        return row["label"], hardware, device, rate, demo_cell, row["verdict"]
    return (
        row["label"],
        hardware,
        device,
        install_cell,
        ram_swap,
        gpu,
        rate,
        demo_cell,
        row["verdict"],
    )


def _throughput(receipt, row):
    is_cpu = row["device"].lower() == "cpu"
    tier = schema.mapping(receipt.get("tier2_microbench"))
    status = _status(tier, completed=2 in receipt["tiers_completed"])
    ism = schema.mapping(tier.get("ism"))
    ledidi = schema.mapping(tier.get("ledidi"))
    tag = " (extrap.)" if is_cpu or ism.get("extrapolated") is True else ""
    ledidi_rate = _num(row["ledidi_s_per_iter"], " s")
    if ledidi_rate == _NA and (
        ledidi.get("exit_code") == -9
        or str(ledidi.get("status", "")).strip().lower() == "killed"
    ):
        ledidi_rate = "OOM/killed"
    return (
        row["label"],
        status,
        _num(row["checkpoint_load_seconds"], " s"),
        _num(row["predict_median_seconds"], " s"),
        ledidi_rate,
        _num(row["ledidi_projected_50_iter_minutes"], " min"),
        _num(row["ism_s_per_round"], " s" + tag),
        _num(row["ism_projected_20_round_minutes"], " min" + tag),
        _num(row["ism_projected_100_round_minutes"], " min" + tag),
        _num(row["tier2_peak_swap_gib"], " GiB"),
        *(
            _num(row[key]) if row[key] is None else str(row[key])
            for key in ("swapins", "swapouts", "pageins", "pageouts", "major_faults")
        ),
    )


def _check_mark(value):
    if isinstance(value, dict):
        return _status(value)
    if isinstance(value, bool):
        return "PASS" if value else "FAIL"
    return value if isinstance(value, str) and value else _NA


def _install_detail(receipt, row):
    tier = schema.mapping(receipt.get("tier1_install"))
    return (
        row["label"],
        _status(tier, completed=1 in receipt["tiers_completed"]),
        _wall(row["tier1_wall_seconds"]),
        _num(row["venv_disk_gib"], " GiB"),
        _check_mark(tier.get("pip_check")),
        _check_mark(tier.get("mcp_smoke")),
    )


def _demo_detail(receipt, row):
    tier = schema.mapping(receipt.get("tier3_demo"))
    resources = list(schema.resource_sources(tier))
    cost = row["tier3_cost_usd"]
    return (
        row["label"],
        _status(tier, completed=3 in receipt["tiers_completed"]),
        _wall(row["tier3_wall_seconds"]),
        f"${cost:.4g}" if cost is not None else _NA,
        _check_mark(tier.get("acceptance")),
        _num(schema.resource_peak(resources, "peak_rss_gib"), " GiB"),
        _num(schema.peak_swap_gib(resources), " GiB"),
    )


def render_markdown(receipts, *, compact=False):
    rows = [_row(receipt) for receipt in receipts]
    headlines = (_headline(item, row, compact=compact) for item, row in zip(receipts, rows))
    if compact:
        summary = _table(
            (
                "Environment",
                "CPU / RAM / GPU",
                "Device / Optimizer",
                "Predict / Ledidi / ISM",
                "Demo Wall / Cost / Status",
                "Verdict",
            ),
            headlines,
            pending=not rows,
        )
        return summary + ("\n\n" + _PENDING if not rows else "")

    headline = _table(
        (
            "Environment",
            "CPU / RAM / GPU",
            "Device & Default Optimizer",
            "Install (Time / Venv Disk)",
            "Peak RAM & Swap",
            "Peak VRAM / Util",
            "Predict / Ledidi (s/iter) / ISM (s/round)",
            "Demo Run (200 bp, capped 20 iters): Wall / Cost / Status",
            "Verdict",
        ),
        headlines,
        pending=not rows,
    )
    if not rows:
        return f"### Headline Hardware Decision Table\n\n{headline}\n\n{_PENDING}"

    install = _table(
        ("Environment", "Status", "Wall", "Venv Disk", "Pip Check", "MCP Smoke"),
        (_install_detail(item, row) for item, row in zip(receipts, rows)),
    )
    throughput = _table(
        (
            "Environment",
            "Tier 2 Status",
            "Checkpoint Load",
            "Predict Median",
            "Ledidi / Iter",
            "Ledidi 50 Iter Est.",
            "ISM / Round",
            "ISM 20 Round Est.",
            "ISM 100 Round Est.",
            "Tier 2 Peak Swap",
            "Swap-ins",
            "Swap-outs",
            "Page-ins",
            "Page-outs",
            "Major Faults",
        ),
        (_throughput(item, row) for item, row in zip(receipts, rows)),
    )
    demo = _table(
        ("Environment", "Status", "Wall", "LLM Cost", "Acceptance", "Peak RAM", "Peak Swap"),
        (_demo_detail(item, row) for item, row in zip(receipts, rows)),
    )
    provenance = [
        f"- {_plain(row['label'])} ({_plain(row['run_id'])}): "
        f"git SHA {_plain(row['git_sha'] or 'not recorded')}; "
        f"data mode {_plain(row['data_mode'] or 'not recorded')}; "
        f"recorded {_plain(row['recorded_at_utc'])}."
        + (f" {_sleep_badge(row)} (sleep_detected: true)." if row["sleep_detected"] else "")
        for row in rows
    ]
    return "\n\n".join(
        (
            f"### Headline Hardware Decision Table\n\n{headline}",
            f"### Detailed Tier 1 Install and Smoke Checks\n\n{install}",
            f"### Detailed Tier 2 Throughput & Extrapolations\n\n{throughput}",
            f"### Detailed Tier 3 Demo Outcomes\n\n{demo}",
            "### Provenance & Caveats\n\n" + "\n".join(provenance),
            "- `public` uses portable data; `bound_hpc` uses site data. Compare matching data modes "
            "and checkpoints before attributing differences to hardware.\n"
            "- Apple Silicon uses the CPU for these AgenticCRE benchmarks (`mps_used: false`).\n"
            "- Projected iteration/round times exclude checkpoint load and live agent overhead. "
            "CPU ISM projections are extrapolations, not measured CPU ISM runs. A capped demo is "
            "not a multi-seed ISM or Borzoi throughput benchmark.\n"
            "- Peak memory and GPU utilization are sampled; swap and paging are host-wide counters "
            "and units can differ by OS. Demo wall time includes sleep; a sleep badge reports the "
            "largest recorded sleep estimate, where available.\n"
            "- `—` means not run or not recorded, not zero; `FAIL` denotes an unsuccessful tier. "
            "LLM cost is reported only when captured.",
        )
    )


def _marked_content(path, kind, generated):
    text = path.read_bytes().decode("utf-8")
    start = f"<!-- BEGIN GENERATED HARDWARE {kind} -->"
    end = f"<!-- END GENERATED HARDWARE {kind} -->"
    if text.count(start) != 1 or text.count(end) != 1 or text.index(start) >= text.index(end):
        raise ValueError(f"{path}: expected exactly one ordered pair of {kind} markers")
    before, _, suffix = text.partition(start)
    middle, _, after = suffix.partition(end)
    newline = "\r\n" if middle.startswith("\r\n") else "\n"
    return (
        before
        + start
        + newline * 2
        + generated.replace("\n", newline)
        + newline * 2
        + end
        + after
    ).encode("utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "inputs", nargs="+", type=Path, help="receipt files or directories to search"
    )
    parser.add_argument("--markdown-out", type=Path, help="write the full Markdown report")
    parser.add_argument("--csv-out", type=Path, help="write one flat CSV row per receipt")
    parser.add_argument("--json-out", type=Path, help="write the sorted JSON receipt index")
    parser.add_argument(
        "--update-doc", type=Path, help="replace the marked full-report section"
    )
    parser.add_argument(
        "--update-readme", type=Path, help="replace the marked compact summary"
    )
    parser.add_argument(
        "--strict", action="store_true", help="fail without writing on invalid receipts"
    )
    args = parser.parse_args(argv)
    outputs = [
        p
        for p in (
            args.markdown_out,
            args.csv_out,
            args.json_out,
            args.update_doc,
            args.update_readme,
        )
        if p
    ]
    if len({path.resolve() for path in outputs}) != len(outputs):
        parser.error("output paths must be distinct")
    receipts, diagnostics = load_receipts(args.inputs, exclude=outputs)
    for diagnostic in diagnostics:
        print(diagnostic, file=sys.stderr)
    if args.strict and diagnostics:
        return 1

    generated = render_markdown(receipts)
    standalone = (
        "# AgenticCRE hardware benchmarks\n\n## Measured hardware comparison\n\n"
        + generated
        + "\n"
    )
    try:
        updates = {}
        if args.update_doc:
            updates[args.update_doc] = _marked_content(args.update_doc, "TABLE", generated)
        if args.update_readme:
            updates[args.update_readme] = _marked_content(
                args.update_readme, "SUMMARY", render_markdown(receipts, compact=True)
            )
        for path in (args.markdown_out, args.csv_out, args.json_out):
            if path:
                path.parent.mkdir(parents=True, exist_ok=True)
        if args.markdown_out:
            args.markdown_out.write_text(standalone, encoding="utf-8")
        if args.csv_out:
            with args.csv_out.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=_CSV_FIELDS)
                writer.writeheader()
                for receipt in receipts:
                    writer.writerow(
                        {
                            key: int(value)
                            if isinstance(value, float) and value.is_integer()
                            else value
                            for key, value in _row(receipt).items()
                        }
                    )
        if args.json_out:
            index = {
                "schema_version": schema.SCHEMA_VERSION,
                "receipts": [
                    {**r, "verdict": schema.verdict_for_receipt(r)} for r in receipts
                ],
            }
            args.json_out.write_text(
                json.dumps(index, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
        for path, content in updates.items():
            path.write_bytes(content)
        if not outputs:
            print(standalone, end="")
    except (OSError, ValueError) as exc:
        print(f"hardware report: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
