"""Lightweight CLI installation checks. No credentials or external services."""

import os
from pathlib import Path
import platform
import sys

from rich.console import Console
from rich.text import Text

from .recordings import SHIPPED_DEMO_TRAJECTORIES, shipped_demo_dir


def _same_environment(active: str) -> bool:
    # Venv interpreters often link to the same base Python. Compare directories.
    try:
        return Path(active).samefile(sys.prefix)
    except OSError:
        return False


def print_installation(console: Console, *, details: bool = False) -> None:
    """Keep personal paths off the welcome screen and show them only on request."""
    active = os.environ.get("VIRTUAL_ENV")
    mismatch = active and not _same_environment(active)
    recordings = [shipped_demo_dir(name) / "trajectory.csv" for name in SHIPPED_DEMO_TRAJECTORIES]
    missing = [path for path in recordings if not path.is_file()]

    if details:
        def show_path(label: str, path: str | Path) -> None:
            literal = str(path).encode(console.encoding, "backslashreplace").decode(console.encoding)
            console.print(Text.assemble((label + "  ", "agcre.dim"), literal), soft_wrap=True)

        show_path(f"Python {platform.python_version()}", sys.executable)
        show_path("Package", Path(__file__).resolve().parents[1])
        if mismatch:
            show_path("VIRTUAL_ENV", active)
        override = os.environ.get("AGENTICCRE_REPO_ROOT")
        if override:
            show_path("AGENTICCRE_REPO_ROOT", override)
        console.print(f"{len(recordings) - len(missing)} of {len(recordings)} recording files found.")
        for path in missing:
            show_path("Missing", path)

    if mismatch:
        console.print("This CLI is running outside the active VIRTUAL_ENV.", style="agcre.warn")
    if not details and missing:
        console.print("Offline recording files are missing.", style="agcre.warn")
    if not details and (missing or mismatch):
        console.print("Run agenticcre version to check the paths.", style="agcre.accent")
    console.print("Local design requires software and data beyond the base install.", style="agcre.dim")
