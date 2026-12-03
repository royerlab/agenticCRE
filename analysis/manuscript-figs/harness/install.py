"""Install the built figures into the Overleaf-leaf manuscript repo, with provenance.

The build directory is a workspace: every panel lands in one flat folder because that is
convenient for a script. The manuscript repo is the deliverable, and there each figure gets
its own directory holding the composite plus a `panels/` subdirectory with the panels under
their printed letters. A co-author opening `Fig_agent_eval/panels/panel_b.pdf` should get
panel b of Figure 2 without having to know that the builder called it `panel_fig2b`.

Nothing here overwrites a hand-made file. An existing figure PDF is moved into `_archive/`
with the date it was replaced, so the Affinity-assembled version stays recoverable, and a
figure the author has taken over by hand is listed in `HAND_ASSEMBLED` and refused outright.

    python install.py            # report what would change, write nothing
    python install.py --apply    # do it
    python install.py --only Figure2 --apply          # one figure
    python install.py --force-over-hand-assembled Figure1 --apply
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILD = HERE.parent / "figures"
ASSETS = HERE.parent / "assets"
MS = Path("/hpc/projects/data.science/yangjoon.kim/github_repos/"
          "manuscript-agentic-reg-seq-design")
FIGROOT = MS / "figures"

#: build stem -> (manuscript directory, installed basename, {panel letter: build stem})
TARGETS = {
    "Figure1": dict(
        dirname="Fig_agent_architecture",
        basename="Fig_agent_architecture",
        panels={"a": "panel_fig1a", "b": "panel_fig1b", "c": "panel_fig1c"},
        title="Figure 1 - the AgenticCRE framework and one design taken into live embryos",
    ),
    "Figure2": dict(
        dirname="Fig_agent_eval",
        basename="Fig_agent_eval",
        panels={"a": "panel_fig2_bench", "b": "panel_fig2_tasks", "c": "panel_fig2_items"},
        title="Figure 2 - decision quality at scale on CRE-DesignBench",
    ),
    "FigureSI": dict(
        dirname="Fig_SI_eval_detail",
        basename="Fig_SI_eval_detail",
        panels={},          # the SI figure is one script drawing its own a-e grid
        title="Supplementary Figure - evaluation detail",
    ),
}

EXTS = ("pdf", "png", "svg")

#: Figures the author now assembles BY HAND, and when they took that over. install.py
#: refuses to touch these.
#:
#: A generated figure and a hand-assembled one cannot share a path. On 2026-11-07 Yang-Joon
#: started composing Figure 1 in Illustrator, on the Dropbox copy of the Overleaf project,
#: using these panels as placed art. An install would still have "worked": it moves the old
#: composite into `_archive/` and copies the build over it, so nothing is destroyed and
#: nothing reports an error. The figure in the manuscript would simply go back to the script
#: composite, and the next person to look would see a figure they did not recognise with no
#: record of why. The panels are listed with the composite because a linked placement reads
#: the panel file at open time, so overwriting `panels/panel_b.pdf` edits the author's
#: document from outside it.
#:
#: Rebuild freely. The build directory is not the manuscript. What stops here is the copy
#: INTO the manuscript repo.
HAND_ASSEMBLED = {
    "Figure1": "2026-11-07, assembled in Illustrator on the Dropbox/Overleaf copy",
}


def git_sha(repo: Path) -> str:
    r = subprocess.run(["git", "-C", str(repo), "rev-parse", "--short", "HEAD"],
                       capture_output=True, text=True)
    return r.stdout.strip() or "unknown"


def readme(spec, stem, sha, today):
    """Provenance beside the figure, so a reader can rebuild it without asking anyone."""
    panels = "\n".join(
        f"- `panels/panel_{L}.pdf` - built by `analysis/manuscript-figs/harness/{s}.py`"
        for L, s in sorted(spec["panels"].items())
    ) or "- this figure is drawn by one script; it has no separate panel files"
    # A forced install over a hand-assembled figure must not leave a README claiming the
    # figure is generated. The reader would believe it and rebuild over the author's work.
    if stem in HAND_ASSEMBLED:
        standing = f"""This figure was hand-assembled by the author ({HAND_ASSEMBLED[stem]}) and has just been
overwritten by a forced install. The hand-assembled version is in `_archive/` under today's
date. Restore it, or say here which version the manuscript is meant to carry."""
    else:
        standing = """Generated, not hand-assembled. Do not edit these files in Illustrator or Affinity: the edit
will be lost on the next rebuild, and the figure will stop agreeing with the data it came
from. Change the script and rebuild."""
    return f"""# {spec['title']}

{standing}

## How to rebuild

```bash
cd agenticCRE/analysis/manuscript-figs/harness
/home/yang-joon.kim/.conda/envs/litemind_env/bin/python panel_<name>.py   # one panel
/home/yang-joon.kim/.conda/envs/litemind_env/bin/python assemble.py       # stack them
/home/yang-joon.kim/.conda/envs/litemind_env/bin/python verify_figures.py # the gate
/home/yang-joon.kim/.conda/envs/litemind_env/bin/python install.py --apply
```

`litemind_env` is the only environment on this machine with both matplotlib 3.9 and the
licensed Avenir Light face. Without Avenir the build falls back to Nunito Sans Light at the
same metrics, so it still renders, but the type will not match the rest of the manuscript.

## Panels

{panels}

## Files

- `{spec['basename']}.pdf` - the composite, 170 mm wide, vector, editable text
- `{spec['basename']}.png` - 300 dpi preview
- `panels/` - the same panels standing alone, for a talk or a poster

## Provenance

- built from agenticCRE `{sha}` on {today}
- every number is re-derived from its source file at build time and asserted; see
  `harness/fig2data.py` and the per-panel scripts
- `harness/verify_figures.py` gates the result: 170 mm width, embedded editable text, no
  type below 5 pt, no AI mock-up art, no colour outside the locked palette, and every
  reused raster at or above 300 ppi

## A previous version is in `_archive/`

The figure that was here before was assembled by hand. It was moved, not deleted.
"""


def guard_provenance_roots():
    """Refuse to install over a file the build reads back as the source of the author's art.

    This exists because it happened. On 2026-10-28 an install wrote the rebuilt composite
    over `figures/Fig_agent_architecture/Fig_agent_architecture.pdf`, which both asset
    manifests named as their `source_pdf`. Nothing was corrupted, because the art had long
    since been extracted and every digest still matched -- but `plate_scale` re-reads that
    PDF on each build to re-derive the scale bar from the author's own plate, and it was one
    build away from deriving panel c's scale bar from panel c's own previous render.

    A circular provenance root does not announce itself: the figure would have kept building
    and the number would have kept looking reasonable. So the check is here, at the only
    step that can create the loop, and it names the manifest that would break.
    """
    roots = {}
    for man in sorted(ASSETS.glob("*/manifest*.json")):
        try:
            rec = json.loads(man.read_text())
        except Exception:
            continue
        # A manifest pinned to a git blob cannot be clobbered by an install, because the
        # build resolves it by content and never opens a working-tree path. That is the
        # whole point of pinning, so such a manifest has no root to protect here.
        if rec.get("source_pdf_blob"):
            continue
        # Otherwise: `source_pdf_path` is where the build READS, while `source_pdf` is the
        # logical identity of the author's figure and may name a path the installer owns.
        where = rec.get("source_pdf_path") or rec.get("source_pdf")
        if where:
            roots.setdefault(os.path.realpath(where), []).append(f"{man.parent.name}/{man.name}")

    clashes = []
    for spec in TARGETS.values():
        for ext in ("pdf", "png"):
            dest = os.path.realpath(FIGROOT / spec["dirname"] / f"{spec['basename']}.{ext}")
            if dest in roots:
                clashes.append((dest, roots[dest]))
    if clashes:
        lines = [f"  {p}\n      named by {', '.join(sorted(set(m)))}" for p, m in clashes]
        raise SystemExit(
            "refusing to install: an install target is a manifest's provenance root, so the "
            "build would read its own output back as the author's source.\n"
            + "\n".join(lines)
            + "\n  Fix: point that manifest's source_pdf_path at an immutable copy "
              "(an _archive/ name install.py never writes), and record source_pdf_sha256.")


def guard_hand_assembled(targets, forced):
    """Refuse to install over a figure the author now assembles by hand.

    See :data:`HAND_ASSEMBLED` for why this exists. The check runs in the dry run too,
    because the dry run prints a plan a reader then follows.

    *forced* holds the stems the caller named on the command line. Forcing is per figure on
    purpose: there is no flag that waves the whole set through, so forcing Figure 1 cannot
    quietly carry Figure 2 with it.
    """
    blocked = [s for s in targets if s in HAND_ASSEMBLED and s not in forced]
    if not blocked:
        return
    lines = [f"  {s} -> figures/{TARGETS[s]['dirname']}/  ({HAND_ASSEMBLED[s]})"
             for s in sorted(blocked)]
    raise SystemExit(
        "refusing to install: the author assembles this figure by hand, so an install "
        "would replace their composite with the script's.\n"
        + "\n".join(lines)
        + "\n  The build in " + str(BUILD) + " is unaffected; open the panels from there.\n"
        "  To install the OTHER figures, name them: "
        + " ".join(f"--only {s}" for s in sorted(set(targets) - set(blocked))) + "\n"
        "  To install anyway, name the figure: "
        + " ".join(f"--force-over-hand-assembled {s}" for s in sorted(blocked))
        + "\n  To hand a figure back to the script, drop its entry from HAND_ASSEMBLED "
          "in install.py.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="write; otherwise report only")
    # One figure at a time is the normal case rather than the exception. The figures reach
    # the manuscript on their own schedules, and installing one whose scope is still open
    # puts a build in front of a co-author that is about to be superseded.
    ap.add_argument("--only", action="append", metavar="STEM",
                    help="install just this figure; repeatable. One of: "
                         + ", ".join(sorted(TARGETS)))
    ap.add_argument("--force-over-hand-assembled", action="append", default=[],
                    metavar="STEM", dest="forced",
                    help="install over a figure the author assembles by hand, naming it. "
                         "Currently hand-assembled: "
                         + (", ".join(sorted(HAND_ASSEMBLED)) or "none"))
    args = ap.parse_args()

    bad_force = [s for s in args.forced if s not in TARGETS]
    if bad_force:
        ap.error(f"unknown figure(s) {bad_force}; known: {sorted(TARGETS)}")

    targets = dict(TARGETS)
    if args.only:
        unknown = [s for s in args.only if s not in TARGETS]
        if unknown:
            ap.error(f"unknown figure(s) {unknown}; known: {sorted(TARGETS)}")
        targets = {k: v for k, v in TARGETS.items() if k in args.only}
        held = sorted(set(TARGETS) - set(targets))
        print(f"installing {', '.join(sorted(targets))}; holding {', '.join(held) or 'nothing'}")

    guard_hand_assembled(targets, set(args.forced))
    guard_provenance_roots()

    today = datetime.date.today().isoformat()
    sha = git_sha(HERE)
    act = "install" if args.apply else "would install"
    missing, planned = [], 0

    for stem, spec in targets.items():
        src = BUILD / f"{stem}.pdf"
        if not src.exists():
            missing.append(f"{stem}.pdf has not been built")
            continue

        figdir = FIGROOT / spec["dirname"]
        paneldir = figdir / "panels"
        print(f"\n{spec['dirname']}/")

        if args.apply:
            paneldir.mkdir(parents=True, exist_ok=True)

        # Archive whatever is already there under this name, rather than clobbering it.
        for ext in ("pdf", "png"):
            old = figdir / f"{spec['basename']}.{ext}"
            if old.exists():
                arch = figdir / "_archive"
                dest = arch / f"{spec['basename']}_superseded_{today}.{ext}"
                print(f"  archive  {old.name} -> _archive/{dest.name}")
                if args.apply:
                    arch.mkdir(exist_ok=True)
                    shutil.move(str(old), str(dest))

        for ext in ("pdf", "png"):
            s = BUILD / f"{stem}.{ext}"
            if not s.exists():
                continue
            d = figdir / f"{spec['basename']}.{ext}"
            print(f"  {act}  {d.relative_to(FIGROOT)}  ({s.stat().st_size // 1024} kB)")
            planned += 1
            if args.apply:
                shutil.copy2(s, d)

        for letter, pstem in sorted(spec["panels"].items()):
            for ext in EXTS:
                s = BUILD / f"{pstem}.{ext}"
                if not s.exists():
                    missing.append(f"{pstem}.{ext}")
                    continue
                d = paneldir / f"panel_{letter}.{ext}"
                print(f"  {act}  {d.relative_to(FIGROOT)}  ({s.stat().st_size // 1024} kB)")
                planned += 1
                if args.apply:
                    shutil.copy2(s, d)

        rp = figdir / "README.md"
        print(f"  {act}  {rp.relative_to(FIGROOT)}")
        if args.apply:
            rp.write_text(readme(spec, stem, sha, today))

    print("\n" + "-" * 70)
    if missing:
        print(f"{len(missing)} file(s) not found:")
        for m in missing:
            print(f"  - {m}")
    print(f"{planned} file(s) {'installed' if args.apply else 'would be installed'}")
    if not args.apply:
        print("re-run with --apply to write")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
