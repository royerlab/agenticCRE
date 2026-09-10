/**
 * CRE-DesignBench — PROOF SCRIPT: can an Apps Script Web App SERVE the review page?
 *
 * This script is a measuring instrument, not a product. It answers four
 * questions that cannot be answered without deploying, and it prints the
 * answer on the page it serves.
 *
 *   Q1  Does Session.getActiveUser().getEmail() return a real address under
 *       this deployment's settings, or the empty string?
 *   Q2  What ORIGIN does an HtmlService page actually run on? (Probe A.)
 *   Q3  Does a google.script.run call reach the server and append to a Sheet?
 *       (Probe B.)
 *   Q4  Does a plain fetch() POST from the served page to this same web app's
 *       /exec URL succeed? (Probe C.) This is the load-bearing question. The
 *       phrase "if Apps Script served the page the POST would be same-origin"
 *       is a HYPOTHESIS, and Probe C is the test. See the note under Q2 below.
 *
 * Plus two size probes, because Apps Script publishes no HtmlService output
 * size limit:
 *
 *   ?mode=filler&mb=N   serve N MB of synthetic markup; reports build time.
 *   ?mode=drive         read DRIVE_FILE_ID from Drive and serve it verbatim;
 *                       reports byte count, read time and total doGet time.
 *
 * ---------------------------------------------------------------------------
 * HOW TO DEPLOY
 * ---------------------------------------------------------------------------
 *
 *  1. Create a NEW Google Sheet. Do not reuse the live scores Sheet.
 *  2. Extensions -> Apps Script. Delete Code.gs's contents, paste this file,
 *     rename the file to Code.gs. Save.
 *  3. Upload analysis/designbench-review/designbench-review-v2.html to Drive.
 *     Open it, copy the id out of the URL, and paste it into DRIVE_FILE_ID
 *     below. Skip this only if you do not want the ?mode=drive probe.
 *  4. Deploy -> New deployment -> type "Web app".
 *
 *     Run BOTH of these deployments. They answer different questions, and the
 *     difference between them IS the finding.
 *
 *       Deployment 1 — "identity, owner authority"
 *         Execute as:     Me
 *         Who has access: Anyone within <your Workspace domain>
 *       Deployment 2 — "identity, visitor authority"
 *         Execute as:     User accessing the web app
 *         Who has access: Anyone within <your Workspace domain>
 *
 *     Documented behaviour to check against: getActiveUser().getEmail() is
 *     blank in "any context that allows a script to run without that user's
 *     authorization", which includes a web app deployed to execute as the
 *     developer -- EXCEPT that "these restrictions generally do not apply if
 *     the developer ... belongs to the same Google Workspace domain as the
 *     user" (Apps Script reference, Class Session). So Deployment 1 should
 *     show an email for a czbiohub.org reviewer and a BLANK for a reviewer on
 *     a personal gmail.com account. If any reviewer is outside the domain,
 *     Deployment 1 cannot identify them and Deployment 2 is the only option
 *     that can -- but Deployment 2 runs as the visitor, so every reviewer
 *     needs edit access to the Sheet. Measure it; do not assume it.
 *
 *  5. Copy the /exec URL. Paste it into EXEC_URL below. Save. Then
 *     Deploy -> Manage deployments -> Edit -> Deploy, to publish the edit.
 *     Probe C cannot run until EXEC_URL is filled in.
 *  6. Open the /exec URL in a browser.
 *
 * ---------------------------------------------------------------------------
 * WHAT A PASS LOOKS LIKE
 * ---------------------------------------------------------------------------
 *
 *  The page loads and shows, without you touching the console:
 *
 *    Q1  "active user: someone@czbiohub.org"       <- not "(blank)"
 *    Q2  "page origin: https://<hash>-script.googleusercontent.com"
 *    Q3  Probe B prints "PASS - appended, row N" and a new row appears on the
 *        `serve_proof` tab of the Sheet within a second or two.
 *    Q4  Probe C prints either
 *          "PASS - fetch POST accepted"   -> the same-origin hypothesis holds
 *        or
 *          "FAIL - <TypeError text>"      -> it does not, and google.script.run
 *                                            (Probe B) is the only working path.
 *
 *  A FAIL on Probe C with a PASS on Probe B is a useful result, not a broken
 *  test: it means the page can still submit under login, but the existing
 *  transport in designbench-review-v2.html must be rewritten from fetch() to
 *  google.script.run before it will work behind a login.
 *
 *  For the size probes, a pass is: ?mode=filler&mb=14 renders, and ?mode=drive
 *  renders the real page with its nav and panes intact. Record the reported
 *  build/read/total milliseconds. The script runtime cap is 6 min per
 *  execution (documented). If ?mode=drive reports anywhere near 300000 ms,
 *  14 MB is not servable in practice even if it technically returns.
 *
 * ---------------------------------------------------------------------------
 * WHAT THIS SCRIPT DOES NOT PROVE
 * ---------------------------------------------------------------------------
 *
 *  Nothing here has been executed. It was written and read, not run. Every
 *  number it prints is a number only the deployment can produce.
 */

/* --------------------------------------------------------------- settings */

var PROOF_SHEET   = 'serve_proof';

/* Drive file id of designbench-review-v2.html. Leave '' to disable ?mode=drive. */
var DRIVE_FILE_ID = '';

/* This deployment's own /exec URL. Leave '' to disable Probe C. */
var EXEC_URL      = '';

var PROOF_REV     = '2026-09-08';

/* ------------------------------------------------------------------- GET  */

function doGet(e) {
  var t0   = _ms();
  var p    = (e && e.parameter) || {};
  var mode = p.mode || 'proof';

  if (mode === 'filler') return _serveFiller(p, t0);
  if (mode === 'drive')  return _serveDrive(t0);
  return HtmlService.createHtmlOutput(_proofPage(t0));
}

/* Size probe 1: synthetic markup, no Drive read, so it isolates the cost of
   HtmlService emitting N MB from the cost of getting N MB into the script. */
function _serveFiller(p, t0) {
  var mb    = Math.max(1, Math.min(64, Number(p.mb) || 1));
  var block = _fillerBlock();                    /* ~27 KB of plausible markup */
  var reps  = Math.ceil(mb * 1024 * 1024 / block.length);
  var parts = [];
  for (var i = 0; i < reps; i++) parts.push(block);
  var body  = parts.join('');
  var built = _ms() - t0;

  var head = '<!DOCTYPE html><html><head><meta charset="utf-8">' +
             '<title>filler ' + mb + ' MB</title></head><body>' +
             '<pre style="font:13px monospace">' +
             'mode        filler\n' +
             'requested   ' + mb + ' MB\n' +
             'built       ' + body.length + ' chars\n' +
             'build time  ' + built + ' ms\n' +
             'blocks      ' + reps + '\n' +
             '</pre>';
  var out = HtmlService.createHtmlOutput(head + body + '</body></html>');
  console.log('filler mb=%s chars=%s build_ms=%s', mb, body.length, built);
  return out;
}

function _fillerBlock() {
  /* Shaped like a review pane: nested divs, a table, some prose. Repetitive
     content compresses well, which is also true of the real page (it gzips
     8.0x), so this over-states what the wire has to carry and under-states
     nothing. */
  var row = '<tr><td>BIO-1</td><td>Did it identify the cell type correctly?</td>' +
            '<td><label><input type="radio" name="x"> Y</label>' +
            '<label><input type="radio" name="x"> N</label></td>' +
            '<td class="note">grounded in the Census vocabulary</td></tr>';
  var rows = [];
  for (var i = 0; i < 120; i++) rows.push(row);
  return '<div class="pane"><h2>filler pane</h2><table>' + rows.join('') +
         '</table></div>';
}

/* Size probe 2: the real 14 MB page, read from Drive and served verbatim.
   DriveApp blobs are capped at 50 MB, so a 14 MB read is inside the cap; what
   is unknown is the time and whether HtmlService will emit it. */
function _serveDrive(t0) {
  if (!DRIVE_FILE_ID) {
    return HtmlService.createHtmlOutput(
      '<p>DRIVE_FILE_ID is empty. Paste the Drive file id of ' +
      'designbench-review-v2.html into the script and redeploy.</p>');
  }
  var html, readMs;
  try {
    /* Deliberately ONE materialisation. Calling getBytes() as well would
       double the read and corrupt the timing this probe exists to produce.
       chars is reported instead of bytes; for this file the two are 0.04%
       apart (14,521,145 bytes vs 14,515,126 chars). */
    var tr = _ms();
    var blob = DriveApp.getFileById(DRIVE_FILE_ID).getBlob();
    html   = blob.getDataAsString('UTF-8');
    readMs = _ms() - tr;
  } catch (err) {
    return HtmlService.createHtmlOutput(
      '<h1>drive read FAILED</h1><pre>' + _esc(String(err)) + '</pre>' +
      '<p>Read time to failure: ' + (_ms() - t0) + ' ms.</p>');
  }

  /* Stamp the measurement into the page so it survives even if the console
     log is lost. Injected right after <body> so it renders first. */
  var stamp = '<pre id="serve-proof-stamp" style="font:13px monospace;' +
              'background:#ffe;padding:8px;border:1px solid #cc0">' +
              'served from Drive\n' +
              'chars       ' + html.length + '\n' +
              'read ms     ' + readMs + '\n' +
              'total ms    ' + (_ms() - t0) + '\n' +
              'active user ' + (_activeEmail() || '(blank)') + '\n' +
              '</pre>';
  var at = html.indexOf('<body');
  if (at >= 0) {
    var close = html.indexOf('>', at);
    if (close >= 0) html = html.slice(0, close + 1) + stamp + html.slice(close + 1);
  } else {
    html = stamp + html;
  }

  console.log('drive chars=%s read_ms=%s total_ms=%s', html.length, readMs, _ms() - t0);
  return HtmlService.createHtmlOutput(html);
}

/* ----------------------------------------------------------- proof page   */

function _proofPage(t0) {
  var active    = _activeEmail();
  var effective = '';
  try { effective = Session.getEffectiveUser().getEmail() || ''; } catch (e2) {}

  var execUrlJs = EXEC_URL ? "'" + EXEC_URL.replace(/'/g, "\\'") + "'" : 'null';

  return [
'<!DOCTYPE html><html><head><meta charset="utf-8">',
'<title>Apps Script serve proof</title>',
'<style>',
'body{font:14px/1.5 system-ui,sans-serif;margin:24px;max-width:56em}',
'h1{font-size:20px} h2{font-size:15px;margin-top:24px}',
'code,pre{font:13px/1.45 ui-monospace,monospace}',
'pre{background:#f5f5f5;padding:10px;border-radius:4px;overflow-x:auto}',
'.q{border-left:3px solid #888;padding-left:12px;margin:18px 0}',
'.pass{color:#0a0;font-weight:600}.fail{color:#c00;font-weight:600}',
'button{font:14px system-ui;padding:6px 12px;margin-right:8px}',
'</style></head><body>',

'<h1>Apps Script serve proof <small>rev ' + _esc(PROOF_REV) + '</small></h1>',

'<div class="q"><h2>Q1 &mdash; identity, resolved on the server</h2><pre>',
'Session.getActiveUser().getEmail()     ' + _esc(active || '(blank)'),
'Session.getEffectiveUser().getEmail()  ' + _esc(effective || '(blank)'),
'doGet server time                      ' + (_ms() - t0) + ' ms',
'</pre>',
'<p>A blank active user means this deployment cannot tell reviewers apart. ',
'Re-read the deployment matrix in this script\'s header before concluding ',
'anything from a blank.</p></div>',

'<div class="q"><h2>Q2 &mdash; what origin is this page on?</h2>',
'<pre id="origin">measuring...</pre></div>',

'<div class="q"><h2>Q3 &mdash; Probe B: google.script.run round trip</h2>',
'<button onclick="probeB()">run Probe B</button>',
'<pre id="b">not run</pre></div>',

'<div class="q"><h2>Q4 &mdash; Probe C: fetch() POST to this app\'s /exec</h2>',
'<button onclick="probeC()">run Probe C</button>',
'<pre id="c">not run</pre>',
'<p>Probe C is the test of the same-origin hypothesis. Compare its verdict ',
'with the origin printed in Q2.</p></div>',

'<script>',
'var EXEC = ' + execUrlJs + ';',
'function show(id, cls, txt){var el=document.getElementById(id);',
'  el.className=cls||"";el.textContent=txt;}',

'(function(){',
'  var lines = [',
'    "window.location.origin   " + window.location.origin,',
'    "window.location.href     " + window.location.href,',
'    "document.referrer        " + (document.referrer || "(none)"),',
'    "in an iframe             " + (window.parent !== window)',
'  ];',
'  if (EXEC) {',
'    var m = /^https?:\\/\\/[^\\/]+/.exec(EXEC);',
'    lines.push("endpoint origin          " + (m ? m[0] : "(unparsed)"));',
'    lines.push("same origin as endpoint  " + (m && m[0] === window.location.origin));',
'  } else {',
'    lines.push("endpoint origin          (EXEC_URL not set)");',
'  }',
'  show("origin", "", lines.join("\\n"));',
'})();',

'function probeB(){',
'  show("b","","calling google.script.run.appendProof ...");',
'  var t=Date.now();',
'  google.script.run',
'    .withSuccessHandler(function(res){',
'      show("b", res && res.ok ? "pass" : "fail",',
'           (res && res.ok ? "PASS" : "FAIL") + " - " + JSON.stringify(res) +',
'           "\\nclient round trip " + (Date.now()-t) + " ms");',
'    })',
'    .withFailureHandler(function(err){',
'      show("b","fail","FAIL - " + (err && err.message ? err.message : String(err)));',
'    })',
'    .appendProof({ via:"google.script.run", href: window.location.href });',
'}',

'function probeC(){',
'  if (!EXEC) { show("c","fail","FAIL - EXEC_URL not set in the script."); return; }',
'  show("c","","POSTing to " + EXEC + " ...");',
'  var t=Date.now();',
/* text/plain keeps this a CORS simple request, matching what the real
   transport in designbench-review-v2.html sends today. */
'  fetch(EXEC, { method:"POST",',
'                headers:{"Content-Type":"text/plain;charset=utf-8"},',
'                body: JSON.stringify({ via:"fetch", href: window.location.href }) })',
'    .then(function(r){ return r.text().then(function(txt){',
'        show("c", r.ok ? "pass" : "fail",',
'             (r.ok ? "PASS" : "FAIL") + " - HTTP " + r.status +',
'             "\\nfinal url  " + r.url +',
'             "\\nredirected " + r.redirected +',
'             "\\nbody       " + txt.slice(0,400) +',
'             "\\nround trip " + (Date.now()-t) + " ms");',
'      }); })',
'    .catch(function(err){',
'      show("c","fail","FAIL - " + (err && err.message ? err.message : String(err)) +',
'           "\\nA TypeError here is the expected shape of a login redirect the" +',
'           "\\nbrowser followed to accounts.google.com and then could not read." +',
'           "\\nround trip " + (Date.now()-t) + " ms");',
'    });',
'}',
'</' + 'script>',
'</body></html>'
  ].join('\n');
}

/* ------------------------------------------------------- server functions */

/* Probe B target. Callable from the served page via google.script.run. */
function appendProof(payload) {
  try {
    var sh   = _proofSheet();
    var row  = [ new Date().toISOString(),
                 PROOF_REV,
                 (payload && payload.via) || 'unknown',
                 _activeEmail() || '(blank)',
                 (function(){ try { return Session.getEffectiveUser().getEmail() || ''; }
                              catch (e) { return ''; } })(),
                 (payload && payload.href) || '' ];
    sh.appendRow(row);
    return { ok: true, row: sh.getLastRow(), active_user: row[3] };
  } catch (err) {
    return { ok: false, error: String(err) };
  }
}

/* Probe C target. Same job, reached over HTTP instead of the RPC bridge. */
function doPost(e) {
  var payload = {};
  try { payload = JSON.parse((e && e.postData && e.postData.contents) || '{}'); }
  catch (err) { payload = { via: 'fetch (unparsed body)' }; }
  var res = appendProof(payload);
  return ContentService
    .createTextOutput(JSON.stringify(res))
    .setMimeType(ContentService.MimeType.JSON);
}

/* ------------------------------------------------------------- utilities */

function _proofSheet() {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  var sh = ss.getSheetByName(PROOF_SHEET);
  if (!sh) sh = ss.insertSheet(PROOF_SHEET);
  if (sh.getLastRow() === 0) {
    sh.appendRow(['received_at', 'proof_rev', 'via',
                  'active_user', 'effective_user', 'page_href']);
  }
  return sh;
}

function _activeEmail() {
  try { return Session.getActiveUser().getEmail() || ''; }
  catch (err) { return ''; }
}

function _ms() { return new Date().getTime(); }

function _esc(s) {
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;')
                  .replace(/>/g, '&gt;');
}

/* Run this from the editor before deploying. It exercises the Sheet write
   path with the owner's own authority, so a failure here is a Sheet or
   permission problem and not a deployment problem. */
function selfTest() {
  var res = appendProof({ via: 'selfTest (editor)', href: '(none)' });
  console.log(JSON.stringify(res));
  if (!res.ok) throw new Error('selfTest failed: ' + res.error);
  console.log('selfTest OK. Sheet write path works. Now deploy and open /exec.');
}
