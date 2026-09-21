# -*- coding: utf-8 -*-
"""Generate synthetic reviewer CSVs in the spec-6c export shape, with known properties.

Deliberately plants each thing score_report.py claims to detect, so the mutation tests
below have something real to switch off.
"""
from __future__ import print_function
import csv, io, json, os, random, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
D = json.load(io.open(os.path.join(ROOT, "runs.json"), encoding="utf-8"))
RUNS = [r["id"] for r in D["runs"]]
ITEMS = [x["code"] for x in D["rubric"]]
PRE = {}
for r in D["runs"]:
    for code, e in (r.get("prescore") or {}).items():
        if e.get("value"):
            PRE[(r["id"], code)] = e["value"]

HEADER = ["slot", "name", "build", "run", "item", "score", "comment",
          "flag_false_premise", "quote", "first_touch", "last_touch", "secs_on_item"]


def rows_for(slot, name, seed, incomplete=(), disagree_on=(), mode="mark"):
    rnd = random.Random(seed)
    out = []
    # The provenance row the real export carries (eng-frontend, 156c791). It uses the
    # frozen columns: run=_META, item=PRESCORE_MODE, the value in `comment`, score empty.
    if mode:
        out.append([slot, name, "run3", "_META", "PRESCORE_MODE", "", mode,
                    "", "", "", "", ""])
    for r in RUNS:
        for it in ITEMS:
            if (r, it) in incomplete:
                sc = ""
            elif (r, it) in PRE:
                sc = PRE[(r, it)]                      # confirms the pre-fill
            elif it == "DEC-2":
                sc = "Y"                               # planted zero variance
            elif (r, it) in disagree_on:
                sc = "N" if seed % 2 else "Y"          # planted disagreement
            else:
                # NA-agent MUST be in here. Without it the --collapse flag has nothing to
                # collapse, so the test that "collapse changes the kappa" passes whether or
                # not the flag works -- a check that cannot fail.
                sc = rnd.choice(["Y", "Y", "N", "NA-item", "NA-agent", "ABSTAIN"])
            out.append([slot, name, "run3", r, it, sc,
                        "because" if sc == "N" else "", "", "", "", "", "3"])
        out.append([slot, name, "run3", r, "NOTE", "",
                    "looks off" if r in ("P4", "N1") else "", "", "", "", "", ""])
    return out


def write(path, rows):
    with io.open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(HEADER)
        w.writerows(rows)
    print("wrote %s (%d rows)" % (os.path.basename(path), len(rows)))


if __name__ == "__main__":
    # one reviewer, complete
    write(os.path.join(HERE, "R1.csv"), rows_for("R1", "Reviewer-A", 1))
    # one reviewer, two runs unfinished -> completeness must catch it
    inc = set((r, it) for r in ("Z3", "Z4") for it in ITEMS[:7])
    write(os.path.join(HERE, "R2_incomplete.csv"),
          rows_for("R2", "Reviewer-B", 2, incomplete=inc))
    # three reviewers who disagree on a known set of cells
    dis = set((r, "VER-1") for r in RUNS[:12]) | set((r, "BIO-6") for r in RUNS[:6])
    for i, (slot, nm) in enumerate([("R1", "Reviewer-A"), ("R2", "Reviewer-B"), ("R3", "Ana")]):
        write(os.path.join(HERE, "multi_%s.csv" % slot),
              rows_for(slot, nm, 10 + i, disagree_on=dis))
