"""Harness: warnings backstop (the 463b9dc class) + D4 score-vocabulary tests."""
import io
import sys

PATH = sys.argv[1] if len(sys.argv) > 1 else 'harness.js'
src = io.open(PATH, encoding='utf-8').read()

if 'T22. D4' in src:
    print('already patched; nothing to do')
    raise SystemExit(0)

subs = []


def sub(old, new, label):
    subs.append((old, new, label))


# --- the 463b9dc backstop: a swallowed throw must not read as success --------
sub("""check('log rows', log().data().length, PER * 7);""",
    """// Commit 463b9dc shipped with KEY_SEP undeclared. _rebuildLatest threw
// ReferenceError on every submission, the throw was swallowed into `warnings`,
// and the response stayed ok:true with latest_rows null. node --check passed.
// These two checks name that failure directly instead of leaving it to be
// inferred from a row count three lines later.
check('happy path emits NO warnings (a swallowed throw surfaces here)',
  r1.warnings, []);
check('latest_rows is a number, not null', typeof r1.latest_rows, 'number');
check('log rows', log().data().length, PER * 7);""",
    'warnings backstop')

# --- D4 tests --------------------------------------------------------------
NEW = """hr('T22. D4: the score vocabulary is enforced server-side');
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

hr('RESULT');"""

sub("hr('RESULT');", NEW, 'D4 tests')

for old, new, label in subs:
    n = src.count(old)
    assert n == 1, 'pattern %r matched %d times, expected 1' % (label, n)
    src = src.replace(old, new)
    print('  ok  %s' % label)

io.open(PATH, 'w', encoding='utf-8').write(src)
print('patched %d sites' % len(subs))
