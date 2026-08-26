/**
 * Static scan for identifiers that are used but declared nowhere in the file.
 *
 * WHY THIS EXISTS. Commit 463b9dc shipped an endpoint in which `KEY_SEP` was
 * referenced once and declared nowhere. `_rebuildLatest` threw ReferenceError on
 * every submission, the throw was swallowed into the `warnings` array, and the
 * response stayed `ok: true`. The gate at the time was `node --check`, which
 * passes on an undeclared identifier because that is valid SYNTAX that fails at
 * RUNTIME. This closes that gap without executing anything.
 *
 * SCOPE AND LIMITS. This is a single-file script with no imports, so any
 * identifier that is neither declared here nor a known global is a defect. That
 * makes a conservative scan reliable for this file and this file only. It strips
 * comments and string literals, then compares used names against declarations
 * plus an explicit allow-list. It does NOT understand scope, so it will not catch
 * an identifier declared in one function and used in another. The harness's
 * "no warnings on the happy path" check is the runtime backstop for that.
 *
 * Run: node check_globals.js [path-to.gs]
 * Exit 0 clean, 1 on any undeclared identifier.
 */
'use strict';

const fs = require('fs');
const path = require('path');

const SRC = process.argv[2] ||
  path.join(__dirname, '..', '..', 'designbench-prototype', 'apps-script-endpoint.gs');

/** Replace comment and string/template bodies with spaces, preserving length. */
function blank(src) {
  const out = src.split('');
  let i = 0;
  const n = src.length;
  const wipe = (from, to) => {
    for (let k = from; k < to && k < n; k++) {
      if (out[k] !== '\n') out[k] = ' ';
    }
  };
  while (i < n) {
    const c = src[i], d = src[i + 1];
    if (c === '/' && d === '*') {
      const end = src.indexOf('*/', i + 2);
      const stop = end === -1 ? n : end + 2;
      wipe(i, stop); i = stop; continue;
    }
    if (c === '/' && d === '/') {
      let end = src.indexOf('\n', i);
      if (end === -1) end = n;
      wipe(i, end); i = end; continue;
    }
    if (c === '"' || c === "'" || c === '`') {
      let k = i + 1;
      while (k < n) {
        if (src[k] === '\\') { k += 2; continue; }
        if (src[k] === c) break;
        k++;
      }
      wipe(i, k + 1); i = k + 1; continue;
    }
    // A regex literal would need real parsing; this file has one (/[:.]/g).
    // Treat  /.../flags  as a literal only when the previous code char suggests
    // a value position, which is enough here and errs toward blanking.
    if (c === '/') {
      let j = i - 1;
      while (j >= 0 && /\s/.test(src[j])) j--;
      const prev = j >= 0 ? src[j] : '';
      if ('(,=:[!&|?{};'.indexOf(prev) !== -1) {
        let k = i + 1;
        while (k < n && src[k] !== '\n') {
          if (src[k] === '\\') { k += 2; continue; }
          if (src[k] === '/') break;
          k++;
        }
        if (k < n && src[k] === '/') {
          let e = k + 1;
          while (e < n && /[a-z]/.test(src[e])) e++;
          wipe(i, e); i = e; continue;
        }
      }
    }
    i++;
  }
  return out.join('');
}

const raw = fs.readFileSync(SRC, 'utf8');
const code = blank(raw);

/* ---------------------------------------------------------- declared names */

const declared = new Set();

// function NAME(params)
let m;
const fnRe = /\bfunction\s+([A-Za-z_$][\w$]*)\s*\(([^)]*)\)/g;
while ((m = fnRe.exec(code))) {
  declared.add(m[1]);
  m[2].split(',').forEach(p => {
    const t = p.trim();
    if (t) declared.add(t);
  });
}

// anonymous function (params)
const anonRe = /\bfunction\s*\(([^)]*)\)/g;
while ((m = anonRe.exec(code))) {
  m[1].split(',').forEach(p => {
    const t = p.trim();
    if (t) declared.add(t);
  });
}

// var a, b = 1, c;   and   for (var i = 0; ...)
const varRe = /\bvar\s+([^;\n]+)/g;
while ((m = varRe.exec(code))) {
  // split on commas at depth 0 so `var a = f(x, y), b` works
  let depth = 0, cur = '';
  const parts = [];
  for (const ch of m[1]) {
    if ('([{'.indexOf(ch) !== -1) depth++;
    if (')]}'.indexOf(ch) !== -1) depth--;
    if (ch === ',' && depth === 0) { parts.push(cur); cur = ''; } else cur += ch;
  }
  parts.push(cur);
  parts.forEach(p => {
    const name = p.split('=')[0].trim();
    if (/^[A-Za-z_$][\w$]*$/.test(name)) declared.add(name);
  });
}

// catch (e)
const catchRe = /\bcatch\s*\(\s*([A-Za-z_$][\w$]*)\s*\)/g;
while ((m = catchRe.exec(code))) declared.add(m[1]);

/* ------------------------------------------------------------- allow-list */

const KEYWORDS = `var function return if else for while do switch case break continue
try catch finally throw new delete typeof instanceof in of void this arguments
true false null undefined let const class extends super yield await async
default get set static`.split(/\s+/);

const BUILTINS = `Object Array String Number Boolean Math JSON Date RegExp Error
TypeError RangeError SyntaxError isNaN isFinite parseInt parseFloat NaN Infinity
encodeURIComponent decodeURIComponent Map Set Promise console`.split(/\s+/);

// Apps Script service globals.
const APPS_SCRIPT = `SpreadsheetApp LockService PropertiesService ContentService
Utilities Logger Session ScriptApp CacheService UrlFetchApp HtmlService DriveApp
MailApp GmailApp CalendarApp FormApp DocumentApp SitesApp Charts Browser`.split(/\s+/);

const allowed = new Set([].concat(KEYWORDS, BUILTINS, APPS_SCRIPT));

/* ------------------------------------------------------------- used names */

const used = new Map();   // name -> first line number
const idRe = /[A-Za-z_$][\w$]*/g;
const lineOf = (idx) => code.slice(0, idx).split('\n').length;

while ((m = idRe.exec(code))) {
  const name = m[0];
  const at = m.index;

  // member access:  foo.BAR
  let p = at - 1;
  while (p >= 0 && /\s/.test(code[p])) p--;
  if (p >= 0 && code[p] === '.') continue;

  // object literal key:  { BAR: 1 }  but not a ternary  x ? y : z
  let q = at + name.length;
  while (q < code.length && /\s/.test(code[q])) q++;
  if (code[q] === ':') {
    let r = at - 1;
    while (r >= 0 && /\s/.test(code[r])) r--;
    if (code[r] !== '?') continue;
  }

  // the name in `function NAME(` and params are declarations, already captured
  if (allowed.has(name) || declared.has(name)) continue;
  if (!used.has(name)) used.set(name, lineOf(at));
}

/* ---------------------------------------------------------------- report */

console.log('file      : ' + SRC);
console.log('declared  : ' + declared.size + ' names');
console.log('undeclared: ' + used.size);

if (used.size === 0) {
  console.log('PASS  no undeclared identifiers');
  process.exit(0);
}
for (const [name, line] of used) {
  console.log('  FAIL  ' + name + '  first used at line ' + line + ', declared nowhere');
}
process.exit(1);
