/**
 * Execute the REAL apps-script-endpoint.gs under a stubbed Apps Script runtime.
 *
 * This runs the shipped code, not a re-implementation of it, so the row-level
 * outcomes below are properties of the file that will be pasted into Code.gs.
 *
 * Run: node harness.js
 */
'use strict';

const fs = require('fs');
const path = require('path');
const vm = require('vm');

// Resolve the endpoint relative to this file so the suite runs from any checkout.
const SRC = process.argv[2] ||
  path.join(__dirname, '..', '..', 'designbench-prototype', 'apps-script-endpoint.gs');
if (!fs.existsSync(SRC)) {
  console.error('endpoint not found: ' + SRC);
  process.exit(2);
}

/* ----------------------------------------------------------- fake Sheets API */

let API_CALLS = 0;
let CELLS = 0;                 // cells read or written, to size the payload
function api() { API_CALLS++; }
function cells(n) { CELLS += n; }

class Range {
  constructor(sheet, row, col, nRows, nCols) {
    Object.assign(this, { sheet, row, col, nRows, nCols });
  }
  getValues() {
    api(); cells(this.nRows * this.nCols);
    const out = [];
    for (let r = 0; r < this.nRows; r++) {
      const src = this.sheet._rows[this.row - 1 + r] || [];
      const line = [];
      for (let c = 0; c < this.nCols; c++) {
        line.push(src[this.col - 1 + c] === undefined ? '' : src[this.col - 1 + c]);
      }
      out.push(line);
    }
    return out;
  }
  setValues(vals) {
    api(); cells(this.nRows * this.nCols);
    if (vals.length !== this.nRows) {
      throw new Error('setValues height ' + vals.length + ' != range ' + this.nRows);
    }
    if (vals.length && vals[0].length !== this.nCols) {
      throw new Error('setValues width ' + vals[0].length + ' != range ' + this.nCols);
    }
    for (let r = 0; r < vals.length; r++) {
      const ri = this.row - 1 + r;
      while (this.sheet._rows.length <= ri) this.sheet._rows.push([]);
      const target = this.sheet._rows[ri];
      for (let c = 0; c < vals[r].length; c++) target[this.col - 1 + c] = vals[r][c];
    }
    return this;
  }
  clearContents() {
    api(); cells(this.nRows * this.nCols);
    for (let r = 0; r < this.nRows; r++) {
      const ri = this.row - 1 + r;
      if (!this.sheet._rows[ri]) continue;
      for (let c = 0; c < this.nCols; c++) this.sheet._rows[ri][this.col - 1 + c] = '';
    }
    // Sheets collapses fully-blank trailing rows out of getLastRow().
    while (this.sheet._rows.length &&
           this.sheet._rows[this.sheet._rows.length - 1]
               .every(v => v === '' || v === undefined)) {
      this.sheet._rows.pop();
    }
    return this;
  }
}

class Sheet {
  constructor(name) { this._name = name; this._rows = []; this._frozen = 0; }
  getName() { return this._name; }
  getLastRow() { api(); return this._rows.length; }
  getLastColumn() {
    api();
    return this._rows.reduce((m, r) => Math.max(m, r.length), 0);
  }
  getRange(row, col, nRows, nCols) { return new Range(this, row, col, nRows, nCols); }
  setFrozenRows(n) { api(); this._frozen = n; return this; }
  deleteRow(r) { api(); this._rows.splice(r - 1, 1); }
  deleteRows(r, n) { api(); this._rows.splice(r - 1, n); }
  appendRow(vals) { api(); this._rows.push(vals.slice()); }
  data() { return this._rows.slice(1); }
}

class Spreadsheet {
  constructor() { this._sheets = new Map(); }
  getName() { return 'DesignBench Scores (test)'; }
  getId() { return 'TEST_SS_ID'; }
  getSpreadsheetTimeZone() { return 'America/Los_Angeles'; }
  getSheetByName(n) { return this._sheets.get(n) || null; }
  insertSheet(n) { api(); const s = new Sheet(n); this._sheets.set(n, s); return s; }
}

let SS = new Spreadsheet();

/* ----------------------------------------------------------- runtime globals */

let uuidN = 0;
let lockHeld = false;
let lockFailNext = false;

const sandbox = {
  SpreadsheetApp: {
    getActiveSpreadsheet: () => SS,
    flush: () => { api(); },
  },
  LockService: {
    getScriptLock: () => ({
      tryLock(ms) {
        if (lockFailNext) { lockFailNext = false; return false; }
        if (lockHeld) return false;
        lockHeld = true; return true;
      },
      waitLock(ms) { if (lockHeld) throw new Error('lock timeout'); lockHeld = true; },
      releaseLock() { lockHeld = false; },
    }),
  },
  PropertiesService: {
    _p: {},
    getScriptProperties() {
      const self = this;
      return {
        getProperty: k => (k in self._p ? self._p[k] : null),
        setProperty: (k, v) => { self._p[k] = String(v); },
        deleteProperty: (k) => { delete self._p[k]; },
      };
    },
  },
  Utilities: { getUuid: () => 'uuid' + String(++uuidN).padStart(4, '0') + '-rest' },
  ContentService: {
    MimeType: { JSON: 'application/json' },
    createTextOutput(s) {
      return { _s: s, setMimeType() { return this; }, getContent() { return this._s; } };
    },
  },
  Logger: { log: () => {} },
  console,
};

const code = fs.readFileSync(SRC, 'utf8');
vm.createContext(sandbox);
vm.runInContext(code, sandbox, { filename: 'apps-script-endpoint.gs' });

/* ------------------------------------------------------------------ helpers */

const COLS = sandbox.COLS;
const LOG_COLS = sandbox.LOG_COLS;
const N_RUNS = 36, N_ITEMS = 13;
const PER = N_RUNS * N_ITEMS;              // 468
const SLOTS = ['R1', 'R2', 'R3', 'R4', 'R5', 'R6', 'R7'];

function marks(slot, score) {
  const out = [];
  for (let r = 0; r < N_RUNS; r++) {
    for (let i = 0; i < N_ITEMS; i++) {
      out.push({
        name: 'reviewer-' + slot,
        run: 'RUN' + String(r).padStart(2, '0'),
        item: 'ITEM' + String(i).padStart(2, '0'),
        score: score || 'Y',
        comment: '', flag_false_premise: '', quote: '',
        first_touch: 1000, last_touch: 5000, secs_on_item: 4,
      });
    }
  }
  return out;
}

function post(build, slot, rows) {
  API_CALLS = 0; CELLS = 0;
  const body = JSON.stringify({ build, slot, rows });
  const res = JSON.parse(sandbox.doPost({ postData: { contents: body } }).getContent());
  res._api_calls = API_CALLS;
  return res;
}

function wipeProps() { sandbox.PropertiesService._p = {}; }
function props() { return sandbox.PropertiesService._p; }

function log() { return SS.getSheetByName('scores'); }
function latest() { return SS.getSheetByName('latest'); }

function countIn(sheet, build, slot, cols) {
  if (!sheet) return 0;
  const bi = cols.indexOf('build'), si = cols.indexOf('slot');
  return sheet.data().filter(r => String(r[bi]) === build && String(r[si]) === slot).length;
}

let FAILS = 0;
function check(label, got, want) {
  const ok = JSON.stringify(got) === JSON.stringify(want);
  if (!ok) FAILS++;
  console.log('  %s %s: got %s want %s',
    ok ? 'PASS' : 'FAIL', label, JSON.stringify(got), JSON.stringify(want));
  return ok;
}

function hr(t) { console.log('\n' + '='.repeat(74) + '\n' + t + '\n' + '='.repeat(74)); }

/* -------------------------------------------------------------------- tests */

hr('T0. Step 3 of the runbook: doGet on a virgin spreadsheet');
SS = new Spreadsheet();
const g0 = JSON.parse(sandbox.doGet().getContent());
console.log(sandbox.doGet().getContent().replace(/,"/g, ',\n   "'));
check('ok:true before anything is submitted', g0.ok, true);
check('log_exists false', g0.log_exists, false);
check('log_rows 0', g0.log_rows, 0);
check('header_ok null (no sheet to check)', g0.header_ok, null);
check('names the spreadsheet', g0.spreadsheet, 'DesignBench Scores (test)');
check('operator note present', typeof g0.note, 'string');

hr('T1. Seven reviewers submit once each');
SS = new Spreadsheet();
let r1;
for (const s of SLOTS) r1 = post('run3', s, marks(s));
console.log('  last response: ok=%s rows_written=%s log_rows=%s latest_rows=%s api=%s',
  r1.ok, r1.rows_written, r1.log_rows, r1.latest_rows, r1._api_calls);
// Commit 463b9dc shipped with KEY_SEP undeclared. _rebuildLatest threw
// ReferenceError on every submission, the throw was swallowed into `warnings`,
// and the response stayed ok:true with latest_rows null. node --check passed.
// These two checks name that failure directly instead of leaving it to be
// inferred from a row count three lines later.
check('happy path emits NO warnings (a swallowed throw surfaces here)',
  r1.warnings, []);
check('latest_rows is a number, not null', typeof r1.latest_rows, 'number');
check('log rows', log().data().length, PER * 7);
check('latest rows', latest().data().length, PER * 7);
check('rows_written', r1.rows_written, PER);

hr('T2. R4 re-submits four times, changing every score');
const before = {};
for (const s of SLOTS) before[s] = countIn(latest(), 'run3', s, COLS);
const seq = [];
for (let k = 0; k < 4; k++) {
  const res = post('run3', 'R4', marks('R4', 'N'));
  seq.push({ n: k + 1, latest_R4: countIn(latest(), 'run3', 'R4', COLS),
             log_R4: countIn(log(), 'run3', 'R4', LOG_COLS),
             api: res._api_calls, receipt: res.receipt.slice(0, 24) });
}
console.log('  submit  latest[R4]  log[R4]  api_calls');
for (const s of seq) {
  console.log('  N=' + s.n + '       ' + String(s.latest_R4).padEnd(10) + '  ' +
              String(s.log_R4).padEnd(7) + '  ' + s.api);
}
check('latest[R4] stays exactly one set', seq.map(s => s.latest_R4), [PER, PER, PER, PER]);
check('log[R4] grows (audit trail kept)', seq.map(s => s.log_R4),
  [PER * 2, PER * 3, PER * 4, PER * 5]);

const lostRows = [];
for (const s of SLOTS) {
  if (s === 'R4') continue;
  const now = countIn(latest(), 'run3', s, COLS);
  if (now !== before[s]) lostRows.push(s + ':' + before[s] + '->' + now);
}
check('other reviewers untouched', lostRows, []);

const bi = COLS.indexOf('build'), si = COLS.indexOf('slot'), sci = COLS.indexOf('score');
const r4latest = latest().data().filter(r => r[si] === 'R4');
check('latest[R4] holds the NEWEST score only',
  Array.from(new Set(r4latest.map(r => r[sci]))), ['N']);

hr('T3. API round trips per submission, by sheet size');
console.log('  (contrast: a per-row delete purge of %d rows is %d deleteRow calls alone)',
  PER, PER);
SS = new Spreadsheet();
for (let k = 0; k < 6; k++) {
  const s = SLOTS[k % SLOTS.length];
  const res = post('run3', s, marks(s));
  console.log('  submission ' + (k + 1) + '  log_rows=' +
              String(res.log_rows).padEnd(6) + ' api_calls=' + res._api_calls +
              '  cells_touched=' + CELLS);
}

hr('T4. Rejections write nothing');
SS = new Spreadsheet();
post('run3', 'R1', marks('R1'));
const baseline = log().data().length;
const bad = [
  ['missing build', () => post('', 'R1', marks('R1')), 'missing_build'],
  ['missing slot', () => post('run3', '', marks('R1')), 'missing_slot'],
  ['no rows', () => post('run3', 'R1', []), 'no_rows'],
  ['bad json', () => JSON.parse(sandbox.doPost(
    { postData: { contents: '{not json' } }).getContent()), 'bad_json'],
  ['empty body', () => JSON.parse(sandbox.doPost({}).getContent()), 'empty_body'],
];
for (const [label, fn, want] of bad) {
  const res = fn();
  check(label + ' -> ok:false/' + want, [res.ok, res.error], [false, want]);
}
check('sheet unchanged by rejections', log().data().length, baseline);

hr('T5. Lock contention returns JSON, not an HTML error page');
lockFailNext = true;
const busy = post('run3', 'R2', marks('R2'));
check('busy -> ok:false', [busy.ok, busy.error], [false, 'busy']);
check('busy wrote nothing', log().data().length, baseline);

hr('T6. Drifted header is refused, not written into');
SS = new Spreadsheet();
post('run3', 'R1', marks('R1'));
const scrambled = LOG_COLS.slice();
scrambled[6] = 'comment'; scrambled[7] = 'score';     // swap score/comment
log()._rows[0] = scrambled;
const hm = post('run3', 'R2', marks('R2'));
check('header_mismatch refused', [hm.ok, hm.error], [false, 'header_mismatch']);
console.log('  detail: %s', hm.header_detail || hm.detail);

hr('T7. Server overrides client-claimed build/slot (no cross-reviewer writes)');
SS = new Spreadsheet();
const forged = marks('R1').map(r => Object.assign({}, r, { build: 'run3', slot: 'R7' }));
post('run3', 'R1', forged);
check('forged slot ignored', [countIn(log(), 'run3', 'R1', LOG_COLS),
                              countIn(log(), 'run3', 'R7', LOG_COLS)], [PER, 0]);

hr('T8. Column contract');
check('cols 1-13 are the frozen spec block', LOG_COLS.slice(0, 13), COLS);
check('spec block order exact', COLS, ['received_at', 'build', 'slot', 'name', 'run',
  'item', 'score', 'comment', 'flag_false_premise', 'quote', 'first_touch',
  'last_touch', 'secs_on_item']);
check('audit cols appended after', LOG_COLS.slice(13),
  ['submission_id', 'seq', 'client_saved_at']);
SS = new Spreadsheet();
post('run3', 'R1', marks('R1'));
check('latest header == spec cols', latest()._rows[0].slice(0, 13), COLS);
// latest deliberately carries the audit columns too (F6): an analyst must be
// able to see that a mark was revised. Cols 1-13 stay the spec block.
check('latest width is spec block + audit', latest().getLastColumn(),
  LOG_COLS.length);
check('latest cols 1-13 unchanged', latest()._rows[0].slice(0, 13), COLS);

hr('T9. New score vocabulary passes through unvalidated');
SS = new Spreadsheet();
const vocab = ['Y', 'N', 'NA', 'NA-item', 'NA-agent', 'ABSTAIN'];
const vrows = vocab.map((v, i) => ({ name: 'r', run: 'RUN00', item: 'ITEM' + i, score: v }));
post('run3', 'R1', vrows);
check('all six values stored verbatim',
  log().data().map(r => r[LOG_COLS.indexOf('score')]), vocab);

hr('T10. doGet is diagnostic');
const g = JSON.parse(sandbox.doGet().getContent());
console.log(JSON.stringify(g, null, 2).split('\n').slice(0, 22).join('\n'));
check('doGet ok', g.ok, true);
check('doGet names the sheet', typeof g.spreadsheet, 'string');
check('doGet reports row count', g.log_rows, vocab.length);
check('doGet reports header_ok', g.header_ok, true);

hr('T11. doGet surfaces a drifted header as ok:false');
log()._rows[0] = scrambled;
const g2 = JSON.parse(sandbox.doGet().getContent());
check('doGet ok:false on drift', [g2.ok, g2.error], [false, 'header_mismatch']);

hr('T13. Key separator: ids containing spaces must not collide');
SS = new Spreadsheet();
// "A B"/"C" and "A"/"B C" join to the same string under a space separator.
post('run3', 'R1', [
  { name: 'r', run: 'A B', item: 'C',   score: 'Y' },
  { name: 'r', run: 'A',   item: 'B C', score: 'N' },
]);
check('both marks survive de-dupe', latest().data().length, 2);
check('scores kept distinct',
  latest().data().map(r => r[COLS.indexOf('score')]).sort(), ['N', 'Y']);

hr('T12. A failing latest-rebuild still commits the log (ok:true + warning)');
SS = new Spreadsheet();
post('run3', 'R1', marks('R1'));
const goodRebuild = sandbox._rebuildLatest;
sandbox._rebuildLatest = function () { throw new Error('simulated rebuild failure'); };
const warned = post('run3', 'R2', marks('R2'));
check('log write still succeeded', [warned.ok, warned.rows_written], [true, PER]);
check('log holds both reviewers', log().data().length, PER * 2);
check('warning surfaced', warned.warnings.length, 1);
console.log('  warning: %s', warned.warnings[0]);
sandbox._rebuildLatest = goodRebuild;
const healed = sandbox.rebuildLatestNow();
check('rebuildLatestNow() heals the view', healed, PER * 2);

hr('T14. F4: sorting the log must not invert a revision');
SS = new Spreadsheet(); wipeProps();
post('run3', 'R1', [{ name: 'r', run: 'RUN00', item: 'BIO-1', score: 'Y' }]);
post('run3', 'R1', [{ name: 'r', run: 'RUN00', item: 'BIO-1', score: 'N' }]);
check('before sort: newest N wins',
  latest().data()[0][COLS.indexOf('score')], 'N');
// A reviewer clicks the score column header. Log row order is now Y, N -> N, Y.
const SC = LOG_COLS.indexOf('score');
log()._rows = [log()._rows[0]].concat(
  log().data().slice().sort((a, b) => String(a[SC]).localeCompare(String(b[SC]))));
check('log really was reordered',
  log().data().map(r => r[SC]), ['N', 'Y']);
sandbox.rebuildLatestNow();
check('after sort: newest N STILL wins (seq, not position)',
  latest().data()[0][COLS.indexOf('score')], 'N');

hr('T15. F5: a throw during the survivors write must not empty latest');
SS = new Spreadsheet(); wipeProps();
for (const s of ['R1', 'R2']) post('run3', s, marks(s));
check('latest full before', latest().data().length, PER * 2);
// Throw on the bulk write of survivors into `latest` (row 2, many rows).
// Under write-then-trim nothing has been cleared yet, so the old rows survive.
// Under the old clear-then-write order the body is already gone -> empty sheet.
const realSet = Range.prototype.setValues;
Range.prototype.setValues = function (v) {
  if (this.sheet._name === 'latest' && this.row === 2 && v.length > 1) {
    throw new Error('survivors write failed');
  }
  return realSet.call(this, v);
};
let threw = false;
try { sandbox.rebuildLatestNow(); } catch (e) { threw = true; }
Range.prototype.setValues = realSet;
check('the write did throw', threw, true);
check('latest is NOT empty', latest().data().length > 0, true);
check('R1 rows still all present',
  countIn(latest(), 'run3', 'R1', LOG_COLS), PER);
check('R2 rows still all present',
  countIn(latest(), 'run3', 'R2', LOG_COLS), PER);

hr('T16. F6: seq must not restart after a script-properties reset');
SS = new Spreadsheet(); wipeProps();
const s1 = post('run3', 'R1', marks('R1')).seq;
const s2 = post('run3', 'R2', marks('R2')).seq;
wipeProps();                       // properties cleared; log intact
const s3 = post('run3', 'R3', marks('R3')).seq;
check('seq strictly increases across a reset', [s1, s2, s3], [1, 2, 3]);
check('not the 1,2,1 pattern', s3 > s2, true);

hr('T17. F6: latest carries submission_id and seq');
SS = new Spreadsheet(); wipeProps();
post('run3', 'R1', marks('R1'));
check('latest header includes audit cols', latest()._rows[0], LOG_COLS);
check('latest width', latest().getLastColumn(), LOG_COLS.length);
const li = LOG_COLS.indexOf('submission_id'), ls = LOG_COLS.indexOf('seq');
check('submission_id populated in latest',
  latest().data()[0][li].length > 0, true);
check('seq populated in latest', Number(latest().data()[0][ls]), 1);

hr('T18. F7: doGet skips the census above budget');
SS = new Spreadsheet(); wipeProps();
post('run3', 'R1', marks('R1'));
const gSmall = JSON.parse(sandbox.doGet().getContent());
check('small log: census present', typeof gSmall.submissions_by_slot, 'object');
check('small log: not skipped', gSmall.census_skipped, undefined);
// Force the row count over budget without writing 20k rows.
const realLastRow = Sheet.prototype.getLastRow;
Sheet.prototype.getLastRow = function () {
  return this._name === 'scores' ? 25001 : realLastRow.call(this);
};
const gBig = JSON.parse(sandbox.doGet().getContent());
Sheet.prototype.getLastRow = realLastRow;
check('big log: census skipped', gBig.submissions_by_slot, null);
check('big log: reason given', typeof gBig.census_skipped, 'string');

hr('T19. F8: a stale tab resending an old set must lose');
SS = new Spreadsheet(); wipeProps();
// Reviewer answers N in the live tab (saved later).
sandbox.doPost({ postData: { contents: JSON.stringify({
  build: 'run3', slot: 'R1', client_saved_at: '2026-08-26T12:00:00.000Z',
  rows: [{ name: 'r', run: 'RUN00', item: 'BIO-1', score: 'N' }] }) } });
// A stale tab, open since the morning, autosaves its OLD answer set afterwards.
sandbox.doPost({ postData: { contents: JSON.stringify({
  build: 'run3', slot: 'R1', client_saved_at: '2026-08-26T09:00:00.000Z',
  rows: [{ name: 'r', run: 'RUN00', item: 'BIO-1', score: 'Y' }] }) } });
check('log kept both', log().data().length, 2);
check('stale resend does NOT win',
  latest().data()[0][COLS.indexOf('score')], 'N');
// Without client_saved_at the server cannot tell, and falls back to seq.
SS = new Spreadsheet(); wipeProps();
post('run3', 'R1', [{ name: 'r', run: 'RUN00', item: 'BIO-1', score: 'N' }]);
post('run3', 'R1', [{ name: 'r', run: 'RUN00', item: 'BIO-1', score: 'Y' }]);
check('no client_saved_at: later submission wins (documented fallback)',
  latest().data()[0][COLS.indexOf('score')], 'Y');

hr('T20. F3: the rebuild budget must clear one full study pass');
// Client submits once per run and resends the whole set: 13 * sum(1..36) rows.
const perReviewer = 13 * (36 * 37 / 2);
const sevenReviewers = perReviewer * 7;
console.log('  worst-case log rows for 7 reviewers: ' + sevenReviewers);
console.log('  MAX_LOG_ROWS_FOR_AUTO_REBUILD       : ' +
            sandbox.MAX_LOG_ROWS_FOR_AUTO_REBUILD);
check('one full pass fits under the budget',
  sandbox.MAX_LOG_ROWS_FOR_AUTO_REBUILD > sevenReviewers, true);
check('budget derived from cells, not rounds',
  sandbox.MAX_LOG_ROWS_FOR_AUTO_REBUILD,
  Math.floor(sandbox.MAX_REBUILD_CELLS / sandbox.LOG_COLS.length));

hr('T21. Staleness is durable and doGet reports it');
SS = new Spreadsheet(); wipeProps();
post('run3', 'R1', marks('R1'));
check('not stale after a clean submit',
  JSON.parse(sandbox.doGet().getContent()).latest_stale, null);
const good = sandbox._rebuildLatest;
sandbox._rebuildLatest = function () { throw new Error('boom'); };
const w = post('run3', 'R2', marks('R2'));
sandbox._rebuildLatest = good;
check('submit still ok', w.ok, true);
check('doGet now reports stale',
  typeof JSON.parse(sandbox.doGet().getContent()).latest_stale, 'string');
sandbox.rebuildLatestNow();
check('rebuildLatestNow clears it',
  JSON.parse(sandbox.doGet().getContent()).latest_stale, null);

hr('T22. D4: the score vocabulary is enforced server-side');
SS = new Spreadsheet(); wipeProps();
const VOCAB = ['', 'Y', 'N', 'NA', 'NA-item', 'NA-agent', 'ABSTAIN'];
const okRows = VOCAB.map((v, i) => ({ name: 'r', run: 'RUN00', item: 'I' + i, score: v }));
const accepted = post('run3', 'R1', okRows);
check('all seven accepted values stored verbatim',
  [accepted.ok, log().data().map(r => r[LOG_COLS.indexOf('score')])],
  [true, VOCAB]);

const baseRows = log().data().length;
const rejected = post('run3', 'R1', [
  { name: 'r', run: 'RUN00', item: 'BIO-1', score: 'Y' },
  { name: 'r', run: 'RUN00', item: 'BIO-2', score: 'MAYBE' },
]);
check('unknown value -> ok:false/bad_score',
  [rejected.ok, rejected.error], [false, 'bad_score']);
check('the whole submission is refused, nothing written',
  log().data().length, baseRows);
check('the error names the offending value',
  rejected.detail.indexOf('MAYBE') !== -1, true);
check('the error names the allowed set',
  rejected.detail.indexOf('NA-agent') !== -1, true);

// The case that motivated this: a client emitting plain NA where the rubric
// needs NA-item vs NA-agent is NOT caught, because NA is a legal value. The
// guard catches malformed values, not a wrong-but-legal one.
const naOk = post('run3', 'R2', [{ name: 'r', run: 'RUN00', item: 'DEC-3', score: 'NA' }]);
check('plain NA is legal (documented limit of this guard)', naOk.ok, true);

hr('T23. D4: surrounding whitespace is normalised, not silently stored');
SS = new Spreadsheet(); wipeProps();
const padded = post('run3', 'R1', [
  { name: 'r', run: 'RUN00', item: 'BIO-1', score: '  Y  ' },
  { name: 'r', run: 'RUN00', item: 'BIO-2', score: 'ABSTAIN ' },
]);
check('padded values accepted', padded.ok, true);
check('stored trimmed so an analyst filter matches',
  log().data().map(r => r[LOG_COLS.indexOf('score')]), ['Y', 'ABSTAIN']);
check('latest agrees',
  latest().data().map(r => r[COLS.indexOf('score')]), ['Y', 'ABSTAIN']);

hr('RESULT');
console.log(FAILS === 0 ? 'ALL CHECKS PASSED' : FAILS + ' CHECK(S) FAILED');
process.exit(FAILS === 0 ? 0 : 1);
