#!/usr/bin/env python3
"""Portable cross-platform environment benchmark runner for AgenticCRE.

Runs up to three benchmark tiers on macOS Apple Silicon, Linux CPU, Linux GPU,
or HPC SLURM nodes using Python's standard library only:

  Tier 1: Fresh wheel build, isolated venv install (torch + agenticcre + gReLU
          + Ledidi), ``pip check``, ``check_clean_install.py``, cold import
          timing, disk footprint, and optional public data fetch.
  Tier 2: Model load, single forward pass, Ledidi, and (on CUDA) ISM
          microbenchmarks — each wrapped individually in
          ``scripts/run_with_resource_log.py`` for uncontaminated per-phase
          RSS, swap, paging, and GPU VRAM peaks.
  Tier 3: Bounded end-to-end ``agenticcre design`` run under resource logging
          followed by ``scripts/check_design_acceptance.py check``, cost
          extraction, and tool-call profiling.

Always emits a ``"schema_version": "1.0"`` JSON receipt at
``<out>/env_benchmark_receipt.json``. Supports ``--collect-only`` so a SLURM
USR1 wall-limit warning handler can rebuild a valid partial receipt from
flushed stage artifacts and ``resource_samples.jsonl``.
"""

from __future__ import annotations

import argparse
import datetime as dt
from decimal import Decimal
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import shutil
import statistics
import subprocess
import sys
import time
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

if sys.version_info < (3, 8):
    sys.exit(
        f"run_env_benchmark.py requires Python 3.8+, got "
        f"{sys.version_info.major}.{sys.version_info.minor}."
    )

SCHEMA_VERSION = "1.0"

PUBLIC_DATA_ARTIFACTS: Tuple[str, ...] = (
    "daniodecima_checkpoint",
    "daniodecima_source",
    "zebrafish_grcz11_fasta",
    "zebrafish_grcz11_gtf",
)

# Lab-only HPC data env vars scrubbed in public data mode so the benchmark
# exercises the exact public-user data surface.
LAB_ONLY_ENV_VARS: Tuple[str, ...] = (
    "AGENTICCRE_ZEBRAHUB_RNA",
    "AGENTICCRE_ZEBRAHUB_ATAC",
    "AGENTICCRE_ZEBRAHUB_ATAC_PEAKS",
    "AGENTICCRE_ZEBRAHUB_MASTER",
    "ZEBRAHUB_ATLAS_PATH",
    "AGENTICCRE_ZEBRAHUB_MULTIOME",
    "AGENTICCRE_ZEBRAHUB_MULTIOME_DIR",
    "AGENTICCRE_ATAC_PEAKS_BED",
    "AGENTICCRE_PEAK_CACHE",
    "AGENTICCRE_CISBP_PWM_DIR",
    "AGENTICCRE_CISBP_DANIO_CONSENSUS",
    "AGENTICCRE_PROMOTER_EMB",
    "AGENTICCRE_ENHANCER_EMB",
)

# Bound-data artifact overrides also scrubbed in public mode so tools resolve
# artifacts strictly from AGENTICCRE_DATA_DIR staged by `agenticcre fetch-data`.
BOUND_DATA_ENV_VARS: Tuple[str, ...] = (
    "DECIMA_CHECKPOINT_DIR",
    "AGENTICCRE_DECIMA_CHECKPOINT",
    "DECIMA_SRC_DIR",
    "AGENTICCRE_GRCZ11_FASTA",
    "AGENTICCRE_ZEBRAFISH_FASTA",
    "GENOME_FASTA_PATH",
    "AGENTICCRE_GRCZ11_GTF",
    "AGENTICCRE_ZEBRAFISH_GTF",
    "GENOME_GTF_PATH",
)

GATE_DRIFT_RE = re.compile(r"expected\s+(\d+)\s+tools?.*?got\s+(\d+)", re.I | re.S)


def _now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def _to_utc(stamp: Any) -> Optional[dt.datetime]:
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


def _read_json(path: Path) -> Optional[Dict[str, Any]]:
    try:
        data = json.loads(path.read_text())
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    try:
        with path.open("r", encoding="utf-8", errors="replace") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    parsed = json.loads(line)
                except ValueError:
                    continue
                if isinstance(parsed, dict):
                    rows.append(parsed)
    except OSError:
        return []
    return rows


def _write_json_atomic(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, default=str) + "\n")
    os.replace(tmp, path)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def directory_size_gib(path: Path) -> Optional[float]:
    """Sum regular file sizes under ``path`` in GiB without following symlinks."""
    if not path.exists():
        return None
    total = 0
    for root, _dirs, files in os.walk(path, followlinks=False):
        root_p = Path(root)
        for name in files:
            fpath = root_p / name
            try:
                st = os.lstat(fpath)
            except OSError:
                continue
            if os.path.isfile(fpath) and not fpath.is_symlink():
                total += st.st_size
    return round(total / (1024 ** 3), 3)


def parse_tiers(spec: str) -> List[int]:
    """Parse comma-separated tier numbers into a sorted unique list of ints in {1,2,3}."""
    tiers: List[int] = []
    for piece in (spec or "").split(","):
        token = piece.strip()
        if not token:
            continue
        try:
            num = int(token)
        except ValueError as exc:
            raise ValueError(f"Invalid tier {token!r}; expected integers from 1, 2, 3") from exc
        if num not in (1, 2, 3):
            raise ValueError(f"Invalid tier {num}; expected 1, 2, or 3")
        if num not in tiers:
            tiers.append(num)
    if not tiers:
        raise ValueError("At least one tier (1, 2, or 3) must be requested")
    return sorted(tiers)


def parse_slurm_int(raw: Optional[str]) -> Optional[int]:
    """Parse a SLURM integer field like '8' or '8(x1)'."""
    if not raw:
        return None
    text = str(raw).strip()
    digits = ""
    for ch in text:
        if ch.isdigit():
            digits += ch
        else:
            break
    if not digits:
        return None
    value = int(digits)
    return value if value > 0 else None


def parse_slurm_mem_gib(
    env: Mapping[str, str],
    allocated_cpus: Optional[int] = None,
) -> Optional[float]:
    """Parse SLURM_MEM_PER_NODE or SLURM_MEM_PER_CPU into GiB."""
    def _parse_mb(raw: Optional[str]) -> Optional[float]:
        if not raw:
            return None
        text = str(raw).strip().upper()
        match = re.match(r"^(\d+(?:\.\d+)?)\s*([KMGT]?)$", text)
        if not match:
            return None
        value = float(match.group(1))
        unit = match.group(2)
        if value <= 0:
            return None
        if unit == "K":
            return value / 1024.0
        if unit in ("", "M"):
            return value
        if unit == "G":
            return value * 1024.0
        if unit == "T":
            return value * 1024.0 * 1024.0
        return None

    node_mb = _parse_mb(env.get("SLURM_MEM_PER_NODE"))
    if node_mb is not None:
        return round(node_mb / 1024.0, 2)

    cpu_mb = _parse_mb(env.get("SLURM_MEM_PER_CPU"))
    if cpu_mb is not None and allocated_cpus and allocated_cpus > 0:
        return round((cpu_mb * allocated_cpus) / 1024.0, 2)

    return None


def parse_nvidia_smi_rows(stdout: str) -> List[Dict[str, Any]]:
    """Parse ``nvidia-smi --query-gpu=name,memory.total --format=csv,noheader,nounits``."""
    gpus: List[Dict[str, Any]] = []
    for line in (stdout or "").splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 2:
            continue
        name = parts[0]
        if not name:
            continue
        try:
            mem_mib = float(parts[1].split()[0])
        except (ValueError, IndexError):
            continue
        gpus.append({
            "name": name,
            "vram_gib": round(mem_mib / 1024.0, 2),
        })
    return gpus


def _probe_nvidia_smi() -> List[Dict[str, Any]]:
    if shutil.which("nvidia-smi") is None:
        return []
    try:
        completed = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.total",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    return parse_nvidia_smi_rows(completed.stdout)


def _sysctl(key: str) -> Optional[str]:
    try:
        out = subprocess.run(
            ["sysctl", "-n", key],
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        ).stdout.strip()
        return out or None
    except (OSError, subprocess.SubprocessError):
        return None


def _parse_proc_cpuinfo_brand(text: str) -> Optional[str]:
    for line in text.splitlines():
        if line.lower().startswith("model name") and ":" in line:
            val = line.split(":", 1)[1].strip()
            if val:
                return val
    return None


def _parse_proc_cpuinfo_physical_cores(text: str) -> Optional[int]:
    pairs = set()
    phys_id: Optional[str] = None
    core_id: Optional[str] = None
    for line in text.splitlines():
        if not line.strip():
            if phys_id is not None and core_id is not None:
                pairs.add((phys_id, core_id))
            phys_id = None
            core_id = None
            continue
        if ":" not in line:
            continue
        key, _, val = line.partition(":")
        k = key.strip().lower()
        v = val.strip()
        if k == "physical id":
            phys_id = v
        elif k == "core id":
            core_id = v
    if phys_id is not None and core_id is not None:
        pairs.add((phys_id, core_id))
    return len(pairs) if pairs else None


def _probe_cpu_info(system: str) -> Tuple[Optional[str], Optional[int]]:
    if system == "Darwin":
        brand = _sysctl("machdep.cpu.brand_string")
        phys = parse_slurm_int(_sysctl("hw.physicalcpu"))
        return brand, phys
    if system == "Linux":
        try:
            text = Path("/proc/cpuinfo").read_text(errors="replace")
        except OSError:
            return platform.processor() or None, None
        return (
            _parse_proc_cpuinfo_brand(text) or platform.processor() or None,
            _parse_proc_cpuinfo_physical_cores(text),
        )
    return platform.processor() or None, None


def _probe_ram_total_gib(system: str) -> Optional[float]:
    if system == "Darwin":
        raw = _sysctl("hw.memsize")
        if raw and raw.isdigit():
            return round(int(raw) / (1024 ** 3), 2)
    if system == "Linux":
        try:
            for line in Path("/proc/meminfo").read_text().splitlines():
                if line.startswith("MemTotal:"):
                    kb = int(line.split()[1])
                    return round((kb * 1024) / (1024 ** 3), 2)
        except (OSError, ValueError, IndexError):
            pass
    try:
        pages = os.sysconf("SC_PHYS_PAGES")
        page_size = os.sysconf("SC_PAGE_SIZE")
        if pages > 0 and page_size > 0:
            return round((pages * page_size) / (1024 ** 3), 2)
    except (OSError, ValueError, AttributeError):
        pass
    return None


def probe_hardware(
    env: Optional[Mapping[str, str]] = None,
    *,
    system: Optional[str] = None,
    os_platform: Optional[str] = None,
    architecture: Optional[str] = None,
    python_version: Optional[str] = None,
    logical_cpus: Optional[int] = None,
    physical_cpus: Optional[int] = None,
    cpu_brand: Optional[str] = None,
    ram_total_gib: Optional[float] = None,
    gpus: Optional[List[Dict[str, Any]]] = None,
    slurm_available: Optional[bool] = None,
) -> Dict[str, Any]:
    """Collect a portable hardware & scheduler fingerprint."""
    environ = os.environ if env is None else env
    sys_name = system or platform.system()
    plat_str = os_platform or platform.platform()
    arch = architecture or platform.machine()
    py_ver = python_version or platform.python_version()
    log_cpus = int(logical_cpus) if logical_cpus is not None else (os.cpu_count() or 1)

    if cpu_brand is None or physical_cpus is None:
        detected_brand, detected_phys = _probe_cpu_info(sys_name)
        if cpu_brand is None:
            cpu_brand = detected_brand
        if physical_cpus is None:
            physical_cpus = detected_phys

    if ram_total_gib is None:
        ram_total_gib = _probe_ram_total_gib(sys_name)

    slurm_cpus = parse_slurm_int(environ.get("SLURM_CPUS_PER_TASK")) or parse_slurm_int(
        environ.get("SLURM_CPUS_ON_NODE")
    )
    if slurm_cpus is not None:
        alloc_cpus = slurm_cpus
    else:
        alloc_cpus = log_cpus
        if hasattr(os, "sched_getaffinity") and env is None:
            try:
                aff = len(os.sched_getaffinity(0))
                if 0 < aff < log_cpus:
                    alloc_cpus = aff
            except OSError:
                pass
    alloc_cpus = max(1, int(alloc_cpus))

    slurm_ram = parse_slurm_mem_gib(environ, allocated_cpus=alloc_cpus)
    alloc_ram = slurm_ram if slurm_ram is not None else ram_total_gib

    gpu_list = _probe_nvidia_smi() if gpus is None else gpus
    has_gpu = bool(gpu_list)
    device = "cuda" if has_gpu else "cpu"
    gpu_name = gpu_list[0]["name"] if has_gpu else None
    gpu_vram_gib = gpu_list[0]["vram_gib"] if has_gpu else None

    has_slurm = (shutil.which("sbatch") is not None) if slurm_available is None else bool(slurm_available)
    slurm_partition = environ.get("SLURM_JOB_PARTITION") or environ.get("SLURM_PARTITION") or None
    slurm_job_id = environ.get("SLURM_JOB_ID") or None

    default_optimizer = "ism" if (device == "cuda" or has_slurm) else "ledidi"

    return {
        "os": sys_name,
        "os_platform": plat_str,
        "architecture": arch,
        "python_version": py_ver,
        "cpu_brand": cpu_brand,
        "cpu_model": cpu_brand,
        "logical_cpus": log_cpus,
        "physical_cpus": physical_cpus,
        "allocated_cpus": alloc_cpus,
        "ram_gib": alloc_ram if alloc_ram is not None else ram_total_gib,
        "ram_total_gib": ram_total_gib,
        "allocated_ram_gib": alloc_ram,
        "device": device,
        "torch_version": None,
        "torch_cuda_available": has_gpu,
        "torch_mps_available": False,
        "mps_used": False,
        "gpu_name": gpu_name,
        "gpu_model": gpu_name,
        "gpu_count": len(gpu_list),
        "gpu_vram_gib": gpu_vram_gib,
        "slurm_available": has_slurm,
        "slurm_partition": slurm_partition,
        "slurm_job_id": slurm_job_id,
        "default_optimizer": default_optimizer,
    }


def infer_environment_class(hardware: Mapping[str, Any]) -> str:
    """Infer a canonical environment_class from hardware fingerprint."""
    sys_name = str(hardware.get("os") or "").lower()
    arch = str(hardware.get("architecture") or "").lower()
    device = str(hardware.get("device") or "cpu").lower()
    in_slurm = bool(hardware.get("slurm_job_id") or hardware.get("slurm_partition"))

    if sys_name == "darwin":
        if "arm" in arch or "aarch64" in arch:
            return "mac_apple_silicon"
        return "custom"

    if device == "cuda":
        vram = hardware.get("gpu_vram_gib")
        if in_slurm or hardware.get("slurm_available"):
            if isinstance(vram, (int, float)) and vram >= 80:
                return "hpc_high_gpu"
            return "hpc_mid_gpu"
        return "gpu_workstation"

    if in_slurm:
        cpus = hardware.get("allocated_cpus") or hardware.get("logical_cpus") or 0
        if cpus <= 8:
            return "hpc_cpu_8c"
        if cpus <= 16:
            return "hpc_cpu_16c"
        return "linux_cpu"

    return "linux_cpu"


def build_default_label(hardware: Mapping[str, Any], environment_class: str) -> str:
    """Generate a concise human-readable hardware label."""
    sys_name = str(hardware.get("os") or "Unknown OS")
    device = str(hardware.get("device") or "cpu").lower()
    ram = hardware.get("allocated_ram_gib") or hardware.get("ram_total_gib")
    ram_str = f"{round(ram)} GiB" if isinstance(ram, (int, float)) else "? GiB"

    if device == "cuda":
        gpu = hardware.get("gpu_name") or "CUDA GPU"
        vram = hardware.get("gpu_vram_gib")
        vram_str = f" {round(vram)} GB" if isinstance(vram, (int, float)) else ""
        if environment_class == "hpc_high_gpu":
            return f"HPC High-GPU ({gpu}{vram_str})"
        if environment_class == "hpc_mid_gpu":
            return f"HPC Mid-GPU ({gpu}{vram_str})"
        return f"{sys_name} GPU ({gpu}{vram_str})"

    if sys_name == "Darwin":
        brand = hardware.get("cpu_brand") or hardware.get("architecture") or "Apple Silicon"
        return f"macOS {brand} ({ram_str})"

    cpus = hardware.get("allocated_cpus") or hardware.get("logical_cpus") or "?"
    prefix = "HPC Linux CPU" if environment_class.startswith("hpc_") else f"{sys_name} CPU"
    return f"{prefix} ({cpus} cores, {ram_str})"


def refine_label(
    label: Optional[str],
    hardware: Mapping[str, Any],
    environment_class: str,
) -> str:
    """Expand GPU placeholders or refine default HPC GPU row labels with runtime gpu_name."""
    if not label or not label.strip():
        return build_default_label(hardware, environment_class)

    text = label.strip()
    gpu_name = hardware.get("gpu_name")
    gpu_vram = hardware.get("gpu_vram_gib")
    vram_str = f"{round(gpu_vram)} GB" if isinstance(gpu_vram, (int, float)) else ""

    if "{gpu_name}" in text or "{gpu_vram_gib}" in text:
        return text.format(
            gpu_name=gpu_name or "GPU",
            gpu_vram_gib=round(gpu_vram) if isinstance(gpu_vram, (int, float)) else "?",
        )

    if (
        environment_class in ("hpc_mid_gpu", "hpc_high_gpu")
        and gpu_name
        and (text.startswith("HPC Mid-GPU (") or text.startswith("HPC High-GPU ("))
        and gpu_name.lower() not in text.lower()
    ):
        prefix = "HPC High-GPU" if environment_class == "hpc_high_gpu" else "HPC Mid-GPU"
        suffix = f" {vram_str}" if vram_str else ""
        return f"{prefix} ({gpu_name}{suffix})"

    return text


def resolve_torch_backend(requested: str, system: str, has_gpu: bool) -> str:
    """Select torch backend ('pypi'|'cpu'|'cu124') for the target platform."""
    req = (requested or "auto").strip().lower()
    if req != "auto":
        if req not in ("cpu", "cu124", "pypi"):
            raise ValueError(f"Unsupported torch backend: {requested!r}")
        return req
    if system == "Darwin":
        return "pypi"
    return "cu124" if has_gpu else "cpu"


def resolve_clean_install_torch_source(system: str) -> str:
    """Select --torch-source for scripts/check_clean_install.py."""
    return "pypi" if system == "Darwin" else "pytorch-cpu"


def resolve_default_python_version(
    requested: Optional[str],
    use_venv_python: bool,
    system: str,
) -> str:
    """Select the target Python version for the fresh benchmark venv."""
    if use_venv_python:
        return f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    if requested:
        return requested.strip()
    return "3.12" if system == "Darwin" else "3.11.3"


def resolve_installer(requested: str, uv_path: Optional[str] = None) -> str:
    """Select 'uv' or 'pip' for fresh venv creation and package installation."""
    req = (requested or "auto").strip().lower()
    if req == "auto":
        found_uv = uv_path if uv_path is not None else shutil.which("uv")
        return "uv" if found_uv else "pip"
    if req in ("uv", "pip"):
        return req
    raise ValueError(f"Unsupported installer: {requested!r}")


def resolve_data_mode(requested: str, env: Optional[Mapping[str, str]] = None) -> str:
    """Resolve 'auto'|'public'|'bound' against DECIMA_CHECKPOINT_DIR weights."""
    req = (requested or "auto").strip().lower()
    if req in ("public", "bound"):
        return req
    if req != "auto":
        raise ValueError(f"Unsupported data mode: {requested!r}")
    environ = os.environ if env is None else env
    ckpt_dir = environ.get("DECIMA_CHECKPOINT_DIR", "").strip()
    if ckpt_dir:
        p = Path(ckpt_dir)
        if p.is_dir() and any(p.rglob("*.ckpt")):
            return "bound"
    return "public"


def should_use_caffeinate(
    flag: Optional[bool],
    system: str,
    caffeinate_path: Optional[str] = None,
) -> bool:
    """Decide whether to wrap long commands with macOS ``caffeinate -i``."""
    if flag is False:
        return False
    binary = (
        caffeinate_path
        if caffeinate_path is not None
        else ("/usr/bin/caffeinate" if Path("/usr/bin/caffeinate").is_file() else shutil.which("caffeinate"))
    )
    if flag is True:
        return bool(binary)
    return system == "Darwin" and bool(binary)


def wrap_with_caffeinate(
    cmd: Sequence[str],
    enabled: bool,
    caffeinate_bin: str = "/usr/bin/caffeinate",
) -> List[str]:
    """Prefix a command with ``caffeinate -i`` when enabled."""
    if enabled:
        return [caffeinate_bin, "-i", *cmd]
    return list(cmd)


def scrub_env_for_public_mode(
    env: Mapping[str, str],
    data_dir: Optional[Path] = None,
) -> Dict[str, str]:
    """Return a copy of ``env`` scrubbed of HPC lab-only and bound-data env vars."""
    cleaned = dict(env)
    for key in (*LAB_ONLY_ENV_VARS, *BOUND_DATA_ENV_VARS):
        cleaned.pop(key, None)
    if data_dir is not None:
        cleaned["AGENTICCRE_DATA_DIR"] = str(data_dir)
    return cleaned


def apply_thread_pins(env: Dict[str, str]) -> Dict[str, str]:
    """Pin BLAS/OpenMP/Torch threads to SLURM_CPUS_PER_TASK when running under SLURM."""
    cpus = parse_slurm_int(env.get("SLURM_CPUS_PER_TASK"))
    if cpus is not None:
        text = str(cpus)
        for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "TORCH_NUM_THREADS"):
            env[key] = text
    return env


def summarize_resource_samples(rows: Sequence[Mapping[str, Any]]) -> Optional[Dict[str, Any]]:
    """Derive a resource summary from ``resource_samples.jsonl`` when summary is absent."""
    if not rows:
        return None

    def _peak(values):
        return max((v for v in values if v is not None), default=None)

    gaps = [
        Decimal(str(right["elapsed_seconds"])) - Decimal(str(left["elapsed_seconds"]))
        for left, right in zip(rows, rows[1:])
        if left.get("elapsed_seconds") is not None and right.get("elapsed_seconds") is not None
    ]
    utc_times = [_to_utc(r.get("t")) for r in rows]
    valid_utc = [t for t in utc_times if t is not None]
    max_utc_gap: Optional[float] = None
    for left, right in zip(utc_times, utc_times[1:]):
        if left is not None and right is not None:
            gap = (right - left).total_seconds()
            max_utc_gap = round(max(max_utc_gap or 0.0, gap), 2)

    elapsed_wall: Optional[float] = None
    if len(valid_utc) >= 2:
        elapsed_wall = round(max(0.0, (valid_utc[-1] - valid_utc[0]).total_seconds()), 2)
    elif rows[-1].get("elapsed_seconds") is not None:
        elapsed_wall = round(max(0.0, float(rows[-1]["elapsed_seconds"])), 2)

    monotonic_sec = (
        round(max(0.0, float(rows[-1]["elapsed_seconds"])), 2)
        if rows[-1].get("elapsed_seconds") is not None
        else None
    )
    slept_sec: Optional[float] = None
    if elapsed_wall is not None and monotonic_sec is not None:
        slept_sec = round(max(0.0, elapsed_wall - monotonic_sec), 2)

    peak_rss = _peak(r.get("rss_bytes") for r in rows)
    systems = [r["system"] for r in rows if isinstance(r.get("system"), dict)]
    swap_used: List[Optional[int]] = []
    for system in systems:
        value = system.get("swap_used_bytes")
        if value is None and system.get("swap_used_mb") is not None:
            value = int(float(system["swap_used_mb"]) * 1024 * 1024)
        swap_used.append(value)

    paging: Dict[str, int] = {}
    if systems:
        for key in (
            "pageins_total",
            "pageouts_total",
            "swapins_total",
            "swapouts_total",
            "major_faults_total",
        ):
            start, end = systems[0].get(key), systems[-1].get(key)
            if start is not None and end is not None:
                delta = int(end) - int(start)
                if delta >= 0:
                    paging[key.replace("_total", "")] = delta

    gpus = [gpu for r in rows for gpu in (r.get("gpu") or []) if isinstance(gpu, dict)]

    return {
        "derived_from": "resource_samples.jsonl",
        "n_samples": len(rows),
        "started_at": rows[0].get("t"),
        "ended_at": rows[-1].get("t"),
        "wall_seconds": elapsed_wall,
        "elapsed_wall_seconds": elapsed_wall,
        "monotonic_seconds": monotonic_sec,
        "slept_seconds": slept_sec,
        "max_sample_gap_seconds": max_utc_gap,
        "median_sample_gap_seconds": float(statistics.median(gaps)) if gaps else None,
        "peak_rss_bytes": peak_rss,
        "peak_rss_gib": round(peak_rss / (1024 ** 3), 3) if peak_rss is not None else None,
        "peak_processes": _peak(r.get("n_processes") for r in rows),
        "sampled_cpu_seconds": rows[-1].get("cpu_seconds"),
        "peak_rss_bytes_machine": _peak(
            (r.get("machine_processes") or {}).get("rss_bytes_machine") for r in rows
        ),
        "peak_swap_used_bytes": _peak(swap_used),
        "paging_over_the_run": paging or None,
        "gpu_present": bool(gpus),
        "peak_gpu_memory_mb": _peak(g.get("memory_used_mb") for g in gpus),
        "peak_gpu_utilization_pct": _peak(g.get("utilization_pct") for g in gpus),
    }


def load_resource_summary(resource_dir: Path) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Load ``resource_summary.json`` or derive from ``resource_samples.jsonl``."""
    summary = _read_json(resource_dir / "resource_summary.json")
    if summary is not None:
        return summary, "resource_summary.json"
    samples = _read_jsonl(resource_dir / "resource_samples.jsonl")
    derived = summarize_resource_samples(samples)
    if derived is not None:
        return derived, "resource_samples.jsonl"
    return None, None


def _nonneg_num(value: Any) -> Optional[float]:
    if type(value) in (int, float) and math.isfinite(value) and value >= 0:
        return value
    return None


def extract_resource_fields(summary: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    """Promote schema-recognized resource metrics from a resource summary dict."""
    if not summary:
        return {}
    out: Dict[str, Any] = {}

    rss_gib = _nonneg_num(summary.get("peak_rss_gib"))
    if rss_gib is None:
        rss_bytes = _nonneg_num(summary.get("peak_rss_bytes"))
        if rss_bytes is not None:
            rss_gib = round(rss_bytes / (1024 ** 3), 3)
    # getrusage ru_maxrss catches short memory spikes (and OOM peaks) between
    # ps polling intervals; keep the larger of the two as peak_rss_gib.
    rusage_maxrss_bytes = _nonneg_num(summary.get("rusage_children_maxrss_bytes"))
    if rusage_maxrss_bytes is not None:
        rusage_gib = round(rusage_maxrss_bytes / (1024 ** 3), 3)
        out["rusage_maxrss_gib"] = rusage_gib
        rss_gib = rusage_gib if rss_gib is None else max(rss_gib, rusage_gib)
    if rss_gib is not None:
        out["peak_rss_gib"] = rss_gib

    swap_bytes = _nonneg_num(summary.get("peak_swap_used_bytes"))
    if swap_bytes is not None:
        out["peak_swap_used_bytes"] = int(swap_bytes)
        out["peak_swap_gib"] = round(swap_bytes / (1024 ** 3), 3)

    paging = summary.get("paging_over_the_run")
    if isinstance(paging, dict):
        clean_paging = {}
        for k in ("swapouts", "swapins", "pageouts", "pageins", "major_faults"):
            val = _nonneg_num(paging.get(k))
            if val is not None:
                out[k] = int(val)
                clean_paging[k] = int(val)
        if clean_paging:
            out["paging_over_run"] = clean_paging

    gpu_mb = _nonneg_num(summary.get("peak_gpu_memory_mb"))
    if gpu_mb is not None:
        out["peak_gpu_memory_mb"] = round(float(gpu_mb), 2)
        gpu_gib = round(float(gpu_mb) / 1024.0, 3)
        out["peak_gpu_memory_gib"] = gpu_gib
        out["peak_gpu_vram_gib"] = gpu_gib

    gpu_util = _nonneg_num(summary.get("peak_gpu_utilization_pct"))
    if gpu_util is not None:
        out["peak_gpu_utilization_pct"] = round(float(gpu_util), 2)
        out["peak_gpu_util_pct"] = round(float(gpu_util), 2)

    slept = _nonneg_num(summary.get("slept_seconds"))
    if slept is not None:
        out["slept_seconds"] = round(float(slept), 2)
    if isinstance(summary.get("sleep_detected"), bool):
        out["sleep_detected"] = summary["sleep_detected"]

    wall = _nonneg_num(summary.get("elapsed_wall_seconds"))
    if wall is None:
        wall = _nonneg_num(summary.get("wall_seconds"))
    if wall is not None:
        out["elapsed_wall_seconds"] = round(float(wall), 2)
        out["wall_seconds"] = round(float(wall), 2)

    return out


def classify_clean_install_gate(rc: Optional[int], log_path: Path) -> Dict[str, Any]:
    """Classify check_clean_install.py outcome into pass / tool_count_drift / fail / skipped."""
    if rc is None:
        return {"rc": None, "verdict": "skipped", "detail": ""}
    if rc == 0:
        return {"rc": 0, "verdict": "pass", "detail": ""}
    text = ""
    try:
        text = log_path.read_text(errors="replace")
    except OSError:
        pass
    hit = GATE_DRIFT_RE.search(text)
    if hit:
        return {
            "rc": rc,
            "verdict": "tool_count_drift",
            "detail": f"expected {hit.group(1)} tools, got {hit.group(2)}",
        }
    tail = "\n".join(text.splitlines()[-20:])
    return {"rc": rc, "verdict": "fail", "detail": tail}


def _run_logged(
    cmd: Sequence[str],
    log_path: Path,
    *,
    cwd: Optional[Path] = None,
    env: Optional[Mapping[str, str]] = None,
    timeout: Optional[float] = None,
) -> Tuple[int, float]:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()
    with log_path.open("w", encoding="utf-8") as handle:
        handle.write(f"# CMD: {json.dumps(list(cmd))}\n")
        if cwd is not None:
            handle.write(f"# CWD: {cwd}\n")
        handle.flush()
        try:
            proc = subprocess.run(
                list(cmd),
                cwd=str(cwd) if cwd is not None else None,
                env=dict(env) if env is not None else None,
                stdout=handle,
                stderr=subprocess.STDOUT,
                timeout=timeout,
                check=False,
            )
            rc = proc.returncode
        except subprocess.TimeoutExpired:
            handle.write(f"\n# TIMEOUT after {timeout}s\n")
            rc = 124
        except OSError as exc:
            handle.write(f"\n# LAUNCH ERROR: {exc}\n")
            rc = 127
    return rc, round(time.monotonic() - t0, 3)


def _git_head_sha(repo: Path) -> Optional[str]:
    if not (repo / ".git").exists():
        return None
    try:
        out = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        ).stdout.strip()
        return out or None
    except (OSError, subprocess.SubprocessError):
        return None


def _venv_python(venv_dir: Path) -> Path:
    return venv_dir / "bin" / "python"


def _venv_cli(venv_dir: Path) -> Path:
    return venv_dir / "bin" / "agenticcre"


def _probe_venv_runtime(venv_py: Path, env: Mapping[str, str]) -> Optional[Dict[str, Any]]:
    code = (
        "import importlib.metadata as m, json, platform, torch;"
        "mps = getattr(torch.backends, 'mps', None);"
        "print(json.dumps({"
        "'agenticcre_version': m.version('agenticcre'),"
        "'python_version': platform.python_version(),"
        "'torch_version': str(torch.__version__),"
        "'torch_cuda_available': bool(torch.cuda.is_available()),"
        "'torch_mps_available': bool(mps is not None and mps.is_available()),"
        "'mps_used': False,"
        "'gpu_name': str(torch.cuda.get_device_name(0)) if torch.cuda.is_available() else None,"
        "'gpu_vram_gib': round(torch.cuda.get_device_properties(0).total_memory / 1024**3, 2) "
        "if torch.cuda.is_available() else None"
        "}))"
    )
    clean = dict(env)
    clean.pop("PYTHONPATH", None)
    clean.pop("PYTHONHOME", None)
    try:
        proc = subprocess.run(
            [str(venv_py), "-I", "-c", code],
            env=clean,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    for line in reversed(proc.stdout.splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                return json.loads(line)
            except ValueError:
                continue
    return None


def _time_venv_import(venv_py: Path, expr: str, env: Mapping[str, str]) -> Tuple[bool, float, str]:
    clean = dict(env)
    clean.pop("PYTHONPATH", None)
    clean.pop("PYTHONHOME", None)
    t0 = time.monotonic()
    try:
        proc = subprocess.run(
            [str(venv_py), "-I", "-c", expr],
            env=clean,
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
        elapsed = round(time.monotonic() - t0, 3)
        return proc.returncode == 0, elapsed, (proc.stderr or proc.stdout).strip()[:500]
    except (OSError, subprocess.SubprocessError) as exc:
        return False, round(time.monotonic() - t0, 3), str(exc)


def _run_tier1(
    *,
    out_dir: Path,
    repo: Path,
    requested_sha: Optional[str],
    wheel_override: Optional[Path],
    python_version: str,
    installer: str,
    torch_backend: str,
    data_mode: str,
    data_dir: Path,
    tiers_requested: Sequence[int],
    skip_clean_install_gate: bool,
    system: str,
    base_env: Mapping[str, str],
) -> Tuple[Dict[str, Any], Path, Optional[Dict[str, Any]]]:
    t_stage0 = time.monotonic()
    tier1_dir = out_dir / "tier1"
    wheel_dir = tier1_dir / "wheel"
    logs_dir = tier1_dir / "logs"
    venv_dir = out_dir / "env" / "run"
    wheel_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)

    # 1. Build or copy wheel.
    build_seconds = 0.0
    build_rc = 0
    wheel_path: Optional[Path] = None
    if wheel_override is not None:
        t0 = time.monotonic()
        dest = wheel_dir / wheel_override.name
        shutil.copy2(wheel_override, dest)
        wheel_path = dest
        build_seconds = round(time.monotonic() - t0, 3)
    else:
        build_src = repo
        head_sha = _git_head_sha(repo)
        # Always export into an isolated src/ tree whenever a git SHA is given
        # so parallel SLURM matrix rows never race on shared build/ or egg-info/
        # directories inside the checkout.
        if requested_sha and head_sha:
            src_export = tier1_dir / "src"
            if src_export.exists():
                shutil.rmtree(src_export)
            rc_clone, _ = _run_logged(
                ["git", "clone", "-q", "--no-checkout", "--shared", str(repo), str(src_export)],
                logs_dir / "git-clone.log",
                env=base_env,
                timeout=300,
            )
            if rc_clone == 0:
                rc_co, _ = _run_logged(
                    ["git", "-C", str(src_export), "checkout", "-q", requested_sha],
                    logs_dir / "git-checkout.log",
                    env=base_env,
                    timeout=300,
                )
                if rc_co == 0:
                    build_src = src_export
                else:
                    build_rc = rc_co
            else:
                build_rc = rc_clone
        if build_rc == 0:
            if installer == "uv":
                build_cmd = ["uv", "build", "--wheel", "--out-dir", str(wheel_dir), str(build_src)]
            else:
                build_cmd = [
                    sys.executable,
                    "-m",
                    "pip",
                    "wheel",
                    "--no-deps",
                    "--wheel-dir",
                    str(wheel_dir),
                    str(build_src),
                ]
            build_rc, build_seconds = _run_logged(build_cmd, logs_dir / "build.log", env=base_env, timeout=900)
            wheels = sorted(wheel_dir.glob("*.whl"))
            if build_rc == 0 and wheels:
                wheel_path = wheels[0]

    if wheel_path is None:
        state = {
            "status": "fail",
            "wall_seconds": round(time.monotonic() - t_stage0, 3),
            "build_rc": build_rc,
            "build_seconds": build_seconds,
            "installer": installer,
            "torch_backend": torch_backend,
            "python_version": python_version,
            "error": "Wheel build failed; see tier1/logs/build.log",
        }
        _write_json_atomic(tier1_dir / "stage_state.json", state)
        return state, venv_dir, None

    wheel_sha = _sha256_file(wheel_path)
    (logs_dir / "wheel-sha256.txt").write_text(f"{wheel_sha}  {wheel_path.name}\n")

    # 2. Create fresh venv and install torch + wheel + grelu + ledidi.
    install_log = logs_dir / "install.log"
    t_inst0 = time.monotonic()
    venv_py = _venv_python(venv_dir)
    if installer == "uv":
        rc_venv, _ = _run_logged(
            ["uv", "venv", "--python", python_version, str(venv_dir)],
            logs_dir / "venv.log",
            env=base_env,
            timeout=300,
        )
        if rc_venv == 0:
            uv_cmd = ["uv", "pip", "install", "--python", str(venv_py)]
            if torch_backend in ("cpu", "cu124"):
                uv_cmd.append(f"--torch-backend={torch_backend}")
            uv_cmd.extend(["torch==2.6.0", str(wheel_path), "grelu==1.1.0", "ledidi==2.2.0"])
            install_rc, _ = _run_logged(uv_cmd, install_log, env=base_env, timeout=2400)
        else:
            install_rc = rc_venv
    else:
        rc_venv, _ = _run_logged(
            [sys.executable, "-m", "venv", str(venv_dir)],
            logs_dir / "venv.log",
            env=base_env,
            timeout=300,
        )
        if rc_venv == 0:
            _run_logged([str(venv_py), "-m", "pip", "install", "--upgrade", "pip"], logs_dir / "pip-upgrade.log", env=base_env, timeout=600)
            if torch_backend in ("cpu", "cu124"):
                torch_cmd = [
                    str(venv_py), "-m", "pip", "install",
                    "--index-url", f"https://download.pytorch.org/whl/{torch_backend}",
                    "--extra-index-url", "https://pypi.org/simple",
                    "torch==2.6.0",
                ]
            else:
                torch_cmd = [str(venv_py), "-m", "pip", "install", "torch==2.6.0"]
            rc_torch, _ = _run_logged(torch_cmd, logs_dir / "install-torch.log", env=base_env, timeout=1800)
            if rc_torch == 0:
                install_rc, _ = _run_logged(
                    [str(venv_py), "-m", "pip", "install", str(wheel_path), "grelu==1.1.0", "ledidi==2.2.0"],
                    install_log,
                    env=base_env,
                    timeout=2400,
                )
            else:
                install_rc = rc_torch
        else:
            install_rc = rc_venv
    install_seconds = round(time.monotonic() - t_inst0, 3)

    # Save pip freeze + pip check.
    pip_check_rc: Optional[int] = None
    if install_rc == 0 and venv_py.exists():
        if installer == "uv":
            _run_logged(["uv", "pip", "freeze", "--python", str(venv_py)], logs_dir / "pip-freeze.txt", env=base_env, timeout=120)
            pip_check_rc, _ = _run_logged(["uv", "pip", "check", "--python", str(venv_py)], logs_dir / "pip-check.txt", env=base_env, timeout=120)
        else:
            _run_logged([str(venv_py), "-m", "pip", "freeze"], logs_dir / "pip-freeze.txt", env=base_env, timeout=120)
            pip_check_rc, _ = _run_logged([str(venv_py), "-m", "pip", "check"], logs_dir / "pip-check.txt", env=base_env, timeout=120)

    # 3. Clean install gate.
    gate_rc: Optional[int] = None
    gate_seconds: Optional[float] = None
    gate_log = logs_dir / "clean-install.log"
    if install_rc == 0 and not skip_clean_install_gate:
        gate_script = repo / "scripts" / "check_clean_install.py"
        if gate_script.is_file():
            gate_work = out_dir / "env" / "gate"
            gate_art = tier1_dir / "gate-artifacts"
            gate_work.mkdir(parents=True, exist_ok=True)
            gate_art.mkdir(parents=True, exist_ok=True)
            torch_source = resolve_clean_install_torch_source(system)
            gate_rc, gate_seconds = _run_logged(
                [
                    str(venv_py),
                    str(gate_script),
                    str(wheel_path),
                    "--work-dir",
                    str(gate_work),
                    "--artifact-dir",
                    str(gate_art),
                    "--torch-source",
                    torch_source,
                ],
                gate_log,
                env=base_env,
                timeout=2400,
            )
    gate_info = classify_clean_install_gate(gate_rc, gate_log)

    # 4. Cold import checks + runtime probe.
    ledidi_import_ok = False
    ledidi_import_seconds: Optional[float] = None
    ledidi_import_error = ""
    pybigwig_build_ok = False
    venv_runtime: Optional[Dict[str, Any]] = None
    if install_rc == 0 and venv_py.exists():
        ledidi_import_ok, ledidi_import_seconds, ledidi_import_error = _time_venv_import(
            venv_py, "import ledidi, grelu.sequence.format", base_env
        )
        pybigwig_build_ok, _, _ = _time_venv_import(venv_py, "import pyBigWig", base_env)
        venv_runtime = _probe_venv_runtime(venv_py, base_env)

    # 5. Venv disk footprint.
    venv_disk_gib = directory_size_gib(venv_dir)

    # 6. `agenticcre fetch-data --list` and optional public data fetch.
    fetch_list_ok = False
    fetch_data_rc: Optional[int] = None
    fetch_data_seconds: Optional[float] = None
    data_disk_gib: Optional[float] = None
    fetch_artifacts: List[str] = []
    cli = _venv_cli(venv_dir)
    if install_rc == 0 and cli.exists():
        fetch_env = scrub_env_for_public_mode(base_env, data_dir=data_dir) if data_mode == "public" else dict(base_env)
        fetch_env.pop("PYTHONPATH", None)
        fetch_env.pop("PYTHONHOME", None)
        rc_list, _ = _run_logged([str(cli), "fetch-data", "--list"], logs_dir / "fetch-list.log", env=fetch_env, timeout=120)
        fetch_list_ok = rc_list == 0

        if data_mode == "public" and (2 in tiers_requested or 3 in tiers_requested):
            data_dir.mkdir(parents=True, exist_ok=True)
            fetch_cmd = [str(cli), "fetch-data"]
            for artifact in PUBLIC_DATA_ARTIFACTS:
                fetch_cmd.extend(["-a", artifact])
            fetch_artifacts = list(PUBLIC_DATA_ARTIFACTS)
            fetch_data_rc, fetch_data_seconds = _run_logged(
                fetch_cmd,
                logs_dir / "fetch-data.log",
                env=fetch_env,
                timeout=3600,
            )
            data_disk_gib = directory_size_gib(data_dir)

    # Determine Tier 1 status.
    gate_ok = gate_info["verdict"] in ("pass", "tool_count_drift", "skipped")
    fetch_ok = fetch_data_rc in (None, 0)
    tier1_ok = (
        install_rc == 0
        and pip_check_rc == 0
        and gate_ok
        and ledidi_import_ok
        and fetch_ok
    )

    mcp_smoke: Any = None
    if gate_info["verdict"] == "pass":
        mcp_smoke = True
    elif gate_info["verdict"] == "fail":
        mcp_smoke = False
    elif gate_info["verdict"] != "skipped":
        mcp_smoke = gate_info["verdict"]

    state = {
        "status": "ok" if tier1_ok else "fail",
        "wall_seconds": round(time.monotonic() - t_stage0, 3),
        "build_rc": build_rc,
        "build_seconds": build_seconds,
        "wheel_name": wheel_path.name,
        "wheel_sha256": wheel_sha,
        "installer": installer,
        "torch_backend": torch_backend,
        "python_version": (venv_runtime or {}).get("python_version") or python_version,
        "install_rc": install_rc,
        "install_seconds": install_seconds,
        "pip_check_rc": pip_check_rc,
        "pip_check": (pip_check_rc == 0) if pip_check_rc is not None else None,
        "clean_install_gate_rc": gate_info["rc"],
        "clean_install_gate_verdict": gate_info["verdict"],
        "clean_install_gate_detail": gate_info["detail"],
        "clean_install_gate_seconds": gate_seconds,
        "mcp_smoke": mcp_smoke,
        "ledidi_import_ok": ledidi_import_ok,
        "ledidi_import_seconds": ledidi_import_seconds,
        "ledidi_import_error": ledidi_import_error if not ledidi_import_ok else "",
        "pybigwig_build_ok": pybigwig_build_ok,
        "venv_disk_gib": venv_disk_gib,
        "fetch_list_ok": fetch_list_ok,
        "fetch_data_rc": fetch_data_rc,
        "fetch_data_seconds": fetch_data_seconds,
        "fetch_artifacts": fetch_artifacts,
        "data_disk_gib": data_disk_gib,
        "venv_path": str(venv_dir),
    }
    _write_json_atomic(tier1_dir / "stage_state.json", state)
    return state, venv_dir, venv_runtime


def _build_runtime_env(
    base_env: Mapping[str, str],
    *,
    data_mode: str,
    data_dir: Path,
) -> Dict[str, str]:
    if data_mode == "public":
        env = scrub_env_for_public_mode(base_env, data_dir=data_dir)
    else:
        env = dict(base_env)
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONHOME", None)
    apply_thread_pins(env)
    return env


def _run_tier2(
    *,
    out_dir: Path,
    repo: Path,
    venv_dir: Path,
    data_mode: str,
    data_dir: Path,
    device: str,
    ledidi_iters: Optional[int],
    ism_iters: Optional[int],
    sample_interval: float,
    use_caffeinate: bool,
    base_env: Mapping[str, str],
) -> Dict[str, Any]:
    tier2_dir = out_dir / "tier2"
    logs_dir = tier2_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)

    venv_py = _venv_python(venv_dir)
    microbench_script = Path(__file__).resolve().parent / "tier2_microbench.py"
    resource_script = repo / "scripts" / "run_with_resource_log.py"

    env = _build_runtime_env(base_env, data_mode=data_mode, data_dir=data_dir)
    env.pop("AGENTICCRE_MAX_OPT_ITERS", None)
    env.pop("AGENTICCRE_MAX_OPT_INITS", None)

    common_args = [
        str(venv_py),
        str(microbench_script),
        "--out",
        str(tier2_dir),
        "--device",
        device,
    ]
    if ledidi_iters is not None:
        common_args.extend(["--ledidi-iters", str(ledidi_iters)])
    if ism_iters is not None:
        common_args.extend(["--ism-iters", str(ism_iters)])

    def _run_wrapped_phase(phase: str, extra: Sequence[str] = ()) -> Tuple[int, float]:
        res_dir = tier2_dir / f"resource_{phase}"
        res_dir.mkdir(parents=True, exist_ok=True)
        cmd: List[str] = [
            str(venv_py),
            str(resource_script),
            "--out",
            str(res_dir),
            "--interval",
            str(sample_interval),
            "--label",
            f"tier2-{phase}",
            "--",
            *common_args,
            "--phase",
            phase,
            *extra,
        ]
        cmd = wrap_with_caffeinate(cmd, use_caffeinate)
        return _run_logged(cmd, logs_dir / f"{phase}.log", env=env, timeout=7200)

    t0 = time.monotonic()
    rc_lp, wall_lp = _run_wrapped_phase("load_predict")
    rc_ledidi, wall_ledidi = _run_wrapped_phase("ledidi")

    if device == "cuda":
        rc_ism, wall_ism = _run_wrapped_phase("ism", ("--run-ism", "auto"))
    else:
        # On CPU, ISM is skipped and extrapolated in <1s without loading weights.
        rc_ism, wall_ism = _run_logged(
            [*common_args, "--phase", "ism", "--run-ism", "auto"],
            logs_dir / "ism.log",
            env=env,
            timeout=120,
        )

    state = {
        "wall_seconds": round(time.monotonic() - t0, 3),
        "phases": {
            "load_predict": {"rc": rc_lp, "wall_seconds": wall_lp},
            "ledidi": {"rc": rc_ledidi, "wall_seconds": wall_ledidi},
            "ism": {"rc": rc_ism, "wall_seconds": wall_ism},
        },
    }
    _write_json_atomic(tier2_dir / "stage_state.json", state)
    return _collect_tier2(out_dir)


def _check_claude_cli(repo: Path) -> Tuple[Optional[str], Optional[str], bool]:
    claude_bin = shutil.which("claude")
    if not claude_bin:
        return None, None, False
    try:
        ver_out = subprocess.run(
            [claude_bin, "--version"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return claude_bin, None, False
    version = ver_out.split()[0] if ver_out else None
    if not version:
        return claude_bin, None, False
    floor_script = repo / "scripts" / "hpc_loop" / "check_cli_floor.py"
    if not floor_script.is_file():
        return claude_bin, version, True
    try:
        proc = subprocess.run(
            [sys.executable, str(floor_script), version],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        return claude_bin, version, proc.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return claude_bin, version, False


def _run_tier3(
    *,
    out_dir: Path,
    repo: Path,
    venv_dir: Path,
    data_mode: str,
    data_dir: Path,
    goal_text: str,
    model: str,
    optimizer: str,
    max_turns: int,
    max_opt_iters: int,
    max_opt_inits: int,
    sample_interval: float,
    use_caffeinate: bool,
    base_env: Mapping[str, str],
) -> Dict[str, Any]:
    tier3_dir = out_dir / "tier3"
    run_dir = tier3_dir / "run"
    resource_dir = tier3_dir / "resource"
    logs_dir = tier3_dir / "logs"
    resource_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)

    venv_py = _venv_python(venv_dir)
    cli = _venv_cli(venv_dir)
    resource_script = repo / "scripts" / "run_with_resource_log.py"
    acceptance_script = repo / "scripts" / "check_design_acceptance.py"

    env = _build_runtime_env(base_env, data_mode=data_mode, data_dir=data_dir)
    env["AGENTICCRE_EXECUTION_MODE"] = "direct"
    env["AGENTICCRE_SLURM_OUTPUT_DIR"] = str(run_dir)
    env["AGENTICCRE_MAX_OPT_ITERS"] = str(max_opt_iters)
    env["AGENTICCRE_MAX_OPT_INITS"] = str(max_opt_inits)

    claude_bin, claude_ver, floor_ok = _check_claude_cli(repo)
    if claude_bin and floor_ok:
        env["AGENTICCRE_CLAUDE_BIN"] = claude_bin

    # Pre-flight auth check (supports both ANTHROPIC_API_KEY and `agenticcre auth login`).
    auth_rc, _ = _run_logged([str(cli), "auth", "status"], logs_dir / "auth-status.log", env=env, timeout=60)
    if auth_rc != 0:
        state = {
            "status": "fail",
            "exit_code": auth_rc,
            "model": model,
            "optimizer_requested": optimizer,
            "max_turns": max_turns,
            "max_opt_iters": max_opt_iters,
            "max_opt_inits": max_opt_inits,
            "claude_version": claude_ver,
            "claude_floor_ok": floor_ok,
            "auth_status_ok": False,
            "error": "agenticcre auth status failed; configure ANTHROPIC_API_KEY or run `agenticcre auth login`.",
        }
        _write_json_atomic(tier3_dir / "stage_state.json", state)
        return _collect_tier3(out_dir)

    # Write acceptance case JSON so check_design_acceptance.py check can validate the run.
    case_path = tier3_dir / "acceptance_case.json"
    case_payload = {
        "goal": goal_text,
        "organism": "zebrafish",
        "llm_model": model,
        "target_celltype": "notochord",
        "timepoint": "24hpf",
        "required_score_keys": ["specificity"],
        "expected_dna_length": 200,
        "max_turns": max_turns,
        "timeout_seconds": 21600,
        "optimizer": optimizer,
        "full_role_workflow": False,
    }
    _write_json_atomic(case_path, case_payload)
    case_sha = _sha256_file(case_path)

    design_cmd = [
        str(cli),
        "design",
        goal_text,
        "--no-ui",
        "--optimizer",
        optimizer,
        "-O",
        str(run_dir),
        "--model",
        model,
        "--max-turns",
        str(max_turns),
    ]
    wrapped_cmd: List[str] = [
        str(venv_py),
        str(resource_script),
        "--out",
        str(resource_dir),
        "--interval",
        str(sample_interval),
        "--label",
        f"tier3-design-{optimizer}",
        "--",
        *design_cmd,
    ]
    wrapped_cmd = wrap_with_caffeinate(wrapped_cmd, use_caffeinate)

    started_iso = _now_iso()
    design_rc, wall_seconds = _run_logged(wrapped_cmd, logs_dir / "design.log", env=env, timeout=21600)
    finished_iso = _now_iso()

    # Write run_metadata.json required by scripts/check_design_acceptance.py check.
    if run_dir.is_dir():
        run_meta = {
            "command": design_cmd,
            "started_at_utc": started_iso,
            "finished_at_utc": finished_iso,
            "elapsed_seconds": wall_seconds,
            "returncode": design_rc,
            "timed_out": design_rc == 124,
            "interrupted": None,
            "launch_error": None if design_rc != 127 else "design command could not launch",
            "case_sha256": case_sha,
        }
        _write_json_atomic(run_dir / "run_metadata.json", run_meta)

    # Run artifact acceptance check.
    acceptance_passed: Optional[bool] = None
    acceptance_errors: List[str] = []
    if acceptance_script.is_file() and run_dir.is_dir():
        try:
            proc = subprocess.run(
                [
                    str(venv_py),
                    str(acceptance_script),
                    "check",
                    "--case",
                    str(case_path),
                    "--output",
                    str(run_dir),
                ],
                capture_output=True,
                text=True,
                timeout=120,
                check=False,
            )
            (logs_dir / "acceptance.log").write_text(proc.stdout + ("\n" + proc.stderr if proc.stderr else ""))
            parsed = json.loads(proc.stdout) if proc.stdout.strip().startswith("{") else {}
            acceptance_passed = bool(parsed.get("artifact_contract_passed"))
            if not acceptance_passed:
                err = parsed.get("error") or proc.stderr.strip() or f"check exited {proc.returncode}"
                acceptance_errors.append(str(err))
            _write_json_atomic(tier3_dir / "acceptance_result.json", parsed)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            acceptance_passed = False
            acceptance_errors.append(str(exc))

    if design_rc == 124:
        status = "timeout"
    elif design_rc != 0:
        status = "fail"
    elif acceptance_passed is False:
        status = "acceptance_failed"
    else:
        status = "ok"

    state = {
        "status": status,
        "exit_code": design_rc,
        "wall_seconds": wall_seconds,
        "model": model,
        "optimizer_requested": optimizer,
        "max_turns": max_turns,
        "max_opt_iters": max_opt_iters,
        "max_opt_inits": max_opt_inits,
        "claude_version": claude_ver,
        "claude_floor_ok": floor_ok,
        "auth_status_ok": True,
        "acceptance_passed": acceptance_passed,
        "acceptance_errors": acceptance_errors,
    }
    _write_json_atomic(tier3_dir / "stage_state.json", state)
    return _collect_tier3(out_dir)


def _collect_tier1(out_dir: Path, requested: bool) -> Dict[str, Any]:
    if not requested:
        return {"status": "skipped"}
    state = _read_json(out_dir / "tier1" / "stage_state.json")
    if state is None:
        return {"status": "not_run"}
    return state


def _attach_phase_resources(phase_dict: Dict[str, Any], resource_dir: Path) -> Dict[str, Any]:
    merged = dict(phase_dict)
    summary, source = load_resource_summary(resource_dir)
    if summary is not None:
        merged["resource_source"] = source
        merged["resources"] = summary
        promoted = extract_resource_fields(summary)
        # Preserve microbench-measured kernel wall_seconds over wrapper wall_seconds.
        for key, value in promoted.items():
            if key in ("wall_seconds", "elapsed_wall_seconds") and key in merged and merged[key] is not None:
                continue
            if key in ("peak_gpu_memory_gib", "peak_gpu_vram_gib") and merged.get(key) is not None:
                merged[key] = max(merged[key], value)
                continue
            merged[key] = value
    return merged


def _synthesize_killed_phase(phase_name: str, resource_dir: Path) -> Optional[Dict[str, Any]]:
    """Recover a killed/OOM phase from resource_summary.json or samples when no phase JSON exists."""
    summary, _ = load_resource_summary(resource_dir)
    if summary is None:
        return None
    exit_code = summary.get("exit_code")
    ended_by = summary.get("ended_by")
    reason = ended_by or (f"exit code {exit_code}" if exit_code is not None else "terminated before writing output")
    if exit_code == -9:
        reason = f"{reason} (SIGKILL; likely OOM)"
    return {
        "status": "killed",
        "exit_code": exit_code,
        "ended_by": ended_by,
        "error": f"{phase_name} did not complete: {reason}",
    }


def _collect_tier2(out_dir: Path, requested: bool = True) -> Dict[str, Any]:
    if not requested:
        return {"status": "skipped"}
    tier2_dir = out_dir / "tier2"
    if not tier2_dir.exists():
        return {"status": "not_run"}

    lp = _read_json(tier2_dir / "phase_load_predict.json")
    led = _read_json(tier2_dir / "phase_ledidi.json")
    ism_p = _read_json(tier2_dir / "phase_ism.json")
    combined = _read_json(tier2_dir / "tier2_results.json")

    # Prefer per-phase files when present; fall back to monolithic tier2_results.json.
    load_res = (lp or {}).get("load") or (combined or {}).get("load")
    predict_res = (lp or {}).get("predict") or (combined or {}).get("predict")
    ledidi_res = (led or {}).get("ledidi") or (combined or {}).get("ledidi")
    ism_res = (ism_p or {}).get("ism") or (combined or {}).get("ism")
    runtime = (lp or led or ism_p or combined or {}).get("runtime")

    if predict_res is None:
        predict_res = _synthesize_killed_phase("load_predict", tier2_dir / "resource_load_predict")
    if ledidi_res is None:
        ledidi_res = _synthesize_killed_phase("ledidi", tier2_dir / "resource_ledidi")
    if ism_res is None:
        ism_res = _synthesize_killed_phase("ism", tier2_dir / "resource_ism")

    if predict_res is not None:
        predict_res = _attach_phase_resources(predict_res, tier2_dir / "resource_load_predict")
    if ledidi_res is not None:
        ledidi_res = _attach_phase_resources(ledidi_res, tier2_dir / "resource_ledidi")
    if ism_res is not None and ism_res.get("status") != "skipped_cpu":
        ism_res = _attach_phase_resources(ism_res, tier2_dir / "resource_ism")

    if load_res is None and predict_res is None and ledidi_res is None and ism_res is None:
        return {"status": "not_run"}

    statuses = [
        d.get("status")
        for d in (load_res, predict_res, ledidi_res)
        if isinstance(d, dict)
    ]
    ism_status = ism_res.get("status") if isinstance(ism_res, dict) else None
    if any(s in ("fail", "killed") for s in statuses) or ism_status in ("fail", "killed"):
        overall = "killed" if ("killed" in statuses or ism_status == "killed") else "fail"
    elif (
        isinstance(load_res, dict)
        and load_res.get("status") == "ok"
        and isinstance(predict_res, dict)
        and predict_res.get("status") == "ok"
        and isinstance(ledidi_res, dict)
        and ledidi_res.get("status") == "ok"
        and ism_status in ("ok", "skipped_cpu", "skipped", None)
    ):
        overall = "ok"
    else:
        overall = "killed"

    ckpt_load = (
        load_res.get("wall_seconds")
        if isinstance(load_res, dict) and load_res.get("status") == "ok"
        else None
    )

    stage_state = _read_json(tier2_dir / "stage_state.json") or {}

    result: Dict[str, Any] = {
        "status": overall,
        "wall_seconds": stage_state.get("wall_seconds"),
        "checkpoint_load_seconds": ckpt_load,
        "runtime": runtime,
        "load": load_res,
        "predict": predict_res,
        "ledidi": ledidi_res,
        "ism": ism_res,
    }
    _write_json_atomic(tier2_dir / "tier2_results.json", result)
    return result


def _latest_session_dir(run_dir: Path) -> Optional[Path]:
    if not run_dir.is_dir():
        return None
    sessions = sorted(p for p in run_dir.glob("session_*") if p.is_dir())
    return sessions[-1] if sessions else None


def _collect_tier3(out_dir: Path, requested: bool = True) -> Dict[str, Any]:
    if not requested:
        return {"status": "skipped"}
    tier3_dir = out_dir / "tier3"
    run_dir = tier3_dir / "run"
    resource_dir = tier3_dir / "resource"
    if not tier3_dir.exists():
        return {"status": "not_run"}

    state = _read_json(tier3_dir / "stage_state.json") or {}
    session = _latest_session_dir(run_dir)
    design = _read_json(run_dir / "design_result.json")
    metadata = _read_json(session / "metadata.json") if session else None

    # Cost extraction (matches scripts/hpc_loop/collect.py two-channel fallback).
    cost = _read_json(session / "cost_breakdown.json") if session else None
    cost_source = "cost_breakdown.json" if cost else None
    if not cost:
        embedded = ((design or {}).get("metadata") or {}).get("cost_breakdown")
        if isinstance(embedded, dict):
            cost = embedded
            cost_source = "design_result.json:metadata.cost_breakdown"
    cost_usd = _nonneg_num((cost or {}).get("total_cost_usd"))

    # Tool-call summary.
    observations = _read_jsonl(session / "observation_log.jsonl") if session else []
    tool_calls = _read_jsonl(session / "tool_calls.jsonl") if session else []
    starts = sum(1 for row in tool_calls if row.get("event") == "tool_start")
    ends = sum(1 for row in tool_calls if row.get("event") == "tool_end")
    log_complete = (ends == len(observations)) if tool_calls else None
    failures = [o for o in observations if o.get("success") is False]
    by_time = sorted(
        (o for o in observations if isinstance(o.get("duration_s"), (int, float))),
        key=lambda o: o["duration_s"],
        reverse=True,
    )
    by_role: Dict[str, Dict[str, Any]] = {}
    for entry in observations:
        role = entry.get("agent_role") or "orchestrator"
        bucket = by_role.setdefault(role, {"calls": 0, "seconds": 0.0, "failures": 0})
        bucket["calls"] += 1
        if isinstance(entry.get("duration_s"), (int, float)):
            bucket["seconds"] = round(bucket["seconds"] + float(entry["duration_s"]), 3)
        if entry.get("success") is False:
            bucket["failures"] += 1

    # Resource summary with sample-derived fallback for killed/interrupted runs.
    resources, resource_source = load_resource_summary(resource_dir)
    promoted_res = extract_resource_fields(resources)

    # Acceptance check.
    acceptance_result = _read_json(tier3_dir / "acceptance_result.json")
    acceptance_passed = state.get("acceptance_passed")
    acceptance_errors = list(state.get("acceptance_errors") or [])
    if acceptance_passed is None and acceptance_result is not None:
        acceptance_passed = bool(acceptance_result.get("artifact_contract_passed"))
        if not acceptance_passed and acceptance_result.get("error"):
            acceptance_errors.append(str(acceptance_result["error"]))

    # Status reconciliation (e.g. if collected via USR1 before stage_state.json was written).
    status = state.get("status")
    if not status:
        if resources is not None or session is not None or design is not None:
            status = "killed"
        else:
            status = "not_run"

    wall_seconds = _nonneg_num(promoted_res.get("elapsed_wall_seconds"))
    if wall_seconds is None:
        wall_seconds = _nonneg_num(state.get("wall_seconds"))

    result: Dict[str, Any] = {
        "status": status,
        "exit_code": state.get("exit_code"),
        "wall_seconds": wall_seconds,
        "elapsed_wall_seconds": wall_seconds,
        "cost_usd": round(float(cost_usd), 6) if cost_usd is not None else None,
        "cost_source": cost_source,
        "model": state.get("model"),
        "optimizer_requested": state.get("optimizer_requested"),
        "max_turns": state.get("max_turns"),
        "max_opt_iters": state.get("max_opt_iters"),
        "max_opt_inits": state.get("max_opt_inits"),
        "claude_version": state.get("claude_version"),
        "auth_status_ok": state.get("auth_status_ok"),
        "acceptance": acceptance_passed,
        "acceptance_passed": acceptance_passed,
        "acceptance_errors": acceptance_errors,
        "design": {
            "status": (design or {}).get("status"),
            "has_sequence": bool((design or {}).get("designed_sequence")),
            "sequence_length": len((design or {}).get("designed_sequence") or ""),
            "target_celltype": (design or {}).get("target_celltype"),
            "timepoint": (design or {}).get("timepoint"),
            "scores": (design or {}).get("scores"),
        },
        "tool_calls": {
            "observation_rows": len(observations),
            "tool_starts": starts,
            "tool_ends": ends,
            "log_complete": log_complete,
            "failures": len(failures),
            "by_role": by_role,
            "slowest": [
                {
                    "tool": o.get("tool"),
                    "role": o.get("agent_role"),
                    "duration_s": o.get("duration_s"),
                }
                for o in by_time[:10]
            ],
            "failed": [
                {
                    "step": o.get("step"),
                    "tool": o.get("tool"),
                    "role": o.get("agent_role"),
                }
                for o in failures
            ],
        },
        "usage": (metadata or {}).get("usage"),
        "resource_source": resource_source,
        "resources": resources,
        "session_dir": str(session) if session else None,
    }
    if state.get("error"):
        result["error"] = state["error"]
    for key, value in promoted_res.items():
        if key not in ("wall_seconds", "elapsed_wall_seconds"):
            result[key] = value
    return result


def _write_run_config(out_dir: Path, config: Mapping[str, Any]) -> None:
    """Persist runner metadata wrapped so directory receipt scanners ignore it."""
    _write_json_atomic(
        out_dir / "run_config.json",
        {"config_type": "env_benchmark_run_config", "config": dict(config)},
    )


def _read_run_config(out_dir: Path) -> Dict[str, Any]:
    raw = _read_json(out_dir / "run_config.json") or {}
    if raw.get("config_type") == "env_benchmark_run_config" and isinstance(raw.get("config"), dict):
        return raw["config"]
    return raw


def assemble_receipt(out_dir: Path) -> Dict[str, Any]:
    """Assemble and write ``env_benchmark_receipt.json`` from artifacts in ``out_dir``."""
    out_dir = out_dir.resolve()
    config = _read_run_config(out_dir)

    tiers_requested = config.get("tiers_requested")
    if not isinstance(tiers_requested, list) or not tiers_requested:
        tiers_requested = [1, 2, 3]

    hardware = dict(config.get("hardware") or probe_hardware())
    # Ensure schema-required invariants hold even on partial/legacy config.
    hardware["mps_used"] = False
    if not isinstance(hardware.get("allocated_cpus"), int) or hardware["allocated_cpus"] < 1:
        hardware["allocated_cpus"] = max(1, int(os.cpu_count() or 1))
    if hardware.get("ram_gib") is None:
        hardware["ram_gib"] = hardware.get("allocated_ram_gib") or hardware.get("ram_total_gib")

    tier1 = _collect_tier1(out_dir, requested=1 in tiers_requested)
    tier2 = _collect_tier2(out_dir, requested=2 in tiers_requested)
    tier3 = _collect_tier3(out_dir, requested=3 in tiers_requested)

    # Enrich hardware with runtime torch/GPU probe recorded by Tier 1 or Tier 2.
    runtime_probe = config.get("venv_runtime") or (tier2.get("runtime") if isinstance(tier2, dict) else None)
    if isinstance(runtime_probe, dict):
        for key in (
            "torch_version",
            "torch_cuda_available",
            "torch_mps_available",
            "python_version",
            "gpu_name",
            "gpu_vram_gib",
        ):
            if runtime_probe.get(key) is not None:
                hardware[key] = runtime_probe[key]
        if runtime_probe.get("device") in ("cpu", "cuda"):
            hardware["device"] = runtime_probe["device"]
        hardware["mps_used"] = False
    if hardware.get("gpu_name") is not None:
        hardware["gpu_model"] = hardware["gpu_name"]
    if hardware.get("cpu_brand") is not None:
        hardware["cpu_model"] = hardware["cpu_brand"]

    env_class = config.get("environment_class") or infer_environment_class(hardware)
    label = refine_label(config.get("label"), hardware, env_class)

    tiers_completed: List[int] = []
    if 1 in tiers_requested and tier1.get("status") == "ok":
        tiers_completed.append(1)
    if 2 in tiers_requested and tier2.get("status") == "ok":
        tiers_completed.append(2)
    if 3 in tiers_requested and tier3.get("status") == "ok":
        tiers_completed.append(3)

    data_mode = config.get("data_mode") or "public"
    caveats: List[str] = []
    if data_mode == "bound":
        caveats.append(
            "Model weights and genome references were bound read-only from the host "
            "(data_mode=bound); software install is fresh, data is pre-staged."
        )
    else:
        caveats.append(
            "Public data mode (data_mode=public): lab-only HPC env vars were scrubbed "
            "and assets were resolved from AGENTICCRE_DATA_DIR."
        )
    if str(hardware.get("os", "")).lower() == "darwin":
        caveats.append(
            "PyTorch MPS is not used for Decima/gReLU (mps_used=false); model inference "
            "and Ledidi run on CPU."
        )
    if hardware.get("device") == "cuda":
        caveats.append(
            "GPU VRAM and utilization figures from nvidia-smi are whole-device; another "
            "job sharing the GPU raises them."
        )
    if hardware.get("device") == "cpu" and hardware.get("slurm_available"):
        caveats.append(
            "sbatch is present on PATH, so agenticcre's hardware probe defaults to ISM; "
            "local CPU benchmarking uses AGENTICCRE_EXECUTION_MODE=direct with Ledidi."
        )
    if isinstance(tier2.get("ism"), dict) and tier2["ism"].get("extrapolated") is True:
        caveats.append(
            "CPU ISM was skipped and its per-round latency is extrapolated (600x single "
            "forward pass), not executed."
        )
    if tier3.get("resource_source") == "resource_samples.jsonl":
        caveats.append(
            "Tier 3 resource metrics were derived from flushed resource_samples.jsonl "
            "because the wrapper had not written resource_summary.json at collection time."
        )
    if isinstance(tier3.get("slept_seconds"), (int, float)) and tier3["slept_seconds"] > 5:
        caveats.append(
            f"Host sleep detected during Tier 3 (~{tier3['slept_seconds']:.1f} s); "
            "elapsed_wall_seconds includes sleep time."
        )

    receipt: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "run_id": config.get("run_id") or out_dir.name,
        "label": label,
        "environment_class": env_class,
        "recorded_at_utc": _now_iso(),
        "git_sha": config.get("git_sha"),
        "agenticcre_version": (
            (runtime_probe or {}).get("agenticcre_version")
            or config.get("agenticcre_version")
        ),
        "data_mode": data_mode,
        "tiers_requested": tiers_requested,
        "tiers_completed": tiers_completed,
        "hardware": hardware,
        "tier1_install": tier1,
        "tier2_microbench": tier2,
        "tier3_demo": tier3,
        "caveats": caveats,
    }
    _write_json_atomic(out_dir / "env_benchmark_receipt.json", receipt)
    return receipt


def _build_parser() -> argparse.ArgumentParser:
    default_repo = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path, help="Output directory for run artifacts & receipt")
    parser.add_argument("--label", default=None, help="Human-friendly hardware label")
    parser.add_argument("--environment-class", default=None, help="Hardware class identifier")
    parser.add_argument("--tiers", default="1,2,3", help="Comma-separated subset of 1,2,3 (default: 1,2,3)")
    parser.add_argument("--repo", type=Path, default=default_repo, help="Path to agenticCRE checkout")
    parser.add_argument("--sha", default=None, help="Git SHA label (defaults to HEAD of --repo)")
    parser.add_argument("--wheel", type=Path, default=None, help="Optional pre-built wheel instead of building")
    parser.add_argument("--python-version", default=None, help="Target venv Python version")
    parser.add_argument("--use-venv-python", action="store_true", help="Use current interpreter version for venv")
    parser.add_argument("--installer", choices=("auto", "uv", "pip"), default="auto")
    parser.add_argument("--torch-backend", choices=("auto", "cpu", "cu124", "pypi"), default="auto")
    parser.add_argument("--data-mode", choices=("auto", "public", "bound"), default="auto")
    parser.add_argument("--data-dir", type=Path, default=None, help="Optional AGENTICCRE_DATA_DIR override")
    parser.add_argument(
        "--goal-file",
        type=Path,
        default=None,
        help="Goal prompt file (default: scripts/hpc_loop/goal_notochord_24hpf.txt)",
    )
    parser.add_argument("--model", default="claude-opus-4-7")
    parser.add_argument("--optimizer", choices=("auto", "ism", "ledidi"), default="auto")
    parser.add_argument("--max-turns", type=int, default=40)
    parser.add_argument("--max-opt-iters", type=int, default=20)
    parser.add_argument("--max-opt-inits", type=int, default=1)
    parser.add_argument("--ledidi-iters", type=int, default=None)
    parser.add_argument("--ism-iters", type=int, default=None)
    parser.add_argument("--sample-interval", type=float, default=2.0)
    parser.add_argument("--existing-venv", type=Path, default=None, help="Reuse existing venv for Tiers 2/3")
    parser.add_argument("--caffeinate", dest="caffeinate", action="store_true", default=None)
    parser.add_argument("--no-caffeinate", dest="caffeinate", action="store_false")
    parser.add_argument("--skip-clean-install-gate", action="store_true", default=False)
    parser.add_argument("--resume", action="store_true", default=False, help="Allow writing into an existing --out")
    parser.add_argument(
        "--collect-only",
        action="store_true",
        default=False,
        help="Rebuild env_benchmark_receipt.json from existing artifacts in --out",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    out_dir = args.out.resolve()

    if args.collect_only:
        if not out_dir.is_dir():
            print(f"FATAL: --collect-only target does not exist: {out_dir}", file=sys.stderr)
            return 2
        receipt = assemble_receipt(out_dir)
        print(f"wrote {out_dir / 'env_benchmark_receipt.json'}")
        print(f"tiers_completed={receipt['tiers_completed']} / {receipt['tiers_requested']}")
        return 0

    receipt_path = out_dir / "env_benchmark_receipt.json"
    if receipt_path.exists() and not args.resume:
        print(
            f"FATAL: {receipt_path} already exists. Refusing to overwrite without --resume.",
            file=sys.stderr,
        )
        return 2

    tiers = parse_tiers(args.tiers)
    repo = args.repo.resolve()
    goal_file = (
        args.goal_file.resolve()
        if args.goal_file is not None
        else (repo / "scripts" / "hpc_loop" / "goal_notochord_24hpf.txt")
    )
    goal_text = ""
    if 3 in tiers:
        if not goal_file.is_file():
            print(f"FATAL: goal file missing: {goal_file}", file=sys.stderr)
            return 2
        goal_text = goal_file.read_text(encoding="utf-8").strip()
        if not goal_text:
            print(f"FATAL: goal file is empty: {goal_file}", file=sys.stderr)
            return 2

    out_dir.mkdir(parents=True, exist_ok=True)
    hardware = probe_hardware()
    system = hardware["os"]
    has_gpu = hardware["device"] == "cuda"
    env_class = args.environment_class or infer_environment_class(hardware)
    label = refine_label(args.label, hardware, env_class)
    torch_backend = resolve_torch_backend(args.torch_backend, system, has_gpu)
    python_version = resolve_default_python_version(args.python_version, args.use_venv_python, system)
    installer = resolve_installer(args.installer)
    data_mode = resolve_data_mode(args.data_mode)
    use_caffeinate = should_use_caffeinate(args.caffeinate, system)
    data_dir = (
        args.data_dir.resolve()
        if args.data_dir is not None
        else (
            Path(os.environ["AGENTICCRE_DATA_DIR"]).resolve()
            if os.environ.get("AGENTICCRE_DATA_DIR")
            else (out_dir / "data")
        )
    )
    git_sha = args.sha or _git_head_sha(repo)
    run_id = f"{env_class}-{dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"

    run_config: Dict[str, Any] = {
        "run_id": run_id,
        "label": label,
        "environment_class": env_class,
        "git_sha": git_sha,
        "data_mode": data_mode,
        "data_dir": str(data_dir),
        "tiers_requested": tiers,
        "hardware": hardware,
        "installer": installer,
        "torch_backend": torch_backend,
        "python_version": python_version,
        "model": args.model,
        "optimizer": args.optimizer,
        "max_turns": args.max_turns,
        "max_opt_iters": args.max_opt_iters,
        "max_opt_inits": args.max_opt_inits,
        "goal_file": str(goal_file),
        "started_at_utc": _now_iso(),
    }
    _write_run_config(out_dir, run_config)

    venv_dir = args.existing_venv.resolve() if args.existing_venv is not None else (out_dir / "env" / "run")
    venv_runtime: Optional[Dict[str, Any]] = None

    if 1 in tiers:
        tier1_state, venv_dir, venv_runtime = _run_tier1(
            out_dir=out_dir,
            repo=repo,
            requested_sha=args.sha,
            wheel_override=args.wheel.resolve() if args.wheel is not None else None,
            python_version=python_version,
            installer=installer,
            torch_backend=torch_backend,
            data_mode=data_mode,
            data_dir=data_dir,
            tiers_requested=tiers,
            skip_clean_install_gate=args.skip_clean_install_gate,
            system=system,
            base_env=os.environ,
        )
        if venv_runtime is not None:
            run_config["venv_runtime"] = venv_runtime
            _write_run_config(out_dir, run_config)
        if tier1_state.get("status") != "ok":
            assemble_receipt(out_dir)
            print(f"Tier 1 failed; wrote partial receipt to {receipt_path}", file=sys.stderr)
            return 1
    else:
        if not _venv_python(venv_dir).exists():
            print(
                f"FATAL: Tier 1 skipped and venv python not found at {_venv_python(venv_dir)}. "
                "Pass --existing-venv <path> or include tier 1.",
                file=sys.stderr,
            )
            return 2
        venv_runtime = _probe_venv_runtime(_venv_python(venv_dir), os.environ)
        if venv_runtime is not None:
            run_config["venv_runtime"] = venv_runtime
            _write_run_config(out_dir, run_config)

    effective_device = (
        "cuda"
        if (venv_runtime or {}).get("torch_cuda_available")
        else ("cuda" if (has_gpu and torch_backend == "cu124") else "cpu")
    )

    if 2 in tiers:
        _run_tier2(
            out_dir=out_dir,
            repo=repo,
            venv_dir=venv_dir,
            data_mode=data_mode,
            data_dir=data_dir,
            device=effective_device,
            ledidi_iters=args.ledidi_iters,
            ism_iters=args.ism_iters,
            sample_interval=args.sample_interval,
            use_caffeinate=use_caffeinate,
            base_env=os.environ,
        )

    if 3 in tiers:
        _run_tier3(
            out_dir=out_dir,
            repo=repo,
            venv_dir=venv_dir,
            data_mode=data_mode,
            data_dir=data_dir,
            goal_text=goal_text,
            model=args.model,
            optimizer=args.optimizer,
            max_turns=args.max_turns,
            max_opt_iters=args.max_opt_iters,
            max_opt_inits=args.max_opt_inits,
            sample_interval=args.sample_interval,
            use_caffeinate=use_caffeinate,
            base_env=os.environ,
        )

    receipt = assemble_receipt(out_dir)
    print(f"wrote {receipt_path}")
    print(
        f"label={receipt['label']!r} env={receipt['environment_class']} "
        f"tiers_completed={receipt['tiers_completed']}/{receipt['tiers_requested']}"
    )
    return 0 if receipt["tiers_completed"] == receipt["tiers_requested"] else 1


if __name__ == "__main__":
    sys.exit(main())
