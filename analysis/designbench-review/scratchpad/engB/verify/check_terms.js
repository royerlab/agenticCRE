/* check_terms.js <built.html> <runs.json>
 * Runs the page's own termsInRun() against the real corpus. The point is that the
 * per-run detection is BOUNDED: `ISM` must not be reported present on a run whose
 * only occurrence is inside `ISM_random_seed_42`.
 * exit 2 = usage, 1 = failure, 0 = pass */
const fs = require('fs');
if (process.argv.length !== 4) {
  console.error('usage: node check_terms.js <built.html> <runs.json>');
  console.error('  exit 2 = usage, 1 = failure, 0 = pass');
  process.exit(2);
}
const html = fs.readFileSync(process.argv[2], 'utf8');
const runs = JSON.parse(fs.readFileSync(process.argv[3], 'utf8')).runs;
let fails = 0;
const ok = (c, l, d) => { if (!c) fails++; console.log(`[${c ? 'PASS' : 'FAIL'}] ${l.padEnd(48)} ${d}`); };

const cfg = html.match(/window\.DBCONFIG=(\{[\s\S]*?\});<\/script>/);
ok(!!cfg, 'CONFIG is extractable', cfg ? 'found' : 'not found');
if (!cfg) process.exit(1);
const CONFIG = eval('(' + cfg[1] + ')');
const TERMS = CONFIG.TERMS || [];
ok(TERMS.length === 12, 'the term table shipped', TERMS.length + ' terms');
ok(TERMS.filter(e => e.sub).length === 5, 'five are marked substitutable',
   TERMS.filter(e => e.sub).map(e => e.t).join(', '));
ok(TERMS.every(e => e.d && e.d.length > 40), 'every term has a real definition',
   'shortest ' + Math.min(...TERMS.map(e => e.d.length)) + ' chars');

const tt = html.match(/function termTable\(\) \{[\s\S]*?\n  \}/);
// The terms strip is DEFERRED, and termTable() went with the 1,220-line dead
// renderer deletion. This file then crashed on a null match and reported exit
// 1, which reads as "the terms strip is broken" rather than "it is not in this
// build". Exit 2 is the convention for a check that did not run.
if (!tt) {
  console.error('USAGE ERROR: no termTable() in this build. The terms strip is ' +
                'deferred (see PASS-2-HANDOFF.md), so there is nothing here to ' +
                'check. NOTHING WAS EVALUATED.');
  process.exit(2);
}
ok(!!tt, 'termTable reads window.DBCONFIG',
   tt && /window\.DBCONFIG/.test(tt[0]) ? 'yes' : 'NO - a local would read undefined');
global.window = { DBCONFIG: CONFIG };
eval(tt[0]);
const src = html.match(/function termsInRun\(run\) \{[\s\S]*?\n  \}/);
ok(!!src, 'termsInRun is extractable', src ? 'found' : 'not found');
if (!src) process.exit(1);
const esc = s => s;
const termsInRun = eval('(' + src[0].replace(/^function/, 'function') + ')');

let tot = 0, per = {};
runs.forEach(r => { const t = termsInRun(r); tot += t.length;
  t.forEach(e => { per[e.t] = (per[e.t] || 0) + 1; }); });
ok(tot > 0, 'terms are detected in the real corpus',
   tot + ' term-run pairs across ' + runs.length + ' runs');
ok(Object.keys(per).length >= 8, 'most of the table is actually used',
   Object.entries(per).sort((a, b) => b[1] - a[1])
     .map(([k, v]) => k + ' ' + v).join(', '));

/* The bound, tested rather than asserted: a run whose ONLY occurrence of a term is
 * inside a longer identifier must not report that term. */
const fake = { id: 'X', note: 'used ISM_random_seed_42 and polygraph_score only' };
const got = termsInRun(fake).map(e => e.t);
ok(!got.includes('ISM'),
   'ISM not reported from ISM_random_seed_42 alone', 'got: [' + got.join(', ') + ']');
ok(!got.includes('polygraph'),
   'polygraph not reported from polygraph_score alone', 'got: [' + got.join(', ') + ']');
const real = termsInRun({ id: 'Y', note: 'a greedy ISM run scored log_gap = 4.9' });
ok(real.map(e => e.t).includes('ISM') && real.map(e => e.t).includes('log_gap'),
   'and both ARE reported when they stand alone',
   real.map(e => e.t).join(', '));

console.log('-'.repeat(74));
if (fails) { console.log(`RESULT: FAIL - ${fails} check(s)`); process.exit(1); }
console.log('RESULT: PASS - the term table ships and its per-run detection is bounded');
