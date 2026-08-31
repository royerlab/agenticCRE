#!/usr/bin/env python3
"""Regenerate every negative control FROM THE CURRENT BUILD, and say so.

Why this exists. The controls used to be stored copies, mutated once and kept. By
the time I looked, they were eight builds old and their md5 no longer matched the
page under test -- so re-running them would have exercised code that had since
changed and reported a confident PASS about a build they had never seen. UX hit the
same shape from the other direction: it debugged a fixed page for two cycles
because its probe was a snapshot taken before the fix. The instrument was stale,
not the page.

So the controls are derived, never stored: this script reads the live build, prints
the md5 it derived from, and writes each mutation next to it. Run it immediately
before running the controls. Every mutation asserts its anchor and dies loudly if
the anchor has moved -- a control whose mutation silently failed to apply is a
control that tests nothing while looking green.

usage: make_nc.py <page.html> [outdir]
"""
from __future__ import print_function

import hashlib
import io
import os
import sys

# (name, anchor, replacement, which check should go red)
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


MUTATIONS = [
    ("nc1_json",
     "'Content-Type': 'text/plain;charset=utf-8'",
     "'Content-Type': 'application/json'",
     "check_scoring submit_hdr / sub_ok"),
    ("nc2_h6",
     "var NEEDS_COMMENT = { 'N': 1, 'NA-item': 1, 'NA-agent': 1 };",
     "var NEEDS_COMMENT = {};",
     "check_scoring h6"),
    ("nc3_blind",
     "'\"]{display:table-cell}\\n' +",
     "'\"], td.sc{display:table-cell}\\n' +",
     "check_scoring lock (7 visible columns)"),
    ("nc4_lock",
     "        b.disabled = true;",
     "        b.disabled = false;",
     "check_scoring lock (no pickers disabled)"),
    # The anchor this control used moved when fillIO gained its `field` argument,
    # and the STORED copy went on "passing" while mutating a line that no longer
    # existed. It had been void for eight builds. That is the whole argument for
    # deriving controls and asserting their anchors.
    ("nc5_rawio",
     "    code.textContent = s;",
     "    code.innerHTML = s;",
     "check_scoring addrun (raw I/O parsed as HTML)"),
    ("nc6_panecss",
     "st.textContent = css + slot;",
     "st.textContent = slot;",
     "check_deeplink (no pane lays out)"),
    ("nc7_fonts",
     'media="print" onload="this.media=',
     'media="all" data-x="this.media=',
     "check_static (brief fact 7)"),
    # Round-2 additions: the two shapes that fabricate evidence.
    ("nc8_nodelim",
     "var out = [], re = /(-?\\d+(?:\\.\\d+)?(?:[eE][-+]?\\d+)?)\\s*(?=,|\\])/g, x;",
     "var out = [], re = /(-?\\d+(?:\\.\\d+)?(?:[eE][-+]?\\d+)?)/g, x;",
     "check_scoring markers (a partial number printed as a value)"),
    ("nc9_nosemi",
     "      .split(';')[0]\n",
     "",
     "check_scoring markers (a fabricated 'not queried' on L3)"),
]


def main():
    if len(sys.argv) < 2:
        usage("make_nc.py <page.html> [outdir]")
    page = os.path.abspath(sys.argv[1])
    need_file(page, "page.html")
    out = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 \
        else os.path.join(os.path.dirname(page), "nc")
    src = io.open(page, encoding="utf-8").read()
    md5 = hashlib.md5(src.encode("utf-8")).hexdigest()
    if not os.path.isdir(out):
        os.makedirs(out)

    print("=== make_nc.py ===")
    print("derived from : %s" % page)
    print("md5          : %s" % md5)
    print("into         : %s" % out)
    print("-" * 74)

    bad = 0
    for name, anchor, repl, expect in MUTATIONS:
        n = src.count(anchor)
        if n < 1:
            print("[MISS] %-12s anchor not found -- this control would test "
                  "NOTHING. Expected to break: %s" % (name, expect))
            bad += 1
            continue
        dest = os.path.join(out, name + ".html")
        io.open(dest, "w", encoding="utf-8").write(src.replace(anchor, repl, 1))
        print("[ ok ] %-12s anchor x%-3d -> %s" % (name, n, expect))

    stamp = os.path.join(out, "DERIVED_FROM.txt")
    io.open(stamp, "w", encoding="utf-8").write(
        u"%s\n%s\n" % (md5, page))
    print("-" * 74)
    if bad:
        print("RESULT: FAIL - %d anchor(s) moved; those controls are void" % bad)
        return 1
    print("RESULT: PASS - %d controls derived from %s" % (len(MUTATIONS), md5[:8]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
