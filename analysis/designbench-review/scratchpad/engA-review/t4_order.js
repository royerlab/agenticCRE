const load = require('./load.js');
const R=(o)=>Object.assign({name:'N',run:'F2',item:'BIO-1',score:'Y',comment:'',
  flag_false_premise:'',quote:'',first_touch:'',last_touch:'',secs_on_item:''},o);
const S=15, I={build:1,slot:2,run:4,item:5,score:6,sid:13,seq:14};

console.log('=== Q2a  is seq monotonic with row order?  (it is, under the lock) ===');
{
  const e=load();
  for (const v of ['Y','N','NA','Y']) e.post({build:'b',slot:'R1',rows:[R({score:v})]});
  const log=e.__sheets.scores.data.slice(1);
  console.log('  row order : %s', log.map(r=>r[I.score]).join(','));
  console.log('  seq       : %s', log.map(r=>r[I.seq]).join(','));
  console.log('  agree     : %s', log.every((r,i)=>r[I.seq]===i+1) ? 'yes' : 'NO');
}

console.log('\n=== Q2b  seq after a script-properties reset (script copy / operator clears) ===');
{
  const e=load();
  e.post({build:'b',slot:'R1',rows:[R({score:'Y'})]});
  e.post({build:'b',slot:'R1',rows:[R({score:'N'})]});
  delete e.__props.seq;                                  // properties reset
  e.post({build:'b',slot:'R1',rows:[R({score:'NA'})]});
  const log=e.__sheets.scores.data.slice(1);
  console.log('  row order : %s', log.map(r=>r[I.score]).join(','));
  console.log('  seq       : %s   <-- no longer monotonic', log.map(r=>r[I.seq]).join(','));
  const byRow=log[log.length-1][I.score];
  const maxSeq=log.reduce((a,b)=>b[I.seq]>=a[I.seq]?b:a)[I.score];
  console.log('  server rule (last row)      -> %s', byRow);
  console.log('  analyst rule (max seq)      -> %s', maxSeq);
  console.log('  SAME ANSWER? %s', byRow===maxSeq ? 'yes' : 'NO - the two rules disagree');
}

console.log('\n=== Q2c  someone sorts the `scores` sheet in the Sheets UI (one click) ===');
{
  const e=load();
  e.post({build:'b',slot:'R1',rows:[R({item:'BIO-1',score:'Y'})]});   // original
  e.post({build:'b',slot:'R1',rows:[R({item:'BIO-1',score:'N'})]});   // revision, correct answer
  let lat=e.__sheets.latest.data.slice(1).filter(x=>x.some(v=>v!==''));
  console.log('  before sort: latest BIO-1 = %s  (revision wins, correct)', lat[0][I.score]);
  // sort the append-only log by `score` -- a plausible thing for an operator to do
  const hdr=e.__sheets.scores.data[0], body=e.__sheets.scores.data.slice(1);
  body.sort((a,b)=>String(a[I.score]).localeCompare(String(b[I.score])));
  e.__sheets.scores.data=[hdr].concat(body);
  const n=e.call('rebuildLatestNow');
  lat=e.__sheets.latest.data.slice(1).filter(x=>x.some(v=>v!==''));
  console.log('  after sort : latest BIO-1 = %s  (rebuild returned %d rows)', lat[0][I.score], n);
  console.log('  -> %s', lat[0][I.score]==='N'
      ? 'survived' : 'SILENTLY WRONG: the superseded mark is now the current grade');
  console.log('  seq is present on every row and would have made this sort-proof, but');
  console.log('  _rebuildLatest never reads it -- it uses positional row order only.');
}

console.log('\n=== Q2d  two submissions from the same slot, stale tab last ===');
{
  const e=load();
  // tab A opened yesterday holds only BIO-1=Y; tab B has the reviewer's real current work
  e.post({build:'b',slot:'R1',rows:[R({item:'BIO-1',score:'N'}),R({item:'BIO-2',score:'N'})]}); // tab B, current
  e.post({build:'b',slot:'R1',rows:[R({item:'BIO-1',score:'Y'})]});                            // tab A, stale
  const lat=e.__sheets.latest.data.slice(1).filter(x=>x.some(v=>v!==''));
  const m=Object.fromEntries(lat.map(r=>[r[I.item],r[I.score]]));
  console.log('  latest: %s', JSON.stringify(m));
  console.log('  BIO-1 = %s (the stale tab\'s value; last-in-log wins by rule)', m['BIO-1']);
  console.log('  Nothing in the payload dates a submission, so the server cannot tell a');
  console.log('  stale resend from a revision. There is no client sequence number sent.');
}

console.log('\n=== Q2e  does `latest` let an analyst detect any of this? ===');
{
  const e=load();
  e.post({build:'b',slot:'R1',rows:[R({score:'Y'})]});
  e.post({build:'b',slot:'R1',rows:[R({score:'N'})]});
  console.log('  latest columns: %s', e.__sheets.latest.data[0].join(','));
  console.log('  submission_id / seq present in latest? %s',
    e.__sheets.latest.data[0].includes('seq') ? 'yes' : 'NO - audit columns are dropped');
  console.log('  So from `latest` alone you cannot tell a mark was ever revised, nor which');
  console.log('  submission it came from. received_at is the only trace.');
}
