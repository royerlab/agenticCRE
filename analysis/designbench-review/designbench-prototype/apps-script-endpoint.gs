/**
 * CRE-DesignBench — score collection endpoint (Google Apps Script)
 *
 * Receives POSTs from the review page and records one row per
 * (reviewer x run x rubric item).
 *
 * Setup: see HOSTING-SETUP.md. Summary:
 *   1. Create a Google Sheet.
 *   2. Extensions -> Apps Script. Replace Code.gs with this file. Save.
 *   3. Deploy -> New deployment -> Web app
 *        Execute as:      Me
 *        Who has access:  Anyone            <- required; reviewers are not signed in
 *   4. Open the /exec URL in a browser. Confirm ok:true BEFORE wiring the HTML.
 *   5. Copy the /exec URL into ENDPOINT in the HTML.
 *
 * Note: the page posts Content-Type text/plain on purpose. That keeps it a
 * CORS "simple request", so the browser skips the preflight OPTIONS that Apps
 * Script web apps cannot answer. Do not "fix" this to application/json.
 *
 * ---------------------------------------------------------------------------
 * STORAGE MODEL — append-only log plus a derived current view
 * ---------------------------------------------------------------------------
 * `scores`  is an APPEND-ONLY log. Nothing is ever deleted from it. Every
 *           submission, including re-submissions, is kept.
 * `latest`  is DERIVED. It is rebuilt from the log on every submission and
 *           holds exactly one row per (build, slot, run, item) — the last
 *           occurrence in log row order. This is the sheet to analyse.
 *
 * Why not delete-then-append ("idempotent purge", spec §7):
 *
 *   Apps Script has no transaction across Sheets calls. Purge-then-append has a
 *   window in which the old rows are gone and the new ones are not yet written.
 *   Any failure in that window — quota, timeout, a thrown setValues — leaves the
 *   reviewer with ZERO server-side rows, and the previous good submission is
 *   unrecoverable from the sheet. Append-only has no such window: the worst case
 *   is a duplicate, which the derived view collapses and which a human can see.
 *
 *   The deletion path is also where every catastrophic bug in this class lives.
 *   A purge loop that walks a cached snapshot FORWARD destroys rows belonging to
 *   other reviewers, silently. Removing the delete call removes the bug class.
 *
 *   De-duplication moves to a single documented rule (last occurrence wins),
 *   applied here in `_rebuildLatest` rather than left to the analyst to
 *   remember. If that rebuild ever fails, the log is still intact.
 *
 * COLUMNS. Columns 1-13 are the spec §7 block, in exactly the spec's order, so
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
 */

var LOG_SHEET    = 'scores';
var LATEST_SHEET = 'latest';
var ENDPOINT_REV = '2026-08-26';

// Frozen: spec §7 column block, exact order. Do not reorder or insert.
var COLS = ['received_at', 'build', 'slot', 'name', 'run', 'item', 'score', 'comment',
            'flag_false_premise', 'quote', 'first_touch', 'last_touch', 'secs_on_item'];

/**
 * Audit columns, appended after the frozen block. Carried on BOTH sheets.
 *
 * `latest` used to drop these. That was wrong: an analyst looking at `latest`
 * could not see that a mark had ever been revised, or which submission it came
 * from. Both sheets now carry all of them.
 *
 * `client_saved_at` is optional and supplied by the client. See _isNewer.
 */
var AUDIT_COLS = ['submission_id', 'seq', 'client_saved_at'];
var LOG_COLS   = COLS.concat(AUDIT_COLS);

// Identity of a single mark, for the de-dupe rule.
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
var KEY_SEP = String.fromCharCode(0);

var MAX_ROWS_PER_SUBMIT = 20000;   // guard against a runaway client

/**
 * Budget for one `latest` rebuild, in cells read plus written.
 *
 * Above this, skip the automatic rebuild and record the staleness durably,
 * rather than risk the 6-minute execution limit part-way through a write.
 *
 * Budget CELLS, not "rounds". An earlier version of this constant was set by
 * counting complete rounds of re-submission, and the unit was wrong: the client
 * submits once PER RUN (36 times per reviewer), not once per reviewer, and it
 * resends the whole answer set each time. So one clean pass through the study is
 * 13 x sum(1..36) = 8,658 rows per reviewer, 60,606 for seven — about 18 rounds'
 * worth of rows, not one. A 60,000-row ceiling would have tripped on the final
 * run of the study. Sizing by cells removes the dependency on client cadence.
 */
var MAX_REBUILD_CELLS = 1500000;
var MAX_LOG_ROWS_FOR_AUTO_REBUILD =
  Math.floor(MAX_REBUILD_CELLS / (COLS.length + AUDIT_COLS.length));

/**
 * `doGet` is a health check an operator hits precisely when something is already
 * wrong, so it must not itself be the expensive call. Above this many rows it
 * reports the row count and skips the per-slot census.
 */
var MAX_LOG_ROWS_FOR_CENSUS = 20000;

/**
 * Accepted values for `score`. A submission carrying anything else is rejected
 * whole, and nothing is written.
 *
 * WHY REJECT RATHER THAN STORE VERBATIM. The analysis plan's rule that
 * `NA-agent` counts as No, and that its rate gets reported, only works if the
 * distinction survives the round trip. A client that emitted plain `NA` would
 * produce a Sheet that looks perfectly healthy and silently cannot answer the
 * question spec section 9 H1 exists to answer. Silent acceptance of a bad
 * payload is this system's dominant failure mode, so this one fails loudly.
 *
 * THE COST, STATED. This couples the endpoint to the rubric. Add a seventh
 * value to the UI without adding it here and every submission is refused with
 * `bad_score` until someone edits this line. That is deliberate: a refused
 * submission is visible and one line from fixed, and the reviewer's marks stay
 * in their browser. A mis-stored one is neither.
 *
 * An empty string is allowed: a row exists for any item that was scored OR
 * commented, so a comment-only row carries no score.
 */
var SCORE_VOCAB = ['', 'Y', 'N', 'NA', 'NA-item', 'NA-agent', 'ABSTAIN'];

// How many offending values to name in the error before truncating.
var MAX_BAD_SCORES_REPORTED = 5;

// Script-property keys.
var PROP_SEQ    = 'seq';
var PROP_STALE  = 'latest_stale';

/* ------------------------------------------------------------------ doPost */

function doPost(e) {
  var lock = LockService.getScriptLock();
  var haveLock = false;

  try {
    // tryLock must be inside the try. If waitLock throws from outside it, the
    // exception escapes doPost, Apps Script serves an HTML error page, and a
    // client that only reads response text reports success over a sheet that
    // was never written.
    haveLock = lock.tryLock(30000);
    if (!haveLock) {
      return _json({
        ok: false,
        error: 'busy',
        detail: 'Another submission held the lock for 30 s. Nothing was written. Retry.'
      });
    }

    if (!e || !e.postData || !e.postData.contents) {
      return _json({ ok: false, error: 'empty_body' });
    }

    var payload;
    try {
      payload = JSON.parse(e.postData.contents);
    } catch (perr) {
      return _json({ ok: false, error: 'bad_json', detail: String(perr) });
    }

    var build = payload.build == null ? '' : String(payload.build);
    var slot  = payload.slot  == null ? '' : String(payload.slot);
    var rows  = payload.rows || [];

    // Validate before touching the sheet. A submission with a missing build or
    // slot cannot be attributed to anyone and must not be written.
    if (!build) return _json({ ok: false, error: 'missing_build' });
    if (!slot)  return _json({ ok: false, error: 'missing_slot' });
    if (!rows.length) return _json({ ok: false, error: 'no_rows' });
    if (rows.length > MAX_ROWS_PER_SUBMIT) {
      return _json({ ok: false, error: 'too_many_rows', detail: rows.length });
    }

    var bad = _badScores(rows);
    if (bad.length) {
      return _json({
        ok: false,
        error: 'bad_score',
        detail: 'unrecognised score value(s): ' + bad.join('; ') +
                '. Allowed: ' + SCORE_VOCAB.map(function (v) {
                  return v === '' ? '(empty)' : v;
                }).join(', ') + '. Nothing was written.'
      });
    }

    var log = _logSheet();
    var hdr = _checkHeader(log, LOG_COLS);
    if (!hdr.ok) {
      // Writing into a shifted header would silently scramble every column.
      return _json({ ok: false, error: 'header_mismatch', detail: hdr.detail });
    }

    var now = new Date().toISOString();
    var submissionId = _submissionId(build, slot, now);
    var seq = _nextSeq(log);

    // Optional, and the only thing that can distinguish a genuine revision from
    // a stale tab resending an old answer set. See _isNewer. Absent is fine.
    var clientSavedAt = payload.client_saved_at == null
      ? '' : String(payload.client_saved_at);

    // Stamp server-side fields; never trust the client for these. The row's
    // build/slot come from the envelope so a row cannot claim another reviewer.
    var out = rows.map(function (r) {
      return LOG_COLS.map(function (c) {
        if (c === 'received_at')   return now;
        if (c === 'build')         return build;
        if (c === 'slot')          return slot;
        if (c === 'submission_id')    return submissionId;
        if (c === 'seq')              return seq;
        if (c === 'client_saved_at')  return clientSavedAt;
        // Store the trimmed score. Validation already accepted it, and a
        // trailing space would break an analyst's filter for no visible reason.
        if (c === 'score')            return _normScore(r[c]);
        return r[c] == null ? '' : r[c];
      });
    });

    var firstRow = log.getLastRow() + 1;
    log.getRange(firstRow, 1, out.length, LOG_COLS.length).setValues(out);

    // Commit the log write before reporting on it, so rows_written is a fact
    // about the spreadsheet and not about a pending buffer.
    SpreadsheetApp.flush();

    var logRows = log.getLastRow() - 1;
    var warnings = [];

    // The derived view is rebuilt after the authoritative write. If it fails the
    // log is still complete, so this is a warning and not a failed submission.
    var latestRows = null;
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
    }

    return _json({
      ok: true,
      rows_written: out.length,
      build: build,
      slot: slot,
      receipt: submissionId,
      submission_id: submissionId,
      seq: seq,
      first_row: firstRow,
      log_rows: logRows,
      latest_rows: latestRows,
      received_at: now,
      warnings: warnings
    });

  } catch (err) {
    return _json({ ok: false, error: 'server_error', detail: String(err) });
  } finally {
    if (haveLock) lock.releaseLock();
  }
}

/* ------------------------------------------------------------------- doGet */

/**
 * Health check. Spec §8 step 3 has the operator paste /exec into a browser and
 * confirm this BEFORE wiring the frontend, so it reports enough to diagnose the
 * two things that actually go wrong: wrong sheet, or a drifted header.
 */
function doGet() {
  try {
    var ss  = SpreadsheetApp.getActiveSpreadsheet();
    var log = ss.getSheetByName(LOG_SHEET);
    var lat = ss.getSheetByName(LATEST_SHEET);

    var info = {
      ok: true,
      service: 'cre-designbench-scores',
      endpoint_rev: ENDPOINT_REV,
      spreadsheet: ss.getName(),
      spreadsheet_id: ss.getId(),
      timezone: ss.getSpreadsheetTimeZone(),
      now: new Date().toISOString(),
      log_sheet: LOG_SHEET,
      latest_sheet: LATEST_SHEET,
      log_exists: !!log,
      latest_exists: !!lat,
      log_rows: log ? Math.max(0, log.getLastRow() - 1) : 0,
      latest_rows: lat ? Math.max(0, lat.getLastRow() - 1) : 0,
      expected_columns: LOG_COLS,
      // Non-null means `latest` is behind the log. Check this before analysing.
      latest_stale: _staleNote()
    };

    if (log) {
      var hdr = _checkHeader(log, LOG_COLS);
      info.header_ok = hdr.ok;
      if (!hdr.ok) {
        info.ok = false;
        info.error = 'header_mismatch';
        info.header_detail = hdr.detail;
      }
      if (info.log_rows > MAX_LOG_ROWS_FOR_CENSUS) {
        info.submissions_by_slot = null;
        info.census_skipped = 'log has ' + info.log_rows + ' rows, over the ' +
                              MAX_LOG_ROWS_FOR_CENSUS + ' row census budget';
      } else {
        info.submissions_by_slot = _submissionCensus(log);
      }
    } else {
      info.header_ok = null;
      info.note = 'No ' + LOG_SHEET + ' sheet yet. It is created on the first POST.';
    }

    return _json(info);
  } catch (err) {
    return _json({ ok: false, error: 'server_error', detail: String(err) });
  }
}

/* ----------------------------------------------------------------- sheets */

function _logSheet() {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  var sh = ss.getSheetByName(LOG_SHEET);
  if (!sh) sh = ss.insertSheet(LOG_SHEET);
  if (sh.getLastRow() === 0) {
    sh.getRange(1, 1, 1, LOG_COLS.length).setValues([LOG_COLS]);
    sh.setFrozenRows(1);
  }
  return sh;
}

/**
 * Verify the existing header matches, cell for cell. A sheet carried over from
 * an earlier revision can have a different column order; appending to it would
 * put comments under scores with no error anywhere.
 */
function _checkHeader(sh, expected) {
  var last = sh.getLastColumn();
  if (last < expected.length) {
    return { ok: false, detail: 'sheet has ' + last + ' columns, expected at least ' +
                                expected.length };
  }
  var have = sh.getRange(1, 1, 1, expected.length).getValues()[0];
  for (var i = 0; i < expected.length; i++) {
    if (String(have[i]).trim() !== expected[i]) {
      return { ok: false, detail: 'column ' + (i + 1) + ' is "' + have[i] +
                                  '", expected "' + expected[i] + '"' };
    }
  }
  return { ok: true, detail: '' };
}

/**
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
}

/* ------------------------------------------------------------------ helpers */

/** Trimmed string form of a score cell. */
function _normScore(v) {
  return v == null ? '' : String(v).trim();
}

/**
 * Score values in `rows` that are not in SCORE_VOCAB, as
 * "row <i> item <item>: <value>" strings. Empty array means the payload is fine.
 */
function _badScores(rows) {
  var out = [];
  for (var i = 0; i < rows.length; i++) {
    var v = _normScore(rows[i].score);
    if (SCORE_VOCAB.indexOf(v) === -1) {
      if (out.length < MAX_BAD_SCORES_REPORTED) {
        out.push('row ' + i + ' item ' + String(rows[i].item) + ': "' + v + '"');
      } else {
        out.push('and ' + (rows.length - i) + ' more not checked');
        return out;
      }
    }
  }
  return out;
}

function _submissionId(build, slot, iso) {
  return [build, slot, iso.replace(/[:.]/g, '-'),
          Utilities.getUuid().slice(0, 8)].join('_');
}

/** Monotonic submission counter. Cheap, and independent of clock resolution. */
/**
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
}

/** For doGet: how many submissions and rows each slot has in the log. */
function _submissionCensus(log) {
  if (log.getLastRow() < 2) return {};
  var bi = LOG_COLS.indexOf('build');
  var si = LOG_COLS.indexOf('slot');
  var ui = LOG_COLS.indexOf('submission_id');
  var vals = log.getRange(2, 1, log.getLastRow() - 1, LOG_COLS.length).getValues();
  var out = {};
  var seen = {};
  for (var i = 0; i < vals.length; i++) {
    var key = String(vals[i][bi]) + '/' + String(vals[i][si]);
    if (!out[key]) out[key] = { rows: 0, submissions: 0 };
    out[key].rows += 1;
    var u = key + '/' + String(vals[i][ui]);
    if (!seen[u]) { seen[u] = 1; out[key].submissions += 1; }
  }
  return out;
}

function _json(o) {
  return ContentService.createTextOutput(JSON.stringify(o))
                       .setMimeType(ContentService.MimeType.JSON);
}

/* --------------------------------------------------------------------------
 * Operator utilities — run from the Apps Script editor, not over HTTP.
 * -------------------------------------------------------------------------- */

/** Rebuild `latest` by hand, e.g. after a warning that the auto-rebuild failed. */
function rebuildLatestNow() {
  var lock = LockService.getScriptLock();
  if (!lock.tryLock(30000)) throw new Error('busy');
  try {
    var n = _rebuildLatest();
    _clearStale();
    SpreadsheetApp.flush();
    Logger.log('latest rebuilt: %s rows', n);
    return n;
  } finally {
    lock.releaseLock();
  }
}

/** Print what doGet would report. Use when the browser shows an error page. */
function selfTest() {
  Logger.log(doGet().getContent());
}
