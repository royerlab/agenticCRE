#!/usr/bin/env python3
"""Validate a zebrafish fluorescence mockup output directory."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys

from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
SCALE_BAR_SCRIPT = SCRIPT_DIR / "png_scale_bar.py"


def check_scale_bar(path: Path) -> tuple[bool, dict]:
    proc = subprocess.run(
        [sys.executable, str(SCALE_BAR_SCRIPT), "check", str(path)],
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    payload: dict = {}
    if proc.stdout.strip():
        try:
            payload = json.loads(proc.stdout)
        except json.JSONDecodeError:
            payload = {"stdout": proc.stdout.strip()}
    if proc.stderr.strip():
        payload["stderr"] = proc.stderr.strip()
    return proc.returncode == 0, payload


def selected_tissue_dirs(root: Path, args: argparse.Namespace) -> list[Path]:
    if args.only_subdirs:
        requested = args.only_subdirs
    elif args.only_required_subdirs and args.require_subdirs:
        requested = args.require_subdirs
    else:
        requested = []

    if requested:
        return sorted((root / name) for name in requested if (root / name).is_dir())

    return sorted(path for path in root.iterdir() if path.is_dir() and path.name != "samples")


def validate(args: argparse.Namespace) -> int:
    root = Path(args.root)
    problems: list[str] = []
    warnings: list[str] = []

    if not root.exists():
        print(json.dumps({"ok": False, "error": f"root does not exist: {root}"}, indent=2))
        return 2
    if not root.is_dir():
        print(json.dumps({"ok": False, "error": f"root is not a directory: {root}"}, indent=2))
        return 2

    for subdir in args.require_subdirs:
        if not (root / subdir).is_dir():
            problems.append(f"missing required subdirectory: {subdir}")

    top_level_pngs = sorted(path.name for path in root.glob("*.png"))
    if top_level_pngs:
        warnings.append(
            "top-level PNGs found; prefer tissue subdirectories: " + ", ".join(top_level_pngs)
        )

    files: list[dict] = []
    for tissue_dir in selected_tissue_dirs(root, args):
        for png in sorted(tissue_dir.glob("*.png")):
            rel = png.relative_to(root)
            record: dict = {"path": str(rel), "tissue": tissue_dir.name}

            if args.stage and args.stage.lower() not in png.name.lower():
                record["stage_warning"] = f"filename does not contain stage {args.stage}"
            if not re.search(r"(mockup|imagegen)", png.name, re.IGNORECASE):
                record["name_warning"] = "filename does not indicate mockup/imagegen"

            if args.check_scale_bars:
                ok, detail = check_scale_bar(png)
                record["scale_bar"] = detail
                if not ok:
                    problems.append(f"scale-bar check failed: {rel}")

            files.append(record)

    for subdir in args.require_subdirs:
        if (root / subdir).is_dir() and not list((root / subdir).glob("*.png")):
            problems.append(f"required subdirectory has no PNGs: {subdir}")

    if not files:
        problems.append("no PNG mockup files found in selected tissue subdirectories")

    for record in files:
        for key in ("stage_warning", "name_warning"):
            if key in record:
                warnings.append(f"{record['path']}: {record[key]}")

    result = {
        "ok": not problems,
        "root": str(root),
        "file_count": len(files),
        "tissue_dirs": sorted({record["tissue"] for record in files}),
        "problems": problems,
        "warnings": warnings,
        "files": files if args.verbose else [record["path"] for record in files],
    }
    print(json.dumps(result, indent=2))
    return 0 if result["ok"] else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        required=True,
        help="root containing one subdirectory per tissue",
    )
    parser.add_argument("--require-subdirs", nargs="*", default=[])
    parser.add_argument(
        "--only-required-subdirs",
        action="store_true",
        help="validate only directories named by --require-subdirs",
    )
    parser.add_argument(
        "--only-subdirs",
        nargs="*",
        default=[],
        help="validate only these subdirs",
    )
    parser.add_argument("--stage", default="24hpf")
    parser.add_argument("--check-scale-bars", action="store_true")
    parser.add_argument("--verbose", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    return validate(build_parser().parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
