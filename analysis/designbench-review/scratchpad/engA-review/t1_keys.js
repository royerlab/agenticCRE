// FINDING 1 candidate: does a client/server key-name mismatch fail loudly or silently?
const load = require('./load.js');
const GOOD = {name:'Reviewer-A',run:'P4',item:'BIO-6',score:'N',comment:'markers are myeloid',
              flag_false_premise:'Y',quote:'blood island',first_touch:'2026-08-26T10:00:00Z',
              last_touch:'2026-08-26T10:01:00Z',secs_on_item:60};
// A plausible frontend drift: eng-B is writing a NEW renderer whose rubric rows are keyed
// `code` (the DOM contract says tr[data-code]) and whose flag is `wrong` (name="..__WRONG__..").
const DRIFT = {name:'Reviewer-A',run:'P4',code:'BIO-6',score:'N',comment:'markers are myeloid',
               wrong:'Y',quote:'blood island',first:'2026-08-26T10:00:00Z',
               last:'2026-08-26T10:01:00Z',secs:60};

function run(row, label) {
  const e = load();
  const r = e.post({build:'run3',slot:'R1',rows:[row]});
  const hdr = e.__sheets.scores.data[0];
  const got = e.__sheets.scores.data[1];
  const blanks = got.filter(v => v === '').length;
  console.log(label);
  console.log('   response      : ok=%s rows_written=%s latest_rows=%s warnings=%s',
              r.ok, r.rows_written, r.latest_rows, JSON.stringify(r.warnings));
  console.log('   row written   : %s', JSON.stringify(got));
  console.log('   blank cells   : %d of %d', blanks, got.length);
  return {ok:r.ok, blanks, n:got.length};
}
const a = run(GOOD,  'A. client sends spec 6c key names');
const b = run(DRIFT, 'B. client drifts to DOM-contract key names (code/wrong/first/last/secs)');
console.log('');
console.log('VERDICT: drifted payload -> ok=%s, %d of %d cells blank, no error, no warning.',
            b.ok, b.blanks, b.n);
console.log('         The 5 server-stamped cells survive, so the row LOOKS populated in the');
console.log('         sheet: received_at, build, slot, submission_id, seq are all present.');
console.log('         A 468-row submission of pure blanks reports rows_written=468.');
