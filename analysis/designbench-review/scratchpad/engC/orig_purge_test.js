/**
 * Settle the disputed claim: which purge reading did the ORIGINAL
 * apps-script-endpoint.gs implement?
 *
 * The prototype directory is UNTRACKED in git, so there is no committed baseline
 * to diff against. The `_purge` below is transcribed verbatim from the file as it
 * stood before I edited it (read at the start of this task). Line numbers 71-81
 * of the 86-line original.
 *
 * Run: node orig_purge_test.js
 */
'use strict';

const COLS = ['received_at', 'build', 'slot', 'name', 'run', 'item', 'score', 'comment',
              'flag_false_premise', 'quote', 'first_touch', 'last_touch', 'secs_on_item'];

/* ---- verbatim from the original file, lines 71-81 ------------------------- */
function _purge(sh, build, slot) {
  var last = sh.getLastRow();
  if (last < 2) return;
  var vals = sh.getRange(2, 1, last - 1, COLS.length).getValues();
  var bi = COLS.indexOf('build'), si = COLS.indexOf('slot');
  for (var i = vals.length - 1; i >= 0; i--) {
    if (String(vals[i][bi]) === String(build) && String(vals[i][si]) === String(slot)) {
      sh.deleteRow(i + 2);
    }
  }
}
/* -------------------------------------------------------------------------- */

let CALLS = 0;

function makeSheet(rows) {
  const grid = [COLS.slice()].concat(rows.map(r => r.slice()));
  return {
    _rows: grid,
    getLastRow() { CALLS++; return this._rows.length; },
    getRange(row, col, nRows, nCols) {
      const self = this;
      return {
        getValues() {
          CALLS++;
          return self._rows.slice(row - 1, row - 1 + nRows)
                           .map(r => r.slice(col - 1, col - 1 + nCols));
        },
        setValues(v) {
          CALLS++;
          for (let k = 0; k < v.length; k++) {
            while (self._rows.length <= row - 1 + k) self._rows.push([]);
            self._rows[row - 1 + k] = v[k].slice();
          }
        },
      };
    },
    deleteRow(r) { CALLS++; this._rows.splice(r - 1, 1); },
    data() { return this._rows.slice(1); },
  };
}

const BI = COLS.indexOf('build'), SI = COLS.indexOf('slot');
const N_RUNS = 36, N_ITEMS = 13, PER = N_RUNS * N_ITEMS;
const SLOTS = ['R1', 'R2', 'R3', 'R4', 'R5', 'R6', 'R7'];

function block(build, slot) {
  const out = [];
  for (let r = 0; r < N_RUNS; r++) {
    for (let i = 0; i < N_ITEMS; i++) {
      const row = new Array(COLS.length).fill('');
      row[0] = '2026-08-26T00:00:00.000Z';
      row[BI] = build; row[SI] = slot;
      row[COLS.indexOf('run')] = 'RUN' + r;
      row[COLS.indexOf('item')] = 'ITEM' + i;
      row[COLS.indexOf('score')] = 'Y';
      out.push(row);
    }
  }
  return out;
}

function census(sh) {
  const c = {};
  for (const r of sh.data()) {
    const k = String(r[BI]) + '/' + String(r[SI]);
    c[k] = (c[k] || 0) + 1;
  }
  return c;
}

// Full sheet: all seven reviewers submitted once.
let rows = [];
for (const s of SLOTS) rows = rows.concat(block('run3', s));

const sh = makeSheet(rows);
const before = census(sh);
CALLS = 0;
_purge(sh, 'run3', 'R4');
const purgeCalls = CALLS;

// then doPost appends the new set
const last = sh.getLastRow();
sh.getRange(last + 1, 1, PER, COLS.length).setValues(block('run3', 'R4'));
const after = census(sh);

console.log('='.repeat(74));
console.log('ORIGINAL _purge (cached snapshot, REVERSE iteration) — R4 re-submits');
console.log('='.repeat(74));
console.log('sheet before : %d data rows across %d reviewers',
  Object.values(before).reduce((a, b) => a + b, 0), Object.keys(before).length);
console.log('');
console.log('  slot   before   after   delta');
let corrupt = false;
for (const s of SLOTS) {
  const k = 'run3/' + s;
  const b = before[k] || 0, a = after[k] || 0;
  const d = a - b;
  if (d !== 0) corrupt = true;
  console.log('  ' + s + '     ' + String(b).padEnd(8) + ' ' + String(a).padEnd(7) +
              ' ' + (d === 0 ? '0' : (d > 0 ? '+' + d : String(d))));
}
console.log('');
console.log('R4 rows after re-submit : %d   (correct = %d)', after['run3/R4'] || 0, PER);
var _d = (after['run3/R4'] || 0) - PER;
console.log('stale/extra R4 rows     : ' + (_d >= 0 ? '+' + _d : String(_d)));
console.log('other reviewers changed : %s', corrupt ? 'YES' : 'NO');
console.log('deleteRow-driven calls  : %d to purge %d rows', purgeCalls, PER);
console.log('');
const ok = (after['run3/R4'] === PER) && !corrupt;
console.log('VERDICT: the original _purge is %s', ok ? 'CORRECT' : 'CORRUPTING');
console.log('');
console.log('The brief asserted this loop corrupts data "in both plausible readings".');
console.log('It implements a THIRD reading — cached snapshot + reverse iteration —');
console.log('which is the standard correct idiom: deleting row i+2 shifts only rows');
console.log('BELOW it, and reverse iteration has already passed those.');
console.log('The real defect is cost: %d API round trips per purge.', purgeCalls);
process.exit(ok ? 0 : 1);
