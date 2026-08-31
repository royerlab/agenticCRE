"""F6 (seq re-seeding + audit cols on latest), F7 (census guard), F8
(client_saved_at), the durable staleness marker, and KEY_SEP.

ASCII only. Idempotent. Each replacement asserts it matched exactly once.
"""
import io
import sys

PATH = sys.argv[1] if len(sys.argv) > 1 else 'apps-script-endpoint.gs'
NL = chr(10)
src = io.open(PATH, encoding='utf-8').read()

if 'function _maxSeqInLog' in src:
    print('already patched; nothing to do')
    raise SystemExit(0)

subs = []


def sub(old, new, label):
    subs.append((old, new, label))


# --- KEY_SEP definition -----------------------------------------------------
sub("""// Identity of a single mark, for the de-dupe rule.
var KEY_COLS = ['build', 'slot', 'run', 'item'];""",
    """// Identity of a single mark, for the de-dupe rule.
var KEY_COLS = ['build', 'slot', 'run', 'item'];

/**
 * Separator for the composite de-dupe key. Must be a character that cannot occur
 * inside an id: a space would let run="A B"/item="C" and run="A"/item="B C"
 * collapse into one key. Built with fromCharCode rather than written as a literal
 * so no raw control byte ever enters this source file.
 *
 * Every key therefore contains NUL, so no key can collide with an
 * Object.prototype member name such as "toString" or "constructor".
 */
var KEY_SEP = String.fromCharCode(0);""",
    'KEY_SEP')

# --- doPost: client_saved_at + stale marker ---------------------------------
sub("""    var now = new Date().toISOString();
    var submissionId = _submissionId(build, slot, now);
    var seq = _nextSeq();""",
    """    var now = new Date().toISOString();
    var submissionId = _submissionId(build, slot, now);
    var seq = _nextSeq(log);

    // Optional, and the only thing that can distinguish a genuine revision from
    // a stale tab resending an old answer set. See _isNewer. Absent is fine.
    var clientSavedAt = payload.client_saved_at == null
      ? '' : String(payload.client_saved_at);""",
    'doPost seq/csa')

sub("""        if (c === 'submission_id') return submissionId;
        if (c === 'seq')           return seq;""",
    """        if (c === 'submission_id')    return submissionId;
        if (c === 'seq')              return seq;
        if (c === 'client_saved_at')  return clientSavedAt;""",
    'doPost row stamp')

sub("""    var latestRows = null;
    if (logRows > MAX_LOG_ROWS_FOR_AUTO_REBUILD) {
      warnings.push('latest_rebuild_skipped: log has ' + logRows + ' rows (limit ' +
                    MAX_LOG_ROWS_FOR_AUTO_REBUILD + '). Run rebuildLatestNow() ' +
                    'from the Apps Script editor. The log is complete.');
    } else {
      try {
        latestRows = _rebuildLatest();
      } catch (lerr) {
        warnings.push('latest_rebuild_failed: ' + String(lerr) +
                      ' — the log is complete; run rebuildLatestNow().');
      }
    }""",
    """    var latestRows = null;
    if (logRows > MAX_LOG_ROWS_FOR_AUTO_REBUILD) {
      _markStale('log has ' + logRows + ' rows, over the ' +
                 MAX_LOG_ROWS_FOR_AUTO_REBUILD + ' row rebuild budget');
      warnings.push('latest_rebuild_skipped: log has ' + logRows + ' rows (limit ' +
                    MAX_LOG_ROWS_FOR_AUTO_REBUILD + '). Run rebuildLatestNow() ' +
                    'from the Apps Script editor. The log is complete.');
    } else {
      try {
        latestRows = _rebuildLatest();
        _clearStale();
      } catch (lerr) {
        _markStale('rebuild threw: ' + String(lerr));
        warnings.push('latest_rebuild_failed: ' + String(lerr) +
                      ' — the log is complete; run rebuildLatestNow().');
      }
    }""",
    'doPost stale marker')

# --- _nextSeq: re-seed from the log ----------------------------------------
sub("""function _nextSeq() {
  var props = PropertiesService.getScriptProperties();
  var n = parseInt(props.getProperty('seq') || '0', 10);
  if (isNaN(n)) n = 0;
  n += 1;
  props.setProperty('seq', String(n));
  return n;
}""",
    """/**
 * Monotonic submission counter.
 *
 * Re-seeds from the log when the stored property is missing or unparseable.
 * Script properties can be cleared, and a fresh deployment over an existing
 * Sheet starts with none, in which case a naive counter restarts at 1 and the
 * sequence reads 1, 2, 1 — after which max-seq and log order disagree about
 * which mark is current. Re-seeding costs one extra read of one column, and only
 * on the submission that finds the property missing.
 */
function _nextSeq(log) {
  var props = PropertiesService.getScriptProperties();
  var raw = props.getProperty(PROP_SEQ);
  var n = parseInt(raw, 10);
  if (raw === null || raw === '' || isNaN(n)) {
    n = _maxSeqInLog(log);
  }
  n += 1;
  props.setProperty(PROP_SEQ, String(n));
  return n;
}

/** Highest seq already recorded in the log, or 0. Reads one column. */
function _maxSeqInLog(log) {
  if (!log || log.getLastRow() < 2) return 0;
  var col = LOG_COLS.indexOf('seq') + 1;
  var vals = log.getRange(2, col, log.getLastRow() - 1, 1).getValues();
  var m = 0;
  for (var i = 0; i < vals.length; i++) {
    var v = Number(vals[i][0]);
    if (!isNaN(v) && v > m) m = v;
  }
  return m;
}

/**
 * Staleness of `latest`, recorded in script properties so it survives the
 * response. A warning on one submission's JSON is invisible to any client that
 * does not read warnings, and the person harmed by a stale view is the analyst,
 * who never sees that response. doGet reports this.
 */
function _markStale(reason) {
  PropertiesService.getScriptProperties()
    .setProperty(PROP_STALE, new Date().toISOString() + ' ' + reason);
}

function _clearStale() {
  PropertiesService.getScriptProperties().deleteProperty(PROP_STALE);
}

function _staleNote() {
  return PropertiesService.getScriptProperties().getProperty(PROP_STALE);
}""",
    '_nextSeq')

# --- F7: guard the census --------------------------------------------------
sub("""      info.submissions_by_slot = _submissionCensus(log);""",
    """      if (info.log_rows > MAX_LOG_ROWS_FOR_CENSUS) {
        info.submissions_by_slot = null;
        info.census_skipped = 'log has ' + info.log_rows + ' rows, over the ' +
                              MAX_LOG_ROWS_FOR_CENSUS + ' row census budget';
      } else {
        info.submissions_by_slot = _submissionCensus(log);
      }""",
    'census guard')

# --- doGet: surface staleness ---------------------------------------------
sub("""      expected_columns: LOG_COLS
    };""",
    """      expected_columns: LOG_COLS,
      // Non-null means `latest` is behind the log. Check this before analysing.
      latest_stale: _staleNote()
    };""",
    'doGet stale')

# --- rebuildLatestNow should clear the marker ------------------------------
sub("""    var n = _rebuildLatest();
    SpreadsheetApp.flush();""",
    """    var n = _rebuildLatest();
    _clearStale();
    SpreadsheetApp.flush();""",
    'rebuildLatestNow clears stale')

# --- header comment: correct the now-wrong column claim -------------------
sub(""" * COLUMNS. Columns 1-13 are the spec §7 block, in exactly the spec's order, so
 * anything reading those 13 by name or by position is unaffected. `scores` adds
 * two audit columns AFTER that frozen block (14: submission_id, 15: seq).
 * `latest` carries the 13 spec columns only.
 */""",
    """ * COLUMNS. Columns 1-13 are the spec §7 block, in exactly the spec's order, so
 * anything reading those 13 by name or by position is unaffected. Three audit
 * columns follow that frozen block on BOTH sheets:
 * 14 submission_id, 15 seq, 16 client_saved_at.
 *
 * RESIDUAL RISKS, stated plainly rather than claimed away:
 *
 *   - Removing the delete call did not remove the delete-window bug class from
 *     the system. It RELOCATED it to `_rebuildLatest`, where the affected sheet
 *     is derived and rebuildable, so the worst case is a stale view rather than
 *     lost marks. `_rebuildLatest` writes before it trims for that reason.
 *   - `latest` staleness is recorded in script properties and reported by doGet.
 *     A submission's `warnings` array alone is not enough, because the analyst
 *     never sees a submission response.
 *   - `client_saved_at` trusts the reviewer's browser clock. Within one browser
 *     it is monotonic, which is the case that matters (a stale second tab).
 *     Across machines it is not, which is why reviewers are told to use one.
 */""",
    'header comment')

for old, new, label in subs:
    n = src.count(old)
    assert n == 1, 'pattern %r matched %d times, expected 1' % (label, n)
    src = src.replace(old, new)
    print('  ok  %s' % label)

io.open(PATH, 'w', encoding='utf-8').write(src)
print('patched %d sites' % len(subs))
