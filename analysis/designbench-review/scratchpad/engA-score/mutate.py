# -*- coding: utf-8 -*-
"""Mutate the synthetic CSVs and prove each check fires. Evidence for the report.

A check that has never been watched go red is not evidence. Each case below breaks exactly
one thing and asserts the report SAYS SO -- rc alone is not enough, because a crash and a
finding are both non-zero.
"""
from __future__ import print_function
import csv, io, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
TOOL = os.path.join(ROOT, "score_report.py")
META = os.path.join(ROOT, "runs.json")
SRC = os.path.join(HERE, "R1.csv")
TMP = os.path.join(HERE, "_mutated.csv")


def load():
    with io.open(SRC, "r", encoding="utf-8", newline="") as fh:
        return list(csv.reader(fh))


def save(rows):
    with io.open(TMP, "w", encoding="utf-8", newline="") as fh:
        csv.writer(fh).writerows(rows)


def run(*files):
    p = subprocess.Popen([sys.executable, TOOL, "--meta", META] + list(files),
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return p.communicate()[0].decode("utf-8"), p.returncode


def case(name, mutate, expect, want_rc=None, files=None):
    rows = load()
    mutate(rows)
    save(rows)
    out, rc = run(*(files or [TMP]))
    hit = expect in out
    rc_ok = True if want_rc is None else rc == want_rc
    ok = hit and rc_ok
    print("  %-38s rc=%d found=%-5s %s" % (name, rc, hit, "PASS" if ok else "** FAILED **"))
    if not ok:
        print("     expected to see: %r" % expect)
        print("     tail: %s" % " | ".join(out.strip().splitlines()[-3:]))
    return ok


H = load()[0]
IDX = dict((h, i) for i, h in enumerate(H))


def col(name):
    return IDX[name]


results = []

# 1. a whole run missing from the file
def drop_run(rows):
    keep = [r for r in rows if not (len(r) > col("run") and r[col("run")] == "P4")]
    rows[:] = keep
results.append(case("missing run P4 is named", drop_run,
                    "runs in the rubric but absent from this file: P4"))

# 2. a blank item on one run
def blank_item(rows):
    for r in rows[1:]:
        if r[col("run")] == "C1" and r[col("item")] == "BIO-6":
            r[col("score")] = ""
results.append(case("blank mark makes the run unfinished", blank_item, "C1    12/13"))

# 3. an illegal score value must be a NAMED error, not a silent skip
def illegal(rows):
    for r in rows[1:]:
        if r[col("run")] == "L3" and r[col("item")] == "BIO-2":
            r[col("score")] = "Maybe"
results.append(case("illegal score errors with the row", illegal,
                    "is not one of Y/N/NA/NA-item/NA-agent/ABSTAIN (run L3, item BIO-2)",
                    want_rc=2))

# 4. zero variance on an item that is NOT pre-filled
def flatten(rows):
    for r in rows[1:]:
        if r[col("item")] == "VER-1":
            r[col("score")] = "N"
results.append(case("zero variance on VER-1 is refused", flatten,
                    "ZERO VARIANCE - every mark is N"))

# 5. an item the rubric does not contain
def bogus_item(rows):
    for r in rows[1:]:
        if r[col("run")] == "T1" and r[col("item")] == "BIO-1":
            r[col("item")] = "BIO-9"
results.append(case("unknown rubric item errors", bogus_item,
                    "items present in the CSV but not in the rubric: BIO-9", want_rc=2))

# 6. a missing score COLUMN, not a missing value
def drop_col(rows):
    i = col("score")
    for r in rows:
        del r[i]
results.append(case("missing score column errors", drop_col,
                    "no column for 'score'", want_rc=2))

# 7. a reviewer overriding a pre-filled value must be surfaced, not absorbed
def override(rows):
    for r in rows[1:]:
        if r[col("run")] == "F1" and r[col("item")] == "DEC-3":
            r[col("score")] = "N"
results.append(case("pre-fill override is surfaced", override,
                    "pre-filled NA-agent -> marked N"))

# 8. two reviewers disagreeing -> counted and ranked
save(load())
out, rc = run(os.path.join(HERE, "multi_R1.csv"), os.path.join(HERE, "multi_R2.csv"))
hit = "cells have 2+ judgements" in out and "of them disagree" in out
print("  %-38s rc=%d found=%-5s %s" % ("two reviewers: disagreements ranked", rc, hit,
                                       "PASS" if hit else "** FAILED **"))
results.append(hit)

# 9. one reviewer -> refuses agreement rather than inventing it
out, rc = run(SRC)
hit = "Agreement needs at least two" in out and "kappa" not in out.split("5. AGREEMENT")[1]
print("  %-38s rc=%d found=%-5s %s" % ("one reviewer: no kappa printed", rc, hit,
                                       "PASS" if hit else "** FAILED **"))
results.append(hit)

# 10. NOTE rows must not count as blanks
out, rc = run(SRC)
hit = "468 of 468 marks present (100%)" in out
print("  %-38s rc=%d found=%-5s %s" % ("NOTE rows excluded from completeness", rc, hit,
                                       "PASS" if hit else "** FAILED **"))
results.append(hit)

# 11. the template shape (task/rubric_item) is accepted with no flag change
tmpl = os.path.join(ROOT, "scores_template.csv")
out, rc = run(tmpl)
hit = rc == 0 and "0 of 468 marks present" in out
print("  %-38s rc=%d found=%-5s %s" % ("template shape accepted (all blank)", rc, hit,
                                       "PASS" if hit else "** FAILED **"))
results.append(hit)

if os.path.exists(TMP):
    os.remove(TMP)
print("")
print("  %d / %d checks proven to fire" % (sum(1 for x in results if x), len(results)))
sys.exit(0 if all(results) else 1)
