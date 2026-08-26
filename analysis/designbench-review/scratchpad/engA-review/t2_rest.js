const load = require('./load.js');
const R = (o) => Object.assign({name:'N',run:'F2',item:'BIO-1',score:'Y',comment:'',
  flag_false_premise:'',quote:'',first_touch:'',last_touch:'',secs_on_item:''}, o);
const line = (s) => console.log('\n=== ' + s + ' ===');

/* ---- T2 key-collapse consequence of the drift in T1 ---- */
line('T2  drift makes `item` empty, and `item` is a de-dupe KEY column');
{
  const e = load();
  const rows = [];
  for (const run of ['F2','P4','N1']) for (const it of ['BIO-1','BIO-2','DEC-1'])
    rows.push({name:'N', run:run, code:it, score:'Y'});      // drifted: no `item`
  const r = e.post({build:'run3',slot:'R1',rows:rows});
  console.log('  submitted %d marks over 3 runs x 3 items', rows.length);
  console.log('  rows_written=%d  latest_rows=%d   <-- 9 marks collapse to %d',
              r.rows_written, r.latest_rows, r.latest_rows);
}

/* ---- T3 de-dupe: last wins, first-appearance ordering ---- */
line('T3  de-dupe rule: last-in-log wins, row order = first appearance');
{
  const e = load();
  e.post({build:'run3',slot:'R1',rows:[R({item:'BIO-1',score:'Y'}),R({item:'BIO-2',score:'Y'})]});
  e.post({build:'run3',slot:'R1',rows:[R({item:'BIO-1',score:'N'})]});      // revision
  const lat = e.__sheets.latest.data.slice(1);
  console.log('  log rows=%d  latest rows=%d', e.__sheets.scores.data.length-1, lat.length);
  lat.forEach(r => console.log('    latest: run=%s item=%s score=%s', r[4], r[5], r[6]));
  const bio1 = lat.find(r => r[5]==='BIO-1');
  console.log('  BIO-1 resolves to %s (expect N, the revision)  -> %s',
              bio1[6], bio1[6]==='N' ? 'CORRECT' : 'WRONG');
  console.log('  ordering: %s (expect BIO-1 first, its first-appearance slot)',
              lat.map(r=>r[5]).join(','));
}

/* ---- T4 the NUL separator claim -- mutate it and watch it go red ---- */
line('T4  NUL key separator: mutate to a space and check the claimed collapse');
for (const [label, mut] of [['as shipped (\\u0000)', null],
                            ['mutated to a space', s => s.replace(".join('\\u0000')", ".join(' ')")]]) {
  const e = load({}, mut);
  // run="A B"/item="C"  vs  run="A"/item="B C"  -- the case the comment names
  e.post({build:'b',slot:'R1',rows:[R({run:'A B',item:'C',score:'Y'})]});
  e.post({build:'b',slot:'R1',rows:[R({run:'A',item:'B C',score:'N'})]});
  console.log('  %-22s log=%d latest=%d %s', label,
    e.__sheets.scores.data.length-1, e.__sheets.latest.data.length-1,
    e.__sheets.latest.data.length-1 === 2 ? '(kept distinct)' : '(COLLAPSED - two marks became one)');
}

/* ---- T5 clearContents-then-throw: does `latest` end up empty with ok:true? ---- */
line('T5  _rebuildLatest fails between clear and write');
{
  const e = load();
  e.post({build:'run3',slot:'R1',rows:[R({item:'BIO-1'}),R({item:'BIO-2'}),R({item:'BIO-3'})]});
  console.log('  before: latest has %d data rows', e.__sheets.latest.data.length-1);
  e.__sheets.latest._throwOnSetValues = 'Service Spreadsheets timed out';
  const r = e.post({build:'run3',slot:'R1',rows:[R({item:'BIO-4'})]});
  const body = e.__sheets.latest.data.slice(1).filter(x => x.some(v => v!==''&&v!=null));
  console.log('  response: ok=%s  latest_rows=%s  warnings=%s', r.ok, r.latest_rows,
              JSON.stringify(r.warnings).slice(0,110));
  console.log('  after : latest has %d non-empty data rows  <-- the analysis sheet', body.length);
  console.log('  log   : %d rows, intact', e.__sheets.scores.data.length-1);
}

/* ---- T6 header drift rejection, and prove the check can fail ---- */
line('T6  header drift');
{
  const e = load();
  e.post({build:'run3',slot:'R1',rows:[R({})]});
  e.__sheets.scores.data[0][7] = 'kommentar';     // rename `comment`
  const r = e.post({build:'run3',slot:'R1',rows:[R({})]});
  console.log('  ok=%s error=%s detail=%s', r.ok, r.error, r.detail);
  const e2 = load({}, s => s.replace('if (!hdr.ok) {\n      // Writing into a shifted header',
                                     'if (false) {\n      //'));
  e2.post({build:'run3',slot:'R1',rows:[R({})]});
  e2.__sheets.scores.data[0][7] = 'kommentar';
  const r2 = e2.post({build:'run3',slot:'R1',rows:[R({})]});
  console.log('  guard removed -> ok=%s (test is live: it goes green only because the guard exists)', r2.ok);
}

/* ---- T7 lock busy ---- */
line('T7  lock contention');
{
  const e = load({lockBusy:true});
  const r = e.post({build:'run3',slot:'R1',rows:[R({})]});
  console.log('  ok=%s error=%s', r.ok, r.error);
  console.log('  rows in log: %d (expect 0)', (e.__sheets.scores ? e.__sheets.scores.data.length : 0));
}

/* ---- T8 _nextSeq when the property write fails ---- */
line('T8  PropertiesService.setProperty throws');
{
  const e = load({propsReadonly:true});
  const r = e.post({build:'run3',slot:'R1',rows:[R({})]});
  console.log('  ok=%s error=%s detail=%s', r.ok, r.error, String(r.detail).slice(0,60));
  console.log('  rows in log: %d', e.__sheets.scores ? e.__sheets.scores.data.length-1 : 0);
}

/* ---- T9 Sheets call count: happy vs failure paths (Q3) ---- */
line('T9  Sheets call count per submission');
{
  function count(opts, setup, body) {
    const e = load(opts);
    if (setup) setup(e);
    Object.values(e.__sheets).forEach(s => s.calls.length = 0);
    const r = e.post(body || {build:'run3',slot:'R1',rows:[R({})]});
    const n = Object.values(e.__sheets).reduce((a,s)=>a+s.calls.length,0);
    return {n, r, flushes: e.__flushes};
  }
  const warm = (e) => e.post({build:'run3',slot:'R1',rows:[R({})]});
  const a = count({}, warm);
  console.log('  happy path (warm sheets)        : %d Sheets calls', a.n);
  const b = count({}, (e)=>{ warm(e); e.__sheets.scores.data[0][7]='x'; });
  console.log('  header_mismatch                 : %d calls, ok=%s', b.n, b.r.ok);
  const c = count({}, (e)=>{ warm(e); e.__sheets.latest._throwOnSetValues='boom'; });
  console.log('  rebuild throws at setValues     : %d calls, ok=%s (warned)', c.n, c.r.ok);
  const d = count({}, (e)=>{ warm(e); e.__sheets.latest._throwOnClear='boom'; });
  console.log('  rebuild throws at clearContents : %d calls, ok=%s (warned)', d.n, d.r.ok);
  const f = count({}, warm, {build:'run3',slot:'R1',rows:[]});
  console.log('  no_rows (rejected early)        : %d calls, ok=%s', f.n, f.r.ok);
  // scaling: does call count grow with log size?
  const e10 = load(); for (let i=0;i<10;i++) e10.post({build:'run3',slot:'R1',rows:[R({item:'I'+i})]});
  Object.values(e10.__sheets).forEach(s => s.calls.length = 0);
  e10.post({build:'run3',slot:'R1',rows:[R({item:'Z'})]});
  const n10 = Object.values(e10.__sheets).reduce((a,s)=>a+s.calls.length,0);
  console.log('  after 10 prior submissions      : %d calls  -> call count is FLAT in log size', n10);
}

/* ---- T10 prototype-pollution key safety ---- */
line('T10 adversarial key strings');
{
  const e = load();
  for (const bad of ['__proto__','constructor','toString','hasOwnProperty'])
    e.post({build:'run3',slot:'R1',rows:[R({run:bad,item:bad,score:'Y'})]});
  console.log('  4 submissions with proto-name run/item -> latest rows=%d (expect 4)',
              e.__sheets.latest.data.length-1);
  const e2 = load();
  e2.post({build:'__proto__',slot:'__proto__',rows:[R({})]});
  const c = e2.get().submissions_by_slot;
  console.log('  census with build=slot=__proto__: %s', JSON.stringify(c));
}
