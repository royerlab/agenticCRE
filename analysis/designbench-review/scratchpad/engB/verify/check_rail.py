#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_rail.py <page.html> [--task P4] [--viewports 1366x768,...]

Measures rail overflow in pixels at the four reviewer screen sizes.

Brief fact 8: a pinned rail is bounded by viewport HEIGHT, not width. Round one
measured width only, so 13 rubric items still overflowed a 1366x768 screen into
the rail's OWN scrollbar - which is exactly how VER-1, the item the banner calls
the point of the exercise, got hidden. A rail that scrolls silently reads as a
rail that fits.

So this checks two things, and both must hold:
  1. #rail overflow px = scrollHeight - clientHeight  must be 0
  2. the LAST rubric item (.rail-l li:last-child) must have its whole box inside
     the rail's client rect

Exit non-zero if either fails at any viewport.

Python 3.6 compatible.
"""
from __future__ import print_function

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probe  # noqa: E402

VIEWPORTS = ["1366x768", "1440x800", "1440x900", "1920x1080"]

# One Chrome run per viewport. Everything the report needs comes back as one
# JSON blob through the document.title channel.
EXPR = r"""(function () {
  var r = document.getElementById('rail');
  if (!r) return { err: 'no #rail element' };
  var cs = getComputedStyle(r);
  var rc = r.getBoundingClientRect();
  var items = document.querySelectorAll('.rail-l li');
  var last = document.querySelector('.rail-l li:last-child');
  var o = {
    vw: window.innerWidth, vh: window.innerHeight,
    pos: cs.position,
    railW: Math.round(rc.width * 10) / 10,
    maxH: cs.maxHeight,
    topbar: (getComputedStyle(document.documentElement)
             .getPropertyValue('--topbar-h') || '').trim(),
    sh: r.scrollHeight, ch: r.clientHeight,
    ov: r.scrollHeight - r.clientHeight,
    n: items.length,
    cols: (getComputedStyle(document.querySelector('.rail-l') || r)
           .gridTemplateColumns || '').split(' ').length,
    pane: document.body.getAttribute('data-local-pane')
  };
  if (!last) { o.lastCode = 'MISSING'; o.lastVisible = false; return o; }
  var lr = last.getBoundingClientRect();
  /* client rect = content+padding box, excluding border and any scrollbar.
     clientTop is the border-top width (the rail has a 3px accent border-top). */
  var cTop = rc.top + r.clientTop;
  var cBot = cTop + r.clientHeight;
  var codeEl = last.querySelector('.ri-c');
  o.lastCode = codeEl ? codeEl.textContent.trim() : last.textContent.trim().slice(0, 12);
  o.lastTop = Math.round(lr.top);
  o.lastBot = Math.round(lr.bottom);
  o.railTop = Math.round(cTop);
  o.railBot = Math.round(cBot);
  o.clipTop = Math.round(Math.max(0, cTop - lr.top));
  o.clipBot = Math.round(Math.max(0, lr.bottom - cBot));
  o.lastVisible = (o.clipTop <= 0 && o.clipBot <= 0);
  return o;
})()"""


def main(argv):
    args = argv[1:]
    task = "P4"
    vps = VIEWPORTS
    if "--task" in args:
        i = args.index("--task")
        task = args[i + 1]
        del args[i:i + 2]
    if "--viewports" in args:
        i = args.index("--viewports")
        vps = [x.strip() for x in args[i + 1].split(",") if x.strip()]
        del args[i:i + 2]
    if not args:
        print("usage: check_rail.py <page.html> [--task P4] [--viewports W xH,...]",
              file=sys.stderr)
        return 2
    page = args[0]
    if not os.path.isfile(page):
        print("no such file: %s" % page, file=sys.stderr)
        return 2

    dx, dy = probe.calibrate()
    print("=== check_rail.py ===")
    print("page     : %s" % os.path.abspath(page))
    print("chrome   : %s   viewport offset dy=%d" % (probe.chrome_version(), dy))
    print("task     : ?task=%s" % task)
    print("")
    hdr = ("%-11s %-9s %6s %6s %6s %8s  %-4s %5s  %-8s %s"
           % ("viewport", "achieved", "railW", "scrollH", "clientH", "overflow",
              "n", "cols", "lastItem", "lastFullyVisible"))
    print(hdr)
    print("-" * len(hdr))

    rows = []
    failures = []
    for vp in vps:
        try:
            val, _, _ = probe.run_probe(page, vp, "?task=" + task, EXPR)
        except RuntimeError as e:
            print("%-11s CHROME-ERROR %s" % (vp, e))
            failures.append("%s: chrome failed" % vp)
            continue
        if val is None or val.startswith("ERR:"):
            print("%-11s PROBE-ERROR %s" % (vp, val))
            failures.append("%s: probe error" % vp)
            continue
        d = json.loads(val)
        if "err" in d:
            print("%-11s %s" % (vp, d["err"]))
            failures.append("%s: %s" % (vp, d["err"]))
            continue
        rows.append((vp, d))
        ach = "%dx%d" % (d["vw"], d["vh"])
        print("%-11s %-9s %6.1f %6d %6d %8d  %-4d %5d  %-8s %s"
              % (vp, ach, d["railW"], d["sh"], d["ch"], d["ov"],
                 d["n"], d["cols"], d["lastCode"],
                 "yes" if d["lastVisible"] else
                 "NO (clip top %d, bottom %d)" % (d["clipTop"], d["clipBot"])))

        want_w, want_h = [int(x) for x in vp.lower().split("x")]
        if (d["vw"], d["vh"]) != (want_w, want_h):
            failures.append("%s: achieved viewport %s - measurement is of the "
                            "WRONG screen, re-run probe.py --calibrate" % (vp, ach))
        if d["ov"] > 0:
            failures.append("%s: rail overflows by %d px (content %d > box %d) - "
                            "items below the fold sit in the rail's own scrollbar"
                            % (vp, d["ov"], d["sh"], d["ch"]))
        if not d["lastVisible"]:
            failures.append("%s: last rubric item %s is clipped (top %d, bottom %d)"
                            % (vp, d["lastCode"], d["clipTop"], d["clipBot"]))
        if d["pos"] != "fixed" and want_w >= 1240:
            failures.append("%s: #rail position is %r, expected 'fixed' above 1240px"
                            % (vp, d["pos"]))

    print("")
    for vp, d in rows:
        print("  %-11s max-height:%s  --topbar-h:%s  rail client %d..%d  last item %d..%d"
              % (vp, d["maxH"], d["topbar"] or "(unset)",
                 d["railTop"], d["railBot"], d["lastTop"], d["lastBot"]))
    print("-" * 78)
    if failures:
        print("RESULT: FAIL (%d)" % len(failures))
        for f in failures:
            print("  - %s" % f)
        return 1
    print("RESULT: PASS - overflow 0 and last rubric item fully visible at all %d "
          "viewports" % len(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
