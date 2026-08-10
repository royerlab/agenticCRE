"""Centralised resolution of external-data paths for AgenticCRE.

The shipped source contains **no personal / absolute lab paths**. Every external
dataset (model checkpoints, reference genomes, single-cell atlases, motif PWMs)
is resolved at run time in this order:

  1. A key-specific environment variable (the ``env`` column in ``KEYS`` below).
  2. An entry in a local, git-ignored config file: ``configs/paths.yaml``
     (copy ``configs/paths.example.yaml`` and edit it for your machine).
  3. ``None`` -> the caller falls back to a built-in default / a clear error.

Repo-internal data (things that live under this repository's ``data/``) is
resolved relative to the repo root instead, so a fresh clone works out of the box.

See ``docs/reference/DATA.md`` for what each dataset is and how to obtain it.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Dict, Optional

try:  # pyyaml is a core dependency, but stay import-safe
    import yaml
except Exception:  # pragma: no cover - optional at import time
    yaml = None  # type: ignore[assignment]


# Logical key -> environment variable that overrides it. Documented in
# configs/paths.example.yaml and docs/reference/DATA.md.
KEYS: Dict[str, str] = {
    # model checkpoints / external code
    "decima_checkpoint": "DECIMA_CHECKPOINT_DIR",
    "decima_src": "DECIMA_SRC_DIR",
    "ledidi_repo": "LEDIDI_REPO_DIR",
    # motif PWM databases
    "cisbp_pwm_dir": "AGENTICCRE_CISBP_PWM_DIR",
    # single-cell atlases (zebrahub)
    "zebrahub_rna": "AGENTICCRE_ZEBRAHUB_RNA",
    "zebrahub_atac": "AGENTICCRE_ZEBRAHUB_ATAC",
    "zebrahub_master": "AGENTICCRE_ZEBRAHUB_MASTER",
    "zebrahub_multiome_dir": "AGENTICCRE_ZEBRAHUB_MULTIOME_DIR",
    "atac_peaks_bed": "AGENTICCRE_ATAC_PEAKS_BED",
    "atac_bam_dir": "AGENTICCRE_ATAC_BAM_DIR",
    # reference genomes (env vars also read directly by agent.py passthrough)
    "zebrafish_fasta": "AGENTICCRE_ZEBRAFISH_FASTA",
    "zebrafish_gtf": "AGENTICCRE_ZEBRAFISH_GTF",
    "reference_root": "AGENTICCRE_REFERENCE_ROOT",
    "hg38_fasta": "AGENTICCRE_HG38_FASTA",
    # mammalian Decima: gene-anchoring table (Genentech/decima-data metadata.h5ad)
    "decima_metadata_h5ad": "AGENTICCRE_DECIMA_METADATA_H5AD",
    # conda env that owns the `decima` package (see scripts/envs/)
    "decima_env_name": "AGENTICCRE_DECIMA_ENV",
}


def repo_root() -> Path:
    """Repository root. Honours ``$AGENTICCRE_REPO_ROOT`` (useful when the
    package is pip-installed away from the data tree); otherwise derived
    relative to this file (``src/agenticcre/data/paths.py`` -> repo root)."""
    env = os.environ.get("AGENTICCRE_REPO_ROOT")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[3]


def repo_path(*parts: str) -> Path:
    """A path under the repository (e.g. ``repo_path('data', 'atlases')``).
    Use for data committed to this repo so a fresh clone resolves it."""
    return repo_root().joinpath(*parts)


@lru_cache(maxsize=1)
def _local_config() -> Dict[str, str]:
    cfg = repo_root() / "configs" / "paths.yaml"
    if yaml is not None and cfg.is_file():
        try:
            data = yaml.safe_load(cfg.read_text()) or {}
            return {str(k): str(v) for k, v in data.items() if v}
        except Exception:  # pragma: no cover - malformed local config
            return {}
    return {}


def resolve(key: str, default: Optional[str] = None) -> Optional[str]:
    """Resolve an external-data path: env var -> configs/paths.yaml -> default.

    Returns ``None`` (or ``default``) if unresolved, so callers keep their own
    graceful fallback / error message. Raises ``KeyError`` for an unknown key.
    """
    env_var = KEYS[key]
    val = os.environ.get(env_var)
    if val:
        return val
    val = _local_config().get(key)
    if val:
        return val
    return default
