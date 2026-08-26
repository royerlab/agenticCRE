"""D4: validate the score vocabulary server-side and reject with a named error.

ASCII only. Idempotent. Asserts each anchor matches exactly once.
"""
import io
import sys

PATH = sys.argv[1] if len(sys.argv) > 1 else 'apps-script-endpoint.gs'
src = io.open(PATH, encoding='utf-8').read()

if 'SCORE_VOCAB' in src:
    print('already patched; nothing to do')
    raise SystemExit(0)

subs = []


def sub(old, new, label):
    subs.append((old, new, label))


# --- the vocabulary constant ------------------------------------------------
sub("""// Script-property keys.""",
    """/**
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

// Script-property keys.""",
    'SCORE_VOCAB constant')

# --- validation in doPost ---------------------------------------------------
sub("""    var log = _logSheet();""",
    """    var bad = _badScores(rows);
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

    var log = _logSheet();""",
    'doPost validation')

# --- normalise the stored value --------------------------------------------
sub("""        if (c === 'client_saved_at')  return clientSavedAt;
        return r[c] == null ? '' : r[c];""",
    """        if (c === 'client_saved_at')  return clientSavedAt;
        // Store the trimmed score. Validation already accepted it, and a
        // trailing space would break an analyst's filter for no visible reason.
        if (c === 'score')            return _normScore(r[c]);
        return r[c] == null ? '' : r[c];""",
    'normalise score')

# --- helpers ---------------------------------------------------------------
sub("""function _submissionId(build, slot, iso) {""",
    """/** Trimmed string form of a score cell. */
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

function _submissionId(build, slot, iso) {""",
    'helpers')

for old, new, label in subs:
    n = src.count(old)
    assert n == 1, 'pattern %r matched %d times, expected 1' % (label, n)
    src = src.replace(old, new)
    print('  ok  %s' % label)

io.open(PATH, 'w', encoding='utf-8').write(src)
print('patched %d sites' % len(subs))
