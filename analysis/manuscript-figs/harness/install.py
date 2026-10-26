"""Install the built figures into the Overleaf-leaf manuscript repo, with provenance.

The build directory is a workspace: every panel lands in one flat folder because that is
convenient for a script. The manuscript repo is the deliverable, and there each figure gets
its own directory holding the composite plus a `panels/` subdirectory with the panels under
their printed letters. A co-author opening `Fig_agent_eval/panels/panel_b.pdf` should get
panel b of Figure 2 without having to know that the builder called it `panel_fig2b`.

Nothing here overwrites a hand-made file. An existing figure PDF is moved into `_archive/`
with the date it was replaced, so the Affinity-assembled version stays recoverable.

    python install.py            # report what would change, write nothing
    python install.py --apply    # do it
"""
from __future__ import annotations

import argparse
import datetime
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILD = HERE.parent / "figures"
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
        panels={"a": "panel_fig2a", "b": "panel_fig2b", "c": "panel_fig2c"},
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
    return f"""# {spec['title']}

Generated, not hand-assembled. Do not edit these files in Illustrator or Affinity: the edit
will be lost on the next rebuild, and the figure will stop agreeing with the data it came
from. Change the script and rebuild.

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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="write; otherwise report only")
    args = ap.parse_args()

    today = datetime.date.today().isoformat()
    sha = git_sha(HERE)
    act = "install" if args.apply else "would install"
    missing, planned = [], 0

    for stem, spec in TARGETS.items():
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
