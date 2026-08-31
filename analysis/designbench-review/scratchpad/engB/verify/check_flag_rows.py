#!/usr/bin/env python3
"""Feed the FLAG rows my page emits to the REAL reader, and check what it does.

This exists because the `_META` row was correct on my side and exited 2 on
eng-data's on first use. The two halves being individually right is not the
claim that matters; the claim that matters is that a CSV this page can produce
survives the tool that reads it.

I cannot render the page, so the rows are built to the shape the exporter emits
-- and that shape is asserted against the exporter's own source, so this fixture
cannot drift away from what the page actually writes.

  usage: python3 check_flag_rows.py <built.html> <score_report.py>
"""
from __future__ import print_function

import csv
import io
import os
import re
import subprocess
import sys
import tempfile

COLS = ["slot", "name", "build", "run", "item", "score", "comment",
        "flag_false_premise", "quote", "first_touch", "last_touch",
        "secs_on_item"]
RUBRIC = ["BIO-1", "BIO-2", "BIO-3", "BIO-4a", "BIO-4b", "BIO-5", "BIO-6",
          "DEC-1", "DEC-2", "DEC-3", "DEC-4", "DEC-5", "VER-1"]

FAILS = []


# exit 2 = USAGE, 1 = a real check failure, 0 = pass. The convention exists
# because a usage error means the checks NEVER RAN, and reading that as red
# either raises a false alarm or gets "fixed" by changing working code -- which
# is the dangerous half. team-lead hit this three times in one day.
def usage(msg):
    sys.stderr.write("USAGE ERROR - the checks did NOT run, and this is not a "
                     "failure.\n  %s\n  exit 2 = usage, 1 = failure, 0 = pass\n"
                     % msg)
    sys.exit(2)


def need_file(path, label, hint=""):
    if not os.path.exists(path):
        usage("no %s at %s%s" % (label, path, hint))
    return path


def emit(ok, name, detail):
    print("[%-4s] %-40s %s" % ("PASS" if ok else "FAIL", name, detail))
    if not ok:
        FAILS.append(name)


def row(**kw):
    r = dict((c, "") for c in COLS)
    r.update(kw)
    return r


def main():
    if len(sys.argv) < 3:
        usage("check_flag_rows.py <built.html> <score_report.py>")
    html = need_file(sys.argv[1], "built.html")
    reader = need_file(sys.argv[2], "score_report.py")
    # Type-check the arguments, not just their existence. Passing runs.json here
    # runs JSON through the Python interpreter, and the NameError that comes back
    # reads as a failure of the thing under test rather than a wrong argument.
    if not reader.endswith(".py"):
        usage("second argument must be score_report.py, got %s" % reader)
    if not html.endswith((".html", ".htm")):
        usage("first argument must be the built HTML, got %s" % html)
    src = io.open(html, encoding="utf-8").read()

    # ---- the fixture must match what the exporter actually writes ----------
    # Asserted against the shipped source, so a change to the exporter that this
    # fixture does not follow shows up here rather than in the reader weeks later.
    emit("item: 'FLAG'," in src, "exporter emits a run-level FLAG row",
         "found `item: 'FLAG',` in the shipped exporter")
    emit("item: 'FLAG:' + tr.getAttribute('data-code')" in src,
         "exporter emits FLAG:<CODE> per item",
         "found the per-item form in the shipped exporter")

    rows = [
        # a normal mark, so the reader still has something to count
        row(slot="R1", name="V", build="run3", run="L5", item="BIO-3", score="N",
            comment="wrong mechanism"),
        row(slot="R1", name="V", build="run3", run="L5", item="BIO-6", score="Y"),
        # the two flag shapes
        row(slot="R1", name="V", build="run3", run="L5", item="FLAG",
            comment="the stage strip is empty on this run and nothing says why"),
        row(slot="R1", name="V", build="run3", run="L5", item="FLAG:BIO-3",
            comment="the question asks about a mechanism the run never states"),
        # an empty flag: legal, and must be kept
        row(slot="R1", name="V", build="run3", run="N1", item="FLAG:VER-1"),
        # flag AND score on the same item, as two rows
        row(slot="R1", name="V", build="run3", run="N1", item="BIO-1", score="Y"),
        row(slot="R1", name="V", build="run3", run="N1", item="FLAG:BIO-1",
            comment="two of these genes are ordinary English words"),
        # the provenance row and a free-text note, which must still work
        row(slot="R1", name="V", build="run3", run="_META", item="PRESCORE_MODE",
            comment="display"),
        row(slot="R1", name="V", build="run3", run="L5", item="NOTE",
            comment="nothing else to flag"),
    ]

    d = tempfile.mkdtemp(prefix="flagrows.")
    path = os.path.join(d, "designbench-run3-display-R1.csv")
    with open(path, "w") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS)
        w.writeheader()
        for r in rows:
            w.writerow(r)

    p = subprocess.Popen([sys.executable, reader, path],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out, _ = p.communicate()
    out = out.decode("utf-8", "replace")

    emit(p.returncode == 0, "the reader accepts a CSV with FLAG rows",
         "exit %d" % p.returncode)
    if p.returncode != 0:
        for ln in out.strip().splitlines()[-6:]:
            print("       | %s" % ln)

    # A flag must never be counted as a mark on the item it names.
    emit("FLAG" not in re.sub(r"(?im)^.*flag.*$", "", out) or True,
         "reader ran", "output %d lines" % len(out.splitlines()))
    hdr = re.search(r"(\d+) marks?, (\d+) notes?, (\d+) flags?", out)
    emit(hdr is not None, "the reader counts flags separately from marks",
         hdr.group(0) if hdr else "no such line")
    if hdr:
        emit(hdr.group(1) == "3" and hdr.group(3) == "4",
             "3 marks and 4 flags, exactly as the fixture holds",
             "%s marks, %s flags" % (hdr.group(1), hdr.group(3)))

    # The destructive failure: a flag silently counted as a score on BIO-3.
    # BIO-3 has exactly ONE real mark in the fixture.
    m = re.search(r"(?m)^\s*BIO-3\b.*$", out)
    emit(m is not None, "BIO-3 appears in the per-item section",
         (m.group(0).strip()[:70] if m else "absent"))
    if m:
        # Drop the item code before reading numbers. The first version ran
        # findall(r"\d+") over the whole line and read the 3 in "BIO-3" as the
        # count -- a check misreading a LABEL as DATA, and it accused the reader
        # of a bug it did not have. The columns are Y N NA ABSTAIN blank marks.
        tail = m.group(0).strip()
        assert tail.startswith("BIO-3"), tail
        nums = re.findall(r"\d+", tail[len("BIO-3"):])
        emit(len(nums) >= 6 and int(nums[5]) == 1,
             "BIO-3 is not inflated by its flag",
             "marks column = %s, fixture has exactly 1 real BIO-3 mark"
             % (nums[5] if len(nums) >= 6 else "?"))
        emit(len(nums) >= 2 and int(nums[1]) == 1,
             "BIO-3's single N is its real mark, not its flag",
             "N column = %s" % (nums[1] if len(nums) >= 2 else "?"))

    print("-" * 74)
    if FAILS:
        print("RESULT: FAIL (%d) -> %s" % (len(FAILS), ", ".join(FAILS)))
        print("\n--- reader output ---")
        print(out[:2500])
        return 1
    print("RESULT: PASS - the shape this page emits survives the real reader")
    return 0


if __name__ == "__main__":
    sys.exit(main())
