"""Replace _rebuildLatest with the F4 (seq ordering) + F5 (write-then-trim) version.

Splices by line range and builds the new text from ASCII only, so no unicode
escape can be mangled in transit. Idempotent: refuses to run twice.
"""
import io
import sys

PATH = sys.argv[1] if len(sys.argv) > 1 else 'apps-script-endpoint.gs'
NL = chr(10)

NEW = '''/**
 * Which of two rows for the same mark is the current one.
 *
 * Order of precedence:
 *
 *   1. `client_saved_at` when BOTH rows carry it. This is the only field that
 *      can tell a genuine revision apart from a stale browser tab resending an
 *      old answer set: the stale tab's saved-at is older even though it reaches
 *      the server later. ISO-8601 UTC strings compare correctly as strings.
 *   2. `seq`, the server's monotonic submission counter.
 *   3. Position in the log, as a last resort.
 *
 * Never rely on position alone. Position is what a reader sees, and a reader can
 * change it: one click on a Sheets column header re-sorts the log, which would
 * silently invert every revision so that a later N loses to an earlier Y.
 */
function _isNewer(a, b) {
  if (a.csa && b.csa && a.csa !== b.csa) return a.csa > b.csa;
  if (a.seq !== b.seq) return a.seq > b.seq;
  return a.pos > b.pos;
}

/**
 * Rebuild the derived current view from the append-only log.
 *
 * Row ORDER in the output follows each key's first appearance in the log, which
 * keeps a reviewer's marks grouped as submitted. Which row WINS for a key is
 * decided by _isNewer, independently of order.
 *
 * Write order is deliberate: header, then survivors, then trim the surplus tail.
 * An earlier version cleared the body FIRST, which reintroduced the very
 * non-atomic window that append-only exists to avoid: a throw between the clear
 * and the write left `latest` empty while doPost still returned ok:true. Writing
 * first means rows 2..N+1 hold valid current data at every instant. The residual
 * is stale surplus rows at the BOTTOM if step 3 fails, which is visible and
 * recoverable, rather than an empty sheet.
 */
function _rebuildLatest() {
  var ss  = SpreadsheetApp.getActiveSpreadsheet();
  var log = ss.getSheetByName(LOG_SHEET);
  if (!log || log.getLastRow() < 2) return 0;

  var nCols = LOG_COLS.length;
  var vals = log.getRange(2, 1, log.getLastRow() - 1, nCols).getValues();

  var keyIdx = KEY_COLS.map(function (c) { return LOG_COLS.indexOf(c); });
  var seqIdx = LOG_COLS.indexOf('seq');
  var csaIdx = LOG_COLS.indexOf('client_saved_at');

  var order = [];
  var best = {};
  for (var i = 0; i < vals.length; i++) {
    var row = vals[i];
    var k = keyIdx.map(function (j) { return String(row[j]); }).join(KEY_SEP);
    var sq = Number(row[seqIdx]);
    var cand = {
      row: row,
      seq: isNaN(sq) ? -1 : sq,
      csa: String(row[csaIdx] == null ? '' : row[csaIdx]),
      pos: i
    };
    if (!(k in best)) { order.push(k); best[k] = cand; }
    else if (_isNewer(cand, best[k])) { best[k] = cand; }
  }

  var out = order.map(function (k) { return best[k].row; });

  var lat = ss.getSheetByName(LATEST_SHEET);
  if (!lat) lat = ss.insertSheet(LATEST_SHEET);
  var oldLast = lat.getLastRow();

  // 1. Header. Idempotent, and self-healing if someone edited it.
  lat.getRange(1, 1, 1, nCols).setValues([LOG_COLS]);
  lat.setFrozenRows(1);

  // 2. Survivors, written over whatever was there.
  if (out.length) {
    lat.getRange(2, 1, out.length, nCols).setValues(out);
  }

  // 3. Trim only the surplus tail, after the new data is already in place.
  var surplusFrom = out.length + 2;
  if (oldLast >= surplusFrom) {
    lat.getRange(surplusFrom, 1, oldLast - surplusFrom + 1,
                 Math.max(lat.getLastColumn(), nCols)).clearContents();
  }

  return out.length;
}'''

src = io.open(PATH, encoding='utf-8').read()
lines = src.split(NL)

if 'function _isNewer' in src:
    print('already patched; nothing to do')
    raise SystemExit(0)

start = [i for i, l in enumerate(lines) if l.startswith('function _rebuildLatest')]
assert len(start) == 1, 'expected exactly one _rebuildLatest, found %d' % len(start)
start = start[0]
end = start
while lines[end] != '}':
    end += 1

# Keep the preceding docblock out of the splice: walk back over the /** ... */
doc = start
if lines[start - 1].strip().endswith('*/'):
    doc = start - 1
    while not lines[doc].strip().startswith('/**'):
        doc -= 1

out = lines[:doc] + NEW.split(NL) + lines[end + 1:]
io.open(PATH, 'w', encoding='utf-8').write(NL.join(out))
print('replaced lines %d..%d (%d lines -> %d)'
      % (doc + 1, end + 1, end - doc + 1, len(NEW.split(NL))))
