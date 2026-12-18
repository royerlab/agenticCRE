/* ============================================================
   AgenticCRE — ASCII logo rendering
   Grid-based bitmap "figlet" (guaranteed aligned in monospace)
   + several hand-built DNA-motif marks.
   ============================================================ */
(function () {
  // 7-row, 5-col block glyphs ------------------------------------------------
  const F = {
    A: [" ███ ", "█   █", "█   █", "█████", "█   █", "█   █", "█   █"],
    G: [" ████", "█    ", "█    ", "█  ██", "█   █", "█   █", " ████"],
    E: ["█████", "█    ", "█    ", "████ ", "█    ", "█    ", "█████"],
    N: ["█   █", "██  █", "█ █ █", "█  ██", "█   █", "█   █", "█   █"],
    T: ["█████", "  █  ", "  █  ", "  █  ", "  █  ", "  █  ", "  █  "],
    I: ["█████", "  █  ", "  █  ", "  █  ", "  █  ", "  █  ", "█████"],
    C: [" ████", "█    ", "█    ", "█    ", "█    ", "█    ", " ████"],
    R: ["████ ", "█   █", "█   █", "████ ", "█ █  ", "█  █ ", "█   █"],
    " ": ["     ", "     ", "     ", "     ", "     ", "     ", "     "],
  };

  function figlet(word) {
    const rows = ["", "", "", "", "", "", ""];
    for (const ch of word.toUpperCase()) {
      const g = F[ch] || F[" "];
      for (let r = 0; r < 7; r++) rows[r] += g[r] + " ";
    }
    return rows.join("\n");
  }

  // colorize a raw base string into spans -----------------------------------
  function bases(str) {
    return [...str].map((c) => {
      const k = c.toUpperCase();
      if ("ATGC".includes(k)) return `<span class="b${k}">${c}</span>`;
      return c;
    }).join("");
  }

  function set(id, html) {
    const el = document.getElementById(id);
    if (el) el.innerHTML = html;
  }

  document.addEventListener("DOMContentLoaded", () => {
    /* ---- Logo 1: bold figlet wordmark, two-tone --------------------------- */
    set(
      "logo-figlet",
      `<pre class="ascii" style="color:var(--txt)">${figlet("AGENTIC")}</pre>` +
        `<pre class="ascii" style="color:var(--acc);text-shadow:0 0 18px var(--glow)">${figlet("CRE")}</pre>`
    );

    /* ---- Logo 2: figlet + tagline + base rule ----------------------------- */
    set(
      "logo-figlet2",
      `<div style="text-align:center">
        <pre class="ascii" style="color:var(--acc);text-shadow:0 0 22px var(--glow);font-size:13px;line-height:1.0">${figlet("ACRE")}</pre>
        <div class="seq" style="margin-top:12px;font-size:12px">${bases("ATGCATGCATGCATGCATGCATGCATGCATGC")}</div>
        <div class="dim" style="margin-top:8px;font-size:11px;letter-spacing:.34em">CIS-REGULATORY ELEMENT DESIGN</div>
      </div>`
    );

    /* ---- Logo 3: DNA double-helix beside wordmark ------------------------- */
    const helix = [
      "   ╭──╮   ",
      ` ${b("A")}─┤  ├─${b("T")} `,
      "   ╰╮╭╯   ",
      ` ${b("G")}══╳══${b("C")} `,
      "   ╭╯╰╮   ",
      ` ${b("C")}─┤  ├─${b("G")} `,
      "   ╰╮╭╯   ",
      ` ${b("T")}══╳══${b("A")} `,
      "   ╭╯╰╮   ",
    ].join("\n");
    set(
      "logo-helix",
      `<div style="display:flex;align-items:center;gap:26px">
        <pre class="ascii seq" style="font-size:13px;line-height:1.1">${helix}</pre>
        <div style="text-align:left">
          <div style="font-size:30px;font-weight:800;letter-spacing:-.02em;color:var(--txt);line-height:1">agentic<span style="color:var(--acc)">CRE</span></div>
          <div class="dim" style="font-size:11px;letter-spacing:.22em;margin-top:8px">SYNTHETIC ENHANCER DESIGN</div>
        </div>
      </div>`
    );

    /* ---- Logo 4: helix-only motif art (big) ------------------------------- */
    const bigHelix = [
      "        ·°·         ",
      "     ${A}╌╌╌╌╌${T}      ",
      "    ╱         ╲     ",
      "  ${G}╌╌╌╌╌╌╌╌╌╌╌${C}  ",
      "    ╲         ╱     ",
      "     ${C}╌╌╌╌╌${G}      ",
      "        ╳╳╳         ",
      "     ${T}╌╌╌╌╌${A}      ",
      "    ╱         ╲     ",
      "  ${A}╌╌╌╌╌╌╌╌╌╌╌${T}  ",
      "    ╲         ╱     ",
      "     ${G}╌╌╌╌╌${C}      ",
      "        ·°·         ",
    ].map((r) => r.replace(/\$\{([ATGC])\}/g, (_, x) => b(x))).join("\n");
    set(
      "logo-helixart",
      `<pre class="ascii seq" style="font-size:13px;line-height:1.05;text-align:center">${bigHelix}</pre>`
    );

    /* ---- Logo 5: compact one-liner (fast startup) ------------------------- */
    set(
      "logo-compact",
      `<div style="font-size:18px;letter-spacing:.02em">
        <span class="dim">╴╴╴ </span><span class="acc b">⌬</span>
        <span style="color:var(--txt);font-weight:700"> agentic</span><span class="acc b">CRE</span>
        <span class="dim"> v0.1 </span><span class="faint">·</span>
        <span class="dim"> ready </span><span class="ok">●</span><span class="dim"> ╴╴╴</span>
      </div>`
    );

    /* ---- Logo 6: boxed monogram + helix strands --------------------------- */
    const boxed = [
      "    ╔═══════════════════╗    ",
      `  ${b("A")}═╣  a g e n t i c   ╠═${b("T")}  `,
      "    ║   ░▒▓ C R E ▓▒░   ║    ",
      `  ${b("G")}═╣  cis-regulatory  ╠═${b("C")}  `,
      "    ╚═══════════════════╝    ",
    ].join("\n");
    set(
      "logo-boxed",
      `<pre class="ascii seq" style="font-size:13px;line-height:1.25;text-align:center;color:var(--txt)">${boxed}</pre>`
    );

    function b(x) {
      return `<span class="b${x}">${x}</span>`;
    }
  });

  // expose for helix builder above (hoisting-safe)
  function b(x) {
    return `<span class="b${x}">${x}</span>`;
  }
})();
