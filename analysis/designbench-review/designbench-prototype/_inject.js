<script>
/* ============================================================
   CRE-DesignBench review — hosting runtime
   Adds: 7 reviewer slots · localStorage autosave · per-item timing
         · reviewer lock via ?rv= · Google Sheet submit · real CSV download
   Injected after the original script. Does not modify original behaviour.
   ============================================================ */
(function () {
  'use strict';

  // ---------- CONFIG ---------------------------------------------------
  var SLOTS    = 7;            // reviewer slots R1..R7
  var BUILD    = 'run3';       // bump when the rubric or run set changes
  var ENDPOINT = '__ENDPOINT__';  // Apps Script Web App URL (see HOSTING-SETUP.md)
  // ---------------------------------------------------------------------

  var body = document.body;
  var $  = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };

  /* ---------- 0. de-artifact the page for plain hosting ----------
     <artifact-local> is an unknown element in a normal browser and defaults to
     display:inline, which would wrap block children badly -> display:contents.
     .ro-only tells the reader to "ask for edit access from the artifact's share
     menu", which is meaningless on a static host. */
  (function () {
    var s = document.createElement('style');
    s.textContent = 'artifact-local{display:contents}.ro-only{display:none!important}';
    document.head.appendChild(s);
  })();

  /* ---------- 1. expand reviewer slots to SLOTS ---------- */
  function existingSlots() {
    var seen = {}, out = [];
    $$('#rvpick button[data-rv]').forEach(function (b) {
      if (!seen[b.dataset.rv]) { seen[b.dataset.rv] = 1; out.push(b.dataset.rv); }
    });
    return out;
  }

  function expandSlots() {
    var have = existingSlots();
    if (!have.length) return;
    var last = have[have.length - 1];
    var want = [];
    for (var i = 1; i <= SLOTS; i++) { if (have.indexOf('R' + i) === -1) want.push('R' + i); }
    if (!want.length) return;

    // scoring cells
    $$('table.grid tr[data-code]').forEach(function (tr) {
      var src = $('td.sc[data-rv="' + last + '"]', tr);
      if (!src) return;
      want.forEach(function (rv) {
        var td = src.cloneNode(true);
        td.dataset.rv = rv;
        $$('input[type=radio]', td).forEach(function (inp) {
          inp.name = inp.name.replace(new RegExp('__' + last + '$'), '__' + rv);
          inp.checked = false;
        });
        var c = $('.cmt', td); if (c) c.textContent = '';
        tr.appendChild(td);
      });
    });

    // false-premise checkboxes
    $$('.wrongbox').forEach(function (wb) {
      var src = $('input[data-rv="' + last + '"]', wb);
      if (!src) return;
      want.forEach(function (rv) {
        var cb = src.cloneNode(true);
        cb.dataset.rv = rv;
        cb.name = cb.name.replace(new RegExp('__' + last + '$'), '__' + rv);
        cb.checked = false;
        src.parentNode.insertBefore(cb, src.nextSibling);
      });
    });

    // picker buttons
    var pick = $('#rvpick');
    if (pick) want.forEach(function (rv) {
      var b = document.createElement('button');
      b.type = 'button'; b.dataset.rv = rv; b.textContent = rv;
      b.setAttribute('aria-pressed', 'false');
      pick.appendChild(b);
    });

    // name inputs
    var anyName = $('input.sl-n');
    if (anyName && anyName.parentNode) want.forEach(function (rv) {
      if ($('input.sl-n[name="name__' + rv + '"]')) return;
      var n = anyName.cloneNode(true);
      n.name = 'name__' + rv; n.value = '';
      anyName.parentNode.appendChild(n);
    });

    // CSS so the new columns can show
    var css = want.map(function (rv) {
      return 'body[data-local-reviewer="' + rv + '"] td.sc[data-rv="' + rv + '"]{display:table-cell}' +
             'body[data-local-reviewer="' + rv + '"] .wrongbox input[data-rv="' + rv + '"]{display:inline-block}';
    }).join('');
    var st = document.createElement('style'); st.textContent = css;
    document.head.appendChild(st);
  }

  /* ---------- 2. reviewer lock via ?rv=R3 ---------- */
  function lockReviewer() {
    var rv = new URLSearchParams(location.search).get('rv');
    if (!rv) return null;
    rv = rv.toUpperCase();
    if (!/^R[1-9]$/.test(rv)) return null;
    body.setAttribute('data-local-reviewer', rv);
    $$('#rvpick button').forEach(function (b) {
      b.setAttribute('aria-pressed', String(b.dataset.rv === rv));
      if (b.dataset.rv !== rv) { b.disabled = true; b.style.opacity = '.35'; b.style.pointerEvents = 'none'; }
    });
    var rev = $('#reveal');            // reviewers must not see others' columns
    if (rev) rev.style.display = 'none';
    return rv;
  }

  function who() { return body.getAttribute('data-local-reviewer'); }

  /* ---------- 3. autosave to localStorage ---------- */
  function keyFor(rv) { return 'designbench:' + BUILD + ':' + rv; }

  var times = {};   // "RUN__CODE" -> {first, last}

  function collect(rv) {
    var d = { v: 2, build: BUILD, rv: rv, saved: new Date().toISOString(),
              name: '', marks: {}, cmts: {}, flags: {}, quotes: {}, times: times, done: {} };
    var nm = $('input.sl-n[name="name__' + rv + '"]'); if (nm) d.name = nm.value || '';
    $$('td.sc[data-rv="' + rv + '"]').forEach(function (td) {
      var pick = $('input:checked', td);
      var any  = $('input[type=radio]', td);
      if (!any) return;
      var base = any.name;
      if (pick) d.marks[base] = pick.value;
      var c = $('.cmt', td);
      if (c && c.textContent.trim()) d.cmts[base] = c.textContent.trim();
    });
    $$('.wrongbox input[data-rv="' + rv + '"]').forEach(function (cb) {
      if (cb.checked) d.flags[cb.name] = true;
    });
    $$('.pane').forEach(function (p) {
      var q = $('[data-q="' + p.dataset.item + '"]', p);
      if (q && q.textContent.trim()) d.quotes[p.dataset.item] = q.textContent.trim();
      var m = $('[data-donemark="' + p.dataset.item + '"]');
      if (m && !m.hidden && (m.getAttribute('data-by') || '').indexOf(rv) !== -1) d.done[p.dataset.item] = true;
    });
    return d;
  }

  var saveTimer = null;
  function save() {
    var rv = who(); if (!rv) return;
    clearTimeout(saveTimer);
    saveTimer = setTimeout(function () {
      try {
        localStorage.setItem(keyFor(rv), JSON.stringify(collect(rv)));
        flash('saved');
      } catch (e) { flash('SAVE FAILED — export your CSV now', true); }
    }, 250);
  }

  function restore() {
    var rv = who(); if (!rv) return;
    var raw; try { raw = localStorage.getItem(keyFor(rv)); } catch (e) { return; }
    if (!raw) return;
    var d; try { d = JSON.parse(raw); } catch (e) { return; }
    if (!d || d.build !== BUILD) return;

    var nm = $('input.sl-n[name="name__' + rv + '"]'); if (nm && d.name) nm.value = d.name;
    Object.keys(d.marks || {}).forEach(function (n) {
      var inp = document.querySelector('input[name="' + CSS.escape(n) + '"][value="' + d.marks[n] + '"]');
      if (inp) inp.checked = true;
    });
    Object.keys(d.cmts || {}).forEach(function (n) {
      var inp = document.querySelector('input[name="' + CSS.escape(n) + '"]');
      var td  = inp && inp.closest('td.sc');
      var c   = td && $('.cmt', td);
      if (c) c.textContent = d.cmts[n];
    });
    Object.keys(d.flags || {}).forEach(function (n) {
      var cb = document.querySelector('input[type=checkbox][name="' + CSS.escape(n) + '"]');
      if (cb) cb.checked = true;
    });
    Object.keys(d.quotes || {}).forEach(function (run) {
      var q = $('[data-q="' + run + '"]'); if (q) q.textContent = d.quotes[run];
    });
    times = d.times || {};
    document.dispatchEvent(new Event('change'));   // repaint progress dots
    flash('restored your saved marks');
  }

  /* ---------- 4. per-item timing ---------- */
  function stampFromName(n) {
    var p = String(n).split('__');
    if (p.length < 2) return null;
    return p[0] + '__' + p[1];
  }
  function stamp(n) {
    var k = stampFromName(n); if (!k) return;
    var t = Date.now();
    if (!times[k]) times[k] = { first: t, last: t };
    else times[k].last = t;
  }

  /* ---------- 5. status pill ---------- */
  var pill;
  function flash(msg, bad) {
    if (!pill) {
      pill = document.createElement('div');
      pill.style.cssText = 'position:fixed;right:14px;bottom:14px;z-index:9999;padding:.45rem .8rem;' +
        'border-radius:999px;font:600 .8rem/1.2 system-ui,sans-serif;box-shadow:0 2px 10px rgba(0,0,0,.18);' +
        'transition:opacity .4s;pointer-events:none';
      document.body.appendChild(pill);
    }
    pill.textContent = msg;
    pill.style.background = bad ? '#8c2b2b' : '#26564a';
    pill.style.color = '#fff';
    pill.style.opacity = '1';
    clearTimeout(pill._t);
    pill._t = setTimeout(function () { pill.style.opacity = '0'; }, bad ? 6000 : 1400);
  }

  /* ---------- 6. rows for export / submit ---------- */
  function rows(rv) {
    var out = [], nm = $('input.sl-n[name="name__' + rv + '"]');
    var name = nm ? (nm.value || '') : '';
    $$('.pane').forEach(function (p) {
      var run = p.dataset.item;
      var q  = $('[data-q="' + run + '"]', p);
      var fl = $('input[name="' + run + '__WRONG__' + rv + '"]', p);
      $$('table.grid tr[data-code]', p).forEach(function (tr) {
        var td = $('td.sc[data-rv="' + rv + '"]', tr); if (!td) return;
        var pick = $('input:checked', td), c = $('.cmt', td);
        var cmt = c ? c.textContent.trim() : '';
        if (!pick && !cmt) return;
        var t = times[run + '__' + tr.dataset.code] || {};
        out.push({
          slot: rv, name: name, build: BUILD, run: run, item: tr.dataset.code,
          score: pick ? pick.value : '', comment: cmt,
          flag_false_premise: (fl && fl.checked) ? 'Y' : '',
          quote: q ? q.textContent.trim() : '',
          first_touch: t.first ? new Date(t.first).toISOString() : '',
          last_touch:  t.last  ? new Date(t.last).toISOString()  : '',
          secs_on_item: (t.first && t.last) ? Math.round((t.last - t.first) / 1000) : ''
        });
      });
    });
    return out;
  }

  var COLS = ['slot','name','build','run','item','score','comment','flag_false_premise',
              'quote','first_touch','last_touch','secs_on_item'];

  function toCSV(rs) {
    var esc = function (c) {
      c = String(c == null ? '' : c);
      return /[",\n]/.test(c) ? '"' + c.replace(/"/g, '""') + '"' : c;
    };
    return [COLS.join(',')].concat(rs.map(function (r) {
      return COLS.map(function (k) { return esc(r[k]); }).join(',');
    })).join('\n');
  }

  /* ---------- 7. submit to Google Sheet ---------- */
  function submit(silent) {
    var rv = who();
    if (!rv) { alert('Pick which reviewer you are first (top left).'); return; }
    if (!ENDPOINT || ENDPOINT.indexOf('__ENDPOINT__') === 0) {
      if (!silent) alert('No submit endpoint configured yet — use Export CSV and send the file instead.');
      return;
    }
    var rs = rows(rv);
    if (!rs.length) { if (!silent) alert('Nothing scored yet.'); return; }
    flash('submitting…');
    // text/plain keeps this a "simple request" so the browser skips CORS preflight,
    // which Apps Script web apps do not answer.
    fetch(ENDPOINT, { method: 'POST', body: JSON.stringify({ build: BUILD, slot: rv, rows: rs }) })
      .then(function (r) { return r.text(); })
      .then(function () {
        flash('submitted — ' + rs.length + ' marks');
        try { localStorage.setItem(keyFor(rv) + ':submitted', new Date().toISOString()); } catch (e) {}
      })
      .catch(function () { flash('submit failed — please Export CSV and email it', true); });
  }

  /* ---------- 8. wire up ---------- */
  expandSlots();
  var locked = lockReviewer();

  // real download, no dependency on window.claude
  var ex = $('#export');
  if (ex) {
    var fresh = ex.cloneNode(true);          // drop the original handler
    ex.parentNode.replaceChild(fresh, ex);
    fresh.addEventListener('click', function () {
      var rv = who();
      var rs = rv ? rows(rv) : [];
      if (!rs.length) { alert('Nothing scored yet.'); return; }
      var blob = new Blob([toCSV(rs)], { type: 'text/csv;charset=utf-8' });
      var a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = 'designbench-' + BUILD + '-' + (rv || 'all') + '.csv';
      document.body.appendChild(a); a.click();
      setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
    });

    // Submit button next to Export
    var sb = document.createElement('button');
    sb.type = 'button'; sb.id = 'submitbtn'; sb.textContent = 'Submit to organiser';
    sb.className = fresh.className;
    sb.addEventListener('click', function () { submit(false); });
    fresh.parentNode.insertBefore(sb, fresh.nextSibling);
  }

  document.addEventListener('change', function (e) {
    if (e.target && e.target.name) stamp(e.target.name);
    save();
  });
  document.addEventListener('input', function (e) {
    var td = e.target && e.target.closest && e.target.closest('td.sc');
    if (td) { var any = $('input[type=radio]', td); if (any) stamp(any.name); }
    save();
  });
  document.addEventListener('click', function (e) {
    if (e.target && e.target.closest && e.target.closest('button[data-done]')) {
      setTimeout(function () { save(); submit(true); }, 60);
    }
  });

  window.addEventListener('beforeunload', function (e) {
    var rv = who(); if (!rv) return;
    if (!rows(rv).length) return;
    var sub = null; try { sub = localStorage.getItem(keyFor(rv) + ':submitted'); } catch (err) {}
    if (sub) return;
    e.preventDefault(); e.returnValue = '';
  });

  if (locked || who()) restore();
  document.addEventListener('click', function (e) {
    if (e.target && e.target.closest && e.target.closest('#rvpick button')) setTimeout(restore, 30);
  });

  console.log('[designbench] runtime ready · slots=' + SLOTS + ' · build=' + BUILD +
              ' · endpoint=' + (ENDPOINT.indexOf('__ENDPOINT__') === 0 ? 'NOT SET' : 'set'));
})();
</script>
