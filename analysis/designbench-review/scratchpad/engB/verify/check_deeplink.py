#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_deeplink.py <page.html> [--tasks P4,N1,Z4] [--viewport 1440x900]

Verifies that ?task=P4 shows pane P4 and ONLY pane P4.

Why this matters (brief fact 7): with an un-deferred Google Fonts <link> the page
sat inert for 25.4 s while showing the CSS-fallback pane, so ?task=P4 displayed
pane C1 and looked right. A reviewer following a deep link out of their sheet
scored the wrong trace. The only honest check is to render the page and ask which
pane actually lays out.

The probe returns the data-item of every section.pane whose offsetParent is not
null. Hidden panes are display:none, so offsetParent is null for them. Exactly one
pane must be visible, and it must be the requested id.

This script also prints, for each id, the unanchored vs <body>-anchored grep count
for data-local-pane="ID" in the dumped DOM. The unanchored count is inflated by
the CSS rules inside <style> that name every id; grepping bare will tell you a
working deep link is broken. Never trust the unanchored number.

Python 3.6 compatible.
"""
from __future__ import print_function

import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probe  # noqa: E402

DEFAULT_TASKS = ["P4", "N1", "Z4"]

EXPR = r"""(function () {
  var all = document.querySelectorAll('section.pane');
  var vis = [];
  for (var i = 0; i < all.length; i++) {
    if (all[i].offsetParent !== null) vis.push(all[i].getAttribute('data-item'));
  }
  var railid = document.getElementById('railid');
  var navOn = [];
  var nb = document.querySelectorAll('.navb[aria-current], .navb');
  return {
    total: all.length,
    count: vis.length,
    visible: vis,
    bodyAttr: document.body.getAttribute('data-local-pane'),
    railId: railid ? railid.textContent.trim() : null,
    navCount: nb.length
  };
})()"""


def main(argv):
    args = argv[1:]
    tasks = DEFAULT_TASKS
    vp = "1440x900"
    if "--tasks" in args:
        i = args.index("--tasks")
        tasks = [x.strip().upper() for x in args[i + 1].split(",") if x.strip()]
        del args[i:i + 2]
    if "--viewport" in args:
        i = args.index("--viewport")
        vp = args[i + 1]
        del args[i:i + 2]
    if not args:
        print("usage: check_deeplink.py <page.html> [--tasks P4,N1,Z4] "
              "[--viewport 1440x900]", file=sys.stderr)
        return 2
    page = args[0]
    if not os.path.isfile(page):
        print("no such file: %s" % page, file=sys.stderr)
        return 2

    print("=== check_deeplink.py ===")
    print("page     : %s" % os.path.abspath(page))
    print("viewport : %s" % vp)
    print("tasks    : %s" % ", ".join(tasks))
    print("")
    hdr = ("%-6s %-7s %-7s %-9s %-7s  %-10s %s"
           % ("?task=", "panes", "visible", "shown", "railid", "grep bare", "grep <body>-anchored"))
    print(hdr)
    print("-" * len(hdr))

    failures = []
    for tid in tasks:
        pat = r'data-local-pane="%s"' % re.escape(tid)
        try:
            val, greps, dump = probe.run_probe(page, vp, "?task=" + tid, EXPR, grep=pat)
        except RuntimeError as e:
            print("%-6s CHROME-ERROR %s" % (tid, e))
            failures.append("%s: chrome failed" % tid)
            continue
        if val is None or val.startswith("ERR:"):
            print("%-6s PROBE-ERROR %s" % (tid, val))
            failures.append("%s: probe error" % tid)
            continue
        d = json.loads(val)
        bare = len(re.findall(pat, dump))
        anch = len(greps or [])
        shown = ",".join(d["visible"]) or "(none)"
        print("%-6s %-7d %-7d %-9s %-7s  %-10d %d"
              % (tid, d["total"], d["count"], shown, d["railId"] or "-", bare, anch))

        if d["count"] != 1:
            failures.append("%s: %d panes laid out, expected exactly 1 (%s)"
                            % (tid, d["count"], shown))
        elif d["visible"][0] != tid:
            failures.append("%s: the visible pane is %s, not %s - a deep link out of "
                            "a reviewer's sheet would open the wrong run"
                            % (tid, d["visible"][0], tid))
        if d["bodyAttr"] != tid:
            failures.append("%s: body[data-local-pane] is %r, expected %r"
                            % (tid, d["bodyAttr"], tid))
        if anch != 1:
            failures.append("%s: %d body-anchored matches for %s, expected 1"
                            % (tid, anch, pat))
        if bare == anch:
            print("       note: bare and anchored counts agree here; on this page the "
                  "<style> block normally inflates the bare count.")

    print("-" * 78)
    if failures:
        print("RESULT: FAIL (%d)" % len(failures))
        for f in failures:
            print("  - %s" % f)
        return 1
    print("RESULT: PASS - each of %d deep links shows exactly its own pane"
          % len(tasks))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
