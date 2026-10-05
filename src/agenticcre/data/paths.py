"""Centralised resolution of external-data paths for AgenticCRE.

The shipped source contains **no personal / absolute lab paths**. Every external
dataset (model checkpoints, reference genomes, single-cell atlases, motif PWMs)
is resolved at run time in this order:

  1. A key-specific environment variable (the ``env`` column in ``KEYS`` below).
  2. An entry in a local, git-ignored config file: ``configs/paths.yaml``
     (copy ``configs/paths.example.yaml`` and edit it for your machine).
  3. The user-level shared config (``~/.config/agenticcre/paths.yaml``).
  4. The local artifact cache staged by ``agenticcre fetch-data``, for the keys
     listed in ``MANIFEST_BRIDGE`` below.
  5. ``None`` -> the caller falls back to a built-in default / a clear error.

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
    "peak_cache": "AGENTICCRE_PEAK_CACHE",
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


# Logical key -> manifest artifact name, for keys that `agenticcre fetch-data`
# can stage into the local cache. Without this, a laptop user who ran fetch-data
# successfully still gets "decima_checkpoint is not configured", because this
# resolver and the manifest-driven one in agenticcre/paths.py are separate.
#
# Deliberately the CACHE ONLY: the manifest also records a `legacy_default` HPC
# path, and consulting it here would change what an unconfigured HPC checkout
# resolves to. HPC keeps resolving exactly as before, through the env var or
# configs/paths.yaml.
MANIFEST_BRIDGE: Dict[str, str] = {
    "decima_checkpoint": "daniodecima_checkpoint",
    "hg38_fasta": "human_grch38_fasta",
    "zebrahub_master": "zebrahub_rna_master",
    "zebrahub_rna": "zebrahub_rna_for_decima",
    "zebrahub_atac": "zebrahub_atac_h5ad",
    "atac_peaks_bed": "zebrahub_atac_peaks_bed",
    "peak_cache": "peak_metadata_cache_v3",
}


def _resolve_from_cache(key: str) -> Optional[str]:
    """The fetch-data cache location for ``key``, if the artifact is staged.

    Returns the directory named by the record's ``dest_dir`` when it has one
    (``ZebrafishDecimaTools`` wants a checkpoint dir, not the file), and only
    when the cached FILE is present — an empty directory left behind by a failed
    download must not look like a satisfied artifact.
    """
    name = MANIFEST_BRIDGE.get(key)
    if not name:
        return None
    try:
        from agenticcre import paths as manifest_paths

        cached_file = manifest_paths.cache_path(name)
        if not cached_file.is_file():
            return None
        cached_dir = manifest_paths.cache_dir_path(name)
        return str(cached_dir if cached_dir else cached_file)
    except Exception:  # pragma: no cover - never let resolution crash a tool
        return None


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
    the ``agenticcre fetch-data`` cache -> ``default``. Returns ``None`` (or
    ``default``) if unresolved, so callers keep their own graceful fallback. Use
    ``require()`` for paths a tool cannot run without. Raises ``KeyError`` for an
    unknown key.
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
    val = _resolve_from_cache(key)
    if val:
        return val
    return default


def peak_parts_paths() -> Dict[str, Optional[str]]:
    """Current Zebrahub peak-cache and utility paths for tools and preflight.

    Resolve at call time so staging data or configuring the multiome tree after
    importing the SDK cannot leave its consumer using an obsolete default.
    """
    multiome = resolve("zebrahub_multiome_dir")
    base = Path(multiome) / "zebrahub-multiome-analysis" if multiome else None
    return {
        "cache": resolve("peak_cache") or (str(
            base / "notebooks/EDA_peak_parts_list/outputs/V3/peak_metadata_cache.parquet"
        ) if base else None),
        "utility": str(base / "scripts/utils/marker_gene_peaks.py") if base else None,
    }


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
    if key in MANIFEST_BRIDGE:
        msg += (
            f" On a machine with no lab filesystem, download it instead: "
            f"`agenticcre fetch-data --artifact {MANIFEST_BRIDGE[key]}`."
        )
    if hint:
        msg += f" {hint}"
    raise RuntimeError(msg)
