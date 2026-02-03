"""
Environment detection for AgenticCRE SLURM job offloading.

This module detects the current execution environment to determine
whether heavy compute should be run locally (on compute nodes with GPUs)
or offloaded to SLURM jobs (when running from login nodes).

Detection methods:
- SLURM_JOB_ID environment variable (indicates running inside a SLURM job)
- GPU availability check via torch
- Hostname patterns (login vs compute nodes)

Usage:
    from agenticcre.sdk.environment import detect_node_type, is_slurm_available

    node_type = detect_node_type()
    if node_type == NodeType.LOGIN:
        # Offload to SLURM
        pass
    else:
        # Run directly
        pass
"""

import os
import re
import subprocess
import socket
from enum import Enum
from typing import Optional


class NodeType(Enum):
    """Type of node the process is running on."""
    LOGIN = "login"       # Login node - should offload compute to SLURM
    COMPUTE = "compute"   # Compute node - can run GPU tasks directly
    UNKNOWN = "unknown"   # Unknown environment - default to direct execution


def get_hostname() -> str:
    """Get the current hostname."""
    return socket.gethostname()


def is_inside_slurm_job() -> bool:
    """
    Check if currently running inside a SLURM job.

    Returns:
        True if SLURM_JOB_ID is set, indicating we're in a SLURM allocation.
    """
    return os.environ.get("SLURM_JOB_ID") is not None


def is_slurm_available() -> bool:
    """
    Check if SLURM commands (sbatch, squeue) are available.

    Returns:
        True if sbatch command is found in PATH.
    """
    try:
        result = subprocess.run(
            ["which", "sbatch"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=5
        )
        return result.returncode == 0
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        return False


def has_gpu_available() -> bool:
    """
    Check if CUDA GPUs are available.

    Returns:
        True if torch can see CUDA devices.
    """
    try:
        import torch
        return torch.cuda.is_available() and torch.cuda.device_count() > 0
    except ImportError:
        # If torch not installed, assume no GPU
        return False
    except Exception:
        return False


def detect_login_node_by_hostname() -> bool:
    """
    Detect if this is a login node based on hostname patterns.

    Common patterns:
    - login*, head*, master* indicate login nodes
    - gpu*, compute*, node* indicate compute nodes

    Returns:
        True if hostname matches login node patterns.
    """
    hostname = get_hostname().lower()

    # Login node patterns
    login_patterns = [
        r'^login',
        r'^head',
        r'^master',
        r'^access',
        r'^submit',
    ]

    for pattern in login_patterns:
        if re.match(pattern, hostname):
            return True

    return False


def detect_compute_node_by_hostname() -> bool:
    """
    Detect if this is a compute node based on hostname patterns.

    Returns:
        True if hostname matches compute node patterns.
    """
    hostname = get_hostname().lower()

    # Compute node patterns
    compute_patterns = [
        r'^gpu',
        r'^compute',
        r'^node',
        r'^cn\d',      # cn001, cn002, etc.
        r'^gn\d',      # gn001, etc. (GPU nodes)
        r'^c\d',       # c001, c002, etc.
        r'^g\d',       # g001, etc.
    ]

    for pattern in compute_patterns:
        if re.match(pattern, hostname):
            return True

    return False


def detect_node_type() -> NodeType:
    """
    Detect the type of node we're running on.

    Detection logic:
    1. If SLURM_JOB_ID is set -> COMPUTE (we're in a SLURM job)
    2. If GPU is available -> COMPUTE (likely a GPU node or workstation)
    3. If hostname matches login patterns -> LOGIN
    4. If hostname matches compute patterns -> COMPUTE
    5. If SLURM is available but no GPU -> LOGIN (probably a login node)
    6. Otherwise -> UNKNOWN (default to direct execution)

    Returns:
        NodeType enum value
    """
    # Check if we're inside a SLURM job
    if is_inside_slurm_job():
        return NodeType.COMPUTE

    # Check GPU availability - if we have GPUs, we're on a compute node
    if has_gpu_available():
        return NodeType.COMPUTE

    # Check hostname patterns
    if detect_login_node_by_hostname():
        return NodeType.LOGIN

    if detect_compute_node_by_hostname():
        return NodeType.COMPUTE

    # If SLURM is available but no GPU, assume we're on a login node
    if is_slurm_available():
        return NodeType.LOGIN

    # Unknown environment
    return NodeType.UNKNOWN


def should_use_slurm(force_mode: Optional[str] = None) -> bool:
    """
    Determine if SLURM should be used for GPU-intensive tools.

    Args:
        force_mode: Optional override. Values:
            - "slurm": Always use SLURM
            - "direct": Never use SLURM
            - "auto" or None: Auto-detect based on environment

    Returns:
        True if SLURM should be used for GPU tools.
    """
    if force_mode == "slurm":
        return True

    if force_mode == "direct":
        return False

    # Auto-detect
    node_type = detect_node_type()

    # Only use SLURM if:
    # 1. We're on a login node
    # 2. SLURM is actually available
    return node_type == NodeType.LOGIN and is_slurm_available()


def get_environment_info() -> dict:
    """
    Get comprehensive environment information for debugging.

    Returns:
        Dictionary with environment details.
    """
    return {
        "hostname": get_hostname(),
        "node_type": detect_node_type().value,
        "inside_slurm_job": is_inside_slurm_job(),
        "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
        "slurm_available": is_slurm_available(),
        "gpu_available": has_gpu_available(),
        "login_hostname_match": detect_login_node_by_hostname(),
        "compute_hostname_match": detect_compute_node_by_hostname(),
    }


# Module-level cache for repeated calls
_cached_node_type: Optional[NodeType] = None


def get_cached_node_type() -> NodeType:
    """Get cached node type (for performance in hot paths)."""
    global _cached_node_type
    if _cached_node_type is None:
        _cached_node_type = detect_node_type()
    return _cached_node_type


def reset_cache():
    """Reset the cached node type (useful for testing)."""
    global _cached_node_type
    _cached_node_type = None
