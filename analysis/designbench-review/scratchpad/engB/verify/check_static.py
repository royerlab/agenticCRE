#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_static.py <page.html>

Browser-free structural checks on the DesignBench review page.
One line per check. Exit 1 if any check fails.

Python 3.6 compatible (no fromisoformat, no f-strings).
"""
from __future__ import print_function

import os
import json
import re
import subprocess
import sys
import tempfile

ALLOWED_HOSTS = ("fonts.googleapis.com", "fonts.gstatic.com")
# An Apps Script endpoint in a fetch() is the expected scoring transport.
INFO_HOST_PAT = re.compile(r"script\.(google|googleusercontent)\.com", re.I)

FAILS = []
INFOS = []


def emit(ok, name, detail):
    tag = "PASS" if ok else "FAIL"
    print("[%-4s] %-34s %s" % (tag, name, detail))
    if not ok:
        FAILS.append(name)


def info(name, detail):
    print("[INFO] %-34s %s" % (name, detail))
    INFOS.append((name, detail))


COMMENT_RE = re.compile(r"<!--.*?-->", re.S)


def strip_comments(text):
    """Remove HTML comments. The generator deliberately writes tag names in
    comments (e.g. the template note), so raw counting produces false hits."""
    return COMMENT_RE.sub(lambda m: " " * (m.end() - m.start()), text)


SCRIPT_RE = re.compile(r"<script([^>]*)>(.*?)</script\s*>", re.S | re.I)


EV_FIELDS_EXPECTED = ["rf", "rr", "io", "scroll", "fallback"]


def check_evidence_state(raw):
    """Every rubric code present, every non-null entry complete, in the PAYLOAD.

    The defect this guards is that an item opened after another inherits its log
    state, so two reviewers on the same item see different pages depending on the
    order they clicked. An entry missing a field is exactly that: the field keeps
    whatever the previous item left.
    """
    m = re.search(r'<script id="designbench-config">window\.DBCONFIG=(.*?);</script>',
                  raw, re.S)
    if not m:
        return False, "no config payload in the page"
    try:
        cfg = json.loads(m.group(1))
    except ValueError as e:
        # ValueError only. A bare `except Exception` here reported a missing
        # import in THIS file as "the config payload is not JSON" -- a checker
        # blaming the artifact for its own defect, which is the worst direction
        # for a checker to be wrong in.
        return False, "config payload is not valid JSON: %s" % e

    fields = cfg.get("EVIDENCE_FIELDS")
    state = cfg.get("EVIDENCE_STATE")
    if not fields or not isinstance(state, dict):
        return False, "config carries no EVIDENCE_FIELDS/EVIDENCE_STATE"
    if fields != EV_FIELDS_EXPECTED:
        return False, "shipped field list is %r, expected %r" % (fields,
                                                                 EV_FIELDS_EXPECTED)

    rubric = re.search(r'<script id="designbench-data">window\.DESIGNBENCH=(.*?);</script>',
                       raw, re.S)
    codes = []
    if rubric:
        try:
            codes = [r["code"] for r in json.loads(rubric.group(1))["rubric"]]
        except (ValueError, KeyError, TypeError):
            codes = []
    if not codes:
        return False, "could not read the rubric from the data payload"

    missing = [c for c in codes if c not in state]
    if missing:
        return False, ("not total over the rubric: %s absent from the shipped table"
                       % ", ".join(missing))

    incomplete = []
    for c in codes:
        st = state[c]
        if st is None:
            continue
        for f in fields:
            if f not in st:
                incomplete.append("%s.%s" % (c, f))
    if incomplete:
        return False, ("shipped entries omit %s -- an omitted field keeps the "
                       "previous item's value" % ", ".join(incomplete))

    n_btn = len([c for c in codes if state[c]])
    return True, ("%d of %d codes total, %d with buttons, all %d fields present"
                  % (len(codes), len(codes), n_btn, len(fields)))


def check_scripts(text):
    blocks = SCRIPT_RE.findall(text)
    if not blocks:
        emit(False, "inline script present", "no <script> block found")
        return []
    kept = []
    for idx, (attrs, body) in enumerate(blocks):
        if re.search(r"\bsrc\s*=", attrs, re.I):
            emit(False, "script block %d has src=" % idx, attrs.strip())
            continue
        typ = re.search(r"type\s*=\s*[\"']([^\"']*)[\"']", attrs, re.I)
        if typ and typ.group(1).lower() not in (
                "text/javascript", "application/javascript", "module", ""):
            info("script block %d non-JS type" % idx, typ.group(1))
            continue
        kept.append(body)

    for idx, body in enumerate(kept):
        fd, path = tempfile.mkstemp(suffix=".js", prefix="dbrv_script_%d_" % idx)
        with os.fdopen(fd, "w") as fh:
            fh.write(body)
        try:
            p = subprocess.Popen(["node", "--check", path],
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            out, _ = p.communicate()
            if p.returncode == 0:
                emit(True, "node --check script[%d]" % idx,
                     "%d bytes, %d lines, syntax OK" % (len(body), body.count("\n") + 1))
            else:
                emit(False, "node --check script[%d]" % idx,
                     out.decode("utf-8", "replace").strip()[:600])
        finally:
            try:
                os.unlink(path)
            except OSError:
                pass
    return kept


STYLE_RE = re.compile(r"(<style\b[^>]*>)(.*?)(</style\s*>)", re.S | re.I)
SCRIPT_BODY_RE = re.compile(r"(<script\b[^>]*>)(.*?)(</script\s*>)", re.S | re.I)


def split_markup(clean):
    """Return (markup, script_bodies, style_bodies).

    `markup` is the page with every <script> and <style> BODY blanked to spaces
    of the same length, so offsets still line up. Tag balance and mark-nesting
    are properties of the markup; a `<div` inside a JS string is data.

    This mattered on a real build: the window.DESIGNBENCH payload writes its HTML
    fragments JSON-escaped, so `<div ...>` matches but the closing tag is
    `<\\/div>` and does not. Counting the raw file reported 144 unclosed <div>s
    that do not exist.
    """
    scripts, styles = [], []
    out = []
    pos = 0
    for m in re.finditer(r"(<(script|style)\b[^>]*>)(.*?)(</\2\s*>)", clean, re.S | re.I):
        body = m.group(3)
        (scripts if m.group(2).lower() == "script" else styles).append(body)
        out.append(clean[pos:m.start(3)])
        out.append(" " * len(body))
        pos = m.start(4)
    out.append(clean[pos:])
    return "".join(out), scripts, styles


def js_unescape(body):
    """Undo the escaping a JSON/JS string literal applies to HTML fragments."""
    return body.replace("<\\/", "</").replace("\\/", "/")


def count_tag(text, tag):
    op = len(re.findall(r"<%s\b" % tag, text, re.I))
    cl = len(re.findall(r"</%s\s*>" % tag, text, re.I))
    return op, cl


def check_balance(markup, scripts):
    for tag in ("div", "details", "mark"):
        op, cl = count_tag(markup, tag)
        emit(op == cl, "<%s> balance (markup)" % tag,
             "open=%d close=%d delta=%d" % (op, cl, op - cl))
    # HTML fragments carried inside window.DESIGNBENCH get innerHTML'd at
    # runtime, so they must balance too - after undoing the JSON escaping.
    payload = js_unescape("\n".join(scripts))
    if re.search(r"<(div|details|mark)\b", payload):
        for tag in ("div", "details", "mark"):
            op, cl = count_tag(payload, tag)
            emit(op == cl, "<%s> balance (script payload)" % tag,
                 "open=%d close=%d delta=%d" % (op, cl, op - cl))


TAG_START_RE = re.compile(r"<[A-Za-z/!?]")


def check_mark_in_tag(clean, label="markup"):
    """Zero `<mark` may appear between a `<` that opens a tag and its matching `>`.

    A lexicon that matched inside a title= attribute once wrote 2,218 nested
    <mark>s. `<` in prose is escaped, so only `<` followed by a tag-name
    character counts as a tag start.
    """
    bad = []
    tags_scanned = 0
    pos = 0
    n = len(clean)
    while pos < n:
        m = TAG_START_RE.search(clean, pos)
        if not m:
            break
        i = m.start()
        j = clean.find(">", i + 1)
        if j == -1:
            break
        tags_scanned += 1
        inner = clean[i + 1:j]
        if re.search(r"<mark\b", inner, re.I):
            bad.append((i, clean[i:min(j + 1, i + 220)]))
        pos = j + 1
    if bad:
        emit(False, "zero <mark> inside a tag (%s)" % label,
             "%d violations; first at offset %d: %r" % (len(bad), bad[0][0], bad[0][1]))
        for off, snip in bad[1:4]:
            print("         ... offset %d: %r" % (off, snip))
    else:
        emit(True, "zero <mark> inside a tag (%s)" % label,
             "0 violations across %d tags scanned" % tags_scanned)


def check_charset(raw):
    m = re.search(r"<meta\s+charset\s*=\s*[\"']?utf-8[\"']?\s*/?>", raw, re.I)
    emit(bool(m), "<meta charset=utf-8>",
         m.group(0) if m else "MISSING - the page must declare utf-8")


LINK_RE = re.compile(r"<link\b[^>]*>", re.I)
NOSCRIPT_RE = re.compile(r"<noscript>(.*?)</noscript>", re.S | re.I)


def check_font_deferral(raw):
    """Brief fact 7. The single most important line in the file.

    An un-deferred Google Fonts <link> is render- AND script-blocking: it left
    the page inert for 25.4 s while displaying the WRONG run, so a reviewer
    following a per-task deep link scored the wrong trace.
    """
    deferred = None
    for tag in LINK_RE.findall(raw):
        if "fonts.googleapis.com" not in tag:
            continue
        if not re.search(r'rel\s*=\s*["\']stylesheet["\']', tag, re.I):
            continue
        has_print = re.search(r'media\s*=\s*["\']print["\']', tag, re.I)
        has_onload = re.search(r'onload\s*=\s*["\']\s*this\.media\s*=\s*[\'"]all[\'"]', tag, re.I)
        if has_print and has_onload:
            deferred = tag
            break
    if deferred:
        emit(True, "fonts deferral link", 'media="print" + onload this.media=\'all\' present')
    else:
        cands = [t for t in LINK_RE.findall(raw)
                 if "fonts.googleapis.com" in t
                 and re.search(r'rel\s*=\s*["\']stylesheet["\']', t, re.I)]
        why = "no fonts.googleapis.com stylesheet <link> at all"
        if cands:
            why = ("stylesheet link found but NOT deferred (needs media=\"print\" AND "
                   "onload=\"this.media='all'\"): %s" % cands[0][:200])
        emit(False, "fonts deferral link", "BRIEF FACT 7 VIOLATED - " + why)

    ns_ok = False
    for body in NOSCRIPT_RE.findall(raw):
        if re.search(r"<link\b[^>]*fonts\.googleapis\.com", body, re.I):
            ns_ok = True
            break
    emit(ns_ok, "fonts <noscript> fallback",
         "present" if ns_ok else "BRIEF FACT 7 VIOLATED - no <noscript> font <link>")


URL_ATTR_RE = re.compile(r"\b(src|href)\s*=\s*[\"']([^\"']*)[\"']", re.I)
CSS_URL_RE = re.compile(r"url\(\s*[\"']?([^)\"']*)[\"']?\s*\)", re.I)
ABS_RE = re.compile(r"^(?:[a-z][a-z0-9+.-]*:)?//", re.I)
HOST_RE = re.compile(r"^(?:[a-z][a-z0-9+.-]*:)?//([^/?#]+)", re.I)


def _classify(kind, url, offenders):
    if url.startswith(("#", "data:", "mailto:", "javascript:", "blob:")):
        return
    if not ABS_RE.match(url):
        return  # relative / in-page -> internal
    h = HOST_RE.match(url)
    host = h.group(1).lower() if h else "?"
    if any(host == a or host.endswith("." + a) for a in ALLOWED_HOSTS):
        return
    if INFO_HOST_PAT.search(host):
        info("expected transport endpoint", "%s -> %s" % (kind, url))
        return
    offenders.append((kind, url))


def check_external(raw, markup, scripts):
    offenders = []
    hosts = {}
    for kind, url in URL_ATTR_RE.findall(markup):
        _classify(kind + "=", url, offenders)
        h = HOST_RE.match(url)
        if h:
            hosts[h.group(1).lower()] = hosts.get(h.group(1).lower(), 0) + 1
    for url in CSS_URL_RE.findall(markup) + CSS_URL_RE.findall(raw):
        _classify("url()", url, offenders)

    # fetch() / XMLHttpRequest / ES import: only meaningful inside script bodies.
    # `import ` also appears hundreds of times in rendered prose (Python code
    # blocks), which is not a resource reference.
    js = "\n".join(scripts)
    fetches = re.findall(r"fetch\(\s*[\"'`]([^\"'`]*)[\"'`]", js)
    for url in fetches:
        _classify("fetch()", url, offenders)
    bare_fetch = len(re.findall(r"\bfetch\s*\(", js)) - len(fetches)
    xhr = len(re.findall(r"\bXMLHttpRequest\b", js))
    imports = re.findall(r"^\s*import\s+.*?from\s*[\"']([^\"']*)[\"']", js, re.M)
    for url in imports:
        _classify("import", url, offenders)

    if bare_fetch > 0:
        info("fetch() with non-literal URL", "%d call(s) - URL not statically checkable" % bare_fetch)
    if xhr > 0:
        info("XMLHttpRequest in script", "%d occurrence(s)" % xhr)

    hs = ", ".join("%s x%d" % (k, v) for k, v in sorted(hosts.items())) or "none"
    if offenders:
        emit(False, "no unexpected external refs",
             "%d offender(s): %s" % (len(offenders),
                                     "; ".join("%s %s" % o for o in offenders[:5])))
    else:
        emit(True, "no unexpected external refs",
             "hosts referenced: %s | fetch=%d xhr=%d js-import=%d"
             % (hs, len(fetches) + bare_fetch, xhr, len(imports)))


def main():
    if len(sys.argv) < 2:
        print("usage: check_static.py <page.html>", file=sys.stderr)
        return 2
    path = sys.argv[1]
    if not os.path.isfile(path):
        print("no such file: %s" % path, file=sys.stderr)
        return 2
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        raw = fh.read()
    clean = strip_comments(raw)

    print("=== check_static.py ===")
    print("page   : %s" % os.path.abspath(path))
    print("bytes  : %d   lines: %d   html comments stripped: %d"
          % (len(raw), raw.count("\n") + 1, len(COMMENT_RE.findall(raw))))
    # Since the renderer moved the pane loop into the page, ZERO here is correct
    # and expected: no pane exists in the served markup. Counting the runs is
    # check_scoring.py's job, in a browser. Printed anyway because a NON-zero count
    # means someone put panes back into the build-time HTML.
    n_panes = len(re.findall(r'<section[^>]*class="pane"', clean))
    print("panes  : %d section.pane in the served markup   distinct data-item: %d%s"
          % (n_panes, len(set(re.findall(r'data-item="([A-Za-z0-9_-]+)"', clean))),
             "   (0 is correct: panes are built in the browser -- see "
             "check_scoring.py)" if n_panes == 0 else ""))
    print("-" * 78)

    # ---- the evidence-state table, as SHIPPED ------------------------------
    # The generator validates the Python constant; this validates what actually
    # reached the page. They are different claims: a table can be correct and then
    # be dropped, truncated or re-keyed on the way into the payload, and the
    # click-order invariant depends on what the browser reads, not on what the
    # build believed.
    # Uses emit(), the same reporter every other check uses. My first version
    # printed its own line and appended to a list that does not exist -- so it
    # worked when green and raised NameError when red, which is the one direction
    # a checker must never fail in: the failure path is the path that matters, and
    # a traceback there hides the reason and skips the RESULT summary.
    ev_ok, ev_msg = check_evidence_state(raw)
    emit(ev_ok, "evidence state, as shipped", ev_msg)

    scripts = check_scripts(clean)
    markup, script_bodies, style_bodies = split_markup(clean)
    print("split  : markup %d chars | %d script body(ies) %d chars | %d style %d chars"
          % (len(markup.strip()), len(script_bodies), sum(len(x) for x in script_bodies),
             len(style_bodies), sum(len(x) for x in style_bodies)))
    check_balance(markup, script_bodies)
    check_mark_in_tag(markup, "markup")
    payload = js_unescape("\n".join(script_bodies))
    if re.search(r"<mark\b", payload):
        check_mark_in_tag(payload, "script payload")
    check_charset(raw)
    check_font_deferral(raw)
    check_external(raw, markup, scripts)

    print("-" * 78)
    if FAILS:
        print("RESULT: FAIL (%d) -> %s" % (len(FAILS), ", ".join(FAILS)))
        return 1
    print("RESULT: PASS (all checks green, %d info note(s))" % len(INFOS))
    return 0


if __name__ == "__main__":
    sys.exit(main())
