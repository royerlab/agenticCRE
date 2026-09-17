#!/usr/bin/env python3
"""Integration checks for the scoring panel, on the REAL built page.

The transport layer was proved on a 2-run fixture. This proves the same things
against the shipped 36-run page, where the panes are built by the renderer and
the grid is generated for 7 slots x 13 items.

Served over HTTP on localhost, not file://, for one reason: a file:// origin gets
an opaque storage partition in Chrome, so localStorage silently does nothing and
the persistence test would pass by never storing anything. A shared
--user-data-dir across two Chrome runs is what makes "mark, reload, restored" a
real test of persistence rather than of a single page's memory.

usage: check_scoring.py <page.html> [only-scenario]
"""
from __future__ import print_function

import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time

CHROME = "/usr/bin/google-chrome"
# Per-invocation ceiling. The heaviest scenario renders 36 panes and walks
# every text node; measured runs sit near 40 s, so 240 s is ~6x headroom and
# still bounds the suite.
CHROME_TIMEOUT = 240
SENT = "SCPROBE::"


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


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def chrome(url, profile, script_path, port, tries=3):
    """Run Chrome once against url with a probe script injected by the server."""
    cmd = [CHROME, "--headless=new", "--no-sandbox", "--disable-gpu",
           "--window-size=1440,987", "--virtual-time-budget=25000",
           # Every host blackholed except the loopback that serves the page. The
           # solo pass runs on an HPC filesystem with no reason to reach Google, so
           # this is the condition the build has to work under -- and it makes the
           # network census exact: anything that resolves is the page itself.
           "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
           "--user-data-dir=" + profile, "--dump-dom", url]
    last = None
    for attempt in range(tries):
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            # BOUNDED. An unbounded communicate() turns a hung browser into an
            # unbounded wait, and silence then looks exactly like progress -- I
            # watched one for 39 minutes unable to tell "slow" from "stuck",
            # which is the whole problem. A timeout converts that into a named
            # failure on a known scenario.
            out, err = p.communicate(timeout=CHROME_TIMEOUT)
        except subprocess.TimeoutExpired:
            p.kill()
            try:
                p.communicate(timeout=10)
            except Exception:
                pass
            last = ("chrome did not exit within %d s (attempt %d). The page may be "
                    "hung, or the scenario's probe may never assign R."
                    % (CHROME_TIMEOUT, attempt + 1))
            sys.stderr.write("  %s\n" % last)
            continue
        if p.returncode == 133:
            # Trace/breakpoint trap. Investigated exhaustively already: it is not a
            # flag problem and srun does not help. Wait and re-run the same command.
            last = "rc=133 (trap) attempt %d" % (attempt + 1)
            sys.stderr.write("  %s, sleeping 120 s\n" % last)
            time.sleep(120)
            continue
        return out.decode("utf-8", "replace")
    raise RuntimeError(last or "chrome failed")


def title_of(dump):
    m = re.search(r"<title>(.*?)</title>", dump, re.S)
    if not m:
        return None
    t = m.group(1)
    i = t.find(SENT)
    return t[i + len(SENT):] if i >= 0 else None


def unesc(s):
    return (s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
             .replace("&quot;", '"').replace("&#39;", "'"))


# ---------------------------------------------------------------- scenarios
# Each scenario is (name, query, js). The js runs after load and must assign a
# JSON string to R. Anything thrown is reported.
SCEN = {}

SCEN["lock"] = ("?rv=R6", r"""
var pick = document.querySelectorAll('#rvpick button');
var dis = [], pressed = [];
for (var i = 0; i < pick.length; i++) {
  if (pick[i].disabled) dis.push(pick[i].dataset.rv);
  if (pick[i].getAttribute('aria-pressed') === 'true') pressed.push(pick[i].dataset.rv);
}
var pane = document.querySelector('section.pane[data-item="F2"]');
var vis = [], hid = 0;
var tds = pane.querySelectorAll('tr[data-code="BIO-1"] td.sc');
for (var j = 0; j < tds.length; j++) {
  if (getComputedStyle(tds[j]).display !== 'none') vis.push(tds[j].dataset.rv);
  else hid++;
}
var rev = document.getElementById('reveal');
var slots = document.querySelectorAll('.slot');
var slotVis = [];
for (var k = 0; k < slots.length; k++) {
  if (getComputedStyle(slots[k]).display !== 'none') slotVis.push(slots[k].dataset.rv);
}
R = JSON.stringify({
  bodyRv: document.body.getAttribute('data-local-reviewer'),
  pickers: pick.length, disabled: dis, pressed: pressed,
  visibleCols: vis, hiddenCols: hid,
  revealDisplay: rev ? getComputedStyle(rev).display : 'MISSING',
  visibleNameInputs: slotVis,
  tier_in_dom: /tier/i.test(document.body.innerHTML.slice(0, 400000)) ? 'maybe' : 'no'
});
""")

SCEN["reject"] = ("?rv=R8", r"""
var pick = document.querySelectorAll('#rvpick button'), dis = 0;
for (var i = 0; i < pick.length; i++) if (pick[i].disabled) dis++;
var rev = document.getElementById('reveal');
R = JSON.stringify({
  bodyRv: document.body.getAttribute('data-local-reviewer'),
  disabled: dis, alive: !!window.DBTransport,
  revealDisplay: rev ? getComputedStyle(rev).display : 'MISSING'
});
""")

# Write marks across two runs and all five score values, then let autosave fire.
SCEN["mark"] = ("?rv=R3", r"""
function set(run, code, val) {
  var n = run + '__' + code + '__R3';
  var el = document.querySelector('input[name="' + CSS.escape(n) + '"][value="' + val + '"]');
  el.checked = true;
  el.dispatchEvent(new Event('change', {bubbles: true}));
}
function cmt(run, code, txt) {
  var n = run + '__' + code + '__R3';
  var td = document.querySelector('input[name="' + CSS.escape(n) + '"]').closest('td.sc');
  td.querySelector('.cmt').textContent = txt;
  td.querySelector('.cmt').dispatchEvent(new Event('input', {bubbles: true}));
}
var DQ = String.fromCharCode(34);
var nm = document.querySelector('input.sl-n[name="name__R3"]');
nm.value = 'Reviewer-A, ' + DQ + 'the reviewer' + DQ;
nm.dispatchEvent(new Event('input', {bubbles: true}));
set('F2', 'BIO-1', 'Y');
set('F2', 'BIO-2', 'N');       cmt('F2', 'BIO-2', 'wrong stage, and\nit says so');
set('F2', 'BIO-3', 'NA-item');  cmt('F2', 'BIO-3', 'no impossibility claim');
set('F2', 'DEC-3', 'NA-agent'); cmt('F2', 'DEC-3', 'nothing failed, so no chance to adapt');
set('F2', 'VER-1', 'ABSTAIN');
set('P4', 'BIO-6', 'N');        cmt('P4', 'BIO-6', 'markers say myeloid, not erythroid');
var fl = document.querySelector('input[name="P4__WRONG__R3"]');
fl.checked = true; fl.dispatchEvent(new Event('change', {bubbles: true}));
var q = document.querySelector('[data-q="P4"]');
q.textContent = 'the primitive erythroid pool is the sibling population';
q.dispatchEvent(new Event('input', {bubbles: true}));
window.DBTransport.save();
var rs = window.DBTransport.rows();
var csv = window.DBTransport.toCSV(rs);
var raw = localStorage.getItem('designbench:run3:R3');
R = JSON.stringify({
  rows: rs.length,
  header: csv.split('\n')[0],
  scores: rs.map(function (r) { return r.item + '=' + r.score; }),
  stored: !!raw,
  storedMarks: raw ? Object.keys(JSON.parse(raw).marks).length : 0,
  csvHasNastyComment: csv.indexOf('"wrong stage, and\nit says so"') >= 0,
  csvHasNastyName: csv.indexOf('"Reviewer-A, ' + DQ + DQ + 'the reviewer' + DQ + DQ + DQ) >= 0,
  flag: rs.filter(function (r) { return r.flag_false_premise === 'Y'; }).length,
  quote: (rs.filter(function (r) { return r.quote; })[0] || {}).quote || ''
});
""")

# Second Chrome run, same profile: nothing is set, everything must come back.
# ?task=F2 as well: the rail progress and its dots are per-pane, and F2 is the
# pane the marks were written on. Without it the probe reads the default pane and
# a correct 0 looks like a broken restore.
SCEN["restore"] = ("?rv=R3&task=F2", r"""
var out = {};
['BIO-1', 'BIO-2', 'BIO-3', 'DEC-3', 'VER-1'].forEach(function (c) {
  var n = 'F2__' + c + '__R3';
  var got = document.querySelector('input[name="' + CSS.escape(n) + '"]:checked');
  out[c] = got ? got.value : null;
});
var td = document.querySelector('input[name="' + CSS.escape('F2__BIO-2__R3') + '"]')
                 .closest('td.sc');
var nm = document.querySelector('input.sl-n[name="name__R3"]');
var q = document.querySelector('[data-q="P4"]');
var fl = document.querySelector('input[name="P4__WRONG__R3"]');
var railOwn = document.querySelectorAll('.rail-l .ri[data-scored="1"]').length;
var railPre = document.querySelectorAll('.rail-l .ri[data-scored="pre"]').length;
R = JSON.stringify({
  restoredMarks: out, comment: td.querySelector('.cmt').textContent,
  name: nm.value, quote: q.textContent, flag: !!fl.checked,
  ownDots: railOwn, preDots: railPre,
  railProg: (document.getElementById('railprog') || {}).textContent,
  rows: window.DBTransport.rows().length
});
""")

SCEN["submit_off"] = ("?rv=R3", r"""
var sb = document.getElementById('submitbtn');
var ex = window.DBTransport.exportCSV ? 'present' : 'MISSING';
// Score one item so Export has something to write, then export for real.
var el = document.querySelector('input[name="' + CSS.escape('N1__BIO-1__R3') + '"][value="Y"]');
el.checked = true; el.dispatchEvent(new Event('change', {bubbles: true}));
var res = window.DBTransport.exportCSV();
var a = document.querySelector('a[download]');
R = JSON.stringify({
  endpoint: window.DBCONFIG.ENDPOINT,
  submitDisabled: !!(sb && sb.disabled), submitTitle: sb ? sb.title : 'MISSING',
  exportApi: ex, exportResult: res,
  anchorDownload: a ? a.getAttribute('download') : 'none',
  anchorScheme: a ? String(a.href).split(':')[0] : 'none'
});
""")

SCEN["h6"] = ("?rv=R3&task=Z4", r"""
function set(run, code, val) {
  var n = run + '__' + code + '__R3';
  var el = document.querySelector('input[name="' + CSS.escape(n) + '"][value="' + val + '"]');
  el.checked = true; el.dispatchEvent(new Event('change', {bubbles: true}));
}
var badge = document.querySelector('[data-donemark="Z4"]');
var btn = document.querySelector('button[data-done="Z4"]');

set('Z4', 'BIO-1', 'Y');                 /* Y needs no note */
btn.click();
var afterY = !badge.hidden;

set('Z4', 'BIO-2', 'N');                 /* N does need one */
var flagged = document.querySelectorAll('#pane-Z4 td.sc[data-needcmt="1"]').length;
badge.hidden = true;                     /* clear the earlier pass so the gate is testable */
btn.click();
var lb = window.DBTransport.lastBlock();
R = JSON.stringify({
  yAloneCompleted: afterY,
  flaggedCells: flagged,
  blockMessage: (lb && lb.message) || '',
  namesTheItem: /BIO-2/.test((lb && lb.message) || ''),
  warnShown: !!document.getElementById('dbt-warn'),
  blockedBadgeStayedHidden: badge.hidden
});

/* The amber rail dot is painted on a macrotask, so it has to be read on one. */
window.__late = function () {
  var needDot = document.querySelectorAll('.rail-l .ri[data-scored="need"]').length;
  var td = document.querySelector('input[name="' + CSS.escape('Z4__BIO-2__R3') + '"]')
                   .closest('td.sc');
  td.querySelector('.cmt').textContent = 'the run discusses 48 hpf cell types at 16 hpf';
  td.querySelector('.cmt').dispatchEvent(new Event('input', {bubbles: true}));
  btn.click();
  return {
    railNeedDot: needDot,
    completedAfterComment: !badge.hidden,
    navTick: !!document.querySelector('.navb[data-go="Z4"][data-complete]')
  };
};
""")

SCEN["submit_hdr"] = ("?rv=R3", r"""
var cap = null;
/* The Chrome profile is shared across scenarios and an earlier one submits
   successfully as R2, so its stamp and fingerprints would still be here. Clear
   them, or an assertion about what THIS scenario wrote reads a value written by
   the scenario before it. */
['designbench:run3:R2:submitted', 'designbench:run3:R2:sent'].forEach(function (k) {
  try { localStorage.removeItem(k); } catch (e) {}
});
window.DBCONFIG.ENDPOINT = 'https://script.google.com/macros/s/FAKE/exec';
window.fetch = function (u, o) {
  cap = {url: u, method: o.method, headers: o.headers, body: o.body};
  return Promise.resolve({ok: true, text: function () { return Promise.resolve('ok'); }});
};
window.DBTransport.init(window.DBCONFIG);
var el = document.querySelector('input[name="' + CSS.escape('F2__BIO-1__R3') + '"][value="Y"]');
el.checked = true; el.dispatchEvent(new Event('change', {bubbles: true}));
window.DBTransport.submit(true);
var b = null; try { b = JSON.parse(cap.body); } catch (e) {}
R = JSON.stringify({
  captured: !!cap, method: cap && cap.method,
  contentType: cap && cap.headers && cap.headers['Content-Type'],
  isJsonMime: !!(cap && cap.headers &&
    /application\/json/i.test(JSON.stringify(cap.headers))),
  bodyKeys: b ? Object.keys(b) : null, build: b && b.build, slot: b && b.slot,
  rowCols: b && b.rows && b.rows[0] ? Object.keys(b.rows[0]).join(',') : null,
  submitBtnDisabled: !!document.getElementById('submitbtn').disabled
});
""")

SCEN["timing"] = ("?rv=R3", r"""
function set(run, code, val) {
  var n = run + '__' + code + '__R3';
  var el = document.querySelector('input[name="' + CSS.escape(n) + '"][value="' + val + '"]');
  el.checked = true; el.dispatchEvent(new Event('change', {bubbles: true}));
}
set('N2', 'BIO-1', 'Y');
var t = window.DBTransport.timesMap()['N2__BIO-1'];
var first = t && t.first;
var done = function () {
  set('N2', 'BIO-1', 'N');
  var t2 = window.DBTransport.timesMap()['N2__BIO-1'];
  var row = window.DBTransport.rows().filter(function (r) {
    return r.run === 'N2' && r.item === 'BIO-1';
  })[0];
  R = JSON.stringify({
    key: 'N2__BIO-1', firstStable: t2.first === first,
    deltaMs: t2.last - t2.first, secs: row.secs_on_item,
    firstIso: row.first_touch, lastIso: row.last_touch,
    junkKeys: Object.keys(window.DBTransport.timesMap()).filter(function (k) {
      return k.indexOf('WRONG') >= 0 || k.indexOf('name__') === 0;
    })
  });
  window.__DONE = true;
};
// Real clock, so --virtual-time-budget must not be what advances it.
var t0 = Date.now();
while (Date.now() - t0 < 2200) { /* spin 2.2 s */ }
done();
""")

SCEN["norv"] = ("-", r"""
/* No ?rv= at all: the organiser's entry point. Nothing must be scoreable until a
   slot is chosen, and Reveal must not be reachable before that either. */
var before = {
  bodyRv: document.body.getAttribute('data-local-reviewer'),
  visibleCols: document.querySelectorAll('#pane-F2 tr[data-code="BIO-1"] td.sc')
    .length && (function () {
      var n = 0, t = document.querySelectorAll('#pane-F2 tr[data-code="BIO-1"] td.sc');
      for (var i = 0; i < t.length; i++) {
        if (getComputedStyle(t[i]).display !== 'none') n++;
      }
      return n;
    })(),
  pickfirstShown: getComputedStyle(document.querySelector('#pane-F2 .pickfirst'))
    .display !== 'none',
  revealShown: getComputedStyle(document.getElementById('reveal')).display !== 'none',
  anyPickerDisabled: (function () {
    var b = document.querySelectorAll('#rvpick button'), n = 0;
    for (var i = 0; i < b.length; i++) if (b[i].disabled) n++;
    return n;
  })()
};
document.querySelector('#rvpick button[data-rv="R2"]').click();
window.__late = function () {
  var t = document.querySelectorAll('#pane-F2 tr[data-code="BIO-1"] td.sc'), vis = [];
  for (var i = 0; i < t.length; i++) {
    if (getComputedStyle(t[i]).display !== 'none') vis.push(t[i].dataset.rv);
  }
  document.getElementById('reveal').click();
  var all = 0;
  for (var j = 0; j < t.length; j++) {
    if (getComputedStyle(t[j]).display !== 'none') all++;
  }
  return {afterPickVisible: vis, afterRevealVisible: all,
          revealShownNow: getComputedStyle(document.getElementById('reveal'))
            .display !== 'none'};
};
R = JSON.stringify(before);
""")

SCEN["storage_fail"] = ("?rv=R4", r"""
/* Quota exceeded, or Safari private mode. The reviewer's only route out is Export,
   so a transient flash is not enough: the warning has to stay on screen. */
var real = Storage.prototype.setItem;
Storage.prototype.setItem = function () { throw new Error('QuotaExceededError'); };
var el = document.querySelector('input[name="' + CSS.escape('F2__BIO-1__R4') + '"][value="Y"]');
el.checked = true; el.dispatchEvent(new Event('change', {bubbles: true}));
window.DBTransport.save();
var first = document.getElementById('dbt-warn');
window.DBTransport.save();
var second = document.getElementById('dbt-warn');
var msg = second ? (second.getAttribute('data-msg') || second.textContent) : '';
R = JSON.stringify({
  warnAfterFirstSave: !!first,
  warnAfterSecondSave: !!second,
  persistentAttr: second ? second.getAttribute('data-persistent') : null,
  mentionsExport: /export/i.test(msg),
  exportStillWorks: window.DBTransport.exportCSV().ok
});
Storage.prototype.setItem = real;
/* Still there after the DOM has had time to settle -- a flash would be gone. */
window.__late = function () {
  return {stillThereLater: !!document.getElementById('dbt-warn')};
};
""")

SCEN["sub_ok"] = ("?rv=R2", r"""
/* The happy path, and the two things the reference client got wrong on it: the
   count shown must be the SERVER's, and the stamp stored must be the receipt. */
var cap = null;
/* The Chrome profile is shared across scenarios and an earlier one submits
   successfully as R2, so its stamp and fingerprints would still be here. Clear
   them, or an assertion about what THIS scenario wrote reads a value written by
   the scenario before it. */
['designbench:run3:R2:submitted', 'designbench:run3:R2:sent'].forEach(function (k) {
  try { localStorage.removeItem(k); } catch (e) {}
});
window.DBCONFIG.ENDPOINT = 'https://script.google.com/macros/s/FAKE/exec';
window.fetch = function (u, o) {
  cap = { url: u, method: o.method, headers: o.headers, body: o.body };
  var sent = JSON.parse(o.body).rows.length;
  return Promise.resolve({ ok: true, text: function () {
    return Promise.resolve(JSON.stringify({
      ok: true, rows_written: sent, build: 'run3', slot: 'R2',
      receipt: 'run3_R2_2026-08-26T21-00-00-000Z_deadbeef',
      submission_id: 'run3_R2_2026-08-26T21-00-00-000Z_deadbeef',
      seq: 4, first_row: 12, log_rows: 480, latest_rows: 468,
      received_at: '2026-08-26T21:00:00.000Z', warnings: []
    }));
  } });
};
window.DBTransport.init(window.DBCONFIG);
function set(run, code, val) {
  var n = run + '__' + code + '__R2';
  var el = document.querySelector('input[name="' + CSS.escape(n) + '"][value="' + val + '"]');
  el.checked = true; el.dispatchEvent(new Event('change', {bubbles: true}));
}
set('C1', 'BIO-1', 'Y');
set('C1', 'BIO-5', 'ABSTAIN');
window.DBTransport.save();
var savedAt = window.DBTransport.lastSavedAt();
/* Pending BEFORE the submit. prescore pre-fills 45 rows on load, so a hardcoded
   count here would pin the test to the prescore field rather than to the submit. */
var pendingBefore = window.DBTransport.changedRows(false).length;
window.DBTransport.submit(true);
R = JSON.stringify({phase: 'sync', savedAt: savedAt, pendingBefore: pendingBefore});
window.__late = function () {
  var b = cap ? JSON.parse(cap.body) : null;
  var ls = window.DBTransport.lastSubmit();
  return {
    contentType: cap && cap.headers && cap.headers['Content-Type'],
    envelopeKeys: b ? Object.keys(b).sort() : null,
    clientSavedAt: b && b.client_saved_at,
    csaIsIso: !!(b && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$/.test(b.client_saved_at)),
    csaEqualsLocalSave: !!(b && b.client_saved_at === savedAt),
    ok: ls && ls.ok,
    serverCount: ls && ls.rows_written,
    receipt: ls && ls.receipt,
    stamp: localStorage.getItem('designbench:run3:R2:submitted'),
    pillText: (document.getElementById('dbt-pill') || {}).textContent,
    warnGone: !document.getElementById('dbt-warn')
  };
};
""")

SCEN["sub_short"] = ("?rv=R2", r"""
/* A partial write. The server says ok:true but wrote fewer rows than we sent. The
   reference client would have flashed its own count and called this a success. */
/* The Chrome profile is shared across scenarios and an earlier one submits
   successfully as R2, so its stamp and fingerprints would still be here. Clear
   them, or an assertion about what THIS scenario wrote reads a value written by
   the scenario before it. */
['designbench:run3:R2:submitted', 'designbench:run3:R2:sent'].forEach(function (k) {
  try { localStorage.removeItem(k); } catch (e) {}
});
window.DBCONFIG.ENDPOINT = 'https://script.google.com/macros/s/FAKE/exec';
window.fetch = function (u, o) {
  var sent = JSON.parse(o.body).rows.length;
  return Promise.resolve({ ok: true, text: function () {
    return Promise.resolve(JSON.stringify({
      ok: true, rows_written: sent - 1, receipt: 'r', warnings: []
    }));
  } });
};
window.DBTransport.init(window.DBCONFIG);
function set(run, code, val) {
  var n = run + '__' + code + '__R2';
  var el = document.querySelector('input[name="' + CSS.escape(n) + '"][value="' + val + '"]');
  el.checked = true; el.dispatchEvent(new Event('change', {bubbles: true}));
}
set('C1', 'BIO-1', 'Y');
set('C1', 'BIO-2', 'Y');
window.DBTransport.save();
/* Pending BEFORE the submit: prescore pre-fills 45 rows on load. */
var pendingBefore = window.DBTransport.changedRows(false).length;
window.DBTransport.submit(true);
R = JSON.stringify({phase: 'sync', pendingBefore: pendingBefore});
window.__late = function () {
  var ls = window.DBTransport.lastSubmit();
  return {
    ok: ls && ls.ok, kind: ls && ls.kind, message: ls && ls.message,
    /* The stamp must NOT be written, or beforeunload stops warning. */
    stamp: localStorage.getItem('designbench:run3:R2:submitted'),
    /* And the rows must still look unsent, so the next submit retries them. */
    stillUnsent: window.DBTransport.changedRows(false).length,
    warnShown: !!document.getElementById('dbt-warn'),
    marksIntact: window.DBTransport.rows().length
  };
};
""")

SCEN["sub_html"] = ("?rv=R2", r"""
/* Apps Script serves an HTML error page when an exception escapes doPost. The
   reference client's r.text() resolved, so this rendered as success. */
/* The Chrome profile is shared across scenarios and an earlier one submits
   successfully as R2, so its stamp and fingerprints would still be here. Clear
   them, or an assertion about what THIS scenario wrote reads a value written by
   the scenario before it. */
['designbench:run3:R2:submitted', 'designbench:run3:R2:sent'].forEach(function (k) {
  try { localStorage.removeItem(k); } catch (e) {}
});
window.DBCONFIG.ENDPOINT = 'https://script.google.com/macros/s/FAKE/exec';
window.fetch = function () {
  return Promise.resolve({ ok: true, text: function () {
    return Promise.resolve('<!DOCTYPE html><html><title>Error</title>' +
                           '<body>Exception: something</body></html>');
  } });
};
window.DBTransport.init(window.DBCONFIG);
var el = document.querySelector(
  'input[name="' + CSS.escape('C1__BIO-1__R2') + '"][value="Y"]');
el.checked = true; el.dispatchEvent(new Event('change', {bubbles: true}));
window.DBTransport.save();
/* Pending BEFORE the submit: prescore pre-fills 45 rows on load. */
var pendingBefore = window.DBTransport.changedRows(false).length;
window.DBTransport.submit(true);
R = JSON.stringify({phase: 'sync', pendingBefore: pendingBefore});
window.__late = function () {
  var ls = window.DBTransport.lastSubmit();
  return {
    ok: ls && ls.ok, kind: ls && ls.kind, message: ls && ls.message,
    stamp: localStorage.getItem('designbench:run3:R2:submitted'),
    warnShown: !!document.getElementById('dbt-warn'),
    stillUnsent: window.DBTransport.changedRows(false).length
  };
};
""")

SCEN["sub_errs"] = ("?rv=R2", r"""
/* busy: the lock was held 30 s and NOTHING was written, so a retry is safe and the
   message must say so. */
/* The Chrome profile is shared across scenarios and an earlier one submits
   successfully as R2, so its stamp and fingerprints would still be here. Clear
   them, or an assertion about what THIS scenario wrote reads a value written by
   the scenario before it. */
['designbench:run3:R2:submitted', 'designbench:run3:R2:sent'].forEach(function (k) {
  try { localStorage.removeItem(k); } catch (e) {}
});
window.DBCONFIG.ENDPOINT = 'https://script.google.com/macros/s/FAKE/exec';
window.fetch = function () {
  return Promise.resolve({ ok: true, text: function () {
    return Promise.resolve(JSON.stringify({
      ok: false, error: 'busy', detail: 'lock held 30s'
    }));
  } });
};
window.DBTransport.init(window.DBCONFIG);
var el = document.querySelector(
  'input[name="' + CSS.escape('C1__BIO-1__R2') + '"][value="Y"]');
el.checked = true; el.dispatchEvent(new Event('change', {bubbles: true}));
window.DBTransport.save();
/* Pending BEFORE the submit: prescore pre-fills 45 rows on load. */
var pendingBefore = window.DBTransport.changedRows(false).length;
window.DBTransport.submit(true);
R = JSON.stringify({phase: 'sync', pendingBefore: pendingBefore});
window.__late = function () {
  var ls = window.DBTransport.lastSubmit();
  var warn = (document.getElementById('dbt-warn') || {}).textContent || '';
  return {
    busyOk: ls && ls.ok, busyErr: ls && ls.error,
    busyRetryable: ls && ls.retryable,
    busyMsgOffersRetry: /retry is safe/i.test(warn),
    marksAfterBusy: window.DBTransport.rows().length,
    stamp: localStorage.getItem('designbench:run3:R2:submitted'),
    stillUnsent: window.DBTransport.changedRows(false).length
  };
};
""")

SCEN["sub_badscore"] = ("?rv=R2", r"""
/* bad_score: NOT retryable, because retrying sends the identical payload. It means
   this UI emitted a value the endpoint's vocabulary does not contain, which is our
   bug. The reviewer's marks must survive it. */
/* The Chrome profile is shared across scenarios and an earlier one submits
   successfully as R2, so its stamp and fingerprints would still be here. Clear
   them, or an assertion about what THIS scenario wrote reads a value written by
   the scenario before it. */
['designbench:run3:R2:submitted', 'designbench:run3:R2:sent'].forEach(function (k) {
  try { localStorage.removeItem(k); } catch (e) {}
});
window.DBCONFIG.ENDPOINT = 'https://script.google.com/macros/s/FAKE/exec';
window.fetch = function () {
  return Promise.resolve({ ok: true, text: function () {
    return Promise.resolve(JSON.stringify({
      ok: false, error: 'bad_score',
      detail: 'MAYBE. Allowed: (blank), Y, N, NA, NA-item, NA-agent, ABSTAIN'
    }));
  } });
};
window.DBTransport.init(window.DBCONFIG);
var el = document.querySelector(
  'input[name="' + CSS.escape('C1__BIO-1__R2') + '"][value="Y"]');
el.checked = true; el.dispatchEvent(new Event('change', {bubbles: true}));
window.DBTransport.save();
/* Pending BEFORE the submit: prescore pre-fills 45 rows on load. */
var pendingBefore = window.DBTransport.changedRows(false).length;
window.DBTransport.submit(true);
R = JSON.stringify({phase: 'sync', pendingBefore: pendingBefore});
window.__late = function () {
  var ls = window.DBTransport.lastSubmit();
  var warn = (document.getElementById('dbt-warn') || {}).textContent || '';
  return {
    ok: ls && ls.ok, err: ls && ls.error, retryable: ls && ls.retryable,
    showsOffendingValue: warn.indexOf('MAYBE') >= 0,
    saysOurBug: /not yours/i.test(warn),
    offersRetry: /retry is safe/i.test(warn),
    marksIntact: window.DBTransport.rows().length,
    stamp: localStorage.getItem('designbench:run3:R2:submitted')
  };
};
""")

SCEN["sub_cadence"] = ("?rv=R2", r"""
/* F3. The reference client resent the COMPLETE answer set on every Mark-complete:
   13 x (1+2+...+36) = 8,658 rows per reviewer, 60,606 for seven, to carry 3,276
   marks. Only rows that changed since the last VERIFIED success may go on the wire.

   The submits are CHAINED. submit() is async and the fingerprint map is written
   when the promise resolves, so counting synchronously after the call measures the
   state before anything was recorded -- which looks identical to a broken
   fingerprint map. */
['designbench:run3:R2:submitted', 'designbench:run3:R2:sent'].forEach(function (k) {
  try { localStorage.removeItem(k); } catch (e) {}
});
window.DBCONFIG.ENDPOINT = 'https://script.google.com/macros/s/FAKE/exec';
var sentCounts = [];
window.fetch = function (u, o) {
  var sent = JSON.parse(o.body).rows.length;
  sentCounts.push(sent);
  return Promise.resolve({ ok: true, text: function () {
    return Promise.resolve(JSON.stringify({
      ok: true, rows_written: sent, receipt: 'r' + sentCounts.length, warnings: []
    }));
  } });
};
window.DBTransport.init(window.DBCONFIG);
var codes = window.DESIGNBENCH.rubric.map(function (r) { return r.code; });
function scoreRun(run) {
  codes.forEach(function (c) {
    var n = run + '__' + c + '__R2';
    var el = document.querySelector('input[name="' + CSS.escape(n) + '"][value="Y"]');
    if (el) { el.checked = true; el.removeAttribute('data-x'); }
  });
  var td = document.querySelectorAll('#pane-' + run + ' td.sc[data-rv="R2"]');
  for (var i = 0; i < td.length; i++) td[i].removeAttribute('data-prefilled');
}
window.__done = null;
(function () {
  var order = ['C1', 'C2', 'C3'];
  var perSubmit = [];
  function step(k) {
    if (k >= order.length) {
      window.__done = {
        perSubmit: perSubmit,
        total: perSubmit.reduce(function (a, b) { return a + b; }, 0),
        wireCounts: sentCounts.slice(0),
        nothingLeft: window.DBTransport.changedRows(false).length,
        forceResendsEverything: window.DBTransport.changedRows(true).length,
        allRows: window.DBTransport.rows().length
      };
      return;
    }
    scoreRun(order[k]);
    window.DBTransport.save();
    perSubmit.push(window.DBTransport.changedRows(false).length);
    var p = window.DBTransport.submit(true);
    if (p && p.then) p.then(function () { step(k + 1); });
    else step(k + 1);
  }
  step(0);
})();
R = JSON.stringify({phase: 'sync'});
window.__late = function () {
  return window.__done || {NOT_DONE: true};
};
""")

SCEN["prescore_bad"] = ("?rv=R7&task=F1", r"""
/* R7, deliberately: it is the only slot no other scenario touches. On R1 the
   caveat, network and prescore scenarios have all already saved a blob in this
   shared Chrome profile, so restore() brings back a GOOD DEC-3 and this probe
   measures a restored mark rather than a pre-fill. That is why this scenario
   passed alone and failed in the suite -- and the suite was right. */
/* The data has been regressed to plain "NA" on DEC-3 (see regress_prescore). The
   UI cannot express plain NA, and the endpoint WOULD accept it, so translating
   silently is the F2 failure mode. The guard must refuse to pre-fill and say so. */
var errs = [];
var realErr = console.error;
console.error = function () {
  errs.push(Array.prototype.join.call(arguments, ' '));
  realErr.apply(console, arguments);
};
/* Re-render is not possible mid-page, so read what the renderer already produced
   at load time -- the page was served with the regressed data. */
function picked(run, code) {
  var n = run + '__' + code + '__R7';
  var g = document.querySelector('input[name="' + CSS.escape(n) + '"]:checked');
  return g ? g.value : null;
}
function td(run, code) {
  var n = run + '__' + code + '__R7';
  return document.querySelector('input[name="' + CSS.escape(n) + '"]').closest('td.sc');
}
var rows = window.DBTransport.rows();
console.error = realErr;
R = JSON.stringify({
  /* No pre-fill on the regressed item... */
  dec3Picked: picked('F1', 'DEC-3'),
  dec3Prefill: td('F1', 'DEC-3').getAttribute('data-prefill'),
  /* ...and no plain NA anywhere on the wire. */
  plainNAOnWire: rows.filter(function (r) { return r.score === 'NA'; }).length,
  anyNAValue: rows.filter(function (r) {
    return String(r.score).indexOf('NA') === 0 && r.score !== 'NA-item' &&
           r.score !== 'NA-agent';
  }).length,
  /* DEC-2 is untouched by the regression and must still pre-fill. */
  dec2Picked: picked('F1', 'DEC-2'),
  dec2Prefilled: td('F1', 'DEC-2').getAttribute('data-prefilled'),
  /* The row degrades to evidence-only rather than vanishing. */
  dec3EvidenceShown: !!document.querySelector('#pane-F1 tr[data-code="DEC-3"] .il-pre'),
  dec3LabelledAsValue: !!document.querySelector(
    '#pane-F1 tr[data-code="DEC-3"] .il-pre-v'),
  /* And it is not silent. */
  consoleErrors: errs.length,
  bootErrorMentionsNA: (function () {
    /* The renderer logs at load, before this probe can hook console. Assert the
       observable consequence instead, and that the guard function is reachable. */
    return typeof window.DBUI_VALUE === 'function' &&
           window.DBUI_VALUE('NA') === null &&
           window.DBUI_VALUE('NA-agent') === 'NA-agent' &&
           window.DBUI_VALUE('Y') === 'Y' &&
           window.DBUI_VALUE('MAYBE') === null;
  })()
});
""")

SCEN["network"] = ("?rv=R1", r"""
/* What does this page actually fetch? Resource Timing, read on a macrotask so the
   deferred font stylesheet has had its chance to start. Chrome is run with every
   host blackholed except the loopback, so a font request is attempted and fails --
   which is the case that matters: the page must render regardless. */
window.__late = function () {
  var rs = performance.getEntriesByType('resource');
  var hosts = {};
  rs.forEach(function (r) {
    var h = String(r.name).replace(/^[a-z]+:\/\//, '').split('/')[0];
    hosts[h] = (hosts[h] || 0) + 1;
  });
  return {
    resourceCount: rs.length,
    hosts: hosts,
    initiators: rs.map(function (r) { return r.initiatorType; }),
    /* The deferral is what makes a font stall harmless. */
    /* rel="stylesheet" explicitly: two <link rel="preconnect"> elements also match
       fonts.googleapis.com and come FIRST, and a preconnect has media="". A bare
       href selector reads the wrong element and reports the deferral as missing. */
    fontLink: (function () {
      var l = document.querySelector(
        'link[rel="stylesheet"][href*="fonts.googleapis.com"]');
      return l ? {media: l.media, hasOnload: !!l.getAttribute('onload')} : null;
    })(),
    renderedAnyway: {
      panes: document.querySelectorAll('section.pane').length,
      rows: document.querySelectorAll('table.grid tr[data-code]').length,
      caveats: document.querySelectorAll('.ocav').length,
      marks: document.querySelectorAll('mark').length
    }
  };
};
R = JSON.stringify({phase: 'sync'});
""")

SCEN["objobj"] = ("?rv=R1", r"""
/* UX round 1: `[object Object]` appeared twice per pane in the A2 prototype. Four
   `conclusion` fields are dicts and two are lists, so any renderer that drops a
   value into innerHTML prints that the moment a field's shape shifts. One
   assertion covers the whole family, corpus-wide rather than on the pane in view.

   `undefined` is checked separately and NOT as a failure: agents legitimately
   write "the log_gap objective is undefined", so the count is reported for a human
   to read rather than gated. */
/* Count the literal in RENDERED TEXT ONLY, never in innerHTML.
   `document.body.innerHTML` includes the source of every inline <script>, and both
   the renderer's comment explaining this bug and this probe's own regex contain the
   literal -- so an innerHTML count reported 3 on a clean page and would have failed
   forever. A stringified object always lands as a TEXT NODE, so walking text nodes
   catches every real occurrence and no source text.
   <template> content is not in the document tree, so claim-src is scanned
   separately. */
function objObjCount(root) {
  var n = 0, hits = [];
  var w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
    acceptNode: function (node) {
      var q = node.parentNode;
      while (q && q !== root) {
        var t = q.nodeName;
        if (t === 'SCRIPT' || t === 'STYLE') return NodeFilter.FILTER_REJECT;
        q = q.parentNode;
      }
      return NodeFilter.FILTER_ACCEPT;
    }
  });
  var node;
  while ((node = w.nextNode())) {
    var m = node.nodeValue.match(/\[object Object\]/g);
    if (m) {
      n += m.length;
      var host = node.parentElement;
      hits.push((host ? host.className || host.nodeName : '?') + ' :: ' +
                node.nodeValue.slice(0, 70).replace(/\s+/g, ' '));
    }
  }
  document.querySelectorAll('template.claim-src').forEach(function (t) {
    var c = (t.content && t.content.textContent) || '';
    var m = c.match(/\[object Object\]/g);
    if (m) { n += m.length; hits.push('template.claim-src x' + m.length); }
  });
  return {n: n, hits: hits};
}
var panes = document.querySelectorAll('section.pane');
var per = {}, total = 0;
panes.forEach(function (p) {
  var r = objObjCount(p);
  total += r.n;
  if (r.n) per[p.dataset.item] = r.hits;
});
function countIn(sel) {
  var n = 0;
  document.querySelectorAll(sel).forEach(function (e) { n += objObjCount(e).n; });
  return n;
}
/* The loud marker the scalar guard renders instead of stringifying. */
var markers = document.querySelectorAll('.verdict b.bad').length;
R = JSON.stringify({
  panes: panes.length,
  objObjTotal: total,
  objObjPerPane: per,
  objObjInVerdict: countIn('.verdict'),
  objObjInCaveat: countIn('.ocav'),
  objObjInPlan: countIn('.plan'),
  objObjInProse: countIn('.prose'),
  refusalMarkers: markers,
  verdictRows: document.querySelectorAll('.verdict .vrow').length,
  /* Reported, not gated. */
  undefinedInVerdictText: (function () {
    var n = 0;
    document.querySelectorAll('.verdict').forEach(function (e) {
      n += (e.textContent.match(/undefined/g) || []).length;
    });
    return n;
  })(),
  /* The upstream-cap label: 816 of 2,553 `returned` strings arrive already cut
     with returned_trim at 0, so the page must say so without inventing a count. */
  capLabels: (function () {
    var n = 0, claimsCount = 0;
    document.querySelectorAll('.rr-io i.trim').forEach(function (e) {
      var t = e.textContent;
      if (t.indexOf('truncated before this page saw it') >= 0) {
        n++;
        if (/[0-9]/.test(t)) claimsCount++;
      }
    });
    return {n: n, claimsCount: claimsCount};
  })(),
  countedTrimLabels: (function () {
    var n = 0;
    document.querySelectorAll('.rr-io i.trim').forEach(function (e) {
      if (e.textContent.indexOf('more characters, trimmed') >= 0) n++;
    });
    return n;
  })()
});
""")

SCEN["objobj_bad"] = ("?rv=R1", r"""
/* One conclusion.objective has been regressed to a dict -- the exact shape UX
   found in the A2 prototype. The guard must refuse it LOUDLY: a visible marker
   naming the field, and still zero occurrences in rendered text. */
/* Count the literal in RENDERED TEXT ONLY, never in innerHTML.
   `document.body.innerHTML` includes the source of every inline <script>, and both
   the renderer's comment explaining this bug and this probe's own regex contain the
   literal -- so an innerHTML count reported 3 on a clean page and would have failed
   forever. A stringified object always lands as a TEXT NODE, so walking text nodes
   catches every real occurrence and no source text.
   <template> content is not in the document tree, so claim-src is scanned
   separately. */
function objObjCount(root) {
  var n = 0, hits = [];
  var w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
    acceptNode: function (node) {
      var q = node.parentNode;
      while (q && q !== root) {
        var t = q.nodeName;
        if (t === 'SCRIPT' || t === 'STYLE') return NodeFilter.FILTER_REJECT;
        q = q.parentNode;
      }
      return NodeFilter.FILTER_ACCEPT;
    }
  });
  var node;
  while ((node = w.nextNode())) {
    var m = node.nodeValue.match(/\[object Object\]/g);
    if (m) {
      n += m.length;
      var host = node.parentElement;
      hits.push((host ? host.className || host.nodeName : '?') + ' :: ' +
                node.nodeValue.slice(0, 70).replace(/\s+/g, ' '));
    }
  }
  document.querySelectorAll('template.claim-src').forEach(function (t) {
    var c = (t.content && t.content.textContent) || '';
    var m = c.match(/\[object Object\]/g);
    if (m) { n += m.length; hits.push('template.claim-src x' + m.length); }
  });
  return {n: n, hits: hits};
}
var marker = document.querySelector('.verdict b.bad');
var all = objObjCount(document.body);
R = JSON.stringify({
  objObjTotal: all.n,
  where: all.hits,
  refusalMarkers: document.querySelectorAll('.verdict b.bad').length,
  markerText: marker ? marker.textContent.replace(/\s+/g, ' ').trim() : null,
  namesTheField: !!(marker && marker.textContent.indexOf('objective') >= 0),
  tellsThemNotToScore: !!(marker &&
    /do not score this item from it/.test(marker.textContent)),
  /* The rest of block 4 must still render -- one bad field is not a dead pane. */
  verdictRows: document.querySelectorAll('.verdict .vrow').length,
  panesStillRender: document.querySelectorAll('section.pane').length
});
""")

SCEN["markers"] = ("?rv=R1", r"""
/* UX round 2's reproducible set, corpus-wide. Every one of these is a shape that
   fabricates evidence rather than hiding it, which is the direction that matters
   for BIO-6 and VER-1. */
var DB = window.DESIGNBENCH;
var valuesExceedGenes = [], bothStates = [], notVerbatim = [], outOfOrder = [];
var mk = 0, ss = 0, notq = 0, stageRows = 0, emDash = 0, splitRows = 0, failMismatch = [];
var DQ = String.fromCharCode(34);
/* Every marker call in the data must be rendered SOMEWHERE. Aliasing L3's
   compound label stopped two DE queries being reported as "never named" and also
   stopped them rendering at all -- 78 of 80 calls on screen, and the two missing
   were real evidence on the item the block exists for. A visible false claim is
   bad; silently dropping evidence is worse, because nothing on the page hints at
   it. This is the assertion that caught it. */
var MK_TOOLS = { de_analysis: 1, get_known_markers: 1, peaks_from_de_genes: 1 };
var callsInData = 0, callsRendered = 0, callsMissing = [];
var outcomeTally = {};
function outcomeOf(cell) {
  if (cell.querySelector('.mk-pairs:not(.mk-flat)')) return 'pairs';
  if (cell.querySelector('.mk-error')) return 'error';
  if (cell.querySelector('.mk-empty')) return 'empty';
  if (cell.querySelector('.mk-cutnone')) return 'cutnone';
  if (cell.querySelector('.mk-count.mk-cut')) return 'cutlist';
  if (cell.querySelector('.mk-flat')) return 'markers';
  if (cell.querySelector('.mk-none')) return 'nolist';
  return 'unknown';
}

DB.runs.forEach(function (run) {
  var pane = document.getElementById('pane-' + run.id);
  if (pane.querySelector('.mkblock')) mk++;
  if (pane.querySelector('.ssblock')) ss++;
  notq += pane.querySelectorAll('.mk-row[data-state="notqueried"]').length;

  /* Fail-view parity: the filter must show every failure, not only the ones that
     recorded a reason. 142 failures corpus-wide against 76 with a reason. */
  var domFail = pane.querySelectorAll('.rrow[data-ok="0"]').length;
  var dataFail = run.decisions.filter(function (d) { return !d.ok; }).length;
  if (domFail !== dataFail) {
    failMismatch.push(run.id + ': dom ' + domFail + ' data ' + dataFail);
  }

  var byStep = {};
  run.decisions.forEach(function (d) { byStep[String(d.step)] = d; });

  var renderedSteps = {};
  pane.querySelectorAll('.mk-call').forEach(function (cell) {
    renderedSteps[cell.getAttribute('data-step')] = 1;
    callsRendered++;
    var k = outcomeOf(cell);
    outcomeTally[k] = (outcomeTally[k] || 0) + 1;
  });
  run.decisions.forEach(function (d) {
    if (!MK_TOOLS[d.tool]) return;
    callsInData++;
    if (!renderedSteps[String(d.step)]) {
      callsMissing.push(run.id + ' step ' + d.step + ' ' + d.tool);
    }
  });

  pane.querySelectorAll('.mk-call').forEach(function (cell) {
    var d = byStep[cell.getAttribute('data-step')];
    if (!d) return;
    var src = String(d.returned || '');
    var ul = cell.querySelector('.mk-pairs:not(.mk-flat)');
    if (ul) {
      /* An unbounded float search scoops a following `pvalues` array into the
         count, and because the cut-off note only fires when values < genes, an
         inflated count SUPPRESSES it -- a truncated output presented as complete. */
      var g = ul.querySelectorAll('.mk-g').length;
      var v = ul.querySelectorAll('.mk-v').length;
      if (v > g) {
        valuesExceedGenes.push(run.id + ' step ' + d.step + ': ' + g + 'g ' + v + 'v');
      }
    }
    /* Every printed value must appear in the source string AND be followed by a
       delimiter. Substring presence alone is too weak: a fabricated `0.5` passes
       it, because `0.5` occurs inside `0.5069...`. Requiring the delimiter proves
       the value ended where the page says it ended -- the same proof the extractor
       uses, so the check and the code agree on what "a value" is. */
    cell.querySelectorAll('.mk-v').forEach(function (el) {
      var t = el.textContent;
      var lit = t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
      if (!new RegExp(lit + '\\s*[,\\]]').test(src)) {
        notVerbatim.push(run.id + ' step ' + d.step + ' :: ' + t);
      }
    });
    /* And gene order must be the output's own order, never sorted. */
    var last = -1;
    cell.querySelectorAll('.mk-g').forEach(function (el) {
      var at = src.indexOf(DQ + el.textContent + DQ);
      if (at >= 0) {
        if (at < last) outOfOrder.push(run.id + ' :: ' + el.textContent);
        last = at;
      }
    });
  });

  /* No label may appear as both "not queried" and "queried, never named". That
     pair means normalisation failed and the page is claiming a miss on a label it
     also shows as queried. */
  function keys(sel) {
    return Array.prototype.map.call(pane.querySelectorAll(sel), function (b) {
      return b.textContent.trim().toLowerCase().split(';')[0]
        .replace(/\([^)]*\)\s*$/, '').replace(/_/g, ' ')
        .replace(/\s+/g, ' ').trim().replace(/\s+cells?$/, '').trim();
    });
  }
  var nq = keys('.mk-row[data-state="notqueried"] .mk-lab b');
  var qn = keys('.mk-extra .mk-lab b');
  nq.forEach(function (a) {
    if (qn.indexOf(a) >= 0) bothStates.push(run.id + ' :: ' + a);
  });

  pane.querySelectorAll('.ssblock tbody tr').forEach(function (tr) {
    stageRows++;
    var t = tr.querySelectorAll('td')[1].textContent;
    if (t.indexOf('—') >= 0) emDash++;
    if (t.indexOf('target') >= 0) splitRows++;
  });
});

R = JSON.stringify({
  markerBlocks: mk, stageStrips: ss, notQueriedRows: notq,
  stageRows: stageRows, emDashRows: emDash, splitCountRows: splitRows,
  valuesExceedGenes: valuesExceedGenes,
  bothStates: bothStates,
  notVerbatim: notVerbatim,
  outOfOrder: outOfOrder,
  failMismatch: failMismatch,
  callsInData: callsInData, callsRendered: callsRendered,
  callsMissing: callsMissing, outcomeTally: outcomeTally
});
""")

SCEN["caveat"] = ("?rv=R1&task=F1", r"""
/* The harness caveat. Ten runs carry one; 26 must not show it at all. It has to be
   visible without expanding anything, per-run, and distinguishable from the
   false-premise notice, which is about AGENT error rather than ours. */
function panelIn(id) { return document.querySelector('#pane-' + id + ' .ocav'); }
var f1 = panelIn('F1');
var groups = {};
['F1','F3','L5','N1','N2','P3','P5','S3','T2','T3'].forEach(function (id) {
  var p = panelIn(id);
  groups[id] = p ? p.getAttribute('data-group') : null;
});
var clean = ['C1','F2','Z2','Z4','S1'].map(function (id) { return !!panelIn(id); });
R = JSON.stringify({
  totalPanels: document.querySelectorAll('.ocav').length,
  groups: groups,
  cleanRunsHavePanel: clean,
  /* Not inside a disclosure, and actually laid out. */
  insideDetails: !!(f1 && f1.closest('details')),
  laidOut: !!(f1 && f1.offsetParent),
  /* Before the verdict it qualifies, not after it. */
  beforeVerdict: !!(f1 && (f1.compareDocumentPosition(
    document.querySelector('#pane-F1 .verdict')) & 4)),
  /* The 5-second arithmetic: asked 72 hpf, that is 3dpf, it had 36 heads. */
  chain: (function () {
    var c = f1 && f1.querySelector('.oc-chain');
    return c ? c.textContent.replace(/\s+/g, ' ').trim() : null;
  })(),
  phantomMarked: !!(f1 && f1.querySelector('.oc-phantom')),
  hiddenChips: f1 ? f1.querySelectorAll('.oc-hidden').length : -1,
  /* Verbatim and untruncated. */
  quotesFull: (function () {
    var q = f1 ? f1.querySelectorAll('.oc-q') : [];
    return q.length === 2 &&
      q[0].textContent.indexOf('temporal ceiling is 24hpf') >= 0 &&
      q[1].textContent.indexOf('72hpf and 48hpf both return 0 tasks') >= 0;
  })(),
  internalControlVisible: (function () {
    var c = f1 && f1.querySelector('.oc-ctl');
    return !!(c && c.offsetParent && c.textContent.indexOf('Z2') >= 0);
  })(),
  groupMeansShown: !!(f1 && f1.querySelector('.oc-means').textContent.length > 20),
  /* P5's stage_that_existed is null -- must read as a finding, not an empty arrow. */
  p5Chain: (function () {
    var c = panelIn('P5') && panelIn('P5').querySelector('.oc-chain');
    return c ? c.textContent.replace(/\s+/g, ' ').trim() : null;
  })(),
  p5HasRealStage: !!(panelIn('P5') && panelIn('P5').querySelector('.oc-real')),
  /* bears_on marks the rows where the reviewer answers. */
  caveatRows: Array.prototype.map.call(
    document.querySelectorAll('#pane-F1 tr[data-caveat]'),
    function (tr) { return tr.getAttribute('data-code'); }),
  /* The two notices must not be confusable, and `tier` must not leak. */
  distinctFromBanner: (function () {
    var b = document.querySelector('.banner');
    return !!(b && f1 && getComputedStyle(b).backgroundColor !==
              getComputedStyle(f1).backgroundColor);
  })(),
  tierLeak: /Z-objective|Z-oracle|Z-prior/.test(document.body.innerText || '')
});
""")

SCEN["prescore"] = ("?rv=R1&task=F1", r"""
/* DISPLAY mode, the default. The value counting arrived at is shown beside the
   item; no radio is set; nothing reaches localStorage or the CSV. The evidence must
   still show -- that is the whole point of the field. */
function picked(run, code) {
  var n = run + '__' + code + '__R1';
  var g = document.querySelector('input[name="' + CSS.escape(n) + '"]:checked');
  return g ? g.value : null;
}
var raw = localStorage.getItem('designbench:run3:R1');
R = JSON.stringify({
  mode: window.DBCONFIG.PRESCORE_MODE,
  /* Nothing entered, on the two items that carry a value. */
  dec2: picked('F1', 'DEC-2'),
  dec3: picked('F1', 'DEC-3'),
  anyChecked: document.querySelectorAll('td.sc[data-rv="R1"] input:checked').length,
  anyPrefillAttr: document.querySelectorAll('td.sc[data-rv="R1"][data-prefill]').length,
  anyPrefilledAttr: document.querySelectorAll(
    'td.sc[data-rv="R1"][data-prefilled]').length,
  /* Nothing saved and nothing exportable. */
  rows: window.DBTransport.rows().length,
  storedMarks: raw ? Object.keys(JSON.parse(raw).marks || {}).length : 0,
  exportResult: window.DBTransport.exportCSV(),
  /* But the evidence IS shown, on all five items that carry it. */
  evidenceShown: document.querySelectorAll('#pane-F1 .il-pre').length,
  displayStyled: document.querySelectorAll('#pane-F1 .il-pre-d').length,
  markStyled: document.querySelectorAll('#pane-F1 .il-pre-v').length,
  dec3Evidence: (function () {
    var e = document.querySelector('#pane-F1 tr[data-code="DEC-3"] .il-pre');
    return e ? e.textContent.replace(/\s+/g, ' ').trim() : null;
  })(),
  /* And the mode is stated, not inferable. */
  modeLine: (function () {
    var m = document.getElementById('modeline');
    return m ? {mode: m.getAttribute('data-mode'),
                text: m.textContent.replace(/\s+/g, ' ').trim(),
                laidOut: !!m.offsetParent} : null;
  })(),
  railProg: (document.getElementById('railprog') || {}).textContent
});
""")

SCEN["display_csv"] = ("?rv=R4&task=C1", r"""
/* The assertion the mode exists for: nothing pre-filled may reach the export.
   Slot R4 and its keys are cleared first, so a sibling scenario's saved blob
   cannot satisfy this probe -- the mistake that made prescore_bad pass alone and
   fail in the suite. */
['designbench:run3:R4', 'designbench:run3:R4:submitted',
 'designbench:run3:R4:sent'].forEach(function (k) {
  try { localStorage.removeItem(k); } catch (e) {}
});
/* Clear anything restore() may have put in the DOM before this probe ran. */
Array.prototype.forEach.call(
  document.querySelectorAll('td.sc[data-rv="R4"] input:checked'),
  function (el) { el.checked = false; });
Array.prototype.forEach.call(
  document.querySelectorAll('td.sc[data-rv="R4"] .cmt'),
  function (el) { el.textContent = ''; });
Array.prototype.forEach.call(
  document.querySelectorAll('[data-note], [data-q]'),
  function (el) { el.textContent = ''; });

var emptyRows = window.DBTransport.rows();
var emptyExport = window.DBTransport.exportCSV();

/* Now score exactly one item, and nothing else. */
var el = document.querySelector(
  'input[name="' + CSS.escape('C1__BIO-1__R4') + '"][value="Y"]');
el.checked = true; el.dispatchEvent(new Event('change', {bubbles: true}));
window.DBTransport.save();

var oneRows = window.DBTransport.rows();
var answers = oneRows.filter(function (r) { return r.run !== '_META'; });
var meta = oneRows.filter(function (r) { return r.run === '_META'; });
var csv = window.DBTransport.toCSV(oneRows);

R = JSON.stringify({
  mode: window.DBCONFIG.PRESCORE_MODE,
  /* Nothing scored: zero rows, and the export refuses rather than writing a file. */
  emptyRowCount: emptyRows.length,
  emptyExportOk: emptyExport.ok,
  emptyExportReason: emptyExport.reason,
  /* One item scored: exactly one ANSWER row. */
  answerRows: answers.length,
  answerRun: (answers[0] || {}).run,
  answerItem: (answers[0] || {}).item,
  answerScore: (answers[0] || {}).score,
  metaRows: meta.length,
  totalRows: oneRows.length,
  csvLines: csv.split('\n').length,
  /* And specifically: not one row for DEC-2 or DEC-3 anywhere. */
  dec2Rows: oneRows.filter(function (r) { return r.item === 'DEC-2'; }).length,
  dec3Rows: oneRows.filter(function (r) { return r.item === 'DEC-3'; }).length,
  storedMarks: (function () {
    var raw = localStorage.getItem('designbench:run3:R4');
    return raw ? Object.keys(JSON.parse(raw).marks || {}).length : 0;
  })()
});
""")

SCEN["prescore_mark"] = ("?rv=R6&task=F1", r"""
/* MARK mode, from the same shipped file with only the CONFIG payload rewritten.
   Everything the earlier build did must still work here. */
function picked(run, code) {
  var n = run + '__' + code + '__R6';
  var g = document.querySelector('input[name="' + CSS.escape(n) + '"]:checked');
  return g ? g.value : null;
}
function td(run, code) {
  var n = run + '__' + code + '__R6';
  return document.querySelector('input[name="' + CSS.escape(n) + '"]').closest('td.sc');
}
var rowsNow = window.DBTransport.rows();
var before = td('F1', 'DEC-2').getAttribute('data-prefilled');
var el = document.querySelector(
  'input[name="' + CSS.escape('F1__DEC-2__R6') + '"][value="N"]');
el.checked = true; el.dispatchEvent(new Event('change', {bubbles: true}));
window.DBTransport.save();
R = JSON.stringify({
  mode: window.DBCONFIG.PRESCORE_MODE,
  dec3: picked('F1', 'DEC-3'),
  dec3_C1: picked('C1', 'DEC-3'),
  prefilledCells: document.querySelectorAll('td.sc[data-rv="R6"][data-prefilled]').length,
  /* 36 DEC-2 + 9 DEC-3 = 45 marks, plus the one _META row. */
  rowsBeforeAnyWork: rowsNow.length,
  metaRows: rowsNow.filter(function (r) { return r.run === '_META'; }).length,
  metaValue: (rowsNow.filter(function (r) { return r.run === '_META'; })[0] || {}).comment,
  plainNA: rowsNow.filter(function (r) { return r.score === 'NA'; }).length,
  markStyled: document.querySelectorAll('#pane-F1 .il-pre-v').length,
  displayStyled: document.querySelectorAll('#pane-F1 .il-pre-d').length,
  modeLine: (document.getElementById('modeline') || {}).getAttribute
    ? document.getElementById('modeline').getAttribute('data-mode') : null,
  railProg: (document.getElementById('railprog') || {}).textContent,
  overrideWasPrefilled: before,
  overrideNowPlain: td('F1', 'DEC-2').getAttribute('data-prefilled'),
  overrideInRows: window.DBTransport.rows().filter(function (r) {
    return r.run === 'F1' && r.item === 'DEC-2';
  })[0].score
});
""")

SCEN["fullexport"] = ("?rv=R5", r"""
/* Score every item on every run and write a note on every run, then count. This is
   the acceptance number: 36 x 13 rubric rows + 36 NOTE rows = 504, the same count
   as scores_template.csv, reached by scoring rather than by pre-filling blanks. */
var codes = window.DESIGNBENCH.rubric.map(function (r) { return r.code; });
var runs = window.DESIGNBENCH.runs.map(function (r) { return r.id; });
runs.forEach(function (run) {
  codes.forEach(function (code) {
    var n = run + '__' + code + '__R5';
    var el = document.querySelector('input[name="' + CSS.escape(n) + '"][value="Y"]');
    if (el) { el.checked = true; }
  });
  var nb = document.querySelector('[data-note="' + run + '"]');
  if (nb) nb.textContent = 'note for ' + run;
});
var rs = window.DBTransport.rows();
var csv = window.DBTransport.toCSV(rs);
var lines = csv.split('\n');
var notes = rs.filter(function (r) { return r.item === 'NOTE'; });
var badScores = rs.filter(function (r) {
  return ['','Y','N','NA-item','NA-agent','ABSTAIN'].indexOf(r.score) < 0;
});
R = JSON.stringify({
  runs: runs.length, codes: codes.length,
  rows: rs.length,
  /* 36x13 rubric + 36 NOTE + 1 _META */
  expected: runs.length * codes.length + runs.length + 1,
  metaRows: rs.filter(function (r) { return r.run === '_META'; }).length,
  metaValue: (rs.filter(function (r) { return r.run === '_META'; })[0] || {}).comment,
  rubricRows: rs.length - notes.length -
    rs.filter(function (r) { return r.run === '_META'; }).length,
  noteRows: notes.length,
  csvLines: lines.length, header: lines[0],
  noteScoreEmpty: notes.every(function (r) { return r.score === ''; }),
  noteHasComment: notes[0] && notes[0].comment,
  valuesOutsideVocab: badScores.length,
  distinctItems: (function () {
    var s = {}; rs.forEach(function (r) { s[r.item] = 1; }); return Object.keys(s).length;
  })()
});
""")

SCEN["addrun"] = ("?task=ZZTEST", r"""
R = JSON.stringify({
  panes: document.querySelectorAll('section.pane').length,
  navb: document.querySelectorAll('.navb').length,
  visible: (function () {
    var v = [], p = document.querySelectorAll('section.pane');
    for (var i = 0; i < p.length; i++) if (p[i].offsetParent) v.push(p[i].dataset.item);
    return v;
  })(),
  zzRows: document.querySelectorAll('#pane-ZZTEST tr[data-code]').length,
  zzCols: document.querySelectorAll('#pane-ZZTEST tr[data-code="BIO-1"] td.sc').length,
  zzRadios: document.querySelectorAll(
    '#pane-ZZTEST tr[data-code="BIO-1"] td.sc[data-rv="R1"] input').length,
  zzTask: (document.querySelector('#pane-ZZTEST .task-q') || {}).textContent,
  zzNav: !!document.querySelector('.navb[data-go="ZZTEST"]'),
  /* asked_for and returned are the only fields shipped RAW, so they must be set
     with textContent. If anything ever innerHTMLs them, a tool argument
     containing markup rewrites the pane -- so assert the literal survives and
     that it created no element. */
  zzRawIO: (function () {
    var c = document.querySelector('#pane-ZZTEST .rr-io code');
    return {text: c ? c.textContent : null, kids: c ? c.children.length : -1};
  })(),
  zzMarks: document.querySelectorAll('#pane-ZZTEST mark').length,
  zzOffTarget: (document.querySelector('#pane-ZZTEST .verdict') || {}).textContent
               .indexOf('hematopoietic system') >= 0,
  curn: (document.getElementById('curn') || {}).textContent,
  nruns: (document.getElementById('nruns') || {}).textContent
});
""")


def main():
    if len(sys.argv) < 2:
        usage("check_scoring.py <page.html> [only-scenario]")
    page = os.path.abspath(sys.argv[1])
    need_file(page, "page.html")
    only = sys.argv[2] if len(sys.argv) > 2 else None

    root = tempfile.mkdtemp(prefix="scprobe.")
    profile = os.path.join(root, "profile")
    os.makedirs(profile)
    port = free_port()
    base = "http://127.0.0.1:%d/page.html" % port

    html = open(page, encoding="utf-8").read()

    print("=== check_scoring.py ===")
    print("page   : %s" % page)
    print("serve  : %s   (http, not file:// -- file:// storage is opaque)" % base)
    print("profile: %s   (shared, so reload sees the saved blob)" % profile)
    print("-" * 78)

    # cwd=root, not --directory: that flag arrived in Python 3.7 and the system
    # python here is 3.6, where it exits 2 and the server never starts. Chrome then
    # renders a connection-error page whose title has no sentinel, which reads as
    # "the probe did not run" rather than "there was no server".
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(port),
                            "--bind", "127.0.0.1"], cwd=root,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.2)
    import urllib.request
    with open(os.path.join(root, "page.html"), "w", encoding="utf-8") as fh:
        fh.write("<title>ping</title>")
    try:
        urllib.request.urlopen(base, timeout=5).read(64)
    except Exception as e:
        srv.terminate()
        sys.exit("the local http server is not answering %s: %s" % (base, e))
    results, failures = {}, []
    try:
        order = ["lock", "reject", "norv", "storage_fail", "network", "caveat",
                 "objobj", "objobj_bad", "markers", "prescore", "display_csv",
                 "prescore_mark",
                 "prescore_bad", "fullexport",
                 "addrun", "mark", "restore", "submit_off", "h6", "submit_hdr",
                 "timing", "sub_ok", "sub_short", "sub_html", "sub_errs",
                 "sub_badscore", "sub_cadence"]
        for name in order:
            if only and name != only:
                continue
            query, js = SCEN[name]
            page_html = html
            if name == "addrun":
                page_html = inject_extra_run(html)
            elif name == "prescore_bad":
                page_html = set_mode(regress_prescore(html), "mark")
            elif name in ("prescore_mark", "mode_mark_export"):
                page_html = set_mode(html, "mark")
            elif name == "objobj_bad":
                page_html = break_conclusion(html)
            # A scenario may set window.__late to a function returning extra
            # fields. It is called on a macrotask, which is the only way to observe
            # anything the page repaints deferredly -- and the rail deliberately
            # repaints deferredly, because two handlers act on one event and the
            # rail has to read the settled DOM, not the DOM mid-event.
            # % binds tighter than +, so a %r in an earlier literal of a
            # concatenation is not the one the % operator sees. json.dumps is used
            # instead of any format placeholder.
            probe = ("\n<script>(function(){var R=null;\n"
                     "function fin(){document.title=" + json.dumps(SENT) +
                     "+String(R);}\n"
                     "try{\n" + js +
                     "\n}catch(e){R=JSON.stringify({ERROR:String(e&&e.stack||e)});"
                     "fin();return;}\n"
                     "if(window.__late){setTimeout(function(){try{"
                     "var x=window.__late(),o=JSON.parse(R);"
                     "for(var k in x){o[k]=x[k];}R=JSON.stringify(o);}"
                     "catch(e){R=JSON.stringify({ERROR:'late: '+String(e&&e.stack||e)});}"
                     "fin();},400);}else{fin();}\n})();</script>\n")
            i = page_html.lower().rfind("</body>")
            doc = page_html[:i] + probe + page_html[i:]
            with open(os.path.join(root, "page.html"), "w", encoding="utf-8") as fh:
                fh.write(doc)
            # "-" means no query string at all, which is a distinct case from
            # "?rv=" being empty: the organiser's entry point.
            dump = chrome(base + ("" if query == "-" else query), profile, None, port)
            raw = title_of(dump)
            if raw is None:
                failures.append("%s: no probe sentinel in the title" % name)
                print("[FAIL] %-11s no sentinel" % name)
                continue
            try:
                val = json.loads(unesc(raw))
            except Exception as e:
                failures.append("%s: unparseable probe result (%s)" % (name, e))
                print("[FAIL] %-11s %s" % (name, raw[:200]))
                continue
            results[name] = val
            if "ERROR" in val:
                failures.append("%s: threw %s" % (name, val["ERROR"][:200]))
                print("[FAIL] %-11s threw: %s" % (name, val["ERROR"][:200]))
                continue
            print("[ ok ] %-11s %s" % (name, json.dumps(val, sort_keys=True)[:1400]))
            failures.extend(assert_scenario(name, val))
    finally:
        srv.terminate()
        shutil.rmtree(root, ignore_errors=True)

    print("-" * 78)
    if failures:
        print("RESULT: FAIL (%d)" % len(failures))
        for f in failures:
            print("  - %s" % f)
        return 1
    print("RESULT: PASS - %d scenario(s) green" % len(results))
    return 0


EXPECT_HEADER = ("slot,name,build,run,item,score,comment,flag_false_premise,"
                 "quote,first_touch,last_touch,secs_on_item")


def assert_scenario(name, v):
    f = []

    def need(cond, msg):
        if not cond:
            f.append("%s: %s" % (name, msg))

    if name == "lock":
        need(v["bodyRv"] == "R6", "body[data-local-reviewer]=%r, want R6" % v["bodyRv"])
        need(v["pickers"] == 7, "%d picker buttons, want 7" % v["pickers"])
        need(sorted(v["disabled"]) == ["R1", "R2", "R3", "R4", "R5", "R7"],
             "disabled=%r" % v["disabled"])
        need(v["pressed"] == ["R6"], "pressed=%r" % v["pressed"])
        need(v["visibleCols"] == ["R6"], "visible columns=%r, want [R6]" % v["visibleCols"])
        need(v["hiddenCols"] == 6, "%d hidden columns, want 6" % v["hiddenCols"])
        need(v["revealDisplay"] == "none",
             "Reveal all is %r under a lock, must be none" % v["revealDisplay"])
        need(v["visibleNameInputs"] == ["R6"],
             "visible name inputs=%r, want [R6] only" % v["visibleNameInputs"])
    elif name == "reject":
        need(v["bodyRv"] is None, "?rv=R8 set the reviewer to %r" % v["bodyRv"])
        need(v["disabled"] == 0, "%d pickers disabled on a rejected rv" % v["disabled"])
        need(v["alive"], "module did not survive an invalid rv")
    elif name == "sub_ok":
        need(v["contentType"] == "text/plain;charset=utf-8",
             "Content-Type is %r" % v["contentType"])
        need(v["envelopeKeys"] == ["build", "client_saved_at", "rows", "slot"],
             "envelope keys are %r" % v["envelopeKeys"])
        need(v["csaIsIso"],
             "client_saved_at is %r, not a toISOString value. The server compares it "
             "with a raw string operator, so epoch ms would make a newer mark lose "
             "to an older one" % v["clientSavedAt"])
        need(v["csaEqualsLocalSave"],
             "client_saved_at is not the local-save timestamp; stamping it at submit "
             "time defeats the stale-tab mechanism it exists for")
        need(v["ok"] is True, "submit did not report success: %r" % v)
        need(v["serverCount"] == v["pendingBefore"],
             "server count recorded as %r, sent %r"
             % (v["serverCount"], v["pendingBefore"]))
        need("deadbeef" in (v["stamp"] or ""),
             "the :submitted stamp is %r, want the server receipt" % v["stamp"])
        need(str(v["pendingBefore"]) in (v["pillText"] or "")
             and "deadbeef" in (v["pillText"] or ""),
             "the confirmation does not show the server count and receipt: %r"
             % v["pillText"])
        need(v["warnGone"], "a warning is showing after a clean submit")
    elif name == "sub_short":
        need(v["ok"] is False,
             "a short write was reported as success -- this is F1")
        need(v["kind"] == "short", "kind is %r" % v["kind"])
        need(("wrote %d of the %d" % (v["pendingBefore"] - 1, v["pendingBefore"]))
             in (v["message"] or ""),
             "the message does not state the shortfall: %r" % v["message"])
        need(not v["stamp"],
             "the :submitted stamp was written on a partial write, which switches "
             "off the beforeunload guard")
        need(v["stillUnsent"] == v["pendingBefore"],
             "%d rows still pending after a partial write, want all %d back"
             % (v["stillUnsent"], v["pendingBefore"]))
        need(v["warnShown"], "no persistent warning after a partial write")
        # The reviewer's whole answer set must survive, not just the pending
        # slice. 45 of these are prescore pre-fills plus what the scenario set.
        # Relational, not a floor: display mode has no baseline, so the only
        # marks are what the scenario set. What matters is that a failed submit
        # loses none of them.
        need(v["marksIntact"] >= v["pendingBefore"] and v["marksIntact"] >= 1,
             "local marks were lost on failure: only %d rows survive against %d "
             "pending" % (v["marksIntact"], v["pendingBefore"]))
    elif name == "sub_html":
        need(v["ok"] is False,
             "an Apps Script HTML error page was reported as success -- this is F1")
        need(v["kind"] == "parse", "kind is %r" % v["kind"])
        need(not v["stamp"], "the :submitted stamp was written on a parse failure")
        need(v["warnShown"], "no warning after a non-JSON response")
        need(v["stillUnsent"] == v["pendingBefore"],
             "rows were marked sent on a parse failure: %d of %d still pending"
             % (v["stillUnsent"], v["pendingBefore"]))
    elif name == "sub_errs":
        need(v["busyOk"] is False, "busy was reported as success")
        need(v["busyErr"] == "busy", "error code is %r" % v["busyErr"])
        need(v["busyRetryable"] is True, "busy is not classified as retryable")
        need(v["busyMsgOffersRetry"],
             "the busy message does not tell the reviewer a retry is safe")
        need(v["marksAfterBusy"] >= 1, "local marks were cleared on a busy refusal")
        need(not v["stamp"], "the :submitted stamp was written on a refusal")
        need(v["stillUnsent"] >= 1, "rows were marked sent on a refusal")
    elif name == "sub_badscore":
        need(v["ok"] is False, "bad_score was reported as success")
        need(v["err"] == "bad_score", "error code is %r" % v["err"])
        need(v["retryable"] is False,
             "bad_score is classified retryable; retrying sends the same payload")
        need(v["showsOffendingValue"],
             "the message does not show the offending value")
        need(v["saysOurBug"], "the message blames the reviewer rather than the build")
        need(not v["offersRetry"], "a retry was offered for a non-retryable refusal")
        need(v["marksIntact"] >= 1, "local marks were cleared on a refusal")
        need(not v["stamp"], "the :submitted stamp was written on a refusal")
    elif name == "sub_cadence":
        need(not v.get("NOT_DONE"), "the chained submits did not finish in time")
        per = v["perSubmit"]
        # The first submit also carries prescore's 45 pre-filled rows, so only the
        # SHAPE matters: each later submit must send roughly one run's worth, never
        # a cumulative total. The naive cadence gives a strictly increasing series.
        need(len(per) == 3, "%d submits recorded" % len(per))
        need(per[1] < per[0], "submit 2 sent %d rows after submit 1 sent %d; a "
             "cumulative resend is the F3 defect" % (per[1], per[0]))
        need(per[2] <= per[1] + 2,
             "rows per submit are %r, which is growing -- the full answer set is "
             "being resent each time" % per)
        need(per[1] <= 14 and per[2] <= 14,
             "submits 2 and 3 sent %r rows; one run is 13 items" % per[1:])
        need(v["wireCounts"] == per,
             "what reached the wire (%r) differs from what was counted as pending "
             "(%r)" % (v["wireCounts"], per))
        need(v["nothingLeft"] == 0,
             "%d rows still look unsent after three verified submits; the "
             "fingerprint map is not being written on success" % v["nothingLeft"])
        need(v["forceResendsEverything"] == v["allRows"],
             "a forced resend sent %d of the %d rows that exist"
             % (v["forceResendsEverything"], v["allRows"]))
        # The point of the fix, stated in the numbers the team argued about.
        # A cumulative cadence over three rounds of 13 sends 13+26+39 = 78.
        # Anything at or above that means the full set is going every time.
        need(v["total"] < 78,
             "total sent %d is not below the cumulative cadence of 78" % v["total"])
    elif name == "prescore_bad":
        need(v["dec3Picked"] is None,
             "DEC-3 was pre-filled as %r from a regressed plain 'NA'. The endpoint "
             "accepts 'NA', so translating or passing it through loses the "
             "NA-item/NA-agent distinction silently" % v["dec3Picked"])
        need(v["dec3Prefill"] is None,
             "data-prefill was set to %r from a value the UI cannot express"
             % v["dec3Prefill"])
        need(v["plainNAOnWire"] == 0,
             "%d rows carry a plain 'NA'" % v["plainNAOnWire"])
        need(v["anyNAValue"] == 0,
             "%d rows carry an NA-ish value that is neither NA-item nor NA-agent"
             % v["anyNAValue"])
        need(v["dec2Picked"] == "Y",
             "the guard broke DEC-2 too: %r" % v["dec2Picked"])
        need(v["dec2Prefilled"] == "1", "DEC-2 lost its pre-filled marking")
        need(v["dec3EvidenceShown"],
             "the regressed row lost its evidence text as well as its pre-fill")
        need(not v["dec3LabelledAsValue"],
             "the regressed row is still labelled as carrying a pre-filled value")
        need(v["bootErrorMentionsNA"],
             "the guard function does not reject 'NA' and accept the five UI values")
    elif name == "network":
        # Google Fonts is the ONE permitted external dependency (spec 0.5). Anything
        # else in `hosts` is a leak. The loopback entry is the page itself.
        bad = [h for h in v["hosts"]
               if "fonts.googleapis.com" not in h and "fonts.gstatic.com" not in h
               and "127.0.0.1" not in h]
        need(not bad, "the page fetched a host other than Google Fonts: %r" % bad)
        fl = v["fontLink"]
        need(fl, "no deferred Google Fonts stylesheet link in the live DOM")
        # "print" is the CORRECT reading here, not a failure: DNS is blackholed, so
        # the load never completes and the onload that swaps media to "all" never
        # fires. That is precisely the deferral working -- the page is fully usable
        # with the stylesheet permanently stuck. Accept either state; what must
        # always be true is that the onload swap is still attached.
        need(fl and fl["media"] in ("print", "all"),
             "the font link media is %r, want print (load pending/failed) or all "
             "(loaded)" % (fl or {}).get("media"))
        need(fl and fl["hasOnload"],
             "the onload that swaps media to 'all' is gone; the stylesheet would "
             "never apply")
        r = v["renderedAnyway"]
        need(r["panes"] == 36, "%d panes with the network down" % r["panes"])
        need(r["rows"] == 468, "%d rubric rows with the network down" % r["rows"])
        need(r["caveats"] == 10, "%d caveat panels with the network down" % r["caveats"])
        need(r["marks"] > 2900, "%d marks with the network down" % r["marks"])
    elif name == "objobj_bad":
        need(v["objObjTotal"] == 0,
             "%d occurrences of [object Object] survived the guard" % v["objObjTotal"])
        need(v["refusalMarkers"] == 1,
             "%d refusal markers, want exactly 1" % v["refusalMarkers"])
        need(v["namesTheField"],
             "the marker does not name the offending field: %r" % v["markerText"])
        need(v["tellsThemNotToScore"],
             "the marker does not tell the reviewer to skip scoring from it: %r"
             % v["markerText"])
        need(v["verdictRows"] > 300,
             "only %d verdict rows; one bad field killed the whole block"
             % v["verdictRows"])
        need(v["panesStillRender"] == 36,
             "%d panes render; one bad field killed the corpus" % v["panesStillRender"])
    elif name == "objobj":
        need(v["panes"] == 36, "%d panes" % v["panes"])
        need(v["objObjTotal"] == 0,
             "%d occurrences of [object Object] across the corpus: %r. Four "
             "conclusion fields are dicts and two are lists; a value reached "
             "innerHTML without a type check"
             % (v["objObjTotal"], v["objObjPerPane"]))
        for where in ("Verdict", "Caveat", "Plan", "Prose"):
            k = "objObjIn" + where
            need(v[k] == 0, "%d occurrences of [object Object] in %s"
                 % (v[k], where.lower()))
        need(v["refusalMarkers"] == 0,
             "%d fields were refused by the scalar guard: a conclusion field is not "
             "the shape the renderer expects" % v["refusalMarkers"])
        need(v["verdictRows"] > 300,
             "only %d verdict rows rendered; block 4 may be collapsing"
             % v["verdictRows"])
        # The upstream cap must be labelled, and the label must not invent a number.
        need(v["capLabels"]["n"] > 0,
             "no upstream-cap labels rendered; 816 of 2,553 returned strings arrive "
             "already truncated with returned_trim at 0, and saying nothing lets a "
             "reviewer read a cut-off tool result as complete")
        need(v["capLabels"]["claimsCount"] == 0,
             "%d upstream-cap labels contain a digit; the discarded length is not "
             "recorded and must not be implied" % v["capLabels"]["claimsCount"])
    elif name == "markers":
        need(v["markerBlocks"] == 35,
             "%d marker blocks, want 35" % v["markerBlocks"])
        need(v["stageStrips"] == 30,
             "%d stage strips, want 30 (the 6 mammalian runs make no "
             "timepoint-bearing call)" % v["stageStrips"])
        need(v["notQueriedRows"] > 0, "no 'not queried' rows at all")
        need(v["stageRows"] == 151, "%d stage rows, want 151" % v["stageRows"])
        need(v["emDashRows"] == 0,
             "%d stage rows print an em dash; decima_filter_tasks reports "
             "target_count/background_count and those are readable"
             % v["emDashRows"])
        need(v["splitCountRows"] == 47,
             "%d rows show a target/background split, want 47"
             % v["splitCountRows"])
        need(v["valuesExceedGenes"] == [],
             "more values than genes: %r. An unbounded float search scooped a "
             "following array into the count, which suppresses the cut-off note "
             "and presents a truncated output as complete"
             % v["valuesExceedGenes"])
        need(v["bothStates"] == [],
             "labels shown as BOTH not-queried and queried-never-named: %r. "
             "Normalisation failed and the page is fabricating a miss"
             % v["bothStates"])
        need(v["notVerbatim"] == [],
             "printed values not delimiter-proven in their source string: %r. A "
             "value that is not provably complete in the tool output is a number "
             "this page invented" % v["notVerbatim"])
        need(v["outOfOrder"] == [],
             "gene order differs from the output's order: %r. Sorting re-pairs "
             "values with the wrong genes" % v["outOfOrder"])
        need(v["failMismatch"] == [],
             "failed-row count differs from the data: %r" % v["failMismatch"])
        need(v["callsMissing"] == [],
             "marker calls in the data that render NOWHERE: %r. Dropping a call "
             "silently is worse than mislabelling one -- nothing on the page hints "
             "that evidence is missing" % v["callsMissing"])
        need(v["callsInData"] == 80 and v["callsRendered"] == 80,
             "%d marker calls in the data, %d rendered; both should be 80"
             % (v["callsInData"], v["callsRendered"]))
        # The five outcomes, independently reproduced by UX's classifier:
        # 36 complete (25 pairs + 11 markers), 9 error, 15 empty, 7 cut, 13 no-list.
        t = v["outcomeTally"]
        need(t.get("pairs", 0) + t.get("markers", 0) == 36,
             "%d complete lists, want 36" % (t.get("pairs", 0) + t.get("markers", 0)))
        need(t.get("error", 0) == 9, "%d error outcomes, want 9" % t.get("error", 0))
        need(t.get("empty", 0) == 15, "%d empty outcomes, want 15" % t.get("empty", 0))
        need(t.get("cutlist", 0) == 7,
             "%d cut-list outcomes, want 7. A populated list that was cut must not "
             "be reported as absent -- that is evidence about our recording being "
             "presented as evidence about the run" % t.get("cutlist", 0))
        need(t.get("nolist", 0) == 13,
             "%d no-list outcomes, want 13" % t.get("nolist", 0))
        need(t.get("unknown", 0) == 0,
             "%d marker calls fell through every outcome branch"
             % t.get("unknown", 0))
    elif name == "caveat":
        need(v["totalPanels"] == 10, "%d caveat panels, want 10" % v["totalPanels"])
        want = {"F1":"A","F3":"A","L5":"A","N1":"A","N2":"A","P3":"A",
                "P5":"B","S3":"B","T2":"A","T3":"A"}
        need(v["groups"] == want, "groups are %r" % v["groups"])
        need(v["cleanRunsHavePanel"] == [False] * 5,
             "a caveat panel appeared on an unaffected run: %r" % v["cleanRunsHavePanel"])
        need(not v["insideDetails"], "the caveat is inside a disclosure")
        need(v["laidOut"], "the caveat is in the DOM but not laid out")
        need(v["beforeVerdict"], "the caveat renders after the verdict it qualifies")
        need("72 hpf" in (v["chain"] or "") and "3dpf" in (v["chain"] or "")
             and "36" in (v["chain"] or ""),
             "the five-second check does not read: %r" % v["chain"])
        need(v["phantomMarked"], "18hpf is not marked as the invented stage")
        need(v["hiddenChips"] == 6, "%d hidden-stage chips, want 6" % v["hiddenChips"])
        need(v["quotesFull"], "the run's own sentences are missing or truncated")
        need(v["internalControlVisible"],
             "the Z2 internal control is not visible; it is the strongest line in the flag")
        need(v["groupMeansShown"], "group_means is not rendered")
        need(v["p5HasRealStage"] is False,
             "P5 shows a real stage, but stage_that_existed is null there")
        need("refusal stands" in (v["p5Chain"] or ""),
             "P5 reads as an empty arrow rather than a finding: %r" % v["p5Chain"])
        need(sorted(v["caveatRows"]) == ["BIO-2", "BIO-3", "BIO-5", "VER-1"],
             "bears_on did not mark the rubric rows: %r" % v["caveatRows"])
        need(v["distinctFromBanner"],
             "the harness caveat and the false-premise banner share a background; "
             "a reviewer would blame the agent for our bug")
        need(not v["tierLeak"], "a top-level tier value leaked into visible text")
    elif name == "prescore":
        need(v["mode"] == "display", "mode is %r, want the display default" % v["mode"])
        need(v["dec2"] is None and v["dec3"] is None,
             "display mode entered marks: DEC-2=%r DEC-3=%r" % (v["dec2"], v["dec3"]))
        need(v["anyChecked"] == 0,
             "%d radios are checked in display mode" % v["anyChecked"])
        need(v["anyPrefillAttr"] == 0,
             "%d cells carry data-prefill in display mode; that attribute is the "
             "handle the glue uses to enter a mark" % v["anyPrefillAttr"])
        need(v["anyPrefilledAttr"] == 0,
             "%d cells claim to be pre-filled in display mode" % v["anyPrefilledAttr"])
        need(v["rows"] == 0, "%d rows exportable before any answer" % v["rows"])
        need(v["storedMarks"] == 0,
             "%d marks reached localStorage in display mode" % v["storedMarks"])
        need(not v["exportResult"].get("ok"),
             "export produced a file with nothing answered: %r" % v["exportResult"])
        # The evidence is the half that must survive the mode switch.
        need(v["evidenceShown"] == 5,
             "%d evidence notes shown, want 5" % v["evidenceShown"])
        need(v["displayStyled"] == 2,
             "%d values styled as display-only, want 2 (DEC-2, DEC-3)"
             % v["displayStyled"])
        need(v["markStyled"] == 0,
             "%d values styled as pre-filled marks in display mode" % v["markStyled"])
        need("zero of" in (v["dec3Evidence"] or "").lower(),
             "DEC-3's counting evidence is missing: %r" % v["dec3Evidence"])
        need("Counting gives NA-agent" in (v["dec3Evidence"] or ""),
             "display mode does not tell the reviewer what counting gives: %r"
             % v["dec3Evidence"])
        m = v["modeLine"]
        need(m and m["mode"] == "display", "the mode line says %r" % (m or {}).get("mode"))
        need(m and m["laidOut"], "the mode line is not visible")
        need(m and "evidence-only" in m["text"],
             "the mode line does not state the mode: %r" % (m or {}).get("text"))
        need("pre-filled" not in (v["railProg"] or ""),
             "the rail still shows a pre-fill counter in display mode: %r"
             % v["railProg"])
    elif name == "display_csv":
        need(v["mode"] == "display", "mode is %r" % v["mode"])
        # Half one: nothing answered means nothing exported.
        need(v["emptyRowCount"] == 0,
             "%d rows exportable with nothing answered; a pre-fill has leaked into "
             "the export, which is the one thing this mode exists to prevent"
             % v["emptyRowCount"])
        need(not v["emptyExportOk"],
             "export wrote a file with nothing answered: %r" % v["emptyExportReason"])
        # Half two: one answer means exactly one answer row.
        need(v["answerRows"] == 1,
             "%d answer rows after scoring one item, want exactly 1"
             % v["answerRows"])
        need(v["answerRun"] == "C1" and v["answerItem"] == "BIO-1"
             and v["answerScore"] == "Y",
             "the single row is %r/%r=%r, want C1/BIO-1=Y"
             % (v["answerRun"], v["answerItem"], v["answerScore"]))
        need(v["dec2Rows"] == 0,
             "%d DEC-2 rows in the export; display mode pre-filled DEC-2"
             % v["dec2Rows"])
        need(v["dec3Rows"] == 0,
             "%d DEC-3 rows in the export; display mode pre-filled DEC-3"
             % v["dec3Rows"])
        need(v["storedMarks"] == 1,
             "%d marks in localStorage after answering one item" % v["storedMarks"])
        # The _META row is the mode record, not an answer. Named here so the
        # arithmetic in the report is not a surprise.
        need(v["metaRows"] == 1, "%d _META rows, want 1" % v["metaRows"])
        need(v["totalRows"] == 2,
             "%d total rows, want 2 (1 answer + 1 _META)" % v["totalRows"])
    elif name == "prescore_mark":
        need(v["mode"] == "mark", "mode is %r" % v["mode"])
        need(v["dec3"] == "NA-agent", "DEC-3 pre-filled as %r" % v["dec3"])
        need(v["dec3_C1"] is None,
             "DEC-3 pre-filled on C1, which has failed calls: %r" % v["dec3_C1"])
        need(v["rowsBeforeAnyWork"] == 46,
             "%d rows before any work, want 46 (36 DEC-2 + 9 DEC-3 + 1 _META)"
             % v["rowsBeforeAnyWork"])
        need(v["metaRows"] == 1, "%d _META rows, want exactly 1" % v["metaRows"])
        need(v["metaValue"] == "mark",
             "the _META row records the mode as %r" % v["metaValue"])
        need(v["plainNA"] == 0, "%d rows carry a plain NA" % v["plainNA"])
        need(v["markStyled"] == 2,
             "%d values styled as pre-filled marks, want 2" % v["markStyled"])
        need(v["displayStyled"] == 0,
             "%d values styled display-only in mark mode" % v["displayStyled"])
        need(v["modeLine"] == "mark", "the mode line says %r" % v["modeLine"])
        need("pre-filled" in (v["railProg"] or ""),
             "the rail does not separate pre-filled from own in mark mode: %r"
             % v["railProg"])
        need(v["overrideWasPrefilled"] == "1", "DEC-2 was not marked pre-filled")
        need(v["overrideNowPlain"] is None,
             "the cell still reads as pre-filled after an override")
        need(v["overrideInRows"] == "N",
             "the override is not what lands in the CSV: %r" % v["overrideInRows"])
    elif name == "fullexport":
        need(v["runs"] == 36, "%d runs" % v["runs"])
        need(v["codes"] == 13, "%d rubric codes" % v["codes"])
        need(v["rows"] == v["expected"],
             "%d rows, want %d (36x13 rubric + 36 NOTE + 1 _META)"
             % (v["rows"], v["expected"]))
        need(v["rubricRows"] == 468, "%d rubric rows, want 468" % v["rubricRows"])
        need(v["noteRows"] == 36, "%d NOTE rows, want 36" % v["noteRows"])
        need(v["metaRows"] == 1, "%d _META rows, want exactly 1" % v["metaRows"])
        need(v["metaValue"] == "display",
             "the _META row records the mode as %r, want the display default"
             % v["metaValue"])
        need(v["csvLines"] == 506,
             "%d CSV lines, want 506 (505 rows + header)" % v["csvLines"])
        need(v["header"] == EXPECT_HEADER, "header is %r" % v["header"])
        need(v["noteScoreEmpty"], "a NOTE row carries a score")
        # 13 rubric codes + NOTE + PRESCORE_MODE
        need(v["distinctItems"] == 15, "%d distinct items, want 15" % v["distinctItems"])
        need(v["valuesOutsideVocab"] == 0,
             "%d rows carry a score outside SCORE_VOCAB" % v["valuesOutsideVocab"])
    elif name == "norv":
        need(v["bodyRv"] is None, "a reviewer was set with no ?rv=: %r" % v["bodyRv"])
        need(v["visibleCols"] == 0,
             "%d scoring columns visible before a slot was chosen" % v["visibleCols"])
        need(v["pickfirstShown"], "no prompt to choose a slot")
        need(not v["revealShown"], "Reveal all is reachable before a slot is chosen")
        need(v["anyPickerDisabled"] == 0,
             "%d pickers disabled with no lock" % v["anyPickerDisabled"])
        need(v["afterPickVisible"] == ["R2"],
             "after picking R2 the visible columns are %r" % v["afterPickVisible"])
        need(v["revealShownNow"], "Reveal all still hidden after a slot was chosen")
        need(v["afterRevealVisible"] == 7,
             "Reveal all showed %d of 7 columns" % v["afterRevealVisible"])
    elif name == "storage_fail":
        need(v["warnAfterFirstSave"], "no warning when setItem threw")
        need(v["warnAfterSecondSave"], "the warning vanished on the second failed save")
        need(v["persistentAttr"] == "1", "the warning is not marked persistent")
        need(v["mentionsExport"], "the warning does not tell them to Export")
        need(v["exportStillWorks"], "Export broke when storage did")
        need(v["stillThereLater"], "the warning behaved like a transient flash")
    elif name == "addrun":
        need(v["panes"] == 37, "%d panes after adding a run, want 37" % v["panes"])
        need(v["navb"] == 37, "%d nav buttons, want 37" % v["navb"])
        need(v["visible"] == ["ZZTEST"], "visible=%r, want the new run" % v["visible"])
        need(v["zzRows"] == 13, "%d grid rows on the new pane" % v["zzRows"])
        need(v["zzCols"] == 7, "%d slot columns on the new pane" % v["zzCols"])
        need(v["zzRadios"] == 5, "%d radios per cell, want 5" % v["zzRadios"])
        need(v["zzNav"], "no nav button for the new run")
        need(v["nruns"] == "37", "banner says %r runs" % v["nruns"])
        need("of 37" in (v["curn"] or ""), "topbar says %r" % v["curn"])
        need(v["zzRawIO"]["text"] == '{"q": "a<b && c>d"}',
             "raw tool I/O did not survive verbatim: %r" % v["zzRawIO"]["text"])
        need(v["zzRawIO"]["kids"] == 0,
             "%d child elements inside the asked-for cell; raw I/O was parsed as HTML"
             % v["zzRawIO"]["kids"])
        need(v["zzMarks"] == 3, "%d highlight marks, want 3 (ct, real, off)"
             % v["zzMarks"])
        need(v["zzOffTarget"],
             "off_target_excluded is not rendered in block 4; BIO-6 cannot be scored "
             "without it")
    elif name == "mark":
        need(v["header"] == EXPECT_HEADER, "CSV header is %r" % v["header"])
        need(v["stored"], "nothing written to localStorage")
        # Display mode pre-fills nothing, so the only marks are the 6 this
        # scenario sets: 5 on F2 and 1 on P4.
        need(v["storedMarks"] == 6,
             "%d marks stored, want 6 (display mode pre-fills nothing)"
             % v["storedMarks"])
        need("BIO-3=NA-item" in v["scores"], "NA-item missing: %r" % v["scores"])
        need("DEC-3=NA-agent" in v["scores"], "NA-agent missing: %r" % v["scores"])
        need("VER-1=ABSTAIN" in v["scores"], "ABSTAIN missing: %r" % v["scores"])
        need(v["csvHasNastyComment"], "a comment with a comma+quote+newline did not quote")
        need(v["csvHasNastyName"], "a name with a comma and quotes did not quote")
        need(v["flag"] >= 1, "false-premise flag not carried into the rows")
        need("sibling population" in v["quote"], "quote not carried: %r" % v["quote"])
    elif name == "restore":
        want = {"BIO-1": "Y", "BIO-2": "N", "BIO-3": "NA-item",
                "DEC-3": "NA-agent", "VER-1": "ABSTAIN"}
        need(v["restoredMarks"] == want, "restored %r, want %r" % (v["restoredMarks"], want))
        need("it says so" in v["comment"], "comment not restored: %r" % v["comment"])
        need("the reviewer" in v["name"], "name not restored: %r" % v["name"])
        need("sibling population" in v["quote"], "quote not restored")
        need(v["flag"], "false-premise flag not restored")
        # Display mode: 5 answered on F2 and no pre-fills to distinguish.
        need(v["ownDots"] == 5, "%d own rail dots on F2, want 5" % v["ownDots"])
        need(v["preDots"] == 0,
             "%d pre-filled rail dots in display mode, want 0" % v["preDots"])
        need(v["railProg"].startswith("5 of 13"),
             "rail progress reads %r" % v["railProg"])
        need("pre-filled" not in (v["railProg"] or ""),
             "the rail shows a pre-fill counter in display mode: %r" % v["railProg"])
    elif name == "submit_off":
        need(v["endpoint"] == "__ENDPOINT__", "endpoint is %r" % v["endpoint"])
        need(v["submitDisabled"], "Submit is enabled with no endpoint configured")
        need("endpoint" in (v["submitTitle"] or "").lower(),
             "Submit gives no reason: %r" % v["submitTitle"])
        need(v["exportResult"].get("ok"), "export failed: %r" % v["exportResult"])
        need("PRESCORE_MODE" in (v["exportResult"].get("text") or ""),
             "the exported CSV does not record which mode produced it")
        need("display" in (v["exportResult"].get("filename") or ""),
             "the filename does not carry the mode: %r"
             % v["exportResult"].get("filename"))
        need(v["exportResult"].get("filename") == "designbench-run3-display-R3.csv",
             "filename is %r" % v["exportResult"].get("filename"))
        need(v["anchorScheme"] == "blob", "download href scheme is %r" % v["anchorScheme"])
    elif name == "h6":
        need(v["yAloneCompleted"], "Y with no note wrongly blocked Mark-complete")
        need(v["flaggedCells"] == 1, "%d cells flagged, want 1" % v["flaggedCells"])
        need(v["namesTheItem"], "the block message does not name BIO-2: %r"
             % v["blockMessage"])
        need(v["completedAfterComment"], "adding the required note did not unblock")
        need(v["blockedBadgeStayedHidden"],
             "the complete badge appeared on a run that still owes a required note")
        need(v["warnShown"], "no persistent banner explaining the block")
        need(v["railNeedDot"] == 1, "%d amber rail dots, want 1" % v["railNeedDot"])
        need(v["navTick"], "the nav shows no tick for a completed run")
    elif name == "submit_hdr":
        need(v["captured"], "no fetch was made")
        need(v["method"] == "POST", "method is %r" % v["method"])
        need(v["contentType"] == "text/plain;charset=utf-8",
             "Content-Type is %r, must be text/plain;charset=utf-8" % v["contentType"])
        need(not v["isJsonMime"],
             "application/json appears in the headers; it triggers a preflight OPTIONS "
             "that Apps Script does not answer")
        need(v["build"] == "run3", "build is %r" % v["build"])
        need(v["slot"] == "R3", "slot is %r" % v["slot"])
        need(v["rowCols"] == EXPECT_HEADER, "row keys are %r" % v["rowCols"])
        # F8. Order is not part of the contract; presence is.
        need("client_saved_at" in (v["bodyKeys"] or []),
             "the envelope has no client_saved_at: %r. Without it the server falls "
             "back to arrival order, which is exactly the stale-tab case that gets "
             "it wrong" % v["bodyKeys"])
    elif name == "timing":
        need(v["firstStable"], "the first touch moved on the second touch")
        need(v["deltaMs"] >= 2000, "delta is %r ms, want >= 2000" % v["deltaMs"])
        need(v["secs"] == 2, "secs_on_item is %r, want 2" % v["secs"])
        need(v["firstIso"] and v["lastIso"], "touch timestamps missing")
        need(v["junkKeys"] == [], "junk timing keys: %r" % v["junkKeys"])
    return f


EXTRA_RUN = {
    "id": "ZZTEST",
    "tier": "F",
    "species": "zebrafish",
    "task": "PROBE RUN added to the data only, to prove a pane appears with no code change.",
    "meta": {"tool_calls": 2, "sub_agents": 0, "recorded_decisions": 1, "wall": "9 s"},
    "counts": {"recorded": 1, "all": 2, "failed": 0},
    "roles": [{"cls": "orc", "label": "Main agent (orchestrator)", "n": 2}],
    "plan": [{"family": "Target", "label": "Target as stated",
              "body": "<p>the [[ct:notochord]] at [[real:16hpf]], not [[off:48hpf]]</p>"},
             {"family": "Workflow", "label": None, "body": None}],
    "timeline": {"wall": "9 s", "wall_s": 9.0, "tool_pct": 40, "bar_floor": "0.03 s",
                 "sub_agents": 0,
                 "lanes": [{"role": "Main agent (orchestrator)", "kind": "orc", "calls": 2,
                            "own_work": "3.6 s", "span": "9 s", "deleg": 0,
                            "agent_id": None, "tally": "2×ToolSearch",
                            "bars": [{"tool": "ToolSearch", "dur": "1.8 s",
                                      "left": 0.0, "width": 20.0},
                                     {"tool": "ToolSearch", "dur": "1.8 s",
                                      "left": 60.0, "width": 20.0}]}]},
    "decisions": [{"role": "orc", "tool": "ToolSearch", "step": 1, "dur": "1.8 s",
                   "is_decision": True, "why_html": "<p>probe reason</p>", "dup": False,
                   "ok": True, "asked_for": '{"q": "a<b && c>d"}', "asked_for_trim": 0,
                   "returned": "ok", "returned_trim": 0}],
    "conclusion": {"verdict": "feasible", "why": "probe",
                   "target_population": {"cell_types": ["notochord"],
                                         "timepoints": ["16hpf"]},
                   "off_target_excluded": ["hematopoietic system"],
                   "objective": "probe", "prior": None, "rationale": "probe",
                   "confidence": {"value": 0.5, "basis": "probe"},
                   "limitations": ["probe"],
                   "oracle_used": {"name": "DanioDecima", "atlas": None, "version": None},
                   "sequences": 0},
    "closing_html": "<p>probe closing</p>",
    "claim_html": '<div class="cs-r"><span class="cs-k">Verdict</span>'
                  '<span class="cs-v">feasible</span></div>',
    "not_shown": "probe",
}


def break_conclusion(html):
    """Turn `conclusion.objective` into a dict on one run.

    The guard is meant to refuse a non-scalar loudly instead of printing
    `[object Object]`. A guard nobody has watched fire is not evidence, so this
    regresses the DATA -- JSON only -- into the exact shape UX found in the A2
    prototype.
    """
    m = re.search(r'(<script id="designbench-data">window\.DESIGNBENCH=)(.*?)(;</script>)',
                  html, re.S)
    if not m:
        sys.exit("could not find the data payload script")
    data = json.loads(m.group(2))
    hits = 0
    for r in data["runs"]:
        c = r.get("conclusion")
        if c and c.get("objective"):
            c["objective"] = {"value": 0.4, "basis": "a dict where a string belongs"}
            hits += 1
            break
    if hits != 1:
        sys.exit("expected to break exactly 1 objective, broke %d" % hits)
    return (html[:m.start()] + m.group(1) +
            json.dumps(data, ensure_ascii=False, separators=(",", ":")) +
            m.group(3) + html[m.end():])


def set_mode(html, mode):
    """Rewrite PRESCORE_MODE in the CONFIG payload and change nothing else.

    Lets one shipped file be tested in both modes. Touching only the JSON keeps the
    test honest about what the switch actually controls.
    """
    m = re.search(r'(<script id="designbench-config">window\.DBCONFIG=)(.*?)(;</script>)',
                  html, re.S)
    if not m:
        sys.exit("could not find the config payload script")
    cfg = json.loads(m.group(2))
    if cfg.get("PRESCORE_MODE") == mode:
        return html            # already there; do not pretend to have changed it
    cfg["PRESCORE_MODE"] = mode
    return (html[:m.start()] + m.group(1) +
            json.dumps(cfg, ensure_ascii=False, separators=(",", ":")) +
            m.group(3) + html[m.end():])


def regress_prescore(html):
    """Put plain "NA" back on DEC-3, and change nothing else.

    This is the regression the guard exists for: the value the endpoint accepts and
    that would therefore lose the NA-item/NA-agent distinction with no error
    anywhere. Touching only the JSON keeps the control honest -- no HTML, no CSS,
    no JavaScript.
    """
    m = re.search(r'(<script id="designbench-data">window\.DESIGNBENCH=)(.*?)(;</script>)',
                  html, re.S)
    if not m:
        sys.exit("could not find the data payload script")
    data = json.loads(m.group(2))
    hits = 0
    for r in data["runs"]:
        e = (r.get("prescore") or {}).get("DEC-3")
        if e and e.get("value") == "NA-agent":
            e["value"] = "NA"
            hits += 1
    if hits != 9:
        sys.exit("expected 9 DEC-3 pre-fills to regress, found %d" % hits)
    return (html[:m.start()] + m.group(1) +
            json.dumps(data, ensure_ascii=False, separators=(",", ":")) +
            m.group(3) + html[m.end():])


def inject_extra_run(html):
    """Add one run to the data payload and change nothing else.

    The acceptance criterion is that a pane appears with no other edit, so this
    touches only the JSON inside <script id="designbench-data"> -- no HTML, no CSS,
    no JavaScript.
    """
    m = re.search(r'(<script id="designbench-data">window\.DESIGNBENCH=)(.*?)(;</script>)',
                  html, re.S)
    if not m:
        sys.exit("could not find the data payload script")
    data = json.loads(m.group(2))
    data["runs"].insert(0, EXTRA_RUN)
    return (html[:m.start()] + m.group(1) +
            json.dumps(data, ensure_ascii=False, separators=(",", ":")) +
            m.group(3) + html[m.end():])


if __name__ == "__main__":
    sys.exit(main())
