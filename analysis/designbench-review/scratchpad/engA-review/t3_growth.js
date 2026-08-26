const load = require('./load.js');
const R=(o)=>Object.assign({name:'N',run:'F2',item:'BIO-1',score:'Y',comment:'',
  flag_false_premise:'',quote:'',first_touch:'',last_touch:'',secs_on_item:''},o);

console.log('=== Q1  does the log reach MAX_LOG_ROWS_FOR_AUTO_REBUILD = 60,000? ===\n');
const RUNS=36, ITEMS=13, REVIEWERS=7;
console.log('The growth driver, read out of _inject.js:');
console.log('  * rows(rv) collects EVERY mark with a score or comment across ALL 36 panes.');
console.log('    A submission is always the reviewer\'s COMPLETE accumulated answer set.');
console.log('  * click on button[data-done] -> submit(true), silent. Spec 4 puts one');
console.log('    Mark-complete button per run, so a full pass fires 36 silent submissions.\n');

let total=0, perRev=0;
for (let k=1;k<=RUNS;k++) perRev += k*ITEMS;         // k runs marked -> k*13 rows resent
total = perRev*REVIEWERS;
console.log('Floor case: each reviewer marks each run complete exactly once, in order,');
console.log('never revises, never presses Submit explicitly.');
console.log('  rows per reviewer = 13 * (1+2+...+36) = 13 * %d = %s', RUNS*(RUNS+1)/2, perRev.toLocaleString());
console.log('  x %d reviewers    = %s rows', REVIEWERS, total.toLocaleString());
console.log('  threshold         = 60,000');
console.log('  -> %s\n', total>60000 ? 'THRESHOLD CROSSED on the floor case' : 'under threshold');

console.log('For comparison, the number the .gs header reasons from:');
console.log('  "3,276 rows per full round" = 7*36*13, i.e. ONE submission per reviewer.');
console.log('  60,000/3,276 = %s "complete rounds" -- which is the right arithmetic for a', (60000/3276).toFixed(1));
console.log('  model where each reviewer submits ONCE. The client submits 36 times.\n');

const subs = RUNS*REVIEWERS;
console.log('Submissions in the floor case: 36 x 7 = %d, each triggering a full rebuild.', subs);
console.log('Crossing point: reviewers all working in lockstep, threshold hit at run ~%d of 36.',
  (()=>{let t=0;for(let k=1;k<=RUNS;k++){t+=k*ITEMS*REVIEWERS;if(t>60000)return k;}return RUNS;})());

console.log('\n=== threshold behaviour, exercised on the real .gs ===');
{
  // shrink the constant rather than write 60k rows, so this is the shipped control flow
  const e = load({}, s => s.replace('var MAX_LOG_ROWS_FOR_AUTO_REBUILD = 60000;',
                                    'var MAX_LOG_ROWS_FOR_AUTO_REBUILD = 5;'));
  for (let i=0;i<3;i++) e.post({build:'run3',slot:'R1',rows:[R({item:'I'+i}),R({item:'J'+i})]});
  const r = e.post({build:'run3',slot:'R1',rows:[R({item:'LAST',score:'N'})]});
  console.log('  ok=%s  rows_written=%s  log_rows=%s  latest_rows=%s',
              r.ok, r.rows_written, r.log_rows, r.latest_rows);
  console.log('  warnings: %s', JSON.stringify(r.warnings));
  const lat = e.__sheets.latest.data.slice(1).filter(x=>x.some(v=>v!==''&&v!=null));
  console.log('  latest now holds %d rows and is STALE: it is missing the LAST mark.', lat.length);
  console.log('  latest contains item=LAST? %s', lat.some(x=>x[5]==='LAST'));
}

console.log('\n=== what the reference client does with that response ===');
console.log('  _inject.js:  .then(r => r.text()).then(() => flash("submitted - N marks"))');
console.log('  It never parses the body. ok:false and every warning are invisible.');
console.log('  It reports the CLIENT-side row count as the success message.');

console.log('\n=== doGet has no such guard ===');
{
  const e = load();
  for (let i=0;i<20;i++) e.post({build:'run3',slot:'R'+(i%7+1),rows:[R({item:'I'+i})]});
  Object.values(e.__sheets).forEach(s=>s.calls.length=0);
  e.get();
  const cells = e.__sheets.scores.calls.filter(c=>c.startsWith('getValues'))
    .map(c=>c.split(':')[1]).map(d=>d.split('x').reduce((a,b)=>a*b,1));
  console.log('  doGet reads the FULL log via _submissionCensus: getValues %s -> %s cells at 20 rows',
              e.__sheets.scores.calls.filter(c=>c.startsWith('getValues')).join(','), cells);
  console.log('  At 60,000 log rows that is 60,000 x 15 = %s cells on a HEALTH CHECK,',
              (60000*15).toLocaleString());
  console.log('  which is exactly what the operator hits when something is already wrong.');
}
