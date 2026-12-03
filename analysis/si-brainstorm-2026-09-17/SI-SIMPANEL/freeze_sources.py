#!/usr/bin/env python3
"""Freeze the inputs of FigS_simulated_eval into ./data, stripped of free text.

Run once. build.py reads ./data only, so the figure rebuilds without the other worktrees.

What is dropped, and why:
  * human marks: the `comment`, `first_touch` and `last_touch` columns. The comments are
    free text written by named people; they are not needed and they must not travel.
  * simulated marks: the `reason` column (free text, 1.5 MB) and `self_confidence`.
  * rubric: only code, label and short name of the 15 items, read from runs-run4b.json.

Both panels' marks keep only the columns that the figure uses. The two stats.json files
are copied byte for byte, because build.py asserts against them.

The human marks come from the worktree that holds the frozen 2026-10-06 outputs. A second
copy, regenerated 2026-11-30 in another worktree, is compared by (reviewer, run, item, value)
and must agree on all 2,550 cells; the script stops if it does not.
"""
import csv
import hashlib
import json
import shutil
import sys
from pathlib import Path

REPOS = Path("/hpc/projects/data.science/yangjoon.kim/github_repos")
HUMAN_DIR = REPOS / "agenticCRE-expert-eval/analysis/expert-reviewer-panel/outputs"
HUMAN_REGEN = REPOS / "agenticCRE-reviewer-key/analysis/expert-reviewer-panel/outputs/marks_long.csv"
SIM_DIR = REPOS / "agenticCRE/analysis/simulated-reviewer-panel/findings/v2"
RUNS4B = REPOS / "agenticCRE-cre-designbench/analysis/designbench-review/runs-run4b.json"
HERE = Path(__file__).resolve().parent
DATA = HERE / "data"

HUMAN_COLS = ["reviewer", "run", "item", "value"]
SIM_COLS = ["persona", "band", "model", "run", "item", "value", "scored", "contaminated"]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def read(p):
    with open(p, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def write(p, rows, cols):
    with open(p, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({c: r[c] for c in cols})


def main():
    DATA.mkdir(exist_ok=True)
    human = read(HUMAN_DIR / "marks_long.csv")
    regen = read(HUMAN_REGEN)
    key = lambda r: (r["reviewer"], r["run"], r["item"])
    hv = {key(r): r["value"] for r in human}
    rv = {key(r): r["value"] for r in regen}
    if hv != rv:
        sys.exit("the two human marks tables disagree on at least one (reviewer, run, item) value")
    if len(hv) != 2550:
        sys.exit(f"expected 2550 human cells, found {len(hv)}")
    if {r["reviewer"] for r in human} != {"E1", "E2", "E3", "E4", "E5"}:
        sys.exit("reviewer column holds something other than the pseudonyms E1 to E5")

    sim = read(SIM_DIR / "marks_long.csv")
    if len(sim) != 5100:
        sys.exit(f"expected 5100 simulated cells, found {len(sim)}")

    write(DATA / "human_marks.csv", human, HUMAN_COLS)
    write(DATA / "sim_marks.csv", sim, SIM_COLS)
    shutil.copyfile(HUMAN_DIR / "stats.json", DATA / "human_stats.json")
    shutil.copyfile(SIM_DIR / "stats.json", DATA / "sim_stats.json")

    rubric = [{k: r[k] for k in ("code", "label", "short")} for r in json.load(open(RUNS4B))["rubric"]]
    if [r["code"] for r in rubric] != ["BIO-1", "BIO-2", "BIO-3", "BIO-4", "BIO-5", "BIO-6", "BIO-7", "DEC-1", "DEC-2",
                                       "DEC-3", "DEC-4", "DEC-5", "DEC-6", "DEC-7", "VER-1"]:
        sys.exit("run4b rubric codes are not the 15 expected items")
    (DATA / "rubric.json").write_text(json.dumps(rubric, indent=1) + "\n")

    manifest = {
        "human_marks.csv": {"from": str(HUMAN_DIR / "marks_long.csv"), "source_sha256": sha(HUMAN_DIR / "marks_long.csv"),
                            "rows": len(human), "columns_kept": HUMAN_COLS,
                            "agrees_on_all_values_with": str(HUMAN_REGEN)},
        "sim_marks.csv": {"from": str(SIM_DIR / "marks_long.csv"), "source_sha256": sha(SIM_DIR / "marks_long.csv"),
                          "rows": len(sim), "columns_kept": SIM_COLS},
        "human_stats.json": {"from": str(HUMAN_DIR / "stats.json"), "source_sha256": sha(HUMAN_DIR / "stats.json")},
        "sim_stats.json": {"from": str(SIM_DIR / "stats.json"), "source_sha256": sha(SIM_DIR / "stats.json")},
        "rubric.json": {"from": str(RUNS4B), "source_sha256": sha(RUNS4B), "keys_kept": ["code", "label", "short"]},
    }
    for name in manifest:
        manifest[name]["frozen_sha256"] = sha(DATA / name)
    (HERE / "sources_manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    print("froze", ", ".join(manifest))


if __name__ == "__main__":
    main()
