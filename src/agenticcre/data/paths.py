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
from typing import Dict, Optional, Tuple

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


# Extra environment variables accepted for a key, consulted LAST (after both
# config files). These names predate KEYS and are what ``data_manifest.yaml``
# declares for the same file, so an operator who sets the documented name is no
# longer ignored -- but an alias must never outrank a config file, or a stale
# host-exported value beats a correct worktree ``configs/paths.yaml``.
#
# One environment name serves exactly ONE key here. ``zebrahub_master`` is the
# manifest artifact ``zebrahub_rna_master`` and ``zebrahub_rna`` is
# ``zebrahub_rna_for_decima`` -- two different files -- so a name shared between
# them would collapse both keys onto one path.
ALIASES: Dict[str, Tuple[str, ...]] = {
    "zebrahub_master": ("ZEBRAHUB_ATLAS_PATH",),
    "zebrahub_rna": ("ZEBRAHUB_RNA_ATLAS_PATH",),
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


def _read_yaml_config(cfg: Path) -> Dict[str, str]:
    if yaml is not None and cfg.is_file():
        try:
            data = yaml.safe_load(cfg.read_text()) or {}
            return {str(k): str(v) for k, v in data.items() if v}
        except Exception:  # pragma: no cover - malformed config
            return {}
    return {}


@lru_cache(maxsize=1)
def _local_config() -> Dict[str, str]:
    """Per-worktree ``configs/paths.yaml`` (git-ignored; does NOT propagate
    across git worktrees)."""
    return _read_yaml_config(repo_root() / "configs" / "paths.yaml")


def _shared_config_path() -> Path:
    """Location of the user-level shared config: ``$AGENTICCRE_PATHS_FILE`` if
    set, else ``$XDG_CONFIG_HOME/agenticcre/paths.yaml`` (default
    ``~/.config/agenticcre/paths.yaml``)."""
    explicit = os.environ.get("AGENTICCRE_PATHS_FILE")
    if explicit:
        return Path(explicit)
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "agenticcre" / "paths.yaml"


@lru_cache(maxsize=1)
def _shared_config() -> Dict[str, str]:
    """User-level shared config, consulted AFTER the per-worktree
    ``configs/paths.yaml``. Because it lives outside any worktree it resolves ONE
    config for ALL git worktrees, so a fresh worktree does not need its own
    ``configs/paths.yaml`` (the git-ignored per-worktree file does not propagate)."""
    return _read_yaml_config(_shared_config_path())


def reset_cache() -> None:
    """Clear cached config reads (for tests, or after writing a config file)."""
    _local_config.cache_clear()
    _shared_config.cache_clear()


def resolve(key: str, default: Optional[str] = None) -> Optional[str]:
    """Resolve an external-data path.

    Order: env var -> per-worktree ``configs/paths.yaml`` -> user-level shared
    config (``$AGENTICCRE_PATHS_FILE`` / ``~/.config/agenticcre/paths.yaml``) ->
    an ``ALIASES`` environment variable for this key -> ``default``. Returns
    ``None`` (or ``default``) if unresolved, so callers keep their own graceful
    fallback. Use ``require()`` for paths a tool cannot run without. Raises
    ``KeyError`` for an unknown key.
    """
    env_var = KEYS[key]
    val = os.environ.get(env_var)
    if val:
        return val
    val = _local_config().get(key)
    if val:
        return val
    val = _shared_config().get(key)
    if val:
        return val
    # Aliases come last: they exist to turn an unresolved key into a path, never
    # to override a config file that already answered.
    for alias in ALIASES.get(key, ()):
        val = os.environ.get(alias)
        if val:
            return val
    return default


def require(key: str, hint: Optional[str] = None) -> str:
    """Resolve a REQUIRED external-data path, raising a clear, actionable error
    if it is not configured (instead of returning ``None`` and letting a cryptic
    ``NoneType`` error surface deep in a downstream library).
    """
    val = resolve(key)
    if val:
        return val
    env_var = KEYS[key]
    shared = os.environ.get("AGENTICCRE_PATHS_FILE") or "~/.config/agenticcre/paths.yaml"
    msg = (
        f"Required external-data path '{key}' is not configured. Set the "
        f"${env_var} environment variable, add '{key}: <path>' to this worktree's "
        f"configs/paths.yaml, or add it to the shared config ({shared}) so it "
        f"resolves for every worktree. See docs/reference/DATA.md."
    )
    if hint:
        msg += f" {hint}"
    raise RuntimeError(msg)
