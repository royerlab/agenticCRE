#!/usr/bin/env python3.12
"""Render the Run4 fleet state as one self-contained HTML console.

Usage: render_monitor.py <state.json> <out.html>
"""
import json
import sys

TEMPLATE = r"""<title>Run4 Fleet Console</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500;600&display=swap">
<style>
:root{
  --ground:#f5f8f9; --surface:#ffffff; --surface-2:#eef3f5; --line:#d3dee2;
  --ink:#11181b; --ink-2:#3d4c52; --muted:#6d818a;
  --accent:#00807f; --accent-soft:#d6ecec;
  --hi:#c4443f; --med:#a86a12; --lo:#4d7d97;
  --live:#00807f; --done:#3d8259; --dead:#8a5a5a;
  --radius:3px;
  --mono:"IBM Plex Mono",ui-monospace,SFMono-Regular,Menlo,monospace;
  --sans:"IBM Plex Sans",system-ui,-apple-system,Segoe UI,sans-serif;
}
@media (prefers-color-scheme:dark){
  :root:not([data-theme="light"]){
    --ground:#0e1417; --surface:#151d21; --surface-2:#1c262b; --line:#2a373d;
    --ink:#dee7ea; --ink-2:#a8bac1; --muted:#7a8e96;
    --accent:#25b8b4; --accent-soft:#12312f;
    --hi:#e2716a; --med:#d5a04a; --lo:#7ba9c0;
    --live:#25b8b4; --done:#5fb383; --dead:#c08b8b;
  }
}
:root[data-theme="dark"]{
  --ground:#0e1417; --surface:#151d21; --surface-2:#1c262b; --line:#2a373d;
  --ink:#dee7ea; --ink-2:#a8bac1; --muted:#7a8e96;
  --accent:#25b8b4; --accent-soft:#12312f;
  --hi:#e2716a; --med:#d5a04a; --lo:#7ba9c0;
  --live:#25b8b4; --done:#5fb383; --dead:#c08b8b;
}
*{box-sizing:border-box}
body{
  margin:0; background:var(--ground); color:var(--ink);
  font-family:var(--sans); font-size:15px; line-height:1.5;
  -webkit-font-smoothing:antialiased;
}
.wrap{max-width:1420px; margin:0 auto; padding:28px 24px 64px; display:flex; flex-direction:column; gap:22px}

/* ---- masthead ---- */
.mast{display:flex; flex-wrap:wrap; align-items:flex-end; justify-content:space-between; gap:16px;
  border-bottom:2px solid var(--ink); padding-bottom:14px}
h1{margin:0; font-size:27px; font-weight:600; letter-spacing:-.02em; text-wrap:balance}
.sub{margin:5px 0 0; color:var(--muted); font-size:13.5px; max-width:62ch}
.stamp{font-family:var(--mono); font-size:11.5px; color:var(--muted); text-align:right; line-height:1.7}
.stamp b{color:var(--ink-2); font-weight:500}

/* ---- phase rail: a real sequence, so it is numbered ---- */
.rail{display:flex; flex-wrap:wrap; gap:2px; background:var(--line); border:1px solid var(--line); border-radius:var(--radius); overflow:hidden}
.stage{flex:1 1 130px; background:var(--surface); padding:9px 12px; display:flex; flex-direction:column; gap:3px; min-width:0}
.stage.on{background:var(--accent-soft)}
.stage .n{font-family:var(--mono); font-size:10px; color:var(--muted); letter-spacing:.09em}
.stage .nm{font-size:13px; font-weight:600; white-space:nowrap; overflow:hidden; text-overflow:ellipsis}
.stage .ct{font-family:var(--mono); font-size:11.5px; color:var(--ink-2); font-variant-numeric:tabular-nums}
.stage.on .ct{color:var(--accent); font-weight:600}

/* ---- tiles ---- */
.tiles{display:grid; grid-template-columns:repeat(auto-fit,minmax(148px,1fr)); gap:10px}
.tile{background:var(--surface); border:1px solid var(--line); border-radius:var(--radius); padding:12px 14px;
  display:flex; flex-direction:column; gap:2px}
.tile .k{font-size:10.5px; text-transform:uppercase; letter-spacing:.1em; color:var(--muted); font-weight:600}
.tile .v{font-family:var(--mono); font-size:26px; font-weight:600; font-variant-numeric:tabular-nums; line-height:1.15}
.tile .n{font-size:11.5px; color:var(--muted)}
.tile.hi .v{color:var(--hi)} .tile.med .v{color:var(--med)} .tile.acc .v{color:var(--accent)}

/* ---- body split ---- */
.split{display:grid; grid-template-columns:minmax(0,1.05fr) minmax(0,1fr); gap:18px; align-items:start}
@media(max-width:1000px){.split{grid-template-columns:1fr}}
.panel{background:var(--surface); border:1px solid var(--line); border-radius:var(--radius); overflow:hidden}
.phead{display:flex; align-items:center; justify-content:space-between; gap:10px;
  padding:10px 14px; border-bottom:1px solid var(--line); background:var(--surface-2)}
.phead h2{margin:0; font-size:12px; text-transform:uppercase; letter-spacing:.11em; font-weight:700; color:var(--ink-2)}
.filters{display:flex; gap:4px; flex-wrap:wrap}
button.f{font-family:var(--mono); font-size:11px; padding:3px 8px; border:1px solid var(--line);
  background:var(--surface); color:var(--ink-2); border-radius:2px; cursor:pointer}
button.f[aria-pressed="true"]{background:var(--ink); color:var(--ground); border-color:var(--ink)}
button.f:focus-visible{outline:2px solid var(--accent); outline-offset:1px}

/* ---- roster ---- */
.roster{max-height:620px; overflow-y:auto}
.row{display:grid; grid-template-columns:9px 1fr auto; gap:0; align-items:stretch;
  border-bottom:1px solid var(--line); cursor:pointer; background:none; border-left:0; border-right:0; border-top:0;
  width:100%; text-align:left; font:inherit; color:inherit; padding:0}
.row:last-child{border-bottom:0}
.row:hover,.row:focus-visible{background:var(--surface-2); outline:none}
.row[aria-selected="true"]{background:var(--accent-soft)}
.stripe{background:var(--line)}
.row.sev-HIGH .stripe{background:var(--hi)} .row.sev-MEDIUM .stripe{background:var(--med)}
.row.sev-LOW .stripe{background:var(--lo)} .row.sev-none .stripe{background:var(--line)}
.rmid{padding:9px 12px; min-width:0; display:flex; flex-direction:column; gap:2px}
.rlab{font-family:var(--mono); font-size:13px; font-weight:600; display:flex; align-items:center; gap:7px}
.rnote{font-size:12px; color:var(--muted); overflow:hidden; text-overflow:ellipsis; white-space:nowrap}
.rright{padding:9px 12px; display:flex; flex-direction:column; align-items:flex-end; gap:3px;
  font-family:var(--mono); font-size:11px; color:var(--muted); font-variant-numeric:tabular-nums; white-space:nowrap}
.dot{width:7px; height:7px; border-radius:50%; flex:0 0 auto}
.dot.running{background:var(--live)} .dot.done{background:var(--done)} .dot.unknown{background:var(--dead)}
@media(prefers-reduced-motion:no-preference){
  .dot.running{animation:pulse 1.9s ease-in-out infinite}
  @keyframes pulse{0%,100%{opacity:1}50%{opacity:.32}}
}
.chip{font-family:var(--mono); font-size:10px; padding:1px 5px; border-radius:2px; border:1px solid var(--line);
  color:var(--ink-2); background:var(--surface-2); font-weight:500}
.chip.pol{border-color:var(--med); color:var(--med)}
.chip.no{border-color:var(--hi); color:var(--hi)}
.chip.ok{border-color:var(--done); color:var(--done)}

/* ---- detail ---- */
.detail{padding:14px; display:flex; flex-direction:column; gap:14px; max-height:620px; overflow-y:auto}
.dtitle{font-family:var(--mono); font-size:15px; font-weight:600; margin:0}
.meta{display:flex; flex-wrap:wrap; gap:5px}
.summ{font-size:13.5px; color:var(--ink-2); margin:0; max-width:66ch}
.find{border:1px solid var(--line); border-left:3px solid var(--line); border-radius:2px; padding:10px 12px;
  display:flex; flex-direction:column; gap:6px; background:var(--surface-2)}
.find.HIGH{border-left-color:var(--hi)} .find.MEDIUM{border-left-color:var(--med)} .find.LOW{border-left-color:var(--lo)}
.find h4{margin:0; font-size:13.5px; font-weight:600; line-height:1.4; text-wrap:balance}
.find .lbl{font-size:10px; text-transform:uppercase; letter-spacing:.1em; color:var(--muted); font-weight:700}
.find p{margin:0; font-size:12.5px; color:var(--ink-2)}
.find pre{margin:0; font-family:var(--mono); font-size:11.5px; background:var(--surface); color:var(--ink-2);
  border:1px solid var(--line); border-radius:2px; padding:8px; overflow-x:auto; white-space:pre-wrap; word-break:break-word}
.empty{color:var(--muted); font-size:13px; font-style:italic}

/* ---- board ---- */
.board{display:grid; grid-template-columns:repeat(auto-fit,minmax(300px,1fr)); gap:12px; padding:14px}
.card{border:1px solid var(--line); border-radius:2px; padding:12px; background:var(--surface-2);
  display:flex; flex-direction:column; gap:8px}
.card h3{margin:0; font-family:var(--mono); font-size:13px; font-weight:600; word-break:break-all}
.card ul{margin:0; padding-left:0; list-style:none; display:flex; flex-direction:column; gap:4px}
.card li{font-family:var(--mono); font-size:11.5px; color:var(--ink-2); display:flex; gap:7px}
.card li .sha{color:var(--accent); flex:0 0 auto}
a{color:var(--accent)}
.foot{font-family:var(--mono); font-size:11.5px; color:var(--muted); border-top:1px solid var(--line); padding-top:12px}
.foot code{background:var(--surface-2); border:1px solid var(--line); border-radius:2px; padding:2px 5px; color:var(--ink-2)}
</style>

<div class="wrap">
  <header class="mast">
    <div>
      <h1>Run4 Fleet Console</h1>
      <p class="sub">Observed state of the agent fleet triaging CRE-DesignBench Run3 defects. Every number here is read from workflow journals, agent transcripts, git, and the GitHub API — never from an agent's own report of its progress.</p>
    </div>
    <div class="stamp" id="stamp"></div>
  </header>

  <nav class="rail" id="rail" aria-label="Pipeline stages"></nav>

  <section class="tiles" id="tiles" aria-label="Fleet summary"></section>

  <div class="split">
    <section class="panel">
      <div class="phead">
        <h2>Agent roster</h2>
        <div class="filters" id="filters"></div>
      </div>
      <div class="roster" id="roster" role="listbox" aria-label="Agents"></div>
    </section>
    <section class="panel">
      <div class="phead"><h2>Detail</h2></div>
      <div class="detail" id="detail"></div>
    </section>
  </div>

  <section class="panel">
    <div class="phead"><h2>Workstreams and pull requests</h2></div>
    <div class="board" id="board"></div>
  </section>

  <p class="foot">Snapshot, not a live feed. Regenerate with <code>scripts/run4-triage/refresh_monitor.sh</code> in the <code>agenticCRE-run4-fixes</code> worktree.</p>
</div>

<script id="fleet-state" type="application/json">__STATE_JSON__</script>
<script>
(function(){
  var S = JSON.parse(document.getElementById('fleet-state').textContent);
  var $ = function(id){ return document.getElementById(id); };
  var esc = function(s){ return String(s==null?'':s).replace(/[&<>"]/g, function(c){
    return ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'})[c]; }); };

  // ---- flatten every agent across every workflow run ----
  var agents = [];
  (S.workflows||[]).forEach(function(wf){
    (wf.agents||[]).forEach(function(a){ a._run = wf.run_id; agents.push(a); });
  });

  var STAGE_OF = [
    ['Scout',     function(a){ return /^scout:/.test(a.label); }],
    ['Triage',    function(a){ return /^VP:/.test(a.label); }],
    ['Design',    function(a){ return /^fix:/.test(a.label); }],
    ['Refute',    function(a){ return /^refute:/.test(a.label); }],
    ['Implement', function(a){ return /^junior:/.test(a.label); }],
    ['Review',    function(a){ return /^principal:/.test(a.label); }]
  ];
  agents.forEach(function(a){
    a._stage = 'Other';
    for (var i=0;i<STAGE_OF.length;i++){ if (STAGE_OF[i][1](a)){ a._stage = STAGE_OF[i][0]; break; } }
    var r = a.result || {};
    a._sev = 'none';
    if (r.severities){
      if (r.severities.HIGH) a._sev='HIGH';
      else if (r.severities.MEDIUM) a._sev='MEDIUM';
      else if (r.severities.LOW) a._sev='LOW';
    }
    if (r.kind==='design') a._sev = r.confirmed===false ? 'none' : 'MEDIUM';
    if (r.kind==='refute') a._sev = r.refuted ? 'HIGH' : 'none';
    a._elapsed = (a.first_ts && a.last_ts)
      ? Math.max(0, Math.round((new Date(a.last_ts)-new Date(a.first_ts))/1000)) : null;
  });
  agents.sort(function(x,y){
    var so = {Scout:0,Triage:1,Design:2,Refute:3,Implement:4,Review:5,Other:6};
    if (so[x._stage]!==so[y._stage]) return so[x._stage]-so[y._stage];
    return String(x.label).localeCompare(String(y.label));
  });

  // ---- stamp ----
  var gen = S.generated_at ? new Date(S.generated_at) : null;
  $('stamp').innerHTML = 'generated <b>' + esc(gen ? gen.toISOString().replace('T',' ').slice(0,19)+' UTC' : '—') + '</b><br>'
    + esc((S.workflows||[]).map(function(w){return w.run_id;}).join(' · ') || 'no workflow runs found');

  // ---- phase rail ----
  $('rail').innerHTML = STAGE_OF.map(function(st, i){
    var mine = agents.filter(function(a){ return a._stage===st[0]; });
    var done = mine.filter(function(a){ return a.status==='done'; }).length;
    var live = mine.filter(function(a){ return a.status==='running'; }).length;
    var body = mine.length===0 ? 'not started'
      : (done + '/' + mine.length + ' returned' + (live ? '  ·  ' + live + ' live' : ''));
    return '<div class="stage' + (live?' on':'') + '">'
      + '<span class="n">STAGE ' + (i+1) + '</span>'
      + '<span class="nm">' + esc(st[0]) + '</span>'
      + '<span class="ct">' + esc(body) + '</span></div>';
  }).join('');

  // ---- tiles ----
  var live = agents.filter(function(a){return a.status==='running';}).length;
  var done = agents.filter(function(a){return a.status==='done';}).length;
  var allFind = [];
  agents.forEach(function(a){ if (a.result && a.result.titles) allFind = allFind.concat(a.result.titles); });
  var nHigh = allFind.filter(function(f){return f.severity==='HIGH';}).length;
  var nPol  = allFind.filter(function(f){return f.policy_risk;}).length;
  var triage = agents.map(function(a){return a.result;}).filter(function(r){return r && r.kind==='triage';})[0];
  var designs = agents.map(function(a){return a.result;}).filter(function(r){return r && r.kind==='design';});
  var confirmed = designs.filter(function(r){return r.confirmed;}).length;
  var refutes = agents.map(function(a){return a.result;}).filter(function(r){return r && r.kind==='refute';});
  var nStreams = (S.git && S.git.streams || []).length;
  var nPRs = (S.prs && S.prs.prs || []).length;

  var tiles = [
    ['agents live', live, agents.length + ' spawned', 'acc'],
    ['returned', done, (agents.length - done) + ' outstanding', ''],
    ['raw findings', allFind.length, nPol + ' flagged policy-risk', ''],
    ['high severity', nHigh, 'across all scouts', 'hi'],
    ['canonical defects', triage ? triage.n_defects : '—', triage ? triage.n_dropped + ' dropped by VP' : 'awaiting triage', ''],
    ['patches confirmed', designs.length ? confirmed : '—', designs.length ? (designs.length - confirmed) + ' killed at design' : 'awaiting design', ''],
    ['refutations', refutes.length ? refutes.filter(function(r){return r.refuted;}).length : '—',
      refutes.length ? 'of ' + refutes.length + ' verdicts' : 'awaiting verify', 'med'],
    ['branches', nStreams, nPRs + ' pull request' + (nPRs===1?'':'s'), '']
  ];
  $('tiles').innerHTML = tiles.map(function(t){
    return '<div class="tile ' + t[3] + '"><span class="k">' + esc(t[0]) + '</span>'
      + '<span class="v">' + esc(t[1]) + '</span><span class="n">' + esc(t[2]) + '</span></div>';
  }).join('');

  // ---- roster + filters ----
  var filter = 'all';
  var selected = null;

  function visible(){
    return agents.filter(function(a){
      if (filter==='all') return true;
      if (filter==='live') return a.status==='running';
      if (filter==='findings') return a.result && a.result.titles && a.result.titles.length;
      if (filter==='high') return a._sev==='HIGH';
      return a._stage===filter;
    });
  }

  function note(a){
    var r = a.result;
    if (!r) return a.last_tool ? ('working · last tool ' + a.last_tool) : 'working';
    if (r.kind==='scout')  return r.n_findings + ' finding' + (r.n_findings===1?'':'s') + (r.run_summary ? ' · ' + r.run_summary.slice(0,90) : '');
    if (r.kind==='triage') return r.n_defects + ' canonical defects, ' + r.n_dropped + ' dropped';
    if (r.kind==='design') return (r.confirmed ? 'confirmed · ' + r.diff_lines + ' diff lines' : 'NOT CONFIRMED') + ' · ' + (r.root_cause||'').slice(0,70);
    if (r.kind==='refute') return (r.refuted ? 'REFUTED' : 'stands') + ' · ' + (r.reason||'').slice(0,80);
    if (r.kind==='principal'){
      var np = (r.prs||[]).length || (r.pr_url?1:0);
      return (r.accepted||[]).length + ' accepted, ' + (r.rejected||[]).length + ' rejected · '
             + (np ? np + ' PR' + (np===1?'':'s') : 'no PR yet')
             + (r.suite_green===false ? ' · SUITE RED' : '');
    }
    return (r.kind||'') + ' returned';
  }

  function drawRoster(){
    var v = visible();
    $('roster').innerHTML = v.length===0
      ? '<p class="empty" style="padding:14px">No agents match this filter.</p>'
      : v.map(function(a, i){
        return '<button class="row sev-' + a._sev + '" role="option" data-i="' + i + '"'
          + ' aria-selected="' + (selected===a.agent_id) + '">'
          + '<span class="stripe" aria-hidden="true"></span>'
          + '<span class="rmid"><span class="rlab"><span class="dot ' + a.status + '" aria-hidden="true"></span>'
          + esc(a.label) + '</span><span class="rnote">' + esc(note(a)) + '</span></span>'
          + '<span class="rright"><span>' + (a._elapsed==null ? '—' : (a._elapsed+'s')) + '</span>'
          + '<span>' + a.tool_calls + ' calls</span></span></button>';
      }).join('');
    Array.prototype.forEach.call($('roster').querySelectorAll('.row'), function(btn){
      btn.addEventListener('click', function(){
        selected = v[+btn.dataset.i].agent_id; drawRoster(); drawDetail();
      });
    });
  }

  var FILTERS = [['all','all'],['live','live'],['findings','has findings'],['high','high sev'],
                 ['Scout','scout'],['Design','design'],['Refute','refute'],['Review','review']];
  $('filters').innerHTML = FILTERS.map(function(f){
    return '<button class="f" data-f="' + f[0] + '" aria-pressed="' + (filter===f[0]) + '">' + esc(f[1]) + '</button>';
  }).join('');
  $('filters').addEventListener('click', function(e){
    var b = e.target.closest('button.f'); if (!b) return;
    filter = b.dataset.f;
    Array.prototype.forEach.call($('filters').querySelectorAll('button.f'), function(x){
      x.setAttribute('aria-pressed', String(x.dataset.f===filter)); });
    drawRoster();
  });

  function drawDetail(){
    var a = agents.filter(function(x){return x.agent_id===selected;})[0];
    if (!a){
      $('detail').innerHTML = '<p class="empty">Select an agent to read what it actually reported, with verbatim evidence.</p>';
      return;
    }
    var r = a.result || {};
    var h = '<h3 class="dtitle">' + esc(a.label) + '</h3><div class="meta">'
      + '<span class="chip">' + esc(a._stage) + '</span>'
      + '<span class="chip ' + (a.status==='done'?'ok':'') + '">' + esc(a.status) + '</span>'
      + '<span class="chip">' + a.tool_calls + ' tool calls</span>'
      + '<span class="chip">' + (a._elapsed==null?'—':a._elapsed+'s') + '</span>'
      + '<span class="chip">' + esc(a.agent_id.slice(0,10)) + '</span></div>';

    if (r.run_summary) h += '<p class="summ">' + esc(r.run_summary) + '</p>';

    if (r.kind==='design'){
      h += '<div class="find ' + (r.confirmed?'MEDIUM':'') + '">'
        + '<h4>' + (r.confirmed ? 'Confirmed' : 'Not confirmed') + ' — ' + esc(r.defect_id||'') + '</h4>'
        + '<p>' + esc(r.root_cause) + '</p>'
        + '<span class="lbl">red proof</span><pre>' + esc(r.red_proof||'(none given)') + '</pre>'
        + '<div class="meta"><span class="chip">' + r.diff_lines + ' diff lines</span>'
        + '<span class="chip">' + r.n_callers_checked + ' callers checked</span>'
        + (r.touches_decision_policy ? '<span class="chip pol">touches decision policy</span>' : '')
        + '</div></div>';
    }
    if (r.kind==='principal'){
      var prs = (r.prs||[]);
      h += '<div class="find ' + (r.suite_green===false?'HIGH':'') + '">'
        + '<h4>Review of ' + esc(r.workstream||'') + '</h4>'
        + '<div class="meta"><span class="chip">' + (r.accepted||[]).length + ' accepted</span>'
        + '<span class="chip ' + ((r.rejected||[]).length?'no':'') + '">' + (r.rejected||[]).length + ' rejected</span>'
        + '<span class="chip ' + (r.suite_green?'ok':'no') + '">suite ' + (r.suite_green?'green':'red') + '</span>'
        + (( r.policy_delta||[]).length ? '<span class="chip pol">' + r.policy_delta.length + ' policy files</span>' : '')
        + '</div>'
        + (r.pr_sizing_rationale ? '<span class="lbl">why this many PRs</span><p>' + esc(r.pr_sizing_rationale) + '</p>' : '')
        + (prs.length ? '<span class="lbl">pull requests</span><ul>' + prs.map(function(x){
             return '<li><span class="sha">' + (x.changed_lines==null?'?':x.changed_lines) + 'L</span>'
                  + '<a href="' + esc(x.url) + '">' + esc(x.title||x.url) + '</a></li>'; }).join('') + '</ul>' : '')
        + (r.verification ? '<span class="lbl">verification actually run</span><pre>' + esc(r.verification) + '</pre>' : '')
        + '</div>';
      (r.rejected||[]).forEach(function(x){
        h += '<div class="find HIGH"><h4>Rejected ' + esc(x.defect_id) + '</h4><p>' + esc(x.reason) + '</p>'
          + (x.action_taken ? '<span class="lbl">action</span><p>' + esc(x.action_taken) + '</p>' : '') + '</div>';
      });
    }
    if (r.kind==='refute'){
      h += '<div class="find ' + (r.refuted?'HIGH':'') + '"><h4>'
        + (r.refuted ? 'Refuted' : 'Stands') + ' — ' + esc(r.lens) + '</h4><p>' + esc(r.reason) + '</p></div>';
    }
    if (r.kind==='triage' && r.defects){
      h += '<span class="lbl">scope check</span><p class="summ">' + esc(r.scope_overlap_check) + '</p>';
      h += r.defects.map(function(d){
        return '<div class="find ' + esc(d.severity) + '"><h4>' + esc(d.id) + ' · ' + esc(d.title) + '</h4>'
          + '<div class="meta"><span class="chip">' + esc(d.klass) + '</span>'
          + '<span class="chip">' + esc(d.severity) + '</span>'
          + '<span class="chip">' + (d.affected_runs||[]).length + ' runs</span>'
          + (d.decision_policy_risk ? '<span class="chip pol">policy risk</span>' : '') + '</div>'
          + '<span class="lbl">root cause</span><p>' + esc(d.root_cause_hypothesis) + '</p>'
          + '<span class="lbl">file scope</span><pre>' + esc((d.file_scope||[]).join('\n')) + '</pre>'
          + '<span class="lbl">why a reviewer notices</span><p>' + esc(d.why_reviewer_notices) + '</p></div>';
      }).join('');
    }
    if (r.titles && r.titles.length){
      h += r.titles.map(function(f){
        return '<div class="find ' + esc(f.severity) + '"><h4>' + esc(f.title) + '</h4>'
          + '<div class="meta"><span class="chip">' + esc(f.klass) + '</span>'
          + '<span class="chip">' + esc(f.severity) + '</span>'
          + (f.policy_risk ? '<span class="chip pol">policy risk</span>' : '')
          + (f.suspected_file ? '<span class="chip">' + esc(f.suspected_file) + '</span>' : '') + '</div>'
          + '<span class="lbl">a reviewer would see</span><p>' + esc(f.reviewer_visible) + '</p>'
          + '<span class="lbl">evidence</span><pre>' + esc(f.evidence) + '</pre></div>';
      }).join('');
    } else if (a.status==='done' && !r.kind){
      h += '<p class="empty">Returned nothing structured.</p>';
    } else if (a.status==='running'){
      h += '<p class="empty">Still working' + (a.last_tool ? ' — last tool ' + esc(a.last_tool) : '') + '.</p>';
    }
    $('detail').innerHTML = h;
  }

  // ---- board ----
  var prByBranch = {};
  (S.prs && S.prs.prs || []).forEach(function(p){ prByBranch[p.branch] = p; });
  var streams = (S.git && S.git.streams || []);
  $('board').innerHTML = streams.length===0
    ? '<p class="empty">No fix branches yet. Workstream branches appear here as principals cut them.</p>'
    : streams.map(function(s){
      var pr = prByBranch[s.branch];
      return '<div class="card"><h3>' + esc(s.branch) + '</h3>'
        + '<div class="meta"><span class="chip">' + s.n_commits + ' commit' + (s.n_commits===1?'':'s') + '</span>'
        + '<span class="chip">' + (s.files_changed||[]).length + ' files</span>'
        + (pr ? '<span class="chip ' + (pr.state==='OPEN'?'ok':'') + '">PR #' + pr.number + ' ' + esc(pr.state) + '</span>'
              : '<span class="chip no">no PR</span>') + '</div>'
        + (s.commits.length ? '<ul>' + s.commits.slice(0,8).map(function(c){
            return '<li><span class="sha">' + esc(c.sha) + '</span><span>' + esc(c.subject) + '</span></li>'; }).join('') + '</ul>' : '')
        + (pr ? '<a href="' + esc(pr.url) + '">' + esc(pr.url) + '</a>' : '')
        + '</div>';
    }).join('');

  drawRoster(); drawDetail();
})();
</script>
"""


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    with open(sys.argv[1], encoding="utf-8") as fh:
        state = json.load(fh)
    payload = json.dumps(state, ensure_ascii=False).replace("</", "<\\/")
    with open(sys.argv[2], "w", encoding="utf-8") as fh:
        fh.write(TEMPLATE.replace("__STATE_JSON__", payload))
    print(f"{sys.argv[2]}: {len(payload)} bytes of state inlined")


if __name__ == "__main__":
    main()
