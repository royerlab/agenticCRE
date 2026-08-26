/**
 * Check HOSTING-SETUP.md against apps-script-endpoint.gs.
 *
 * WHY THIS EXISTS. All seven items in OPERATOR-RUNBOOK-DELTA.md were the same
 * kind of defect: the runbook asserted something the code no longer did. Four of
 * them were troubleshooting rows keyed to an error string, and one was a column
 * list. Those are mechanical, so they should be checked mechanically rather than
 * re-noticed by the next reviewer.
 *
 * What it cannot check is whether the prose gives the right ADVICE. D1 and D7
 * were wrong about what a signal means, not about a string, and no scan finds
 * that.
 *
 * Run: node check_doc_sync.js [gs] [md]
 * Exit 0 clean, 1 on any drift.
 */
'use strict';

const fs = require('fs');
const path = require('path');

const HERE = __dirname;
const GS = process.argv[2] ||
  path.join(HERE, '..', '..', 'designbench-prototype', 'apps-script-endpoint.gs');
const MD = process.argv[3] ||
  path.join(HERE, '..', '..', 'designbench-prototype', 'HOSTING-SETUP.md');

const gs = fs.readFileSync(GS, 'utf8');
const md = fs.readFileSync(MD, 'utf8');

let fails = 0;
const ok = (cond, label, detail) => {
  if (cond) { console.log('  PASS  ' + label); return; }
  fails++;
  console.log('  FAIL  ' + label + (detail ? ' -- ' + detail : ''));
};

/** Pull a JS array literal of strings out of the source by variable name. */
function arrayLiteral(name) {
  const re = new RegExp('var\\s+' + name + '\\s*=\\s*\\[([\\s\\S]*?)\\]');
  const m = gs.match(re);
  if (!m) return null;
  return m[1].split(',')
    .map(s => s.trim())
    .filter(s => s.length)
    .map(s => s.replace(/^['"]|['"]$/g, ''));
}

/** Numeric constant by name. */
function numConst(name) {
  const m = gs.match(new RegExp('var\\s+' + name + '\\s*=\\s*(\\d+)'));
  return m ? Number(m[1]) : null;
}

console.log('gs : ' + GS);
console.log('md : ' + MD);
console.log('');

/* ---------------------------------------------- 1. score vocabulary ------- */
console.log('score vocabulary');
const vocab = arrayLiteral('SCORE_VOCAB');
ok(vocab !== null, 'SCORE_VOCAB found in the endpoint');
if (vocab) {
  const nonEmpty = vocab.filter(v => v.length);
  nonEmpty.forEach(v => {
    // Match the token on a word boundary so NA does not satisfy NA-item.
    const re = new RegExp('(^|[^\\w-])' + v.replace(/[-]/g, '\\-') + '([^\\w-]|$)');
    ok(re.test(md), 'doc mentions score value ' + v);
  });
  // And the reverse: the doc must not advertise a value the server rejects.
  const claimed = (md.match(/`(NA-item|NA-agent|ABSTAIN|Y|N|NA)`/g) || [])
    .map(s => s.replace(/`/g, ''));
  const unknown = claimed.filter(c => vocab.indexOf(c) === -1);
  ok(unknown.length === 0, 'doc advertises no value the server rejects',
     unknown.join(', '));
}

/* ---------------------------------------------- 2. error codes ------------ */
console.log('');
console.log('error codes (the D3 class)');
const errs = new Set();
const errRe = /error:\s*'([a-z_]+)'/g;
let m;
while ((m = errRe.exec(gs))) errs.add(m[1]);
ok(errs.size > 0, 'error codes found in the endpoint');
// server_error is an internal catch-all; the doc covers it inside the
// "Sheet stays empty" row rather than as its own entry.
for (const e of errs) {
  ok(md.indexOf(e) !== -1, 'doc mentions error code ' + e);
}

/* ---------------------------------------------- 3. columns ---------------- */
console.log('');
console.log('columns');
const cols = arrayLiteral('COLS');
const audit = arrayLiteral('AUDIT_COLS');
ok(cols && cols.length === 13, 'COLS has 13 entries',
   cols ? String(cols.length) : 'not found');
if (cols) cols.forEach(c => ok(md.indexOf(c) !== -1, 'doc lists column ' + c));
if (audit) audit.forEach(c => ok(md.indexOf(c) !== -1, 'doc lists audit column ' + c));
const total = (cols ? cols.length : 0) + (audit ? audit.length : 0);
ok(md.indexOf('sixteen') !== -1 || md.indexOf(String(total)) !== -1,
   'doc states the total column count (' + total + ')');

/* ---------------------------------------------- 4. row-count expectations - */
console.log('');
console.log('row-count expectations (the D2 class)');
const N_REV = 7, N_RUNS = 36, N_ITEMS = 13;
const latestRows = N_REV * N_RUNS * N_ITEMS;                       // 3276
const perReviewer = N_ITEMS * (N_RUNS * (N_RUNS + 1) / 2);          // 8658
const logRows = perReviewer * N_REV;                                // 60606
const fmt = n => n.toLocaleString('en-US');
ok(md.indexOf(fmt(latestRows)) !== -1,
   'doc states the latest expectation ' + fmt(latestRows));
ok(md.indexOf(fmt(logRows)) !== -1,
   'doc states the scores expectation ' + fmt(logRows));

const budget = numConst('MAX_REBUILD_CELLS');
const nCols = total;
const ceiling = budget && nCols ? Math.floor(budget / nCols) : null;
ok(ceiling !== null && ceiling > logRows,
   'rebuild ceiling ' + (ceiling === null ? '?' : fmt(ceiling)) +
   ' clears the ' + fmt(logRows) + ' floor case');

/* ---------------------------------------------- 5. operator affordances --- */
console.log('');
console.log('operator affordances');
ok(/Executions/.test(md), 'doc points at the Apps Script Executions log');
ok(/latest_stale/.test(md), 'doc tells the analyst to check latest_stale');
ok(/rebuildLatestNow/.test(md), 'doc names the repair function');
ok(/Manage deployments/.test(md), 'doc states the redeploy rule');
ok(/client_saved_at/.test(md), 'doc explains client_saved_at');

console.log('');
if (fails === 0) { console.log('PASS  doc and code agree'); process.exit(0); }
console.log('FAIL  ' + fails + ' drift(s) between doc and code');
process.exit(1);
