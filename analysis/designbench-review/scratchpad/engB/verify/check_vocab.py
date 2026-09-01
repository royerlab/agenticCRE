#!/usr/bin/env python3
"""check_vocab.py <built.html>

The rail now offers three options per row and NA expands to two. That click path is
new; the wire values are not. This checks the one thing that would be invisible
downstream if it broke: a bare `NA` reaching the CSV. `SCORE_VOCAB` accepts `NA`,
so nothing in the reader would reject it, and the anchored/unanchored agreement
split would silently mix two different judgements into one bucket.

The guarantee is structural, not behavioural: the NA control carries no `data-set`,
so it has nothing to write. This asserts that, and asserts the total vocabulary.

exit 2 = usage, 1 = failure, 0 = pass
"""
import io
import re
import sys

WIRE = ["Y", "N", "NA-item", "NA-agent", "ABSTAIN"]
FAILED = []


def emit(ok, label, detail):
    if not ok:
        FAILED.append(label)
    print("[%s] %-54s %s" % ("PASS" if ok else "FAIL", label, detail))


def main(argv):
    if len(argv) != 2:
        sys.stderr.write("usage: check_vocab.py <built.html>\n"
                         "  exit 2 = usage, 1 = failure, 0 = pass\n")
        return 2
    try:
        src = io.open(argv[1], encoding="utf-8").read()
    except (IOError, OSError) as e:
        sys.stderr.write("cannot read %s: %s\n" % (argv[1], e))
        return 2

    vals = sorted(set(re.findall(r"data-set=\"([^\"]*)\"", src)))
    emit(vals == sorted(WIRE), "the button vocabulary is exactly the five wire values",
         ", ".join(vals) if vals else "none found")
    bare = [v for v in vals if v.upper() == "NA"]
    emit(not bare, "no control offers a bare NA",
         "SCORE_VOCAB accepts 'NA', so nothing downstream would have caught it")

    # The structural part: the NA control is a disclosure, not a value.
    na = re.search(r"<button[^>]*data-na=\"1\"[^>]*>", src)
    emit(bool(na), "the NA control exists", "found" if na else "absent")
    if na:
        emit("data-set" not in na.group(0),
             "and it carries no value to write",
             "it is a disclosure toggle; it cannot reach the wire")
        emit("aria-expanded" in na.group(0),
             "and announces itself as a disclosure",
             "aria-expanded, so it does not read as a third verdict")

    # The two real values must be the ONLY things the expansion offers.
    # Was `sorted(exp) == ["NA-agent","NA-item"]`, which assumed ONE emitter -- a
    # single JS template. The rows are server-rendered now, so there are 13 of each
    # and the old form failed on markup that was entirely correct. The property is
    # that the expansion offers ONLY those two values, on EVERY row.
    exp = re.findall(r"<button[^>]*class=\"rq-s [^\"]*\"[^>]*data-set=\"([^\"]*)\"", src)
    rows = len(re.findall(r'<li class="ri" data-railitem=', src))
    emit(sorted(set(exp)) == ["NA-agent", "NA-item"],
         "the expansion offers only the two real NA values",
         ", ".join(sorted(set(exp))) or "none found")
    emit(rows > 0 and exp.count("NA-item") == rows and exp.count("NA-agent") == rows,
         "and offers both on every rubric row",
         "%d rows, %d NA-item, %d NA-agent"
         % (rows, exp.count("NA-item"), exp.count("NA-agent")))

    # Constraint 4, in the source: clicking NA must store nothing.
    h = re.search(r"var nb = t\.closest && t\.closest\('\[data-na\]'\);(.*?)\n      return;",
                  src, re.S)
    emit(bool(h), "the NA handler is findable", "found" if h else "absent")
    if h:
        emit("setMark" not in h.group(1),
             "the NA handler never calls setMark",
             "click NA, navigate away, and the item stays unanswered")

    # Every row must reach the active reviewer's column only.
    emit("data-local-reviewer" in src,
         "marks are still gated on the active reviewer", "per-slot")

    # The keyboard path must still cover all five, since the rail shows three.
    k = re.search(r"var KEYNUM = \[([^\]]*)\]", src)
    emit(bool(k) and sorted(re.findall(r"'([^']*)'", k.group(1))) == sorted(WIRE),
         "the 1-5 keys still reach all five values",
         "the rail shows three; abstain and the two NAs stay reachable")

    # ---- the deleted renderer must STAY deleted ---------------------------
    # Python emits all 468 answer rows. The JS chain that used to build them was
    # unreachable and is now GONE -- 1,220 lines. This asserted "uncalled" while
    # the code still existed; now that it does not, it asserts ABSENT, which is
    # the stronger claim and the one that actually holds.
    #
    # It matters because re-introducing any of them would double every row in the
    # browser and the markup gate cannot see that: it counts the served HTML, not
    # what script appends afterwards.
    GONE = ("renderPane", "renderScoring", "renderDecisions", "renderVerdict",
            "fillPrescoreNotes", "stageStrip", "markerBlock", "renderPlan",
            "renderTimeline", "termBlock", "uiValue")
    back = [fn for fn in GONE if re.search(r"function\s+" + fn + r"\s*\(", src)]
    emit(not back,
         "the deleted renderer is still absent",
         "gone: %d of %d%s" % (len(GONE) - len(back), len(GONE),
                               (" - RETURNED: " + ", ".join(back)) if back else ""))
    # And nothing may CALL them either, which catches a re-add under a new name
    # that keeps the old call sites.
    called = [fn for fn in GONE
              if re.search(r"[^A-Za-z0-9_.]" + fn + r"\s*\(", src)]
    emit(not called, "and nothing calls them",
         "call sites: %s" % (", ".join(called) if called else "none"))
    # A third assertion stood here -- `"window.DBUI_VALUE" not in src` -- and it
    # was worthless. Its only remaining match was the COMMENT in the generator
    # explaining that the export had been removed, so the check went red on
    # correct code and could only be satisfied by editing prose about itself.
    # Pinning a token rather than a property, and the same shape as a probe that
    # counts its own source.
    #
    # Deleted rather than repaired: the property is already covered. `uiValue` is
    # in the GONE list above, so the function cannot come back unnoticed, and an
    # export of a function that does not exist is a ReferenceError at load, which
    # the try/catch around build() now surfaces in the page title.

    print("-" * 78)
    if FAILED:
        print("RESULT: FAIL - %d check(s): %s" % (len(FAILED), ", ".join(FAILED)))
        return 1
    print("RESULT: PASS - three options on screen, five values on the wire, and a")
    print("        bare NA is structurally unable to reach the CSV")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
