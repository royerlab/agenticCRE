#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""probe.py <page.html> <WxH> <query> <js-expression>

The Chrome measurement primitive for the review page.

  1. copy the page to a temp file,
  2. inject a probe <script> just before </body> that evaluates the given JS
     expression and writes the stringified result into document.title behind a
     unique sentinel,
  3. run headless Chrome with --dump-dom,
  4. print the value it finds behind the sentinel.

Why the title channel: --dump-dom is the only output, and document.title is the
only place a computed value survives into it intact.

Optional: --grep '<regex>' additionally prints regex matches taken from the
dumped DOM *after* the <body> tag. Always use this instead of grepping the whole
dump: a bare grep for data-local-pane="P4" also matches the CSS rules inside
<style> and will report a working deep link as broken.

<WxH> is the CSS VIEWPORT, not --window-size. On Chrome 145 headless
(both =new and =old) `--window-size=W,H` yields a viewport of W x (H-87): the
window size includes browser UI. Measured constant 87 at 768/800/900/1080. Since
the pinned rail is bounded by viewport HEIGHT (brief fact 8), asking for 768 and
silently getting 681 would measure the wrong screen. probe.py therefore
self-calibrates against a tiny page once per Chrome build, caches the offset in
.chrome_calib next to this file, and adds it back. Callers should still assert
window.innerHeight inside their own expression - that is the only proof.

Chrome on this login node intermittently dies with `Trace/breakpoint trap`
(rc=133). That was investigated exhaustively: it is not a flag problem. The only
fix is to wait and re-run the identical command, so the retry loop lives here and
every caller inherits it.

Python 3.6 compatible.
"""
from __future__ import print_function

import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time

CHROME = "/usr/bin/google-chrome"

# Bounded wait, so a hung browser fails by name instead of hanging the harness.
PROBE_TIMEOUT = 240


def _bounded(proc):
    """communicate() with a ceiling. Returns (stdout, stderr)."""
    try:
        return proc.communicate(timeout=PROBE_TIMEOUT)
    except subprocess.TimeoutExpired:
        proc.kill()
        try:
            proc.communicate(timeout=10)
        except Exception:
            pass
        raise RuntimeError("chrome did not exit within %d s" % PROBE_TIMEOUT)

RC_TRACE_TRAP = 133
MAX_ATTEMPTS = 3
RETRY_SLEEP = 120          # brief: wait ~120 s, do not flag-hunt
VIRTUAL_TIME_BUDGET = 8000

PROBE_TEMPLATE = """
<script>
/* injected by probe.py - measurement only, never written back to the real page */
(function () {
  var SENT = %(sent)s;
  function land(v) {
    try { document.title = SENT + v + '::END' + SENT; } catch (e) {}
  }
  function run() {
    var out;
    try {
      out = (function () { return (%(expr)s); })();
    } catch (e) {
      land('ERR:' + ((e && e.message) || e));
      return;
    }
    try {
      if (out === null) out = 'null';
      else if (typeof out === 'undefined') out = 'undefined';
      else if (typeof out === 'object') out = JSON.stringify(out);
      else out = String(out);
    } catch (e2) {
      out = 'ERR:unstringifiable:' + ((e2 && e2.message) || e2);
    }
    land(out);
  }
  /* Fire on load AND unconditionally: with no network the font request may never
     settle, so `load` alone can leave the title unwritten. Virtual time makes
     both timers cheap. */
  setTimeout(run, 2000);
  if (document.readyState === 'complete') setTimeout(run, 50);
  else window.addEventListener('load', function () { setTimeout(run, 300); });
})();
</script>
"""


def make_probe_page(page, expr, workdir):
    """Return (path, sentinel). Never touches the original file."""
    with open(page, "r", encoding="utf-8", errors="replace") as fh:
        html = fh.read()
    sent = "PROBE%06d::" % random.randint(0, 999999)
    snippet = PROBE_TEMPLATE % {
        "sent": "'" + sent + "'",
        "expr": expr,
    }
    low = html.lower()
    i = low.rfind("</body>")
    if i == -1:
        i = low.rfind("</html>")
    if i == -1:
        html = html + snippet
    else:
        html = html[:i] + snippet + html[i:]
    out = os.path.join(workdir, "probe_page.html")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(html)
    return out, sent


CALIB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".chrome_calib")
TINY = ('<!doctype html><html><head><meta charset="utf-8"><title>t</title></head>'
        '<body style="height:5000px"><script>'
        "document.title='CAL::'+window.innerWidth+'x'+window.innerHeight+'::END';"
        '</script></body></html>')


def chrome_version():
    try:
        p = subprocess.Popen([CHROME, "--version"], stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE)
        out, _ = _bounded(p)
        return out.decode("utf-8", "replace").strip()
    except Exception:
        return "unknown"


def calibrate(force=False):
    """Return (dx, dy) to add to a desired viewport to get --window-size.

    Cached per Chrome build in .chrome_calib.
    """
    ver = chrome_version()
    if not force and os.path.isfile(CALIB_FILE):
        try:
            with open(CALIB_FILE) as fh:
                cver, dx, dy = fh.read().strip().split("\t")
            if cver == ver:
                return int(dx), int(dy)
        except Exception:
            pass
    wd = tempfile.mkdtemp(prefix="dbrv_calib_")
    try:
        tp = os.path.join(wd, "tiny.html")
        with open(tp, "w") as fh:
            fh.write(TINY)
        want_w, want_h = 1000, 800
        got = None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            cmd = [CHROME, "--headless=new", "--no-sandbox", "--disable-gpu",
                   "--force-device-scale-factor=1",
                   "--window-size=%d,%d" % (want_w, want_h),
                   "--virtual-time-budget=2000",
                   "--user-data-dir=" + os.path.join(wd, "p%d" % attempt),
                   "--dump-dom", "file://" + tp]
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            out, _ = _bounded(p)
            m = re.search(r"CAL::(\d+)x(\d+)::END", out.decode("utf-8", "replace"))
            if m:
                got = (int(m.group(1)), int(m.group(2)))
                break
            if attempt < MAX_ATTEMPTS:
                sys.stderr.write("probe.py: calibration attempt %d failed, "
                                 "sleeping %ds\n" % (attempt, RETRY_SLEEP))
                time.sleep(RETRY_SLEEP)
        if got is None:
            sys.stderr.write("probe.py: calibration failed, assuming (0, 0)\n")
            return 0, 0
        dx, dy = want_w - got[0], want_h - got[1]
        try:
            with open(CALIB_FILE, "w") as fh:
                fh.write("%s\t%d\t%d\n" % (ver, dx, dy))
        except IOError:
            pass
        return dx, dy
    finally:
        shutil.rmtree(wd, ignore_errors=True)


def chrome_dump(page_path, query, w, h, workdir):
    """Run Chrome --dump-dom with the rc=133 retry loop. Returns the dump text.

    w, h are the desired CSS viewport; the calibrated browser-UI offset is added
    to build --window-size.
    """
    dx, dy = calibrate()
    win_w, win_h = w + dx, h + dy
    url = "file://" + page_path
    if query:
        if not query.startswith("?"):
            query = "?" + query
        url += query
    last = ""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        udd = os.path.join(workdir, "cprof_%d" % attempt)
        cmd = [
            CHROME,
            "--headless=new",
            "--no-sandbox",
            "--disable-gpu",
            "--disable-dev-shm-usage",
            "--force-device-scale-factor=1",
            "--window-size=%d,%d" % (win_w, win_h),
            "--virtual-time-budget=%d" % VIRTUAL_TIME_BUDGET,
            "--user-data-dir=" + udd,
            "--dump-dom",
            url,
        ]
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        out, err = _bounded(p)
        rc = p.returncode
        dump = out.decode("utf-8", "replace")
        if rc == 0 and dump.strip():
            return dump
        last = "rc=%d stderr=%s" % (rc, err.decode("utf-8", "replace").strip()[-400:])
        if rc in (RC_TRACE_TRAP, -5) or not dump.strip():
            sys.stderr.write(
                "probe.py: chrome attempt %d/%d failed (%s); "
                "known transient Trace/breakpoint trap - sleeping %ds and retrying "
                "the identical command\n" % (attempt, MAX_ATTEMPTS, last, RETRY_SLEEP))
            if attempt < MAX_ATTEMPTS:
                time.sleep(RETRY_SLEEP)
                continue
        else:
            sys.stderr.write("probe.py: chrome attempt %d/%d failed (%s)\n"
                             % (attempt, MAX_ATTEMPTS, last))
            if attempt < MAX_ATTEMPTS:
                time.sleep(5)
                continue
    raise RuntimeError("chrome failed after %d attempts: %s" % (MAX_ATTEMPTS, last))


UNESC = (("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&#39;", "'"), ("&amp;", "&"))


def extract(dump, sent):
    m = re.search(re.escape(sent) + r"(.*?)::END" + re.escape(sent), dump, re.S)
    if not m:
        return None
    v = m.group(1)
    for a, b in UNESC:
        v = v.replace(a, b)
    return v


BODY_RE = re.compile(r"<body\b[^>]*>", re.I)
HEAD_END_RE = re.compile(r"</head\s*>", re.I)


def body_slice(dump):
    """The document from the real <body ...> tag onward. Anchor every DOM grep here.

    Skip past </head> before looking for <body>. The first `<body` in this page is
    not the body tag at all: it is inside a CSS comment that reads "pure attribute
    selectors on <body>". Anchoring on the first match therefore put the entire
    stylesheet on the body side of the cut and reported 3 matches for a rule that
    appears once in the markup -- the same class of mistake the anchor exists to
    prevent, one level up. Measured on the 2026-08-26 build: false anchor at offset
    17302, real <body> at 36328.
    """
    h = HEAD_END_RE.search(dump)
    start = h.end() if h else 0
    m = BODY_RE.search(dump, start)
    if m:
        # From the START of the tag, so an attribute ON <body> is inside the slice.
        # data-local-pane lives on <body>, and cutting after the tag scored a working
        # deep link as 0 matches.
        return dump[m.start():]
    # No </head> and no <body>: a fragment. Fall back to the last <body>-shaped
    # match rather than the first, which is at worst no worse than the whole dump.
    all_m = list(BODY_RE.finditer(dump))
    return dump[all_m[-1].start():] if all_m else dump


def run_probe(page, wxh, query, expr, grep=None, keep=False):
    w, h = [int(x) for x in wxh.lower().split("x")]
    workdir = tempfile.mkdtemp(prefix="dbrv_probe_")
    try:
        ppath, sent = make_probe_page(page, expr, workdir)
        dump = chrome_dump(ppath, query, w, h, workdir)
        val = extract(dump, sent)
        greps = None
        if grep:
            greps = re.findall(grep, body_slice(dump))
        return val, greps, dump
    finally:
        if not keep:
            shutil.rmtree(workdir, ignore_errors=True)


def main(argv):
    args = [a for a in argv[1:]]
    if "--calibrate" in args:
        dx, dy = calibrate(force=True)
        print("chrome: %s" % chrome_version())
        print("viewport offset dx=%d dy=%d  (window-size = viewport + offset)" % (dx, dy))
        return 0
    grep = None
    if "--grep" in args:
        i = args.index("--grep")
        grep = args[i + 1]
        del args[i:i + 2]
    if len(args) < 4:
        print("usage: probe.py <page.html> <WxH> <query|-> <js-expression> "
              "[--grep REGEX]", file=sys.stderr)
        return 2
    page, wxh, query, expr = args[0], args[1], args[2], args[3]
    if query in ("-", "none", ""):
        query = ""
    try:
        val, greps, _ = run_probe(page, wxh, query, expr, grep=grep)
    except RuntimeError as e:
        print("PROBE-ERROR: %s" % e, file=sys.stderr)
        return 3
    if val is None:
        print("PROBE-ERROR: sentinel not found in dumped DOM "
              "(the expression may have thrown before the title was written)",
              file=sys.stderr)
        return 4
    print(val)
    if greps is not None:
        print("--- body-anchored grep: %d match(es) ---" % len(greps))
        for g in greps[:20]:
            print(g)
    return 1 if val.startswith("ERR:") else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
