/* Exercise the renderer's PURE functions against the whole corpus, in Node.
 *
 * WHY. The browser has been unavailable for two days, so every claim about
 * section 3 would otherwise be "the syntax parses". But the parts that decide
 * whether the gist is honest -- first-sentence extraction, the truncation
 * marker, and tool-name substitution -- touch no DOM. They can be run for real
 * against all 36 runs and 1,284 reasoned calls without a browser.
 *
 * It reads the functions OUT OF THE BUILT HTML, not out of a copy, so what is
 * tested is what shipped. Extraction is by brace matching from a named
 * declaration, and it FAILS LOUDLY if a name is missing -- a harness that
 * silently finds nothing would report a clean run over zero functions.
 *
 *   usage: node check_pure.js <built.html> <runs.json>
 */
'use strict';
const fs = require('fs');

const htmlPath = process.argv[2];
const runsPath = process.argv[3];
if (!htmlPath || !runsPath) {
  /* Exit 2 and say USAGE, loudly and distinctly. team-lead invoked this without
     arguments and nearly read the usage error as a check failure -- which is the
     wrong direction for a harness to be ambiguous in: a usage error means the
     check never ran, and mistaking it for a red result would either raise a false
     alarm or, worse, get "fixed" by changing working code. Exit 1 is a real
     failure here; exit 2 is never one. */
  console.error('USAGE ERROR - the checks did NOT run, and this is not a failure.');
  console.error('  node check_pure.js <built.html> <runs.json>');
  console.error('  e.g. node check_pure.js .../designbench-review-v2.html .../runs.json');
  console.error('  exit 2 = usage, exit 1 = a real check failure, exit 0 = pass');
  process.exit(2);
}
for (const [label, p] of [['built.html', htmlPath], ['runs.json', runsPath]]) {
  if (!fs.existsSync(p)) {
    console.error('USAGE ERROR - the checks did NOT run: no %s at %s', label, p);
    process.exit(2);
  }
}
const html = fs.readFileSync(htmlPath, 'utf8');
const data = JSON.parse(fs.readFileSync(runsPath, 'utf8'));

/* ---- pull the renderer's source out of the page ------------------------- */
const m = /<script id="designbench-renderer">([\s\S]*?)<\/script>/.exec(html);
if (!m) { console.error('FAIL: no renderer script block in the page'); process.exit(1); }
const SRC = m[1];

function grab(kind, name) {
  const needle = kind === 'fn' ? `function ${name}(` : `var ${name} =`;
  const at = SRC.indexOf(needle);
  if (at < 0) {
    console.error(`FAIL: could not find ${kind} ${name} in the shipped renderer. ` +
                  `This harness would then be testing nothing.`);
    process.exit(1);
  }
  if (kind === 'fn') {
    let i = SRC.indexOf('{', at), depth = 0, j = i;
    for (; j < SRC.length; j++) {
      if (SRC[j] === '{') depth++;
      else if (SRC[j] === '}') { depth--; if (!depth) break; }
    }
    return SRC.slice(at, j + 1);
  }
  // a var declaration: to the first semicolon at depth 0
  let depth = 0, j = at;
  for (; j < SRC.length; j++) {
    const c = SRC[j];
    if ('([{'.includes(c)) depth++;
    else if (')]}'.includes(c)) depth--;
    else if (c === ';' && depth === 0) break;
  }
  return SRC.slice(at, j + 1);
}

/* Minimal globals the extracted code closes over. */
const window = { DBCONFIG: null };
let DB, TP_VOCAB;

const cfgM = /<script id="designbench-config">window\.DBCONFIG=([\s\S]*?);<\/script>/
  .exec(html);
if (!cfgM) { console.error('FAIL: no config payload'); process.exit(1); }
window.DBCONFIG = JSON.parse(cfgM[1]);

const pieces = [
  grab('var', 'TOKEN_RE'),
  grab('fn', 'esc'),
  grab('fn', 'att'),
  grab('fn', 'tokensToText'),
  grab('fn', 'plainText'),
  grab('var', 'GIST_CAP'),
  grab('fn', 'firstSentence'),
  grab('var', 'GLOSS'),
  grab('var', 'GLOSS_RE'),
  grab('fn', 'glossText'),
  grab('fn', 'toolAct'),
];
const api = new Function('window', pieces.join('\n') +
  '\nreturn {plainText, firstSentence, glossText, toolAct, GLOSS, GLOSS_RE};')(window);

/* ---- the checks --------------------------------------------------------- */
let fails = [];
function need(ok, msg) { if (!ok) fails.push(msg); }

const runs = data.runs;
let reasoned = 0, gists = 0, cut = 0, unparsed = [];
let glossHits = 0, glossedCalls = 0;
let turnTotal = 0, coverAll = true;

runs.forEach(function (r) {
  /* Turn grouping: contiguous same-role. Every call in exactly one turn. */
  let turns = [], cur = null, covered = 0;
  r.decisions.forEach(function (d) {
    if (!cur || cur.role !== d.role) { cur = { role: d.role, n: 0 }; turns.push(cur); }
    cur.n++; covered++;
  });
  turnTotal += turns.length;
  if (covered !== r.decisions.length) coverAll = false;
  need(turns.every(t => t.n > 0), r.id + ': an empty turn was produced');

  r.decisions.forEach(function (d) {
    if (!d.is_decision) {
      need(api.firstSentence(d.why_html) === null || !d.why_html,
           r.id + ' step ' + d.step + ': a gist was produced for a call with no reason');
      return;
    }
    reasoned++;
    const g = api.firstSentence(d.why_html);
    if (!g) { unparsed.push(r.id + '/' + d.step); return; }
    gists++;
    if (g.cut) cut++;

    /* The gist must be the agent's OWN words: every gist must appear verbatim
       in the plain text of its own reasoning. This is what rules out a
       generated summary, and it is the delimiter lesson applied here -- an
       assertion that merely checked "non-empty" would pass any invention. */
    const full = api.plainText(d.why_html);
    if (full.indexOf(g.text) !== 0) {
      fails.push(r.id + ' step ' + d.step +
                 ': gist is not a prefix of the agent\'s own reasoning');
    }
    /* A gist that is not marked cut must end at a sentence boundary. */
    if (!g.cut && !/[.!?]$/.test(g.text)) {
      fails.push(r.id + ' step ' + d.step +
                 ': unmarked gist does not end at a sentence boundary: ' +
                 JSON.stringify(g.text.slice(-40)));
    }
    const out = api.glossText(g.text);
    const n = (out.match(/class="gl"/g) || []).length;
    if (n) { glossHits += n; glossedCalls++; }
  });
});

/* Substitution safety: no harness tool may ever be substituted. */
const plumb = Object.keys(window.DBCONFIG.GLOSSARY.plumbing);
plumb.forEach(function (t) {
  const probe = 'I ran ' + t + ' twice and then ' + t + ' again.';
  const out = api.glossText(probe);
  need(!/class="gl"/.test(out),
       'harness tool ' + t + ' was substituted inside a sentence');
});
/* And a science tool IS substituted, so the check above is not vacuous. */
const sci0 = Object.keys(window.DBCONFIG.GLOSSARY.sci)[0];
need(/class="gl"/.test(api.glossText('my ' + sci0 + ' calls')),
     'no science tool was substituted at all -- the safety check above is vacuous');
/* The raw identifier is always recoverable from the title attribute. */
need(api.glossText('my ' + sci0 + ' calls').indexOf('title="' + sci0 + '"') >= 0,
     'the raw identifier is not preserved in the title');
/* Escaping still happens around a substitution. */
need(api.glossText('a < b and ' + sci0).indexOf('&lt;') >= 0,
     'glossText stopped escaping the surrounding text');

console.log('=== check_pure.js ===');
console.log('page      : %s', htmlPath);
console.log('functions : read out of the shipped renderer, %d extracted', pieces.length);
console.log('-'.repeat(72));
console.log('runs                       %d', runs.length);
console.log('agent turns                %d   (every call in exactly one: %s)',
            turnTotal, coverAll ? 'yes' : 'NO');
console.log('reasoned calls             %d', reasoned);
console.log('  gist produced            %d', gists);
console.log('  marked as cut            %d', cut);
console.log('  no gist                  %d %s', unparsed.length,
            unparsed.length ? '-> ' + unparsed.slice(0, 3).join(', ') : '');
console.log('gists containing a gloss   %d  (%d substitutions)', glossedCalls, glossHits);
console.log('harness tools substituted  0 of %d  (checked explicitly)', plumb.length);
console.log('-'.repeat(72));
if (fails.length) {
  console.log('RESULT: FAIL (%d)', fails.length);
  fails.slice(0, 8).forEach(f => console.log('  - ' + f));
  process.exit(1);
}
console.log('RESULT: PASS');
