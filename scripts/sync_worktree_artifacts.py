#!/usr/bin/env python3
"""Promote durable artifacts from a feature worktree into committable analysis dirs.

Pure standard library only (no numpy / pandas / etc).

USAGE
-----
    python scripts/sync_worktree_artifacts.py \
        --source <path> --theme <slug> [--dest <path>] \
        [--include <glob> ...] [--plan | --apply] [--no-git-add]

  --source   (required) worktree dir to scan.
  --theme    (required) kebab-case slug -> analysis/<theme>/.
  --dest     (default = --source) worktree to write committed files into.
  --include  globs restricting promoted FIGURES (matched by basename);
             bundles are ALWAYS promoted regardless of --include.
  --plan     (default) build the plan and print a table; writes NOTHING.
  --apply    execute the plan (copy files, write README/manifest, optional git add).
  --no-git-add  skip `git add` (tests use this).

CLASSIFICATION (with PRECEDENCE)
--------------------------------
Precedence, highest to lowest:

    SCRATCH > BUNDLE > HEAVY > FIGURE > DOC > OTHER

  SCRATCH : basename endswith .lock or .pyc, OR '__pycache__' in path parts,
            OR ext in {.tmp, .out, .err, .log}  (SLURM/run logs are scratch)
  BUNDLE  : basename in {master_report.json, master_report.md,
            ranked_candidates.csv, manifest.csv, metrics.csv} OR ext == .fasta
  HEAVY   : ext in {.npz,.h5ad,.mp4,.cast}  (genuine regenerable data)
            OR (ext == .csv AND size >= 5*1024*1024)
  FIGURE  : ext in {.png,.pdf,.svg}
  DOC     : ext == .md
  OTHER   : anything else

  Consequences of precedence:
    * a 'manifest.csv' is BUNDLE even if it is large (BUNDLE > HEAVY);
    * a generic >=5MB .csv is HEAVY;
    * any .fasta is BUNDLE;
    * a 'metrics.csv.lock' is SCRATCH (SCRATCH > BUNDLE);
    * a .fasta under __pycache__ is SCRATCH (SCRATCH > BUNDLE).

APPLY semantics
---------------
  FIGURE -> copy to  <dest>/analysis/<theme>/figures/<basename>
  BUNDLE -> copy to  <dest>/analysis/<theme>/sequences/<basename>
  HEAVY  -> NOT copied; recorded in manifest/README with the ABSOLUTE source
            path and a '# regenerate: TODO' placeholder.
  DOC / SCRATCH / OTHER -> not promoted (DOC is counted + reported).

  Copies use shutil.copy2; dest dirs are created as needed. Source files are
  never moved or deleted. We never call `git worktree remove` or `git branch -D`.

  Idempotent: if a dest file already exists with identical sha256 we skip
  silently; if it exists with DIFFERENT content we raise SystemExit (non-zero)
  with a collision message naming the file.

  The README is rebuilt fully and deterministically each run (no duplicate
  rows). `git add analysis/<theme>` runs best-effort unless --no-git-add.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
from fnmatch import fnmatch
from pathlib import Path

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
HEAVY_CSV_THRESHOLD = 5 * 1024 * 1024  # 5 MiB

# Only files whose path contains one of these as a TOP segment (relative to
# --source) are even considered for promotion.
SCAN_TOP_SEGMENTS = {
    "results",
    "figures",
    "analysis",
    "prediction",
    "agent_test",
    "examples",
    "auto_design",
    "docs",
}

BUNDLE_BASENAMES = {
    "master_report.json",
    "master_report.md",
    "ranked_candidates.csv",
    "manifest.csv",
    "metrics.csv",
}
HEAVY_EXTS = {".npz", ".h5ad", ".mp4", ".cast"}
# SLURM / run logs carry no regenerate-value as a manifest pointer -> scratch.
SCRATCH_EXTS = {".tmp", ".out", ".err", ".log"}
FIGURE_EXTS = {".png", ".pdf", ".svg"}

REGEN_PLACEHOLDER = "# regenerate: TODO"


# ---------------------------------------------------------------------------
# Classification
# ---------------------------------------------------------------------------
def classify_file(path: str) -> str:
    """Classify a single file path into one of the precedence categories.

    Precedence: SCRATCH > BUNDLE > HEAVY > FIGURE > DOC > OTHER.

    Size is only consulted for the HEAVY large-.csv rule, and only when the
    file exists (a missing file is treated as size 0 -> not heavy-by-size).
    """
    p = Path(path)
    name = p.name
    ext = p.suffix.lower()
    parts = p.parts

    # --- SCRATCH (highest) ---
    if name.endswith(".lock") or name.endswith(".pyc"):
        return "SCRATCH"
    if "__pycache__" in parts:
        return "SCRATCH"
    if ext in SCRATCH_EXTS:
        return "SCRATCH"

    # --- BUNDLE ---
    if name in BUNDLE_BASENAMES or ext == ".fasta":
        return "BUNDLE"

    # --- HEAVY ---
    if ext in HEAVY_EXTS:
        return "HEAVY"
    if ext == ".csv":
        try:
            size = p.stat().st_size
        except OSError:
            size = 0
        if size >= HEAVY_CSV_THRESHOLD:
            return "HEAVY"

    # --- FIGURE ---
    if ext in FIGURE_EXTS:
        return "FIGURE"

    # --- DOC ---
    if ext == ".md":
        return "DOC"

    # --- OTHER ---
    return "OTHER"


# ---------------------------------------------------------------------------
# Scanning / plan construction
# ---------------------------------------------------------------------------
def _in_scan_scope(rel_parts: tuple) -> bool:
    """True if the path's top segment (relative to source) is an in-scope dir."""
    if not rel_parts:
        return False
    return rel_parts[0] in SCAN_TOP_SEGMENTS


def _matches_includes(name: str, includes) -> bool:
    """A figure basename passes if includes is empty/None or it matches a glob."""
    if not includes:
        return True
    return any(fnmatch(name, pat) for pat in includes)


def _git_tracked_paths(source_root: Path) -> set:
    """Return resolved absolute paths of git-tracked files under source_root.

    Empty set if source_root is not a git work tree (or git fails) — in that
    case nothing is treated as tracked.
    """
    try:
        out = subprocess.run(
            ["git", "-C", str(source_root), "ls-files", "-z"],
            capture_output=True,
            text=True,
        )
        if out.returncode != 0:
            return set()
        return {
            (source_root / rel).resolve()
            for rel in out.stdout.split("\0")
            if rel
        }
    except Exception:
        return set()


def _flatten_keep_one(sub, fname):
    """Place a promoted file under at most ONE subfolder.

    `sub` is the tuple of intermediate provenance dirs. Keep the first as a
    subfolder; flatten any deeper dirs into the filename joined by '__'. So
    figures/a/b/c/x.png -> figures/a/b__c__x.png ; figures/a/x.png stays.
    Returns the path components to append under figures/ or sequences/.
    """
    sub = list(sub)
    if len(sub) >= 2:
        return [sub[0], "__".join(sub[1:] + [fname])]
    return sub + [fname]


def build_plan(source: str, theme: str, dest: str, includes, unders=None):
    """Return an ordered list of plan entries.

    Each entry is a dict: {"src": <abs source path>, "category": <CATEGORY>,
    "dest": <abs dest path or "" for HEAVY/none>}.

    Only FIGURE / BUNDLE / HEAVY / DOC entries are returned (the actionable or
    reportable ones). SCRATCH / OTHER are dropped from the plan entirely.

    --includes restricts FIGUREs by basename; bundles are always kept.

    This function performs NO writes and does not create any directories.

    Files already tracked by git in the source worktree are skipped — only
    stranded / uncommitted artifacts are considered.
    """
    source_root = Path(source).resolve()
    dest_root = Path(dest).resolve()
    theme_root = source_root / "analysis" / theme
    tracked = _git_tracked_paths(source_root)

    plan = []
    for dirpath, dirnames, filenames in os.walk(source_root):
        dpath = Path(dirpath)

        # Never descend into .git
        if ".git" in dpath.parts:
            dirnames[:] = [d for d in dirnames if d != ".git"]
            continue
        if ".git" in dirnames:
            dirnames.remove(".git")

        for fname in filenames:
            fpath = dpath / fname
            try:
                rel = fpath.relative_to(source_root)
            except ValueError:
                continue
            rel_parts = rel.parts

            # scope: top segment must be allowed
            if not _in_scan_scope(rel_parts):
                continue

            # optional: restrict to explicit source-relative path prefixes
            # (used to carve one worktree's many areas into focused themes)
            if unders is not None and not any(
                rel.as_posix().startswith(u) for u in unders
            ):
                continue

            # skip files already committed to git (not stranded artifacts)
            if fpath.resolve() in tracked:
                continue

            # skip our own output: anything under <source>/analysis/<theme>/
            try:
                fpath.relative_to(theme_root)
                continue  # it's under analysis/<theme>/ -> skip
            except ValueError:
                pass

            category = classify_file(str(fpath))

            # provenance = intermediate dirs below the top scan segment (excludes
            # the top segment and the filename). Keep at most ONE subfolder under
            # figures/ | sequences/; flatten any deeper dirs into the filename
            # with '__' — easy to navigate, still collision-free (e.g. two areas'
            # 01_trajectory.png).
            prov = rel_parts[1:-1]

            if category == "FIGURE":
                if not _matches_includes(fname, includes):
                    continue
                sub = prov[:-1] if (prov and prov[-1] == "figures") else prov
                tail = _flatten_keep_one(sub, fname)
                dest_path = str(
                    dest_root.joinpath("analysis", theme, "figures", *tail)
                )
            elif category == "BUNDLE":
                sub = prov[:-1] if (prov and prov[-1] == "sequences") else prov
                tail = _flatten_keep_one(sub, fname)
                dest_path = str(
                    dest_root.joinpath("analysis", theme, "sequences", *tail)
                )
            elif category == "HEAVY":
                dest_path = ""  # not copied; recorded in manifest/README
            elif category == "DOC":
                dest_path = ""  # counted + reported, not promoted
            else:
                # SCRATCH / OTHER: nothing to do
                continue

            plan.append(
                {
                    "src": str(fpath.resolve()),
                    "category": category,
                    "dest": dest_path,
                }
            )

    # Deterministic order: by category then by source path.
    cat_order = {"FIGURE": 0, "BUNDLE": 1, "HEAVY": 2, "DOC": 3}
    plan.sort(key=lambda e: (cat_order.get(e["category"], 9), e["src"]))
    return plan


# ---------------------------------------------------------------------------
# Hashing helper
# ---------------------------------------------------------------------------
def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Apply
# ---------------------------------------------------------------------------
def _copy_with_idempotency(src: Path, dst: Path) -> str:
    """Copy src -> dst with idempotency + collision detection.

    Returns:
        "copied"  -- file newly written
        "skipped" -- dst already existed with identical content

    Raises:
        SystemExit -- dst exists with DIFFERENT content (collision).
    """
    if dst.exists():
        if _sha256(src) == _sha256(dst):
            return "skipped"
        raise SystemExit(
            f"collision: destination already exists with different content: "
            f"{dst} (source: {src}). Refusing to overwrite."
        )
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return "copied"


def write_manifest(dest, theme, promoted, heavy) -> None:
    """Write/overwrite <dest>/analysis/<theme>/README.md deterministically.

    `promoted` is a list of dicts with keys: src, category, dest (FIGURE/BUNDLE).
    `heavy` is a list of dicts with keys: src (HEAVY).

    Rebuilt fully each run so re-applies produce identical output (no dup rows).
    """
    dest_root = Path(dest).resolve()
    theme_dir = dest_root / "analysis" / theme
    theme_dir.mkdir(parents=True, exist_ok=True)
    readme = theme_dir / "README.md"

    figures = sorted(
        (e for e in promoted if e["category"] == "FIGURE"),
        key=lambda e: Path(e["dest"]).name,
    )
    bundles = sorted(
        (e for e in promoted if e["category"] == "BUNDLE"),
        key=lambda e: Path(e["dest"]).name,
    )
    heavy_sorted = sorted(heavy, key=lambda e: e["src"])

    lines = []
    lines.append(f"# Promoted artifacts: {theme}")
    lines.append("")
    lines.append(
        "_Generated by `scripts/sync_worktree_artifacts.py` "
        "(rebuilt deterministically each run; do not edit by hand)._"
    )
    lines.append("")
    lines.append("## Committed here")
    lines.append("")
    lines.append("### Figures")
    if figures:
        for e in figures:
            rel = Path(e["dest"]).relative_to(theme_dir)
            lines.append(f"- `{rel.as_posix()}`")
    else:
        lines.append("- (none)")
    lines.append("")
    lines.append("### Bundles")
    if bundles:
        for e in bundles:
            rel = Path(e["dest"]).relative_to(theme_dir)
            lines.append(f"- `{rel.as_posix()}`")
    else:
        lines.append("- (none)")
    lines.append("")
    lines.append("## Heavy outputs (not committed — regenerate)")
    lines.append("")
    if heavy_sorted:
        for e in heavy_sorted:
            lines.append(f"- `{e['src']}`")
            lines.append(f"  {REGEN_PLACEHOLDER}")
    else:
        lines.append("- (none)")
    lines.append("")

    readme.write_text("\n".join(lines))


def apply_plan(plan, dest, theme, do_git_add: bool = True) -> dict:
    """Execute a plan: copy FIGURE/BUNDLE files, write README for HEAVY, git add.

    Returns a summary dict:
        {"copied": int, "skipped": int, "heavy": int, "docs": int,
         "promoted": [...], "heavy_files": [...]}

    Raises SystemExit on a destination collision (different content).
    """
    copied = 0
    skipped = 0
    promoted = []   # FIGURE + BUNDLE entries actually handled
    heavy_files = []
    docs = 0

    for entry in plan:
        cat = entry["category"]
        if cat in ("FIGURE", "BUNDLE"):
            src = Path(entry["src"])
            dst = Path(entry["dest"])
            status = _copy_with_idempotency(src, dst)
            if status == "copied":
                copied += 1
            else:
                skipped += 1
            promoted.append(entry)
        elif cat == "HEAVY":
            heavy_files.append(entry)
        elif cat == "DOC":
            docs += 1
        # SCRATCH / OTHER never appear in plan

    # Deterministic README (rebuilt fully each run).
    write_manifest(dest, theme, promoted, heavy_files)

    if do_git_add:
        _git_add_best_effort(dest, theme)

    return {
        "copied": copied,
        "skipped": skipped,
        "heavy": len(heavy_files),
        "docs": docs,
        "promoted": promoted,
        "heavy_files": heavy_files,
    }


def _git_add_best_effort(dest, theme) -> None:
    """Run `git -C <dest> add analysis/<theme>` best-effort. Never -f."""
    dest_root = Path(dest).resolve()
    # Only attempt if dest is inside a git work tree.
    try:
        chk = subprocess.run(
            ["git", "-C", str(dest_root), "rev-parse", "--is-inside-work-tree"],
            capture_output=True,
            text=True,
        )
        if chk.returncode != 0 or chk.stdout.strip() != "true":
            return
        subprocess.run(
            ["git", "-C", str(dest_root), "add", f"analysis/{theme}"],
            capture_output=True,
            text=True,
        )
    except Exception:
        # Best-effort only — never fail the promotion because git is unhappy.
        pass


# ---------------------------------------------------------------------------
# Plan printing
# ---------------------------------------------------------------------------
def _print_plan(plan, theme) -> None:
    print(f"PLAN for theme '{theme}' ({len(plan)} entr"
          f"{'y' if len(plan) == 1 else 'ies'}):")
    print("-" * 72)
    counts = {}
    for e in plan:
        counts[e["category"]] = counts.get(e["category"], 0) + 1
        dest = e["dest"] if e["dest"] else "(not copied)"
        print(f"  [{e['category']:<7}] {e['src']}")
        print(f"             -> {dest}")
    print("-" * 72)
    summary = ", ".join(f"{k}={v}" for k, v in sorted(counts.items()))
    print(f"Summary: {summary if summary else '(empty)'}")
    print("(--plan mode: nothing written.)")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="sync_worktree_artifacts.py",
        description="Promote durable worktree artifacts into analysis/<theme>/.",
    )
    p.add_argument("--source", required=True, help="worktree dir to scan")
    p.add_argument("--theme", required=True, help="kebab-case slug -> analysis/<theme>/")
    p.add_argument("--dest", default=None, help="worktree to write into (default: --source)")
    p.add_argument(
        "--include",
        action="append",
        default=None,
        help="glob restricting promoted FIGURES (by basename); repeatable",
    )
    p.add_argument(
        "--under",
        action="append",
        default=None,
        help="restrict scan to these source-relative path prefixes; repeatable",
    )
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--plan", dest="mode", action="store_const", const="plan")
    mode.add_argument("--apply", dest="mode", action="store_const", const="apply")
    p.set_defaults(mode="plan")
    p.add_argument("--no-git-add", dest="git_add", action="store_false", default=True)
    return p


def main(argv=None) -> int:
    args = _build_parser().parse_args(argv)
    source = args.source
    dest = args.dest if args.dest is not None else source
    theme = args.theme
    includes = args.include

    plan = build_plan(source, theme, dest, includes, unders=args.under)

    if args.mode == "plan":
        _print_plan(plan, theme)
        return 0

    # apply
    summary = apply_plan(plan, dest, theme, do_git_add=args.git_add)
    print(
        f"APPLIED theme '{theme}': "
        f"copied={summary['copied']} skipped={summary['skipped']} "
        f"heavy(recorded)={summary['heavy']} docs={summary['docs']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
