/* ============================================================
   AgenticCRE — animated streaming TUI simulation
   Scenario: "Design an MHB-specific synthetic enhancer at 16hpf"
   Drives three layouts: calm | dash | adaptive
   ============================================================ */
(function () {
  "use strict";

  /* ---- helpers ---------------------------------------------------------- */
  const SPARK = "▁▂▃▄▅▆▇█";
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const esc = (s) => s;

  function mulberry32(a) {
    return function () {
      a |= 0; a = (a + 0x6d2b79f5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function baseSpan(ch, cls) {
    const k = ch.toUpperCase();
    return `<span class="b${k}${cls ? " " + cls : ""}">${ch}</span>`;
  }

  function sparkline(vals) {
    if (vals.length < 2) return "";
    const mn = Math.min(...vals), mx = Math.max(...vals);
    const sp = mx - mn || 1;
    return vals.map((v) => SPARK[clamp(Math.round(((v - mn) / sp) * 7), 0, 7)]).join("");
  }

  function bar(val, max, color, width) {
    const f = clamp(Math.round((val / max) * width), 0, width);
    return `<span class="${color}">${"█".repeat(f)}</span><span class="e">${"░".repeat(width - f)}</span>`;
  }

  /* ---- scenario data ---------------------------------------------------- */
  const REASON =
    "Target: the midbrain–hindbrain boundary (MHB) at 16 hpf. First I'll confirm " +
    "the MHB cell type exists in the Decima zebrafish atlas and pull its marker " +
    "panel — pax2a, en2a, fgf8a, wnt1 — to anchor specificity. Then I optimize a " +
    "200 bp element to maximize MHB activity while suppressing background across the " +
    "other 303 cell types. decima_optimize is GPU-heavy, so I'll route it through SLURM.";

  const TASKS = [
    { id: 1, label: "Resolve MHB cell type + marker panel", doneAt: 5700 },
    { id: 2, label: "Build background panel (303 cell types)", doneAt: 7200 },
    { id: 3, label: "Optimize 200 bp element  (ISM)", runAt: 7900, doneAt: 17800 },
    { id: 4, label: "Motif + naturalness QC", runAt: 18000, doneAt: 20100 },
    { id: 5, label: "Report sequence + methods", runAt: 20100, doneAt: 20500 },
  ];

  const TOOLS = [
    { name: "decima_list_celltypes", risk: "l", s: 4200, e: 4650, arg: "16hpf", out: "304 cell types" },
    { name: "atlas_search", risk: "l", s: 4650, e: 5250, arg: '"MHB"', out: "midbrain_hindbrain_boundary" },
    { name: "get_known_markers", risk: "l", s: 5250, e: 5700, arg: "MHB", out: "pax2a · en2a · fgf8a · wnt1" },
    { name: "de_analysis", risk: "m", s: 5700, e: 7200, arg: "MHB vs bg", out: "214 DE genes" },
    { name: "decima_optimize", risk: "h", s: 7200, e: 18000, arg: "200bp · MHB", out: "↗ SLURM gpu", slurm: true },
    { name: "jaspar_scan", risk: "m", s: 18000, e: 19300, arg: "final seq", out: "7 enriched motifs" },
    { name: "polygraph_score", risk: "m", s: 19300, e: 20100, arg: "final seq", out: "naturalness 0.81" },
  ];

  const ISM_START = 7900, ISM_END = 17800, N_ROUNDS = 36, SEQLEN = 60;

  // precompute optimization trajectory
  const rng = mulberry32(20260603);
  const ALPH = "ATGC";
  let seed = "";
  for (let i = 0; i < SEQLEN; i++) seed += ALPH[Math.floor(rng() * 4)];

  const ROUNDS = [];
  let cur = seed.split("");
  const mutated = new Set();
  for (let i = 1; i <= N_ROUNDS; i++) {
    const pos = Math.floor(rng() * SEQLEN);
    const oldB = cur[pos];
    let newB = oldB;
    while (newB === oldB) newB = ALPH[Math.floor(rng() * 4)];
    cur[pos] = newB;
    mutated.add(pos);
    const p = i / N_ROUNDS;
    const ease = p * p * (3 - 2 * p); // smoothstep
    const wig = (rng() - 0.5) * 0.018;
    const target = clamp(0.31 + (0.88 - 0.31) * ease + wig, 0, 1);
    const bg = clamp(0.42 - (0.42 - 0.19) * ease - wig * 0.5, 0, 1);
    ROUNDS.push({
      round: i, pos, oldB, newB,
      seq: cur.join(""),
      target, bg, gap: target - bg,
      mutated: new Set(mutated),
    });
  }
  const FINAL = ROUNDS[ROUNDS.length - 1];

  const TOTAL = 23000; // loop length

  /* ---- state derivation ------------------------------------------------- */
  function derive(t) {
    const reasonChars = Math.round(clamp(t / 4200, 0, 1) * REASON.length);
    const tools = TOOLS.map((tl) => {
      let st = "pending";
      if (t >= tl.e) st = "done";
      else if (t >= tl.s) st = "running";
      return { ...tl, st };
    });
    const tasks = TASKS.map((tk) => {
      let st = "pend";
      if (tk.doneAt && t >= tk.doneAt) st = "done";
      else if (tk.runAt && t >= tk.runAt) st = "run";
      else if (!tk.runAt && tk.doneAt && t < tk.doneAt && t > 1500) st = "run";
      return { ...tk, st };
    });
    let ismIdx = -1;
    if (t >= ISM_START) {
      ismIdx = clamp(Math.floor(((t - ISM_START) / (ISM_END - ISM_START)) * N_ROUNDS), 0, N_ROUNDS - 1);
    }
    const slurmTool = TOOLS.find((x) => x.slurm);
    let slurm = null;
    if (t >= slurmTool.s) {
      let sst = "submitted";
      if (t >= ISM_START && t < slurmTool.e) sst = "running";
      else if (t >= slurmTool.e) sst = "completed";
      slurm = { status: sst, elapsed: (clamp(t, slurmTool.s, slurmTool.e) - slurmTool.s) / 1000 };
    }
    const done = t >= 20500;
    let phase = "reasoning";
    if (t >= ISM_START && t < ISM_END) phase = "optimizing";
    else if (t >= 4200 && t < ISM_START) phase = "tooling";
    else if (t >= ISM_END) phase = "qc";
    if (done) phase = "done";
    return { t, reasonChars, tools, tasks, ismIdx, slurm, done, phase };
  }

  function fmtElapsed(s) {
    if (s < 60) return `${s.toFixed(0)}s`;
    return `${Math.floor(s / 60)}m ${Math.floor(s % 60)}s`;
  }

  /* ---- render fragments (shared) --------------------------------------- */
  function rPrompt() {
    return `<div class="prompt"><span class="pfx">agenticcre ❯</span> <span class="usr">stream</span> "Design an MHB-specific synthetic enhancer at 16hpf"</div>`;
  }

  function rReason(s, opts = {}) {
    const txt = REASON.slice(0, s.reasonChars);
    const typing = s.reasonChars < REASON.length && s.t < 4300;
    return `<div class="${typing ? "typing" : ""}" style="color:var(--dim);font-style:italic">${esc(txt)}</div>`;
  }

  function rTasks(s) {
    return s.tasks
      .map((tk) => {
        const box = tk.st === "done" ? '<span class="ok">✓</span>' : tk.st === "run" ? '<span class="spin js-spin acc">⠋</span>' : '<span class="faint">○</span>';
        return `<div class="task ${tk.st}"><span class="box">${box}</span><span class="lbl">${tk.label}</span></div>`;
      })
      .join("");
  }

  function rToolRow(tl) {
    const ic = tl.st === "done" ? '<span class="ok">✓</span>' : tl.st === "running" ? '<span class="spin js-spin acc">⠋</span>' : '<span class="faint">·</span>';
    const rk = `<span class="risk ${tl.risk}">${tl.risk === "h" ? "HIGH" : tl.risk === "m" ? "MED" : "LOW"}</span>`;
    const dur = tl.st === "done" ? `${((tl.e - tl.s) / 1000).toFixed(1)}s` : tl.st === "running" ? "···" : "";
    const detail = tl.st === "pending" ? `<span class="faint">queued</span>` : `<span class="dim">${tl.st === "done" ? tl.out : tl.arg}</span>`;
    return `<div class="trow"><span class="ic">${ic}</span><span class="nm">${tl.name}</span><span>${rk}</span><span class="tm">${dur}</span></div>
            <div style="grid-column:2/-1;margin:-2px 0 3px;padding-left:0">${detail}</div>`;
  }

  function rTools(s, limit) {
    let list = s.tools.filter((t) => t.st !== "pending" || true);
    if (limit) list = list.slice(0, limit);
    return list.map(rToolRow).join("");
  }

  function rSlurm(s) {
    if (!s.slurm) return "";
    const map = { submitted: ["📤", "warn"], running: ["🔄", "info"], completed: ["✓", "ok"] };
    const [ic, cl] = map[s.slurm.status];
    return `<div class="tpanel ${s.slurm.status === "running" ? "" : ""}">
      <div class="ph">Compute job <span class="r dim">decima_optimize</span></div>
      <div>${ic} <span class="${cl} b">job 25381638</span> <span class="dim">· partition</span> gpu:1 <span class="dim">· 32G</span></div>
      <div style="margin-top:4px">status <span class="${cl}">${s.slurm.status}</span> <span class="dim">· elapsed</span> ${fmtElapsed(s.slurm.elapsed)}</div>
    </div>`;
  }

  function rSeq(round, wide) {
    if (!round) return '<span class="dim">seeding 200 bp element…</span>';
    const per = wide ? 60 : 30;
    let out = "";
    const s = round.seq;
    for (let line = 0; line < s.length; line += per) {
      let row = "";
      for (let i = line; i < Math.min(line + per, s.length); i++) {
        const isCur = i === round.pos;
        const isMut = round.mutated.has(i);
        if (isCur) row += baseSpan(s[i], "mut");
        else if (isMut) row += baseSpan(s[i]);
        else row += `<span class="un">${s[i]}</span>`;
      }
      out += `<div class="seq">${row}</div>`;
    }
    return out;
  }

  function rScores(round, s) {
    const r = round || { target: 0, bg: 0, gap: 0 };
    const gaps = s.ismIdx >= 0 ? ROUNDS.slice(0, s.ismIdx + 1).map((x) => x.gap) : [];
    const spk = sparkline(gaps);
    return `
      <div>Target  <span class="dim">MHB</span>     ${bar(r.target, 1, "f", 22)} <span class="ok">${r.target.toFixed(3)}</span></div>
      <div>Backgrnd <span class="dim">303×</span>   ${bar(r.bg, 1, "fb", 22)} <span class="bad">${r.bg.toFixed(3)}</span></div>
      <div style="margin-top:6px">Specificity gap <span class="acc2 b">${r.gap >= 0 ? "+" : ""}${r.gap.toFixed(3)}</span> ${gaps.length > 1 ? `<span class="ok">↑</span>` : ""}</div>
      ${spk ? `<div style="margin-top:4px"><span class="dim">gap </span><span class="spark">${spk}</span></div>` : ""}`;
  }

  function rMutLog(s, max) {
    if (s.ismIdx < 0) return '<span class="dim">no rounds yet…</span>';
    const upto = ROUNDS.slice(0, s.ismIdx + 1).slice(-max);
    return upto
      .map((r, k, arr) => {
        const idx = ROUNDS.indexOf(r);
        const prev = idx > 0 ? ROUNDS[idx - 1].gap : 0;
        const d = r.gap - prev;
        const dcl = d >= 0 ? "ok" : "bad";
        return `<div class="trow" style="grid-template-columns:42px 1fr auto">
          <span class="dim">R${String(r.round).padStart(2, "0")}</span>
          <span>pos ${String(r.pos).padStart(2, "0")} ${baseSpan(r.oldB)}<span class="dim">→</span>${baseSpan(r.newB)}</span>
          <span class="${dcl}">${d >= 0 ? "+" : ""}${d.toFixed(3)}</span>
        </div>`;
      })
      .join("");
  }

  function rFinal(s) {
    if (!s.done) return "";
    return `<div class="tpanel okb" style="margin-top:12px">
      <div class="ph"><span class="ok">✓ design complete</span><span class="r dim">200 bp · converged @ round 36</span></div>
      <div style="margin:6px 0">${rSeq(FINAL, true)}</div>
      <hr class="muted-rule">
      <div>specificity <span class="acc2 b">+0.690</span> <span class="dim">·</span> target <span class="ok">0.880</span> <span class="dim">·</span> background <span class="bad">0.190</span> <span class="dim">·</span> naturalness <span class="info">0.81</span></div>
      <div class="dim" style="margin-top:6px">saved → results/mhb_16hpf/sequence.txt  ·  methods → summary.md  ·  next: clone into reporter, inject at 1-cell</div>
    </div>`;
  }

  function rFooter(s) {
    const turns = clamp(Math.floor(s.t / 1700), 1, 14);
    const cost = (clamp(s.t / TOTAL, 0, 1) * 0.42).toFixed(3);
    return `<div class="tfoot">
      <span>${s.done ? '<span class="ok b">● done</span>' : '<span class="acc b">● live</span>'}</span>
      <span class="k">turns</span><span class="v">${turns}</span>
      <span class="k">tokens</span><span class="v">${(turns * 4.7).toFixed(1)}k</span>
      <span class="k">cost</span><span class="v">$${cost}</span>
      <span class="k">model</span><span class="v acc2">claude-opus-4-6</span>
    </div>`;
  }

  /* ---- layout renderers ------------------------------------------------- */
  function renderCalm(root, s) {
    let focal = "";
    if (s.phase === "reasoning") {
      focal = `<div class="tpanel acc"><div class="ph">Reasoning</div>${rReason(s)}</div>`;
    } else if (s.phase === "tooling") {
      focal = `<div class="tpanel"><div class="ph">Gathering evidence</div>${rTools(s)}${rSlurm(s)}</div>`;
    } else if (s.phase === "optimizing") {
      const r = ROUNDS[s.ismIdx];
      focal = `<div class="tpanel acc"><div class="ph">ISM optimization <span class="r dim">round ${r.round}/${N_ROUNDS}</span></div>
        <div style="margin:8px 0">${rSeq(r, true)}</div>
        <div style="margin-top:4px;color:var(--dim);font-size:11px">▲ pos ${r.pos} ${baseSpan(r.oldB)}→${baseSpan(r.newB)} · showing 1–60 of 200 bp</div>
        <hr class="muted-rule">${rScores(r, s)}</div>`;
    } else {
      focal = rFinal(s);
    }
    // slim breadcrumb of completed phases
    const crumbs = [
      ["resolve MHB", s.t > 5700],
      ["background", s.t > 7200],
      ["optimize", s.t > ISM_END],
      ["QC", s.t > 20100],
    ]
      .map(([l, d]) => `<span class="${d ? "ok" : s.phase !== "done" ? "dim" : "dim"}">${d ? "✓" : "○"} ${l}</span>`)
      .join('<span class="faint">  ›  </span>');
    root.innerHTML = `${rPrompt()}
      <div class="dim" style="margin:8px 0 4px;font-size:11.5px">${crumbs}</div>
      ${focal}
      ${rFooter(s)}`;
  }

  function renderDash(root, s) {
    const r = s.ismIdx >= 0 ? ROUNDS[s.ismIdx] : null;
    root.innerHTML = `${rPrompt()}
      <div class="dash cols" style="margin-top:10px">
        <div class="tpanel acc" style="margin:0"><div class="ph">Reasoning</div>${rReason(s)}
          <hr class="muted-rule"><div class="ph">Tool calls</div>${rTools(s)}
        </div>
        <div style="display:flex;flex-direction:column;gap:12px">
          <div class="tpanel" style="margin:0"><div class="ph">Task plan</div>${rTasks(s)}</div>
          ${s.slurm ? rSlurm(s) : ""}
          <div class="tpanel okb" style="margin:0"><div class="ph">Scores</div>${rScores(r, s)}</div>
        </div>
      </div>
      <div class="tpanel acc full" style="margin-top:12px"><div class="ph">ISM optimization <span class="r dim">${r ? "round " + r.round + "/" + N_ROUNDS : "idle"}</span></div>
        <div class="dash cols">
          <div><div style="margin:6px 0">${rSeq(r, true)}</div>
            ${r ? `<div class="dim" style="font-size:11px">▲ pos ${r.pos} ${baseSpan(r.oldB)}→${baseSpan(r.newB)} · 1–60 of 200 bp</div>` : ""}
          </div>
          <div><div class="ph">Mutation log</div>${rMutLog(s, 6)}</div>
        </div>
      </div>
      ${rFinal(s)}
      ${rFooter(s)}`;
  }

  function renderAdaptive(root, s) {
    // flat transcript built from events up to t
    const lines = [];
    lines.push(rPrompt());
    if (s.reasonChars > 0) lines.push(`<div style="margin:6px 0;color:var(--dim);font-style:italic">${REASON.slice(0, s.reasonChars)}${s.reasonChars < REASON.length && s.t < 4300 ? '<span class="cursor">&nbsp;</span>' : ""}</div>`);
    // tool events appear as completed/running log lines
    s.tools.forEach((tl) => {
      if (tl.st === "pending") return;
      const ic = tl.st === "done" ? '<span class="ok">✓</span>' : '<span class="js-spin acc">⠋</span>';
      const rk = `<span class="risk ${tl.risk}">${tl.risk === "h" ? "HIGH" : tl.risk === "m" ? "MED" : "LOW"}</span>`;
      lines.push(`<div style="padding:1px 0">${ic} <span class="b">${tl.name}</span> ${rk} <span class="dim">${tl.st === "done" ? "— " + tl.out : "" + tl.arg + " …"}</span></div>`);
      if (tl.slurm && s.slurm) lines.push(`<div class="dim" style="padding-left:18px">↳ SLURM job 25381638 · gpu:1 · ${s.slurm.status} · ${fmtElapsed(s.slurm.elapsed)}</div>`);
    });
    // completed task ticks
    s.tasks.forEach((tk) => { if (tk.st === "done" && tk.id <= 2) lines.push(`<div class="dim" style="padding:1px 0"><span class="ok">✓</span> ${tk.label}</div>`); });

    let transcript = lines.join("");

    // pinned ISM strip while optimizing; collapses to summary when done
    let pinned = "";
    if (s.phase === "optimizing") {
      const r = ROUNDS[s.ismIdx];
      const gaps = ROUNDS.slice(0, s.ismIdx + 1).map((x) => x.gap);
      pinned = `<div class="tpanel acc" style="margin-top:10px;position:sticky;bottom:0">
        <div class="ph">⠿ live: ISM optimization <span class="r dim">round ${r.round}/${N_ROUNDS} · pinned</span></div>
        <div style="margin:6px 0">${rSeq(r, true)}</div>
        <div style="display:flex;gap:20px;flex-wrap:wrap;align-items:center">
          <span>gap <span class="acc2 b">+${r.gap.toFixed(3)}</span></span>
          <span>tgt <span class="ok">${r.target.toFixed(3)}</span></span>
          <span>bg <span class="bad">${r.bg.toFixed(3)}</span></span>
          <span class="spark">${sparkline(gaps)}</span>
        </div>
      </div>`;
    } else if (s.t >= ISM_END) {
      transcript += `<div class="dim" style="padding:2px 0"><span class="ok">✓</span> ISM optimization — 36 rounds, gap +0.690 (converged)</div>`;
    }

    root.innerHTML = `<div>${transcript}</div>${pinned}${rFinal(s)}${rFooter(s)}`;
  }

  const LAYOUTS = { calm: renderCalm, dash: renderDash, adaptive: renderAdaptive };

  /* ---- Sim controller --------------------------------------------------- */
  const SPIN = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏";
  class Sim {
    constructor(root, layout) {
      this.root = root;
      this.layout = LAYOUTS[layout];
      this.t = 0;
      this.playing = false;
      this.last = 0;
      this.raf = null;
      this.spinFrame = 0;
      this._loop = this._loop.bind(this);
      this.render();
    }
    render() {
      this.layout(this.root, derive(this.t));
      // animate spinners
      this.spinFrame = (this.spinFrame + 1) % SPIN.length;
      this.root.querySelectorAll(".js-spin").forEach((e) => (e.textContent = SPIN[this.spinFrame]));
    }
    _loop(ts) {
      if (!this.playing) return;
      if (!this.last) this.last = ts;
      const dt = ts - this.last;
      this.last = ts;
      this.t += dt;
      if (this.t > TOTAL) this.t = 0; // loop
      this.render();
      this.raf = requestAnimationFrame(this._loop);
    }
    play() {
      if (this.playing) return;
      this.playing = true;
      this.last = 0;
      this.raf = requestAnimationFrame(this._loop);
    }
    pause() {
      this.playing = false;
      if (this.raf) cancelAnimationFrame(this.raf);
    }
    restart() {
      this.t = 0;
      this.render();
    }
  }

  /* ---- wiring ----------------------------------------------------------- */
  function initSim(block) {
    const root = block.querySelector(".sim-body");
    const layout = block.dataset.layout;
    const sim = new Sim(root, layout);
    block._sim = sim;

    const playBtn = block.querySelector(".js-play");
    const restartBtn = block.querySelector(".js-restart");
    if (playBtn)
      playBtn.addEventListener("click", () => {
        if (sim.playing) { sim.pause(); playBtn.textContent = "▶ Play"; }
        else { sim.play(); playBtn.textContent = "⏸ Pause"; }
      });
    if (restartBtn) restartBtn.addEventListener("click", () => sim.restart());

    // autoplay when scrolled into view; pause when out
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((en) => {
          if (en.isIntersecting) {
            if (!sim.playing && !sim._userPaused) { sim.play(); if (playBtn) playBtn.textContent = "⏸ Pause"; }
          } else {
            sim.pause(); if (playBtn) playBtn.textContent = "▶ Play";
          }
        });
      },
      { threshold: 0.35 }
    );
    io.observe(block);
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll(".sim").forEach(initSim);
  });

  // expose for palette re-theme repaint if needed
  window.__AGCRE = { Sim };
})();
