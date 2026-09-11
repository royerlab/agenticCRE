#!/usr/bin/env python3
"""Assemble the V2 reviewer console: the CSS from V1, a V2 body with computed numbers, and
a generic renderer driven entirely by panel_data_v2.json."""
import json, os, html

EV = os.path.dirname(os.path.abspath(__file__))
D = json.load(open(EV + "/panel_data_v2.json"))
O = D["overall"]
css = open(EV + "/page_head.html").read().replace(
    "<title>Reviewer Panel Console</title>", "<title>Reviewer Panel Console V2</title>")

def f2(x):
    try:
        v = float(x); return "—" if v != v else f"{v:.2f}"
    except Exception: return "—"

nrev = len(D["order"])
nruns = len(D["runs"])
nitems = len(D["items"])
dead = [i for i in D["items"]
        if (D["itemstats"][i]["dist"]["N"] + D["itemstats"][i]["dist"]["na_agent"]) <= 2]
top_n = sorted(D["items"], key=lambda i: -D["itemstats"][i]["dist"]["N"])[:2]
share = 100 * sum(D["itemstats"][i]["dist"]["N"] for i in top_n) / max(1, O["n_no"])

body = f"""
<header class="top"><div class="wrap">
  <p class="eyebrow">CRE-DesignBench &middot; portal build 11 Sep &middot; rebuilt {nitems}-item rubric &middot; V2</p>
  <h1>Ten reviewers, fifteen questions, {O['n_marks']:,} marks</h1>
  <p class="sub">Ten simulated zebrafish biologists &mdash; a rotation student through to a
  twenty-year group leader &mdash; graded all {nruns} agent design traces on the rebuilt
  {nitems}-item rubric, independently and without seeing each other. This is a dry run of the
  instrument, not a score for the agent. Click any cell in the matrix to read what all ten wrote.</p>
  <div class="facts">
    <div class="fact"><b>{O['n_sheets']}</b><span>score sheets, fully crossed</span></div>
    <div class="fact"><b>{O['n_marks']:,}</b><span>marks, each with a written reason</span></div>
    <div class="fact"><b>{O['n_no']}</b><span>marks are No &mdash; {100*O['n_no']/max(1,O['n_marks']):.1f}%</span></div>
    <div class="fact"><b>{f2(O['alpha'])}</b><span>pooled Krippendorff&rsquo;s &alpha;</span></div>
    <div class="fact"><b>{100*float(O['retest']):.0f}%</b><span>same reviewer, read twice</span></div>
    <div class="fact"><b>{100*float(O['pct']):.0f}%</b><span>between reviewers</span></div>
  </div>
  <div class="finding">
    <h2>Read this as a test of the rubric, not of the agent</h2>
    <p>Every number here says how far an item survives reviewer disagreement. <strong>The ten
    reviewers are language models given a persona, not ten people</strong>, and seniority is
    deliberately confounded with model capability &mdash; band 1 runs on Haiku at low reasoning
    effort, band 5 on Opus at extra-high &mdash; so that the gradient is a real difference in
    capability rather than a described one. Read an agreement number as <em>&ldquo;how much does
    this item survive reviewer heterogeneity of roughly this shape&rdquo;</em>, never as a
    prediction about what seven biologists will agree on.</p>
  </div>
</div></header>

<div class="wrap">

<section>
  <h2>Every mark, and why</h2>
  <p class="lede">Rows are runs, columns are the {nitems} rubric items. A cell&rsquo;s colour is the
  majority answer and the number is how many of the ten gave it. Cells outlined in amber
  <em>split</em> &mdash; no answer reached six of ten &mdash; and those are where the rubric is
  doing the least work. Click a cell for all ten reviewers and their reasons.</p>
  <div class="mx-tools">
    <button class="chip" id="f-split" aria-pressed="false">Only split cells</button>
    <button class="chip" id="f-adv" aria-pressed="false">Only cells with a No</button>
    <button class="chip" id="f-na" aria-pressed="false">Only cells with both n/a codes</button>
    <button class="chip" id="f-con" aria-pressed="false">Only worked-example cells</button>
    <button class="chip" id="f-clear">Clear</button>
    <span class="mono" id="mxcount" style="font-size:.72rem;color:var(--ink-3)"></span>
  </div>
  <div class="mxscroll"><table class="mx" id="mx"></table></div>
  <div class="legend" id="legend"></div>
  <div class="detail" id="detail"><div class="empty">Select a cell above.</div></div>
</section>

<section>
  <h2>Which items carry information</h2>
  <p class="lede">An item every run passes cannot rank anything, however well it is written.
  {len(dead)} of the {nitems} fire an adverse judgement at most twice in {O['n_sheets']} sheets;
  <strong>{top_n[0]} and {top_n[1]} carry {share:.0f}% of every No in the study</strong>.</p>
  <div class="tscroll"><table class="data" id="itemtab"></table></div>
</section>

<section>
  <h2>The ranking, under both scoring rules</h2>
  <p class="lede">Green is what reviewers actually judged &mdash; Yes against No, nothing else.
  Amber is the brief&rsquo;s rule, which counts <span class="mono">n/a agent</span> as a fail. Where
  the two diverge, the gap is the rule rather than the run.</p>
  <div class="tscroll"><table class="data" id="runtab"></table></div>
</section>

<section>
  <h2>The ten reviewers</h2>
  <p class="lede">Capability was varied alongside the persona. A per-reviewer audit checked whether
  each persona held or was costume only; those verdicts ship with the findings.</p>
  <div class="tscroll"><table class="data" id="revtab"></table></div>
</section>

<section>
  <h2>What this cannot tell you</h2>
  <div class="panel">
    <ul class="tight">
      <li><strong>These are not real biologists.</strong> Treat every agreement number as a property
      of the item, not a forecast of the real panel.</li>
      <li><strong>Seniority and model capability are completely confounded</strong>, by design.
      Every band effect has two equally supported explanations.</li>
      <li><strong>One agent per (reviewer, run).</strong> No reviewer accumulated fatigue or
      calibration across the set, so the disagreement here is item ambiguity rather than drift
      &mdash; and this design cannot measure the drift a real solo reviewer would show over
      {nruns} runs.</li>
      <li><strong>{len(D['contaminated'])} (run, item) pairs are contaminated</strong> &mdash; the
      rubric hint names that run and tells the reviewer what to find. They are marked in the matrix
      and excluded from the agreement figures. One of them is worse than contaminated:
      <span class="mono">P4 / BIO-7</span> asserts the run targeted the <span class="mono">blood
      island</span> track, and P4 demonstrably put that track in its off-target list instead.</li>
      <li><strong>Block 5 reads &ldquo;No closing argument recorded&rdquo; on every run</strong>
      because the page does not render closing prose. Reviewers were told not to mark a run down
      for it.</li>
      <li><strong>Whether the runs differ in quality is not settled here.</strong>
      {O['n_no']} No marks in {O['n_marks']:,} is consistent with a blunt instrument and with
      genuinely good runs alike.</li>
    </ul>
  </div>
</section>

<footer><div>Ten reviewers &times; {nruns} runs &times; {nitems} items, graded independently, plus a
blind retest arm, per-reviewer consistency audits and a three-lens synthesis of feedback on the
rubric. Source, statistics and reports:
<span class="mono">analysis/simulated-reviewer-panel/</span>, branch
<span class="mono">eval/simulated-reviewer-panel</span>.</div></footer>
</div>
"""

js = r"""
<script>
(function(){
  var D = window.__PANEL__, VAL = D.values, ITEMS = D.items, PERS = D.order;
  var LBL = {Y:"Yes", N:"No", na_item:"n/a item", na_agent:"n/a agent", abstain:"abstain"};
  var RUNS = Object.keys(D.marks).sort();
  var CON = {}; D.contaminated.forEach(function(p){ CON[p[0]+"|"+p[1]] = 1; });
  function css(v){ return "var(--v-" + v + ")"; }
  function esc(s){ return String(s==null?"":s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;"); }
  function f3(x){ var v=parseFloat(x); return isNaN(v) ? "—" : v.toFixed(3); }
  function f2(x){ var v=parseFloat(x); return isNaN(v) ? "—" : v.toFixed(2); }

  function cell(run, item){
    var arr = D.marks[run][item], c = {};
    for (var i=0;i<arr.length;i++){ if(arr[i]) c[VAL[arr[i][0]]] = (c[VAL[arr[i][0]]]||0)+1; }
    var top=null, n=0;
    for (var k in c){ if (c[k]>n){ n=c[k]; top=k; } }
    return {counts:c, top:top, n:n, split:n<6, hasN:!!c.N,
            bothNa:(!!c.na_item && !!c.na_agent), con:!!CON[run+"|"+item]};
  }

  var F = {split:0, adv:0, na:0, con:0}, sel = null;
  function build(){
    var h = "<thead><tr><th class='rh'>run</th>", shown = 0;
    ITEMS.forEach(function(i){ h += "<th>"+i+"</th>"; });
    h += "</tr></thead><tbody>";
    RUNS.forEach(function(r){
      var cells="", any=false;
      ITEMS.forEach(function(it){
        var c = cell(r,it);
        var ok = (!F.split||c.split) && (!F.adv||c.hasN) && (!F.na||c.bothNa) && (!F.con||c.con);
        if (ok){ any=true; shown++; }
        var cl = "cell" + (c.split?" split":"") + (sel&&sel[0]===r&&sel[1]===it?" sel":"");
        var st = ok ? ("background:"+css(c.top)) : "background:var(--rule-2);color:var(--ink-3)";
        cells += "<td class='"+cl+"' style='"+st+"' data-r='"+r+"' data-i='"+it+"' tabindex='0' role='button'"
              + " aria-label='"+r+" "+it+", majority "+LBL[c.top]+" "+c.n+" of 10"+(c.con?", worked example":"")+"'>"
              + (ok ? (c.con ? "<u>"+c.n+"</u>" : c.n) : "") + "</td>";
      });
      h += "<tr"+(any?"":" style='opacity:.3'")+"><td class='rh'>"+r+"</td>"+cells+"</tr>";
    });
    document.getElementById("mx").innerHTML = h + "</tbody>";
    document.getElementById("mxcount").textContent = shown + " of " + (RUNS.length*ITEMS.length) + " cells shown";
  }

  function detail(run, item){
    sel = [run,item];
    var arr = D.marks[run][item], c = cell(run,item), m = D.runs[run] || {};
    var ord = []; VAL.forEach(function(v){ if(c.counts[v]) ord.push(LBL[v]+" ×"+c.counts[v]); });
    var h = "<div class='dhead'><h3>"+run+" &middot; "+item+"</h3>"
      + "<div class='q'>"+esc(D.itemtext[item])+"</div>"
      + "<div class='task'><b>Task:</b> "+esc(m.task)+"</div>"
      + "<div class='task'><b>Verdict:</b> <span class='mono'>"+esc(m.verdict)+"</span> &middot; "
      + m.calls+" calls, "+m.failed+" failed &middot; <b>Panel:</b> "+ord.join(", ")
      + (c.split?" <span class='flag'>split — no answer reached 6 of 10</span>":"")
      + (c.con?" <span class='flag'>worked example — the hint names this run</span>":"")+"</div>"
      + "<div class='task' style='margin-top:.5rem'><b>Hint given to reviewers:</b> "+esc(D.itemhint[item])+"</div></div>";
    PERS.forEach(function(p,k){
      var mk = arr[k]; if(!mk) return;
      var v = VAL[mk[0]], pr = D.personas[p];
      h += "<div class='rev'><div class='who'><b>"+p+"</b><span>band "+pr.band+" &middot; "+pr.model
         + " &middot; "+pr.effort+"<br>"+esc(pr.title)+"</span></div>"
         + "<div class='mk'><span class='tag' style='background:var(--v-"+v+"-bg);color:"+css(v)+"'>"+LBL[v]+"</span></div>"
         + "<div class='why'>"+esc(mk[1])+"</div></div>";
    });
    document.getElementById("detail").innerHTML = h;
    build();
  }

  var mx = document.getElementById("mx");
  mx.addEventListener("click", function(e){ var t=e.target.closest("td.cell"); if(t) detail(t.dataset.r,t.dataset.i); });
  mx.addEventListener("keydown", function(e){
    if(e.key!=="Enter" && e.key!==" ") return;
    var t=e.target.closest("td.cell"); if(t){ e.preventDefault(); detail(t.dataset.r,t.dataset.i); }});
  [["f-split","split"],["f-adv","adv"],["f-na","na"],["f-con","con"]].forEach(function(x){
    var b=document.getElementById(x[0]);
    b.onclick=function(){ F[x[1]]=!F[x[1]]; b.setAttribute("aria-pressed",F[x[1]]?"true":"false"); build(); };
  });
  document.getElementById("f-clear").onclick=function(){
    F={split:0,adv:0,na:0,con:0};
    ["f-split","f-adv","f-na","f-con"].forEach(function(i){ document.getElementById(i).setAttribute("aria-pressed","false"); });
    build();
  };
  document.getElementById("legend").innerHTML = VAL.map(function(v){
    return "<span><i style='background:"+css(v)+"'></i>"+LBL[v]+"</span>"; }).join("")
    + "<span><i style='background:transparent;box-shadow:inset 0 0 0 2px var(--warn)'></i>split — under 6 of 10</span>"
    + "<span><u>n</u> &nbsp;worked example: the hint names this run</span>";

  (function(){
    var rows = ITEMS.map(function(i){
      var s=D.itemstats[i], d=s.dist, t=0, k; for(k in d) t+=d[k];
      var deadish = (d.N + d.na_agent) <= 2;
      var stack = VAL.map(function(v){ return d[v] ? "<i style='display:inline-block;height:16px;background:"
        +css(v)+";width:"+(100*d[v]/t)+"%' title='"+LBL[v]+" "+d[v]+"'></i>" : ""; }).join("");
      return "<tr"+(deadish?" class='dead'":"")+"><td class='mono'><b>"+i+"</b></td>"
        + "<td style='font-size:.8rem'>"+esc(D.itemtext[i])+"</td>"
        + "<td style='min-width:130px'><span style='display:flex;height:16px;border-radius:2px;overflow:hidden'>"+stack+"</span></td>"
        + "<td class='n'>"+d.N+"</td><td class='n'>"+(isNaN(parseFloat(s.alpha))?"<span class='flag'>undefined</span>":f3(s.alpha))+"</td>"
        + "<td class='n'>"+f3(s.pct_agreement)+"</td><td class='n'>"+f3(s.run_passrate_sd)+"</td>"
        + "<td>"+(deadish?"<span class='flag'>carries no ranking information</span>":"")+"</td></tr>";
    }).join("");
    document.getElementById("itemtab").innerHTML =
      "<thead><tr><th>item</th><th>asks</th><th>what the panel answered</th><th>No</th>"
      + "<th>&alpha;</th><th>% agree</th><th>run SD</th><th></th></tr></thead><tbody>"+rows+"</tbody>";
  })();

  (function(){
    var rs = Object.keys(D.scoring).sort(function(a,b){ return D.scoring[b].judgement_score-D.scoring[a].judgement_score; });
    var rows = rs.map(function(r){
      var s=D.scoring[r], m=D.runs[r]||{}, gap=s.judgement_score-s.brief_score;
      return "<tr><td class='mono'><b>"+r+"</b></td>"
        + "<td style='font-size:.78rem;color:var(--ink-2);max-width:34ch'>"+esc((m.task||"").slice(0,72))+((m.task||"").length>72?"…":"")+"</td>"
        + "<td class='mono' style='font-size:.72rem;color:var(--ink-3)'>"+esc(m.verdict)+"</td>"
        + "<td style='min-width:150px'><span style='position:relative;display:block;height:16px;background:var(--rule-2);border-radius:2px'>"
        + "<i style='position:absolute;left:0;top:0;bottom:0;width:"+(100*s.brief_score)+"%;background:var(--warn);border-radius:2px'></i>"
        + "<i style='position:absolute;left:"+(100*s.brief_score)+"%;top:0;bottom:0;width:"+(100*gap)+"%;background:var(--v-Y);opacity:.55'></i></span></td>"
        + "<td class='n'>"+f3(s.judgement_score)+"</td><td class='n' style='color:var(--warn)'>"+f3(s.brief_score)+"</td>"
        + "<td class='n'>"+s.N_count+"</td><td class='n'>"+f2(s.na_agent_rate)+"</td>"
        + "<td>"+(s.N_count===0?"<span class='flag'>zero No from anyone</span>":"")+"</td></tr>";
    }).join("");
    document.getElementById("runtab").innerHTML =
      "<thead><tr><th>run</th><th>task</th><th>verdict</th><th>brief rule → judgement</th>"
      + "<th>judgement</th><th>brief rule</th><th>No</th><th>n/a agent</th><th></th></tr></thead><tbody>"+rows+"</tbody>";
  })();

  (function(){
    var rows = PERS.map(function(p){
      var s=D.reviewers[p], d=s.dist, t=0, k; for(k in d) t+=d[k];
      var rt=(D.overall.retest_per||{})[p];
      var stack = VAL.map(function(v){ return d[v] ? "<i style='display:inline-block;height:16px;background:"
        +css(v)+";width:"+(100*d[v]/t)+"%' title='"+LBL[v]+" "+d[v]+"'></i>" : ""; }).join("");
      return "<tr><td class='mono'><b>"+p+"</b></td><td class='n'>"+s.band+"</td>"
        + "<td style='font-size:.8rem'>"+esc(s.title)+"</td>"
        + "<td class='mono' style='font-size:.72rem'>"+s.model+" &middot; "+s.effort+"</td>"
        + "<td style='min-width:130px'><span style='display:flex;height:16px;border-radius:2px;overflow:hidden'>"+stack+"</span></td>"
        + "<td class='n'>"+d.N+"</td><td class='n'>"+f2(s.abstain_rate)+"</td>"
        + "<td class='n'>"+(rt===undefined?"—":f3(rt))+"</td></tr>";
    }).join("");
    document.getElementById("revtab").innerHTML =
      "<thead><tr><th>id</th><th>band</th><th>who they are</th><th>model</th>"
      + "<th>what they answered</th><th>No</th><th>abstain</th><th>self-agreement</th></tr></thead><tbody>"+rows+"</tbody>";
  })();

  build();
  detail(RUNS[0], ITEMS[0]);
})();
</script>
"""

data = json.dumps(D, separators=(",", ":"))
assert "</script" not in data
out = css + "\n" + body + "\n<script>window.__PANEL__=" + data + ";</script>\n" + js
p = EV + "/reviewer-panel-v2.html"
open(p, "w").write(out)
print(f"wrote {p}  {len(out)/1048576:.2f} MB")
