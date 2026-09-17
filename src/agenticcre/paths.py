"""Central resolver for external data + model artifacts.

This is the single source of truth for *where an artifact lives*, so the same
tools run unchanged on HPC, on a laptop after ``agenticcre fetch-data``, or with
custom environment overrides.

Resolution precedence for any artifact (first existing path wins)::

    1. explicit per-artifact env override(s)     e.g. AGENTICCRE_GRCZ11_FASTA
       (plus the manifest's declared ``env_var``)
    2. the local data cache                      AGENTICCRE_DATA_DIR / <dest>
       (this is where ``agenticcre fetch-data`` downloads things)
    3. the legacy default path                   e.g. the lab /hpc/... path
       (so existing HPC runs keep working with zero changes)

Tools migrate by replacing a hardcoded default with a call to
:func:`resolve`, passing their existing env-var names + legacy default. Nothing
about the env-override behaviour changes; the cache is simply consulted in
between. See ``docs/reference/external-data-setup.md``.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Iterable, List, Optional

ENV_DATA_DIR = "AGENTICCRE_DATA_DIR"
_MANIFEST_RELPATH = ("data", "data_manifest.yaml")


def data_dir() -> Path:
    """Root of the local artifact cache.

    ``AGENTICCRE_DATA_DIR`` if set, else the platform user-cache dir
    (``~/Library/Caches/agenticcre`` on macOS, ``~/.cache/agenticcre`` on
    Linux). Falls back to ``~/.cache/agenticcre`` if ``platformdirs`` is absent.
    """
    override = os.environ.get(ENV_DATA_DIR)
    if override:
        return Path(override).expanduser()
    try:  # platformdirs is preferred but optional at import time
        from platformdirs import user_cache_dir

        return Path(user_cache_dir("agenticcre"))
    except Exception:  # pragma: no cover - trivial fallback
        return Path.home() / ".cache" / "agenticcre"


@lru_cache(maxsize=1)
def _manifest_path() -> Path:
    return Path(__file__).resolve().parent.joinpath(*_MANIFEST_RELPATH)


@lru_cache(maxsize=1)
def load_manifest() -> dict:
    """Load the packaged ``data_manifest.yaml`` (``{}`` if missing/unreadable)."""
    path = _manifest_path()
    if not path.is_file():
        return {"version": 1, "artifacts": {}}
    try:
        import yaml

        with open(path) as fh:
            data = yaml.safe_load(fh) or {}
    except Exception:  # pragma: no cover - defensive
        return {"version": 1, "artifacts": {}}
    data.setdefault("artifacts", {})
    return data


def artifact(name: str) -> Optional[dict]:
    """Return the manifest record for ``name`` (or ``None``)."""
    return load_manifest().get("artifacts", {}).get(name)


def list_artifacts(tier: Optional[int] = None) -> List[str]:
    """Names of all manifest artifacts, optionally filtered by ``tier``."""
    arts = load_manifest().get("artifacts", {})
    if tier is None:
        return sorted(arts)
    return sorted(n for n, a in arts.items() if a.get("tier") == tier)


def cache_path(name: str) -> Path:
    """Where artifact ``name`` lives (or would live) inside the local cache."""
    rec = artifact(name) or {}
    dest = rec.get("dest", name)
    return data_dir() / dest


def cache_dir_path(name: str) -> Optional[Path]:
    """The cached DIRECTORY a consumer should be handed for artifact ``name``.

    Some consumers want a directory rather than the file itself — e.g.
    ``ZebrafishDecimaTools`` takes a ``checkpoint_dir`` and globs inside it. Those
    records declare ``dest_dir`` alongside ``dest``. Returns ``None`` when the
    record declares no ``dest_dir`` (the file in ``dest`` is the whole artifact).
    """
    rec = artifact(name) or {}
    dest_dir = rec.get("dest_dir")
    return (data_dir() / dest_dir) if dest_dir else None


def _existing(p: Optional[str | os.PathLike]) -> Optional[Path]:
    if not p:
        return None
    path = Path(p).expanduser()
    return path if path.exists() else None


def resolve(
    name: str,
    env_vars: Iterable[str] = (),
    legacy_default: Optional[str | os.PathLike] = None,
    *,
    require: bool = False,
) -> Optional[Path]:
    """Resolve artifact ``name`` to a path that exists, by precedence.

    Order: explicit ``env_vars`` -> manifest ``env_var`` -> cache -> legacy.
    Returns the first candidate that exists on disk, else ``None`` (or raises
    ``FileNotFoundError`` if ``require=True``). Use :func:`intended_path` to get
    the path an artifact *would* occupy when nothing exists yet (e.g. for error
    messages or before a fetch).
    """
    rec = artifact(name) or {}

    # 1. explicit env overrides (caller-supplied + manifest-declared)
    for ev in list(env_vars) + ([rec["env_var"]] if rec.get("env_var") else []):
        hit = _existing(os.environ.get(ev))
        if hit:
            return hit

    # 2. local cache (populated by `agenticcre fetch-data`)
    hit = _existing(cache_path(name))
    if hit:
        return hit

    # 3. legacy default (e.g. HPC path) — keeps existing deployments working
    hit = _existing(legacy_default or rec.get("legacy_default"))
    if hit:
        return hit

    if require:
        raise FileNotFoundError(
            f"Artifact '{name}' not found. Tried env {list(env_vars)}, "
            f"cache {cache_path(name)}, and legacy default. "
            f"Run `agenticcre fetch-data --artifact {name}` or set its env override."
        )
    return None


def intended_path(
    name: str,
    env_vars: Iterable[str] = (),
    legacy_default: Optional[str | os.PathLike] = None,
) -> Path:
    """The path ``name`` *should* occupy even if nothing exists yet.

    Prefers a set (even if non-existent) env override, then the cache path.
    Useful for "expected here" error messages.
    """
    rec = artifact(name) or {}
    for ev in list(env_vars) + ([rec["env_var"]] if rec.get("env_var") else []):
        v = os.environ.get(ev)
        if v:
            return Path(v).expanduser()
    return cache_path(name)
