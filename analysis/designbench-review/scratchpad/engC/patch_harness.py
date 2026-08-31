"""Extend harness.js: deleteProperty stub, property reset, and T14-T21 covering
F3-F8. ASCII only, idempotent, asserts each anchor matches once.
"""
import io
import sys

PATH = sys.argv[1] if len(sys.argv) > 1 else 'harness.js'
NL = chr(10)
src = io.open(PATH, encoding='utf-8').read()

if 'T14. F4' in src:
    print('already patched; nothing to do')
    raise SystemExit(0)

subs = []


def sub(old, new, label):
    subs.append((old, new, label))


# --- stub: deleteProperty + resettable store -------------------------------
sub("""  PropertiesService: {
    _p: {},
    getScriptProperties() {
      const p = this._p;
      return {
        getProperty: k => (k in p ? p[k] : null),
        setProperty: (k, v) => { p[k] = v; },
      };
    },
  },""",
    """  PropertiesService: {
    _p: {},
    getScriptProperties() {
      const self = this;
      return {
        getProperty: k => (k in self._p ? self._p[k] : null),
        setProperty: (k, v) => { self._p[k] = String(v); },
        deleteProperty: (k) => { delete self._p[k]; },
      };
    },
  },""",
    'properties stub')

# --- helper: wipe script properties, as a reset would ----------------------
sub("""function log() { return SS.getSheetByName('scores'); }""",
    """function wipeProps() { sandbox.PropertiesService._p = {}; }
function props() { return sandbox.PropertiesService._p; }

function log() { return SS.getSheetByName('scores'); }""",
    'prop helpers')

# --- new tests, inserted before the RESULT banner -------------------------
NEW_TESTS = """hr('T14. F4: sorting the log must not invert a revision');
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

hr('T15. F5: a throw during the trim must not empty latest');
SS = new Spreadsheet(); wipeProps();
for (const s of ['R1', 'R2']) post('run3', s, marks(s));
check('latest full before', latest().data().length, PER * 2);
// Shrink the survivor set so a trim is required, and make the trim throw.
const realClear = Range.prototype.clearContents;
Range.prototype.clearContents = function () { throw new Error('trim failed'); };
let threw = false;
try { sandbox.rebuildLatestNow(); } catch (e) { threw = true; }
Range.prototype.clearContents = realClear;
check('latest is NOT empty after a failed trim', latest().data().length >= PER * 2, true);
check('current rows still present',
  countIn(latest(), 'run3', 'R1', LOG_COLS), PER);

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

hr('RESULT');"""

sub("hr('RESULT');", NEW_TESTS, 'new tests')

for old, new, label in subs:
    n = src.count(old)
    assert n == 1, 'pattern %r matched %d times, expected 1' % (label, n)
    src = src.replace(old, new)
    print('  ok  %s' % label)

io.open(PATH, 'w', encoding='utf-8').write(src)
print('patched %d sites' % len(subs))
