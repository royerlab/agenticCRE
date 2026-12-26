"""Version 1.0 of the portable environment benchmark receipt.

Hardware and tier metadata can be extended without changing the version.
Missing measurements are omitted or null; zero is a measured value. A tier
may have an entry even when it did not complete (e.g. killed or skipped).
"""

from __future__ import annotations

from math import isfinite

SCHEMA_VERSION = "1.0"
ENVIRONMENT_ORDER = (
    ("mac_entry", "mac_m1", "mac_apple_silicon"),
    ("mac_pro", "mac_max"),
    ("linux_cpu", "hpc_cpu_8c"),
    ("hpc_cpu_16c",),
    ("gpu_workstation", "hpc_mid_gpu"),
    ("hpc_high_gpu",),
    ("ci_runner", "custom"),
)
TIER_KEYS = ("tier1_install", "tier2_microbench", "tier3_demo")

_REQUIRED_TEXT = ("run_id", "label", "environment_class", "recorded_at_utc")
_HARDWARE_TEXT = ("os", "architecture", "device")
_SKIP_STATES = {"skip", "skipped", "not_run", "not_applicable", "pending", "unavailable"}
_FAIL_STATES = {
    "fail",
    "failed",
    "error",
    "killed",
    "timeout",
    "timed_out",
    "oom",
    "cancelled",
    "canceled",
    "acceptance_failed",
    "interrupted",
}
_SUCCESS_STATES = {"ok", "pass", "passed", "success", "succeeded", "completed"}

_RESOURCE_FIELDS = (
    "peak_rss_gib",
    "peak_swap_gib",
    "peak_swap_used_bytes",
    "swapouts",
    "swapins",
    "pageouts",
    "pageins",
    "major_faults",
    "peak_gpu_memory_gib",
    "peak_gpu_memory_mb",
    "peak_gpu_utilization_pct",
    "slept_seconds",
)
_TIER_NUMBERS = {
    "tier1_install": ("wall_seconds", "venv_disk_gib"),
    "tier2_microbench": ("checkpoint_load_seconds",),
    "tier3_demo": ("wall_seconds", "elapsed_wall_seconds", "cost_usd"),
}
_KERNEL_NUMBERS = {
    "predict": ("median_seconds",),
    "ledidi": ("seconds_per_iter", "projected_50_iter_minutes"),
    "ism": ("seconds_per_round", "projected_20_round_minutes", "projected_100_round_minutes"),
}


def mapping(value) -> dict:
    return value if isinstance(value, dict) else {}


def _is_measurement(value) -> bool:
    if type(value) not in (int, float) or value < 0:
        return False
    try:
        return isfinite(value)
    except OverflowError:
        return False


def measurement(record: dict, *keys: str) -> int | float | None:
    """First present, non-negative numeric measurement (including zero)."""
    for key in keys:
        value = record.get(key)
        if _is_measurement(value):
            return value
    return None


def resource_sources(tier: dict):
    """The resource summary can be embedded or its measurements promoted to the tier."""
    yield tier
    for key in ("resources", "resource_summary"):
        yield mapping(tier.get(key))


def wall_seconds(tier: dict) -> int | float | None:
    for source in resource_sources(tier):
        if (value := measurement(source, "elapsed_wall_seconds", "wall_seconds")) is not None:
            return value
    return None


def _validate_numbers(record, keys, prefix, errors):
    for key in keys:
        value = record.get(key)
        if value is not None and not _is_measurement(value):
            errors.append(f"{prefix}{key} must be a non-negative finite number or null")


def _is_text(value):
    return isinstance(value, str) and bool(value.strip())


def validate_receipt(receipt: dict) -> list[str]:
    """Validate the receipt envelope and recognized measurement fields."""
    if not isinstance(receipt, dict):
        return ["receipt must be an object"]
    errors = []
    if receipt.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"schema_version must be {SCHEMA_VERSION!r}")
    for key in _REQUIRED_TEXT:
        if not _is_text(receipt.get(key)):
            errors.append(f"{key} must be a non-empty string")
    hardware = receipt.get("hardware")
    if not isinstance(hardware, dict):
        errors.append("hardware must be an object")
    else:
        for key in _HARDWARE_TEXT:
            if not _is_text(hardware.get(key)):
                errors.append(f"hardware.{key} must be a non-empty string")
        cpus = hardware.get("allocated_cpus")
        if type(cpus) is not int or cpus < 1:
            errors.append("hardware.allocated_cpus must be a positive integer")
        if type(hardware.get("mps_used")) is not bool:
            errors.append("hardware.mps_used must be a boolean")
        _validate_numbers(hardware, ("ram_gib", "gpu_vram_gib"), "hardware.", errors)

    def valid_tier_list(value):
        return (
            isinstance(value, list)
            and all(type(n) is int and n in (1, 2, 3) for n in value)
            and len(value) == len(set(value))
        )

    requested, completed = (receipt.get(k) for k in ("tiers_requested", "tiers_completed"))
    for key, value in (("tiers_requested", requested), ("tiers_completed", completed)):
        if not valid_tier_list(value):
            errors.append(f"{key} must be a list of distinct tier numbers (1, 2, 3)")
    if (
        valid_tier_list(requested)
        and valid_tier_list(completed)
        and set(completed) - set(requested)
    ):
        errors.append("tiers_completed must be a subset of tiers_requested")

    for key in TIER_KEYS:
        if key not in receipt:
            continue
        tier = receipt[key]
        if not isinstance(tier, dict):
            errors.append(f"{key} must be an object")
            continue
        if "status" in tier and not _is_text(tier["status"]):
            errors.append(f"{key}.status must be a non-empty string")
        _validate_numbers(tier, _TIER_NUMBERS[key] + _RESOURCE_FIELDS, f"{key}.", errors)
        for field in ("resources", "resource_summary"):
            resources = tier.get(field)
            if resources is not None and not isinstance(resources, dict):
                errors.append(f"{key}.{field} must be an object or null")
            elif isinstance(resources, dict):
                _validate_numbers(resources, _RESOURCE_FIELDS, f"{key}.{field}.", errors)
        if key == "tier2_microbench":
            for name, fields in _KERNEL_NUMBERS.items():
                kernel = tier.get(name)
                if kernel is not None and not isinstance(kernel, dict):
                    errors.append(f"{key}.{name} must be an object or null")
                elif isinstance(kernel, dict):
                    _validate_numbers(
                        kernel, fields + _RESOURCE_FIELDS, f"{key}.{name}.", errors
                    )
    return errors


def tier_state(tier: dict) -> str:
    """Group statuses for rendering. Preserve unknown text in the original receipt."""
    status = str(tier.get("status", "")).strip().lower().replace("-", "_").replace(" ", "_")
    if status in _SKIP_STATES or not tier:
        return "unrun"
    if status in _FAIL_STATES or tier.get("exit_code") not in (None, 0):
        return "failed"
    if status in _SUCCESS_STATES or tier.get("exit_code") == 0:
        return "passed"
    return "unknown"


def tier2_sources(tier: dict):
    yield from resource_sources(tier)
    for name in ("predict", "ledidi", "ism"):
        yield from resource_sources(mapping(tier.get(name)))


def resource_peak(sources, *keys: str) -> int | float | None:
    return max(
        (value for source in sources if (value := measurement(source, *keys)) is not None),
        default=None,
    )


def resource_delta(sources, key: str) -> int | float | None:
    """Largest reported interval delta, never sum overlapping sample windows."""
    return resource_peak(
        (
            view
            for source in sources
            for view in (source, mapping(source.get("paging_over_the_run")))
        ),
        key,
        f"{key}_delta",
    )


def peak_swap_gib(sources) -> int | float | None:
    values = []
    for source in sources:
        value = measurement(source, "peak_swap_gib")
        if value is None:
            byte_count = measurement(source, "peak_swap_used_bytes")
            if byte_count is not None:
                value = byte_count / 1024**3
        if value is not None:
            values.append(value)
    return max(values, default=None)


def projected_minutes(
    kernel: dict, field: str, rate_field: str, count: int
) -> int | float | None:
    estimate = measurement(kernel, field)
    rate = measurement(kernel, rate_field)
    return (
        estimate if estimate is not None else (rate / 60 * count if rate is not None else None)
    )


def verdict_for_receipt(receipt: dict) -> str:
    """Summarize measured timings without treating a projection as a trial."""
    install, micro, demo = (mapping(receipt.get(k)) for k in TIER_KEYS)
    install_state, micro_state, demo_state = map(tier_state, (install, micro, demo))
    if install_state == "failed":
        return "Install failed — check logs"

    hardware = mapping(receipt.get("hardware"))
    device = str(hardware.get("device", "")).lower()
    sources = [*tier2_sources(micro), *resource_sources(demo)]
    swap = peak_swap_gib(sources)
    swapouts = resource_delta(sources, "swapouts")
    pressure = (swap is not None and swap >= 1.0) or (swapouts is not None and swapouts > 1000)
    ledidi = mapping(micro.get("ledidi")) if micro_state != "unrun" else {}
    ism = mapping(micro.get("ism")) if micro_state != "unrun" else {}
    ledidi_minutes = (
        projected_minutes(ledidi, "projected_50_iter_minutes", "seconds_per_iter", 50)
        if tier_state(ledidi) != "failed"
        and (micro_state != "failed" or tier_state(ledidi) == "passed")
        else None
    )
    demo_wall = wall_seconds(demo) if demo_state == "passed" else None

    if device == "cpu":
        if ledidi_minutes is not None:
            time = f"~{ledidi_minutes:.3g} min / 50 iters"
            if pressure:
                return f"Ledidi feasible with swap risk ({time})"
            if ledidi_minutes <= 45:
                return f"Practical local Ledidi design ({time}); use GPU for ISM"
            return f"Light Ledidi exploration ({time}) + discovery; use GPU for sweeps"
        if tier_state(ledidi) == "failed" and (
            ledidi.get("exit_code") == -9
            or str(ledidi.get("status", "")).strip().lower() == "killed"
        ):
            peak_rss = resource_peak(resource_sources(ledidi), "peak_rss_gib")
            if peak_rss is not None:
                return f"Insufficient RAM for Ledidi (killed at {peak_rss:.3g} GiB); predict & discovery only"
            return "Insufficient RAM for Ledidi (killed); predict & discovery only"
        if pressure:
            if demo_wall is not None:
                return f"Capped demo completed in {demo_wall / 60:.3g} min; swapping observed"
            return "Tight RAM (swapping observed); CLI demos & discovery only"
    elif device == "cuda":
        ism_minutes = (
            projected_minutes(ism, "projected_20_round_minutes", "seconds_per_round", 20)
            if tier_state(ism) != "failed"
            and (micro_state != "failed" or tier_state(ism) == "passed")
            else None
        )
        if ism_minutes is not None:
            vram = measurement(hardware, "gpu_vram_gib")
            gpu = "High-VRAM CUDA" if vram is not None and vram >= 70 else "CUDA"
            if vram is not None:
                gpu += f" ({vram:g} GiB)"
            ledidi_time = (
                f"; Ledidi ~{ledidi_minutes:.3g} min / 50 iters"
                if ledidi_minutes is not None
                else ""
            )
            return f"{gpu}: ISM ~{ism_minutes:.3g} min / 20 rounds{ledidi_time}"
        if ledidi_minutes is not None:
            return f"CUDA Ledidi (~{ledidi_minutes:.3g} min / 50 iters); ISM not benchmarked"

    if demo_wall is not None:
        return f"Capped demo completed in {demo_wall / 60:.3g} min; optimizer throughput not measured"
    if install_state in {"passed", "unknown"} and 1 in receipt.get("tiers_completed", []):
        if micro_state == demo_state == "unrun":
            return "Install verified (run Tiers 2–3 to benchmark model speed)"
        return "Install verified; no completed optimizer timing"
    if install_state == "passed" and micro_state == demo_state == "unrun":
        return "Install verified (run Tiers 2–3 to benchmark model speed)"
    return "Insufficient measurements for a hardware recommendation"
