"""Locate the bundled recordings without importing the playback or analysis stack."""

from pathlib import Path

from agenticcre.data import paths

SHIPPED_DEMO_TRAJECTORIES = ("adaxial", "mhb")


def shipped_demo_dir(name: str = "adaxial") -> Path:
    """Directory of a shipped demo trajectory, in a checkout or in a wheel.

    ``setup.py`` lists each ``data/demo/<name>/trajectory.csv`` in
    ``RUNTIME_RESOURCES``, which ``build_py`` copies into
    ``agenticcre/_resources``, so ``repo_path`` finds it either way.
    """
    if name not in SHIPPED_DEMO_TRAJECTORIES:
        raise ValueError(
            f"Unknown demo trajectory {name!r}; this package ships "
            f"{', '.join(SHIPPED_DEMO_TRAJECTORIES)}."
        )
    return paths.repo_path("data", "demo", name)
