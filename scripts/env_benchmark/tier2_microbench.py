#!/usr/bin/env python3
"""Tier 2 model & optimizer microbenchmark for AgenticCRE environment benchmarking.

Executed INSIDE the fresh benchmark venv (optionally wrapped externally by
``scripts/run_with_resource_log.py`` per phase so each workload receives its own
uncontaminated RSS, swap, paging, and GPU VRAM profile).

Phases:
    - ``load_predict``: Phase A (Decima checkpoint load) + Phase B (repeated
      forward passes with per-call timing and median latency).
    - ``ledidi``: Phase C (Ledidi gradient optimization microbenchmark with
      per-iteration timing and 50-iteration projection).
    - ``ism``: Phase D (greedy ISM microbenchmark on CUDA, or an honest
      ``skipped_cpu`` entry with a 600-pass extrapolated per-round estimate on
      CPU).
    - ``all``: Run all phases sequentially in a single process and write
      ``tier2_results.json``.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import resource
import statistics
import sys
import time
from typing import Any, Dict, Iterator, Mapping, Optional

# ru_maxrss is in bytes on macOS and kilobytes on Linux.
_MAXRSS_TO_BYTES = 1 if sys.platform == "darwin" else 1024

_OPT_CAP_ENV_VARS = ("AGENTICCRE_MAX_OPT_ITERS", "AGENTICCRE_MAX_OPT_INITS")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def process_maxrss_gib() -> float:
    """Return process peak RSS (ru_maxrss) in GiB, platform-adjusted."""
    raw = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round((raw * _MAXRSS_TO_BYTES) / (1024 ** 3), 3)


def resolve_cpu_threads(env: Optional[Mapping[str, str]] = None) -> Optional[int]:
    """Return explicit thread count from TORCH/OMP/SLURM env vars, if set."""
    source = os.environ if env is None else env
    for key in ("TORCH_NUM_THREADS", "OMP_NUM_THREADS", "SLURM_CPUS_PER_TASK"):
        raw = source.get(key)
        if raw is None:
            continue
        text = str(raw).strip()
        if not text:
            continue
        # Handle SLURM forms like "8(x1)" defensively.
        digits = ""
        for ch in text:
            if ch.isdigit():
                digits += ch
            else:
                break
        if digits:
            val = int(digits)
            if val > 0:
                return val
    return None


def resolve_device(requested: str, cuda_available: bool) -> str:
    """Resolve requested device ('auto'|'cpu'|'cuda') against CUDA availability."""
    req = (requested or "auto").strip().lower()
    if req == "auto":
        return "cuda" if cuda_available else "cpu"
    if req == "cpu":
        return "cpu"
    if req == "cuda":
        if not cuda_available:
            raise RuntimeError("Requested --device cuda, but torch.cuda.is_available() is False.")
        return "cuda"
    raise ValueError(f"Unsupported device: {requested!r} (expected auto, cpu, or cuda)")


def resolve_phase_budget(
    device: str,
    ledidi_iters: Optional[int] = None,
    ism_iters: Optional[int] = None,
    run_ism: str = "auto",
) -> Dict[str, Any]:
    """Resolve default iteration budgets and whether ISM executes on this device."""
    mode = (run_ism or "auto").strip().lower()
    if mode not in ("auto", "always", "never"):
        raise ValueError(f"Unsupported --run-ism mode: {run_ism!r}")

    resolved_ledidi = (
        int(ledidi_iters) if ledidi_iters is not None else (10 if device == "cuda" else 5)
    )
    if resolved_ledidi <= 0:
        raise ValueError(f"ledidi_iters must be positive, got {resolved_ledidi}")

    if mode == "never":
        should_run_ism = False
        skip_status = "skipped"
    elif mode == "always":
        should_run_ism = True
        skip_status = None
    else:  # auto
        if device == "cuda":
            should_run_ism = True
            skip_status = None
        else:
            should_run_ism = False
            skip_status = "skipped_cpu"

    if should_run_ism:
        resolved_ism = int(ism_iters) if (ism_iters is not None and int(ism_iters) > 0) else 3
    else:
        resolved_ism = 0

    return {
        "ledidi_iters": resolved_ledidi,
        "should_run_ism": should_run_ism,
        "ism_skip_status": skip_status,
        "ism_iters": resolved_ism,
    }


@contextmanager
def unclamped_opt_env() -> Iterator[None]:
    """Temporarily unset optimizer ceiling env vars so microbench budgets aren't clipped."""
    saved: Dict[str, str] = {}
    for key in _OPT_CAP_ENV_VARS:
        if key in os.environ:
            saved[key] = os.environ.pop(key)
    try:
        yield
    finally:
        for key, value in saved.items():
            os.environ[key] = value


def compute_ledidi_metrics(
    wall_seconds: float,
    requested_iters: int,
    result: Mapping[str, Any],
) -> Dict[str, Any]:
    """Compute per-iteration rate and 50-iter projection from a Ledidi result."""
    reported_iters = result.get("iterations")
    if isinstance(reported_iters, (int, float)) and reported_iters > 0:
        actual_iters = int(reported_iters)
    else:
        actual_iters = int(requested_iters)

    wall = round(max(0.0, float(wall_seconds)), 4)
    sec_per_iter = round(wall / actual_iters, 4) if actual_iters > 0 else None
    projected_50 = round(sec_per_iter * 50.0 / 60.0, 2) if sec_per_iter is not None else None

    return {
        "status": "ok",
        "wall_seconds": wall,
        "requested_iters": int(requested_iters),
        "actual_iters": actual_iters,
        "seconds_per_iter": sec_per_iter,
        "projected_50_iter_minutes": projected_50,
        "num_edits": result.get("num_edits"),
        "start_score": result.get("start_score"),
        "best_score": result.get("best_score"),
        "improvement": result.get("improvement"),
        "target_mean": result.get("target_mean"),
        "background_mean": result.get("background_mean"),
        "objective_mode": result.get("objective_mode"),
    }


def compute_ism_metrics(
    wall_seconds: float,
    requested_iters: int,
    result: Mapping[str, Any],
) -> Dict[str, Any]:
    """Compute per-round rate and 20/100-round projections from an ISM result."""
    reported_iters = result.get("num_iterations")
    if isinstance(reported_iters, (int, float)) and reported_iters > 0:
        actual_iters = int(reported_iters)
    else:
        actual_iters = int(requested_iters)

    wall = round(max(0.0, float(wall_seconds)), 4)
    sec_per_round = round(wall / actual_iters, 4) if actual_iters > 0 else None
    proj_20 = round(sec_per_round * 20.0 / 60.0, 2) if sec_per_round is not None else None
    proj_100 = round(sec_per_round * 100.0 / 60.0, 2) if sec_per_round is not None else None

    return {
        "status": "ok",
        "extrapolated": False,
        "wall_seconds": wall,
        "requested_iters": int(requested_iters),
        "actual_iters": actual_iters,
        "seconds_per_round": sec_per_round,
        "projected_20_round_minutes": proj_20,
        "projected_100_round_minutes": proj_100,
        "start_score": result.get("start_score"),
        "best_score": result.get("best_score"),
        "improvement": result.get("improvement"),
        "target_mean": result.get("target_mean"),
        "background_mean": result.get("background_mean"),
        "converged": result.get("converged"),
    }


def build_skipped_ism_result(
    predict_median_seconds: Optional[float],
    element_length: int = 200,
    status: str = "skipped_cpu",
) -> Dict[str, Any]:
    """Construct an honest skipped-ISM record with an extrapolated CPU estimate."""
    forward_passes = 3 * int(element_length)
    extrap_sec: Optional[float] = None
    extrap_20_min: Optional[float] = None
    extrap_100_min: Optional[float] = None
    if (
        predict_median_seconds is not None
        and isinstance(predict_median_seconds, (int, float))
        and predict_median_seconds > 0
    ):
        extrap_sec = round(forward_passes * float(predict_median_seconds), 1)
        extrap_20_min = round(extrap_sec * 20.0 / 60.0, 1)
        extrap_100_min = round(extrap_sec * 100.0 / 60.0, 1)

    return {
        "status": status,
        "extrapolated": True,
        "seconds_per_round": extrap_sec,
        "projected_20_round_minutes": extrap_20_min,
        "projected_100_round_minutes": extrap_100_min,
        "extrapolated_seconds_per_round": extrap_sec,
        "extrapolated_20_round_minutes": extrap_20_min,
        "extrapolated_100_round_minutes": extrap_100_min,
        "forward_passes_per_round": forward_passes,
        "note": (
            f"{forward_passes} unbatched forward passes per {element_length}-bp ISM round; "
            "extrapolated from single-prediction latency, not executed on CPU"
        ),
    }


def _read_json(path: Path) -> Optional[Dict[str, Any]]:
    try:
        data = json.loads(path.read_text())
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def _write_json_atomic(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, default=str) + "\n")
    os.replace(tmp, path)


def _cuda_sync(torch_mod: Any, device: str) -> None:
    if device == "cuda" and torch_mod.cuda.is_available():
        torch_mod.cuda.synchronize()


def _cuda_peak_vram_gib(torch_mod: Any, device: str) -> Optional[float]:
    if device == "cuda" and torch_mod.cuda.is_available():
        return round(torch_mod.cuda.max_memory_allocated() / (1024 ** 3), 3)
    return None


def _probe_torch_runtime(requested_device: str) -> Dict[str, Any]:
    import torch

    cuda_avail = bool(torch.cuda.is_available())
    mps_backend = getattr(torch.backends, "mps", None)
    mps_avail = bool(mps_backend is not None and mps_backend.is_available())
    device = resolve_device(requested_device, cuda_avail)

    configured_threads = resolve_cpu_threads()
    if configured_threads is not None:
        torch.set_num_threads(configured_threads)

    gpu_name: Optional[str] = None
    gpu_vram_gib: Optional[float] = None
    if cuda_avail:
        try:
            gpu_name = str(torch.cuda.get_device_name(0))
            props = torch.cuda.get_device_properties(0)
            gpu_vram_gib = round(props.total_memory / (1024 ** 3), 3)
        except Exception:
            gpu_name = None
            gpu_vram_gib = None

    return {
        "torch_version": str(torch.__version__),
        "torch_cuda_available": cuda_avail,
        "torch_mps_available": mps_avail,
        "mps_used": False,
        "device": device,
        "gpu_name": gpu_name,
        "gpu_vram_gib": gpu_vram_gib,
        "torch_num_threads": int(torch.get_num_threads()),
        "configured_cpu_threads": configured_threads,
    }


def _run_load_phase(
    torch_mod: Any,
    insertion_site: str,
    device: str,
) -> Dict[str, Any]:
    from agenticcre.sdk.tools.decima_tools import get_tools_instance

    if device == "cuda" and torch_mod.cuda.is_available():
        torch_mod.cuda.reset_peak_memory_stats()
    _cuda_sync(torch_mod, device)
    t0 = time.perf_counter()
    try:
        tools = get_tools_instance(insertion_site=insertion_site, device=device)
        # ZebrafishDecimaTools loads the checkpoint and genome lazily on first
        # prediction; trigger both eagerly here so load.wall_seconds measures
        # actual checkpoint + genome load rather than wrapper construction.
        if hasattr(tools, "_load_model"):
            tools._load_model()
        if hasattr(tools, "_get_full_sequence"):
            tools._get_full_sequence()
        _cuda_sync(torch_mod, device)
        wall = round(time.perf_counter() - t0, 4)
        ckpt = getattr(tools, "checkpoint_path", None)
        vram = _cuda_peak_vram_gib(torch_mod, device)
        return {
            "status": "ok",
            "wall_seconds": wall,
            "rss_max_gib": process_maxrss_gib(),
            "peak_gpu_vram_gib": vram,
            "peak_gpu_memory_gib": vram,
            "insertion_site": insertion_site,
            "device": device,
            "checkpoint_path": str(ckpt) if ckpt is not None else None,
        }
    except Exception as exc:
        return {
            "status": "fail",
            "wall_seconds": round(time.perf_counter() - t0, 4),
            "error": f"{type(exc).__name__}: {exc}",
            "insertion_site": insertion_site,
            "device": device,
        }


def _warmup_forward(
    torch_mod: Any,
    start_seq: str,
    target_celltype: str,
    timepoint: str,
    insertion_site: str,
    device: str,
) -> float:
    """Run one untimed forward pass to warm cuDNN autotuning and lazy buffers."""
    from agenticcre.sdk.tools.decima_tools import decima_predict

    _cuda_sync(torch_mod, device)
    t0 = time.perf_counter()
    decima_predict(
        sequence=start_seq,
        target_celltype=target_celltype,
        timepoint=timepoint,
        insertion_site=insertion_site,
    )
    _cuda_sync(torch_mod, device)
    return round(time.perf_counter() - t0, 4)


def _run_predict_phase(
    torch_mod: Any,
    start_seq: str,
    target_celltype: str,
    timepoint: str,
    insertion_site: str,
    predict_repeats: int,
    device: str,
) -> Dict[str, Any]:
    from agenticcre.sdk.tools.decima_tools import decima_predict

    times = []
    last_res: Dict[str, Any] = {}
    try:
        warmup_seconds = _warmup_forward(
            torch_mod, start_seq, target_celltype, timepoint, insertion_site, device
        )
        if device == "cuda" and torch_mod.cuda.is_available():
            torch_mod.cuda.reset_peak_memory_stats()
        for _ in range(predict_repeats):
            _cuda_sync(torch_mod, device)
            t0 = time.perf_counter()
            last_res = decima_predict(
                sequence=start_seq,
                target_celltype=target_celltype,
                timepoint=timepoint,
                insertion_site=insertion_site,
            )
            _cuda_sync(torch_mod, device)
            times.append(round(time.perf_counter() - t0, 4))

        vram = _cuda_peak_vram_gib(torch_mod, device)
        return {
            "status": "ok",
            "warmup_seconds": warmup_seconds,
            "repeats": predict_repeats,
            "all_seconds": times,
            "median_seconds": round(statistics.median(times), 4),
            "min_seconds": round(min(times), 4),
            "max_seconds": round(max(times), 4),
            "n_tasks": last_res.get("num_tasks"),
            "target_count": last_res.get("target_count"),
            "background_count": last_res.get("background_count"),
            "target_mean": last_res.get("target_mean"),
            "background_mean": last_res.get("background_mean"),
            "log_gap": last_res.get("log_gap"),
            "rss_max_gib": process_maxrss_gib(),
            "peak_gpu_vram_gib": vram,
            "peak_gpu_memory_gib": vram,
        }
    except Exception as exc:
        return {
            "status": "fail",
            "repeats": predict_repeats,
            "all_seconds": times,
            "error": f"{type(exc).__name__}: {exc}",
        }


def _run_ledidi_phase(
    torch_mod: Any,
    out_dir: Path,
    start_seq: str,
    target_celltype: str,
    timepoint: str,
    element_length: int,
    insertion_site: str,
    ledidi_iters: int,
    device: str,
) -> Dict[str, Any]:
    from agenticcre.sdk.tools.ledidi_tools import ledidi_optimize

    try:
        warmup_seconds = _warmup_forward(
            torch_mod, start_seq, target_celltype, timepoint, insertion_site, device
        )
    except Exception:
        warmup_seconds = None

    if device == "cuda" and torch_mod.cuda.is_available():
        torch_mod.cuda.reset_peak_memory_stats()
    _cuda_sync(torch_mod, device)
    t0 = time.perf_counter()
    try:
        with unclamped_opt_env():
            res = ledidi_optimize(
                target_celltype=target_celltype,
                start_sequence=start_seq,
                timepoint=timepoint,
                element_length=element_length,
                max_iter=ledidi_iters,
                n_restarts=1,
                batch_size=2,
                insertion_site=insertion_site,
                allow_zero_edits=True,
                verbose=False,
                output_csv=str(out_dir / "ledidi_history"),
            )
        _cuda_sync(torch_mod, device)
        wall = time.perf_counter() - t0
        metrics = compute_ledidi_metrics(wall, ledidi_iters, res)
        metrics["warmup_seconds"] = warmup_seconds
        vram = _cuda_peak_vram_gib(torch_mod, device)
        metrics["rss_max_gib"] = process_maxrss_gib()
        metrics["peak_gpu_vram_gib"] = vram
        metrics["peak_gpu_memory_gib"] = vram
        return metrics
    except Exception as exc:
        return {
            "status": "fail",
            "wall_seconds": round(time.perf_counter() - t0, 4),
            "requested_iters": ledidi_iters,
            "error": f"{type(exc).__name__}: {exc}",
        }


def _run_ism_phase(
    torch_mod: Any,
    out_dir: Path,
    start_seq: str,
    target_celltype: str,
    timepoint: str,
    element_length: int,
    insertion_site: str,
    ism_iters: int,
    device: str,
) -> Dict[str, Any]:
    from agenticcre.sdk.tools.decima_tools import decima_optimize

    try:
        warmup_seconds = _warmup_forward(
            torch_mod, start_seq, target_celltype, timepoint, insertion_site, device
        )
    except Exception:
        warmup_seconds = None

    if device == "cuda" and torch_mod.cuda.is_available():
        torch_mod.cuda.reset_peak_memory_stats()
    _cuda_sync(torch_mod, device)
    t0 = time.perf_counter()
    try:
        with unclamped_opt_env():
            res = decima_optimize(
                target_celltype=target_celltype,
                start_sequence=start_seq,
                timepoint=timepoint,
                element_length=element_length,
                max_iterations=ism_iters,
                insertion_site=insertion_site,
                verbose=False,
                output_csv=str(out_dir / "ism_history.csv"),
            )
        _cuda_sync(torch_mod, device)
        wall = time.perf_counter() - t0
        if isinstance(res, dict) and res.get("error"):
            return {
                "status": "fail",
                "wall_seconds": round(wall, 4),
                "requested_iters": ism_iters,
                "error": str(res["error"]),
            }
        metrics = compute_ism_metrics(wall, ism_iters, res)
        metrics["warmup_seconds"] = warmup_seconds
        vram = _cuda_peak_vram_gib(torch_mod, device)
        metrics["rss_max_gib"] = process_maxrss_gib()
        metrics["peak_gpu_vram_gib"] = vram
        metrics["peak_gpu_memory_gib"] = vram
        return metrics
    except Exception as exc:
        return {
            "status": "fail",
            "wall_seconds": round(time.perf_counter() - t0, 4),
            "requested_iters": ism_iters,
            "error": f"{type(exc).__name__}: {exc}",
        }


def _find_predict_median(out_dir: Path, explicit: Optional[float]) -> Optional[float]:
    if explicit is not None:
        return float(explicit)
    lp = _read_json(out_dir / "phase_load_predict.json")
    if lp and isinstance(lp.get("predict"), dict):
        med = lp["predict"].get("median_seconds")
        if isinstance(med, (int, float)):
            return float(med)
    return None


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path, help="Output directory for microbench JSON")
    parser.add_argument(
        "--phase",
        choices=("all", "load_predict", "ledidi", "ism"),
        default="all",
        help="Run all phases in one process or a single phase for isolated resource logging",
    )
    parser.add_argument("--target-celltype", default="notochord")
    parser.add_argument("--timepoint", default="24hpf")
    parser.add_argument("--element-length", type=int, default=200)
    parser.add_argument("--insertion-site", default="pIGLET14a")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--predict-repeats", type=int, default=3)
    parser.add_argument("--ledidi-iters", type=int, default=None)
    parser.add_argument("--ism-iters", type=int, default=None)
    parser.add_argument("--run-ism", choices=("auto", "always", "never"), default="auto")
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    parser.add_argument(
        "--predict-median-seconds",
        type=float,
        default=None,
        help="Optional measured single-prediction median latency used for CPU ISM extrapolation",
    )
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    out_dir: Path = args.out.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    runtime = _probe_torch_runtime(args.device)
    device = runtime["device"]
    budget = resolve_phase_budget(
        device=device,
        ledidi_iters=args.ledidi_iters,
        ism_iters=args.ism_iters,
        run_ism=args.run_ism,
    )

    meta = {
        "recorded_at_utc": _now_iso(),
        "phase": args.phase,
        "target_celltype": args.target_celltype,
        "timepoint": args.timepoint,
        "element_length": args.element_length,
        "insertion_site": args.insertion_site,
        "seed": args.seed,
        "runtime": runtime,
        "budget": budget,
    }

    # Fast-path for standalone skipped ISM phase (avoid unnecessary model load on CPU).
    if args.phase == "ism" and not budget["should_run_ism"]:
        predict_median = _find_predict_median(out_dir, args.predict_median_seconds)
        ism_result = build_skipped_ism_result(
            predict_median_seconds=predict_median,
            element_length=args.element_length,
            status=budget["ism_skip_status"] or "skipped_cpu",
        )
        payload = {**meta, "ism": ism_result, "status": ism_result["status"]}
        _write_json_atomic(out_dir / "phase_ism.json", payload)
        print(json.dumps(payload, indent=2))
        return 0

    import torch
    from agenticcre.sdk.tools.decima_tools import generate_random_sequence

    start_seq = generate_random_sequence(args.element_length, seed=args.seed)
    meta["start_sequence_length"] = len(start_seq)

    any_failed = False

    if args.phase == "load_predict":
        load_res = _run_load_phase(torch, args.insertion_site, device)
        if load_res["status"] == "ok":
            predict_res = _run_predict_phase(
                torch,
                start_seq=start_seq,
                target_celltype=args.target_celltype,
                timepoint=args.timepoint,
                insertion_site=args.insertion_site,
                predict_repeats=args.predict_repeats,
                device=device,
            )
        else:
            predict_res = {"status": "fail", "error": "skipped because model load failed"}
        any_failed = load_res["status"] != "ok" or predict_res["status"] != "ok"
        payload = {
            **meta,
            "status": "fail" if any_failed else "ok",
            "checkpoint_load_seconds": load_res.get("wall_seconds") if load_res["status"] == "ok" else None,
            "load": load_res,
            "predict": predict_res,
        }
        _write_json_atomic(out_dir / "phase_load_predict.json", payload)
        print(json.dumps(payload, indent=2))
        return 1 if any_failed else 0

    if args.phase == "ledidi":
        warmup_load = _run_load_phase(torch, args.insertion_site, device)
        if warmup_load["status"] == "ok":
            ledidi_res = _run_ledidi_phase(
                torch,
                out_dir=out_dir,
                start_seq=start_seq,
                target_celltype=args.target_celltype,
                timepoint=args.timepoint,
                element_length=args.element_length,
                insertion_site=args.insertion_site,
                ledidi_iters=budget["ledidi_iters"],
                device=device,
            )
        else:
            ledidi_res = {"status": "fail", "error": f"model load failed: {warmup_load.get('error')}"}
        any_failed = ledidi_res["status"] != "ok"
        payload = {
            **meta,
            "status": ledidi_res["status"],
            "warmup_load_seconds": warmup_load.get("wall_seconds"),
            "ledidi": ledidi_res,
        }
        _write_json_atomic(out_dir / "phase_ledidi.json", payload)
        print(json.dumps(payload, indent=2))
        return 1 if any_failed else 0

    if args.phase == "ism":
        warmup_load = _run_load_phase(torch, args.insertion_site, device)
        if warmup_load["status"] == "ok":
            ism_res = _run_ism_phase(
                torch,
                out_dir=out_dir,
                start_seq=start_seq,
                target_celltype=args.target_celltype,
                timepoint=args.timepoint,
                element_length=args.element_length,
                insertion_site=args.insertion_site,
                ism_iters=budget["ism_iters"],
                device=device,
            )
        else:
            ism_res = {"status": "fail", "error": f"model load failed: {warmup_load.get('error')}"}
        any_failed = ism_res["status"] != "ok"
        payload = {
            **meta,
            "status": ism_res["status"],
            "warmup_load_seconds": warmup_load.get("wall_seconds"),
            "ism": ism_res,
        }
        _write_json_atomic(out_dir / "phase_ism.json", payload)
        print(json.dumps(payload, indent=2))
        return 1 if any_failed else 0

    # --phase all
    load_res = _run_load_phase(torch, args.insertion_site, device)
    if load_res["status"] == "ok":
        predict_res = _run_predict_phase(
            torch,
            start_seq=start_seq,
            target_celltype=args.target_celltype,
            timepoint=args.timepoint,
            insertion_site=args.insertion_site,
            predict_repeats=args.predict_repeats,
            device=device,
        )
        ledidi_res = _run_ledidi_phase(
            torch,
            out_dir=out_dir,
            start_seq=start_seq,
            target_celltype=args.target_celltype,
            timepoint=args.timepoint,
            element_length=args.element_length,
            insertion_site=args.insertion_site,
            ledidi_iters=budget["ledidi_iters"],
            device=device,
        )
        if budget["should_run_ism"]:
            ism_res = _run_ism_phase(
                torch,
                out_dir=out_dir,
                start_seq=start_seq,
                target_celltype=args.target_celltype,
                timepoint=args.timepoint,
                element_length=args.element_length,
                insertion_site=args.insertion_site,
                ism_iters=budget["ism_iters"],
                device=device,
            )
        else:
            ism_res = build_skipped_ism_result(
                predict_median_seconds=predict_res.get("median_seconds"),
                element_length=args.element_length,
                status=budget["ism_skip_status"] or "skipped_cpu",
            )
    else:
        err = f"skipped because model load failed: {load_res.get('error')}"
        predict_res = {"status": "fail", "error": err}
        ledidi_res = {"status": "fail", "error": err}
        ism_res = (
            {"status": "fail", "error": err}
            if budget["should_run_ism"]
            else build_skipped_ism_result(
                None,
                element_length=args.element_length,
                status=budget["ism_skip_status"] or "skipped_cpu",
            )
        )

    ism_failed = ism_res.get("status") == "fail"
    any_failed = (
        load_res["status"] != "ok"
        or predict_res["status"] != "ok"
        or ledidi_res["status"] != "ok"
        or ism_failed
    )
    payload = {
        **meta,
        "status": "fail" if any_failed else "ok",
        "checkpoint_load_seconds": load_res.get("wall_seconds") if load_res["status"] == "ok" else None,
        "load": load_res,
        "predict": predict_res,
        "ledidi": ledidi_res,
        "ism": ism_res,
    }
    _write_json_atomic(out_dir / "tier2_results.json", payload)
    print(json.dumps(payload, indent=2))
    return 1 if any_failed else 0


if __name__ == "__main__":
    sys.exit(main())
