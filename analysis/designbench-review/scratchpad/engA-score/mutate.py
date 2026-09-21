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


def load(strip_meta=True):
    """Load the fixture. The generator now stamps a _META row, so a test that plants its
    own must remove that one first -- otherwise it is testing two rows, not the one it
    thinks, and three of these cases passed for the wrong reason before this was added."""
    with io.open(SRC, "r", encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh))
    if strip_meta:
        hdr = rows[0]
        ri = hdr.index("run") if "run" in hdr else 3
        rows = [rows[0]] + [r for r in rows[1:] if len(r) <= ri or r[ri] != "_META"]
    return rows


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

# ---- the _META provenance row (eng-frontend 156c791) ----------------------------
# The break that started this: a row using the frozen columns, on a reserved pseudo-run.
def meta_row(mode):
    return ["R9", "Test", "run3", "_META", "PRESCORE_MODE", "", mode, "", "", "", "", ""]


def write_rows(path, rows):
    with io.open(path, "w", encoding="utf-8", newline="") as fh:
        csv.writer(fh).writerows(rows)


A = os.path.join(HERE, "_mode_a.csv")
B = os.path.join(HERE, "_mode_b.csv")

# 12. a _META row is read, reported, and never becomes a 37th run
rows = load()
rows.insert(1, meta_row("mark"))
save(rows)
out, rc = run(TMP)
hit = ("prescore: mark" in out and rc == 0
       and "_META" not in out.split("3. PER-RUN SUMMARY")[1].split("4. PRE-FILLED")[0])
print("  %-38s rc=%d found=%-5s %s" % ("_META read, not a run", rc, hit,
                                       "PASS" if hit else "** FAILED **"))
results.append(hit)

# 13. absent _META -> "mode not recorded", nothing assumed
save(load())
out, rc = run(TMP)
hit = "mode not recorded" in out and "carry no _META row" in out and rc == 0
print("  %-38s rc=%d found=%-5s %s" % ("absent _META says 'not recorded'", rc, hit,
                                       "PASS" if hit else "** FAILED **"))
results.append(hit)

# 14. two files, modes AGREE -> agreement proceeds
for p, slot in ((A, "R8"), (B, "R9")):
    r = load()
    for row in r[1:]:
        row[col("slot")] = slot
    r.insert(1, [slot, "T", "run3", "_META", "PRESCORE_MODE", "", "mark",
                 "", "", "", "", ""])
    write_rows(p, r)
out, rc = run(A, B)
hit = "PRESCORE MODE CONFLICT" not in out and "cells have 2+ judgements" in out
print("  %-38s rc=%d found=%-5s %s" % ("modes agree -> agreement runs", rc, hit,
                                       "PASS" if hit else "** FAILED **"))
results.append(hit)

# 15. two files, modes DISAGREE -> loud, and agreement refused
r = load()
for row in r[1:]:
    row[col("slot")] = "R9"
r.insert(1, [ "R9", "T", "run3", "_META", "PRESCORE_MODE", "", "display",
              "", "", "", "", ""])
write_rows(B, r)
out, rc = run(A, B)
hit = "PRESCORE MODE CONFLICT" in out and "REFUSED" in out and "cells have 2+ judgements" not in out
print("  %-38s rc=%d found=%-5s %s" % ("modes disagree -> refused", rc, hit,
                                       "PASS" if hit else "** FAILED **"))
results.append(hit)

# 16. the strict unknown-item check still fires for a non-_META item
rows = load()
rows.insert(1, meta_row("mark"))
for row in rows[1:]:
    if len(row) > col("item") and row[col("run")] == "T1" and row[col("item")] == "BIO-1":
        row[col("item")] = "BIO-9"
save(rows)
out, rc = run(TMP)
hit = rc == 2 and "not in the rubric: BIO-9" in out
print("  %-38s rc=%d found=%-5s %s" % ("unknown non-_META item still rc=2", rc, hit,
                                       "PASS" if hit else "** FAILED **"))
results.append(hit)

# 17. display mode must NOT discard the pre-filled cells -- they are the reviewer's own
#     work. (Whether they are POOLED into the headline is case 18: they must not be.)
rows = load()
rows.insert(1, meta_row("display"))
save(rows)
out, rc = run(TMP)
hit = ("none is discarded" in out and "EXCLUDED, not empty" not in out
       and "reported APART from the headline" in out)
print("  %-38s rc=%d found=%-5s %s" % ("display keeps pre-filled cells", rc, hit,
                                       "PASS" if hit else "** FAILED **"))
results.append(hit)

# ---- the anchored/unanchored split (team-lead ruling) ---------------------------
def pair(mode, slot_a="R8", slot_b="R9", drop_item=None):
    """Two files in the same mode, optionally with one item removed entirely."""
    out = []
    for p, slot in ((A, slot_a), (B, slot_b)):
        r = load()
        body = [row for row in r[1:]
                if not (drop_item and len(row) > col("item")
                        and row[col("item")] == drop_item)]
        for row in body:
            row[col("slot")] = slot
        write_rows(p, [r[0], [slot, "T", "run3", "_META", "PRESCORE_MODE", "", mode,
                              "", "", "", "", ""]] + body)
        out.append(p)
    return out


def headline_kappas(out):
    """Kappas from the HEADLINE bucket only."""
    seg = out.split("HEADLINE")[1].split("ANCHORED")[0]
    return dict(re.findall(r"(\S+)\s+kappa\s+(-?\d+\.\d+)", seg))


import re
# 18. display mode -> TWO figures, the anchored one named as anchored
out, rc = run(*pair("display"))
hit = ("HEADLINE - unanchored items" in out and "ANCHORED cells" in out
       and "never pooled into the headline" in out and rc == 0)
print("  %-38s rc=%d found=%-5s %s" % ("display -> two buckets, named", rc, hit,
                                       "PASS" if hit else "** FAILED **"))
results.append(hit)

# 19. mark mode -> anchored bucket is EXCLUDED, not an empty zero
out, rc = run(*pair("mark"))
hit = ("EXCLUDED, not empty" in out and "exported" in out
       and "ANCHORED cells" in out and rc == 0)
print("  %-38s rc=%d found=%-5s %s" % ("mark -> anchored excluded not empty", rc, hit,
                                       "PASS" if hit else "** FAILED **"))
results.append(hit)

# 20. THE load-bearing one: the headline must not move when an anchored item is
#     added or removed. If it does, the buckets are not a real partition.
base, _ = run(*pair("display"))
gone, _ = run(*pair("display", drop_item="DEC-2"))
kb, kg = headline_kappas(base), headline_kappas(gone)
shared = set(kb) & set(kg)
hit = bool(shared) and all(kb[k] == kg[k] for k in shared) and "DEC-2" not in kg
print("  %-38s rc=0 found=%-5s %s" % ("headline unmoved by anchored item", hit,
                                      "PASS" if hit else "** FAILED **"))
if not hit:
    print("     with DEC-2: %s" % sorted(kb.items())[:4])
    print("     without   : %s" % sorted(kg.items())[:4])
results.append(hit)

def anchored_count(out):
    m = re.search(r"ANCHORED cells - (\d+) cells", out)
    return int(m.group(1)) if m else 0


# 21. THE INVARIANT eng-frontend's finding is about: the anchor is a property of the
#     CORPUS, so the same marks exported in either mode must report the SAME anchored
#     count. If this ever differs, the bucket is being keyed on the export instead.
d_out, _ = run(*pair("display"))
m_out, _ = run(*pair("mark"))
dc, mc = anchored_count(d_out), anchored_count(m_out)
hit = dc == mc and dc > 0
print("  %-38s rc=0 found=%-5s %s  (display %d, mark %d)"
      % ("same anchored count in both modes", hit, "PASS" if hit else "** FAILED **",
         dc, mc))
results.append(hit)

# 22. and the bucket must be NON-EMPTY -- 20/20 could pass against an empty one, which is
#     how the display-mode hole survived a green suite.
hit = dc == 45 and "no cells in this bucket" not in d_out
print("  %-38s rc=0 found=%-5s %s" % ("anchored bucket is non-empty (45)", hit,
                                      "PASS" if hit else "** FAILED **"))
results.append(hit)

# 23. without --meta the split is REFUSED, not silently empty
files = pair("display")
p = subprocess.Popen([sys.executable, TOOL] + files,
                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
nm = p.communicate()[0].decode("utf-8")
hit = ("SPLIT REFUSED" in nm and "NO --meta" in nm and "kappa " not in nm)
print("  %-38s rc=%d found=%-5s %s" % ("no --meta refuses the split", p.returncode, hit,
                                       "PASS" if hit else "** FAILED **"))
results.append(hit)

# ---- the FLAG instrument-feedback channel (shape agreed with eng-frontend) -------
def flag_row(run, item, text):
    return ["R1", "Reviewer-A", "run3", run, item, "", text, "", "", "", "", ""]


# 24. a flag row is read, reported, and is not a mark
rows = load()
rows.insert(1, flag_row("P4", "FLAG:BIO-3", "the impossibility boundary is unclear here"))
save(rows)
out, rc = run(TMP)
hit = (rc == 0 and "1 flag(s) filed" in out
       and "the impossibility boundary is unclear here" in out
       and "468 of 468 marks present" in out)      # completeness unchanged
print("  %-38s rc=%d found=%-5s %s" % ("flag read, not counted as a mark", rc, hit,
                                       "PASS" if hit else "** FAILED **"))
results.append(hit)

# 25. a flag with no text is legal and reported as such
rows = load()
rows.insert(1, flag_row("N1", "FLAG", ""))
save(rows)
out, rc = run(TMP)
hit = rc == 0 and "(filed, no text)" in out and "1 with no text" in out
print("  %-38s rc=%d found=%-5s %s" % ("empty flag legal, said so", rc, hit,
                                       "PASS" if hit else "** FAILED **"))
results.append(hit)

# 26. a flag on an item that is ALSO scored: both survive, distinguishable
rows = load()
rows.insert(1, flag_row("C1", "FLAG:BIO-1", "gene list is ambiguous"))
save(rows)
out, rc = run(TMP)
seg = out.split("2. PER-ITEM DISTRIBUTION")[1].split("3. PER-RUN")[0]
bio1 = [l for l in seg.splitlines() if l.strip().startswith("BIO-1")][0]
hit = (rc == 0 and " 36 " in bio1 and "gene list is ambiguous" in out)
print("  %-38s rc=%d found=%-5s %s  (BIO-1 still 36 marks)"
      % ("flag + score on one item coexist", rc, hit, "PASS" if hit else "** FAILED **"))
results.append(hit)

# 27. a flag on an item NOT scored -> completeness still counts it unanswered
rows = load()
for r in rows[1:]:
    if len(r) > col("item") and r[col("run")] == "Z3" and r[col("item")] == "VER-1":
        r[col("score")] = ""
rows.insert(1, flag_row("Z3", "FLAG:VER-1", "cannot answer this from the evidence shown"))
save(rows)
out, rc = run(TMP)
hit = rc == 0 and "467 of 468" in out and "Z3    12/13" in out and \
      "cannot answer this from the evidence shown" in out
print("  %-38s rc=%d found=%-5s %s" % ("flag without score stays unanswered", rc, hit,
                                       "PASS" if hit else "** FAILED **"))
results.append(hit)

# 28. flags alongside _META and NOTE rows
rows = load()
rows.insert(1, meta_row("mark"))
rows.insert(2, flag_row("F1", "FLAG:DEC-3", "evidence line contradicts the item"))
save(rows)
out, rc = run(TMP)
hit = (rc == 0 and "prescore: mark" in out and "1 flag(s) filed" in out
       and "Note rows with text" in out)
print("  %-38s rc=%d found=%-5s %s" % ("flag + _META + NOTE together", rc, hit,
                                       "PASS" if hit else "** FAILED **"))
results.append(hit)

# 29. THE ONE THAT MATTERS: an unknown item that is neither FLAG nor _META still exits 2,
#     AND a malformed flag code fails the rubric gate rather than being swallowed.
for label, bad_item, expect in (("unknown item still rc=2", "BIO-9", "not in the rubric: BIO-9"),
                                ("malformed FLAG:BIO-99 rejected", "FLAG:BIO-99",
                                 "not in the rubric: FLAG:BIO-99")):
    rows = load()
    rows.insert(1, flag_row("T1", bad_item, "x"))
    save(rows)
    out, rc = run(TMP)
    hit = rc == 2 and expect in out
    print("  %-38s rc=%d found=%-5s %s" % (label, rc, hit, "PASS" if hit else "** FAILED **"))
    results.append(hit)

# 30. exact membership, not prefix: a bare "FLAGGED" item is NOT a flag
rows = load()
rows.insert(1, flag_row("T1", "FLAGGED", "x"))
save(rows)
out, rc = run(TMP)
hit = rc == 2 and "not in the rubric: FLAGGED" in out
print("  %-38s rc=%d found=%-5s %s" % ("prefix lookalike is not a flag", rc, hit,
                                       "PASS" if hit else "** FAILED **"))
results.append(hit)

# 31. team-lead's dedup case: TWO flags on ONE item in ONE run must BOTH survive.
#     completeness does seen[(run, item)] = score, last-wins. Flags exit at the `continue`
#     in read_file before marks.append, so they never reach it -- but "never reaches it"
#     is exactly the kind of structural claim that is worth an assertion rather than a
#     reading of the control flow.
rows = load()
rows.insert(1, flag_row("N1", "FLAG:BIO-3", "first problem: boundary is unclear"))
rows.insert(2, flag_row("N1", "FLAG:BIO-3", "second problem: evidence does not support it"))
save(rows)
out, rc = run(TMP)
hit = (rc == 0 and "2 flag(s) filed" in out
       and "first problem: boundary is unclear" in out
       and "second problem: evidence does not support it" in out
       and "BIO-3        2 flag(s)" in out)
print("  %-38s rc=%d found=%-5s %s" % ("two flags on one item both survive", rc, hit,
                                       "PASS" if hit else "** FAILED **"))
if not hit:
    print("     flags section:")
    print("     " + "\n     ".join(out.split("INSTRUMENT FEEDBACK")[1].splitlines()[:10]))
results.append(hit)

# 32. and the same run's marks are untouched by those two flags
hit = "468 of 468 marks present" in out
print("  %-38s rc=%d found=%-5s %s" % ("  ...and completeness unaffected", rc, hit,
                                       "PASS" if hit else "** FAILED **"))
results.append(hit)

for p in (A, B):
    if os.path.exists(p):
        os.remove(p)
if os.path.exists(TMP):
    os.remove(TMP)
print("")
print("  %d / %d checks proven to fire" % (sum(1 for x in results if x), len(results)))
sys.exit(0 if all(results) else 1)
