# Handoff: AgenticCRE Terminal Identity + Dashboard Streaming UI

> Implementation brief for Claude Code. Self-contained: a developer who wasn't in the
> design conversation should be able to build this from this document alone.

---

## Status: built. This is the record, not a task list.

The brief below is written in the future tense, as an instruction to an implementer. The
work is done. Read it as the reason the terminal UI looks the way it does.

The code that implements it is on `main`:

| Part of the brief | File on `main` |
|---|---|
| Design tokens (§5, §11) | `src/agenticcre/cli/theme.py` |
| Banner and wordmark (§0) | `src/agenticcre/cli/banner.py` |
| Dashboard layout (§6) and panel mapping (§7) | `src/agenticcre/cli/dashboard.py` |
| Streaming wiring (§7, §8) | `src/agenticcre/cli/stream.py` |
| CLI flags (§10) | `src/agenticcre/cli/main.py` |

Pull request #214 merged the theme and the banner on 2026-07-01. The dashboard module
arrived in commit `f48a9189`. `agenticcre replay` (pull request #136) renders a recorded
session into this same dashboard, so the layout below is what a reader of the project sees
first.

The four open questions in §14 were settled as follows.

1. **Brand hex.** The derived accent `#9d7bff` stayed. It is at `theme.py:27`.
2. **pyfiglet.** Not added. The banner uses the baked block art in `snippets/banner_art.txt`.
3. **Full-screen mode.** The UI stayed on `rich.live.Live`. Textual is not a dependency.
4. **Queue-time telemetry.** Not wired. The SLURM panel shows no submit-to-start time.

The `calm` layout is a branch of its own. It shows one tool row without the detail column
and keeps only the last component. See `stream.py:807` and
`tests/unit/test_stream_presentation.py:49`, which covers it at widths 42, 80 and 120.

Demo playback reaches the dashboard for the data the package ships.
`DemoRunner._replay_trajectory` calls `play_recording` in `cli/playback.py`, which builds
its frames from `dashboard.panel`, `dashboard.bar` and `dashboard.sparkline`.

One gap remains. `DemoRunner.run` branches on `self.data.tool_calls`. A session directory
that carries `tool_calls.jsonl` takes the `AgenticCREDisplay` path instead, which never
reaches the dashboard. Issue #739 tracks it.

---

## 0. Decisions locked (what to build)

| Axis | Choice | Notes |
|---|---|---|
| **ASCII logo** | **C — Helix + wordmark** | DNA double-helix motif beside the `agenticCRE` wordmark. One-liner (F) for quiet mode; plain figlet (A) as the no-fancy-glyph fallback. |
| **Palette** | **Biohub violet (periwinkle)** | Primary accent `#9d7bff` on near-black. DNA base colors unchanged. |
| **Streaming layout** | **B — Dashboard ("mission control")** | Reasoning, tool stream, task plan, SLURM, scores, and the live ISM optimizer all visible at once. |

---

## 1. Overview

AgenticCRE is a Claude-powered CLI agent that designs synthetic cis-regulatory elements
(enhancers/promoters). It already has a Rich terminal UI (banner, chain-of-thought panel,
tool-call stream with risk tiers, SLURM job panel, and a live ISM optimization viewer).

This handoff restyles that UI to a single coherent identity and reorganizes the live run
into a **dashboard** so a scientist watching a long GPU optimization can see everything at
a glance. Three things change: **(1)** the startup banner, **(2)** the color theme, **(3)**
the streaming layout. The underlying agent logic, tools, and data flow do **not** change.

**Canonical scenario used throughout the mock:** `"Design an MHB-specific synthetic enhancer
at 16hpf"` (zebrafish / Decima). All numbers in the mock are illustrative.

---

## 2. About the design files in this bundle

The files under `reference/` are an **HTML/CSS/JS prototype** — a design reference showing the
intended look, color, and behavior. **Do not ship the HTML.** The target is the existing
**Python + [Rich](https://rich.readthedocs.io/) terminal app** in `src/agenticcre/cli/`.

Your job: **recreate the prototype's look & behavior in the Rich TUI**, using Rich's
primitives (`Console`, `Theme`, `Layout`, `Live`, `Panel`, `Table`, `Text`). The
`snippets/` folder contains ready-to-paste, Rich-correct Python for the theme, banner,
dashboard layout, and render helpers — start from those.

> If you decide a full-screen app is warranted, [Textual](https://textual.textualize.io/)
> (same authors as Rich) is the natural upgrade path and the dashboard layout maps onto it
> 1:1. For now the spec targets `rich.live.Live`, which is the smaller change.

---

## 3. Fidelity

- **Hi-fi (copy exactly):** all **colors** (hex below), the **DNA base scheme**, the **risk-tier
  colors**, the **banner ASCII art**, the **sequence/score/sparkline rendering**.
- **Spec, not pixels (translate):** the **dashboard layout**. Terminals reflow; reproduce the
  *structure, proportions, and grouping*, not exact character coordinates. Use the Rich
  `Layout` tree in §6 and `snippets/dashboard.py`.

---

## 4. The existing codebase — file map

> Read each file before editing. Paths are under `src/agenticcre/cli/`. (These are the modules
> present in the repo; confirm exact function names in-place — they may have evolved.)

| File | What it does | What changes here |
|---|---|---|
| `main.py` | CLI entry / command dispatch (`stream`, `watch`, `design`, `ism-demo`, …), arg parsing, startup. | Add `--layout`, `--quiet`, `--big`, `--no-color`; print new banner; select dashboard renderer. |
| `__main__.py` | `python -m agenticcre.cli` shim. | none expected. |
| `stream.py` | **Streaming bridge** — consumes Claude Agent SDK messages (thinking / tool_use / tool_result / text) and pushes them to the display. | This is the heart of the change: feed the **dashboard** instead of sequential prints. Map SDK events → panel updates (§7). |
| `display.py` | Rich rendering helpers — header, task list + status icons, current-op spinner, SLURM panel, chain-of-thought panel, interactive questions. | Re-theme to the violet `Theme`; refactor panels to be **renderables** the dashboard can place (return a `Panel`, don't `console.print` directly). |
| `ism_viewer.py` | Live ISM viewer for `watch` — polls the optimization CSV, renders colored 200 bp sequence, mutation highlight (`▲ T→G`), specificity sparkline, target-vs-background bars, scrolling mutation log. | Reuse its colorizer + sparkline (or replace with `snippets/render_helpers.py`); embed its output as the dashboard's full-width **ISM panel**. |
| `demo_mode.py`, `demo_data.py` | Canned run for demos/recording (no live agent / GPU). | Update to drive the new dashboard so talks/videos look right. Great for verifying the layout without a cluster. |

**New files to add:**
- `theme.py` ← `snippets/theme.py` (colors + Rich `Theme`)
- `banner.py` ← `snippets/banner.py` (logo C / one-liner / fallback)
- optionally `dashboard.py` ← `snippets/dashboard.py` (Layout builder + panel helper)

---

## 5. Design tokens

### 5.1 Palette — Biohub violet (periwinkle)

| Token | Hex | Role |
|---|---|---|
| `bg0` | `#0c0a12` | deepest background (full-screen only) |
| `bg1` | `#14111f` | terminal body bg |
| `bg2` | `#1b1730` | panel bg |
| `bg3` | `#241d40` | raised bg |
| `line` | `#342a52` | inert border |
| `line2` | `#46396e` | active/hover border |
| **`acc`** | **`#9d7bff`** | **PRIMARY** — titles, focus, spinners, banner |
| `acc_d` | `#6d4bd6` | deep violet — panel borders |
| `acc2` | `#c89bff` | light violet — values, highlights |
| `mag` | `#d77bff` | magenta pop (use sparingly) |
| `txt` | `#e8e3f5` | primary text |
| `dim` | `#8c83a8` | labels / secondary |
| `faint` | `#5b5470` | disabled / tertiary |
| `ok` | `#5bd6a0` | success · **LOW** risk · target signal |
| `warn` | `#f2b441` | warning · **MED** risk · queued |
| `bad` | `#ff6076` | error · **HIGH** risk · background signal |
| `info` | `#6fb6ff` | info · running |

> **Why `#9d7bff` and not the raw biohub.ai purple?** The brand purple is too dark to read as
> foreground text on a near-black terminal. `#9d7bff` is that hue lifted for legible contrast.
> If you have the official brand hex, keep it for accents/borders but keep a lifted variant for text.

### 5.2 DNA bases — **DO NOT CHANGE** (constant across every palette)

| Base | Hex | |
|---|---|---|
| **A** | `#ef5a60` | red |
| **T** | `#57c873` | green |
| **G** | `#e6a94b` | amber |
| **C** | `#5b8def` | blue |

- Just-mutated position: text `#0c0a12` **on** `#9d7bff` (violet highlight block).
- Untouched positions during optimization: dim to `faint` `#5b5470`.

### 5.3 Risk tiers (tool calls) — preserve existing semantics
`HIGH → bad #ff6076` · `MED → warn #f2b441` · `LOW → ok #5bd6a0`.
(Same mapping the current `stream.py` uses; only the exact hexes are refreshed.)

### 5.4 Type & glyphs
- Monospace (the terminal's font). Banner wordmark via **`pyfiglet`** (recommended) or the
  baked block art in `snippets/banner.py`.
- Spinner frames: braille `⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏`. Live indicator: `⠿`. Status icons: `✓ ✗ ○ ▲ ●`.
- **Emoji:** keep tasteful only — `🧬` in the long banner subtitle is fine; SLURM states may use
  `📤 🔄 ✓`. Everything load-bearing must also read without color/emoji (NO_COLOR).

### 5.5 Color downsampling & NO_COLOR
Use 24-bit hex; Rich auto-downsamples to 256/16. Honor `NO_COLOR` and a `--no-color` flag
(fall back to glyph-only differentiation: `✓ ▲ ⚠`, bracket labels `[HIGH]`).

---

## 6. Dashboard layout (Variation B)

Target width **≥ 100 cols** for the full dashboard; below that, degrade to the single-column
adaptive log (see §9). Build with `rich.layout.Layout` + `rich.live.Live`. Full tree and a
working skeleton: `snippets/dashboard.py`.

```
┌ status bar ───────────────────────────────────────────────────────────────┐  size 1
├ BODY ──────────────────────────────────────────────┬──────────────────────┤
│ LEFT  (ratio 2)                                     │ RIGHT (ratio 1)       │
│ ┌ Reasoning ─────────────────────────────────────┐ │ ┌ Task plan ────────┐ │
│ │ italic dim, streamed extended thinking          │ │ │ ✓ resolve MHB     │ │  ratio 2
│ │                                                 │ │ │ ⠿ optimize 200bp  │ │
│ └─────────────────────────────────────────────────┘ │ └───────────────────┘ │
│ ┌ Tool calls ────────────────────────────────────┐ │ ┌ Compute (SLURM) ──┐ │  size 5
│ │ ✓ decima_list_celltypes   LOW   0.4s            │ │ │ 🔄 job 25381638   │ │
│ │ ⠿ decima_optimize         HIGH  ···             │ │ │ gpu:1 · running   │ │
│ └─────────────────────────────────────────────────┘ │ └───────────────────┘ │
│                                                     │ ┌ Scores ───────────┐ │  ratio 2
│                                                     │ │ Target  ████░ .88 │ │
│                                                     │ │ Bg      ██░░░ .19 │ │
│                                                     │ │ gap +0.69 ▁▃▅▇█   │ │
│                                                     │ └───────────────────┘ │
├ ISM optimization (FULL WIDTH) ─────────────────────┴──────────────────────┤  size 12
│ ┌ sequence (ratio 2) ──────────────────┐ ┌ Mutation log (ratio 1) ───────┐ │
│ │ ATGC… colored, ▲ mutated pos          │ │ R34 pos 12 A→G  +0.012        │ │
│ │ 1–60 of 200 bp                        │ │ R35 pos 47 C→T  +0.004        │ │
│ └───────────────────────────────────────┘ └────────────────────────────────┘ │
├ footer ────────────────────────────────────────────────────────────────────┤  size 1
│ ● live · turns 9 · 42k tok · $0.31 · claude-opus-4-6                         │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Panel-by-panel spec

All panels: `box.ROUNDED`, `title_align="left"`, title in `agcre.title` (`bold #9d7bff`),
`padding=(0,1)`. Border `agcre.border` (`#46396e`) normally; the two "live focus" panels
(**Reasoning** and **ISM**) use `agcre.border.accent` (`#6d4bd6`); **Scores** uses
`agcre.border.ok` when a positive gap exists.

1. **Status bar** (size 1, no border): `⠿ live · designing MHB enhancer @ 16hpf` in
   `agcre.foot.live`. At `t=0` (before the run) this row is where the **banner** prints; once
   streaming starts it collapses to this one-line status.
2. **Reasoning** (left, ratio 1): streamed extended thinking, `italic #8c83a8`. Soft-wrap;
   keep last N lines so it never pushes the layout.
3. **Tool calls** (left, ratio 1): one row per tool — `icon name  RISK  duration`, with a dim
   detail sub-line (args while running, result when done). Icons: done `✓` ok, running `⠿`
   accent, pending `·` faint. Risk pill colored per §5.3. HIGH-risk tools (e.g.
   `decima_optimize`) must always be visible. See `render_helpers.tool_row`.
4. **Task plan** (right, ratio 2): checklist — `✓` done (dim label), `⠿` running (bright
   label), `○` pending (faint). This is the agent's plan/todo list.
5. **Compute / SLURM** (right, size 5): job id, partition/resources (`gpu:1 · 32G`), and
   **status with queue vs run time shown separately** — `queued 0m12s` then `running 3m40s`.
   State glyphs `📤 submitted · 🔄 running · ✓ completed`, colored warn/info/ok.
6. **Scores** (right, ratio 2): target & background bars (22 wide) + numeric values, the
   **specificity gap** in `agcre.accent2`, and a **gap sparkline** of the trajectory. See
   `render_helpers.scores_block`.
7. **ISM optimization** (full width, size 12): split row.
   - **left (ratio 2):** the evolving sequence, colored bases, `▲` highlight on the
     just-mutated position, caption `▲ pos 47 C→T · 1–60 of 200 bp`.
   - **right (ratio 1):** scrolling mutation log, newest at bottom: `R{n} pos {i} {old}→{new}
     {Δgap}` with Δ colored ok/bad.
8. **Footer** (size 1, no border): `● live`/`● done` + `turns · tokens · cost · model`.

---

## 7. Data → panel mapping (wire this in `stream.py`)

The stream bridge consumes Claude Agent SDK messages. Map them to panel `.update()` calls and
let `Live(refresh_per_second=8)` repaint. Keep a single `RunState` dataclass the panels read.

| SDK / source event | Updates panel | How |
|---|---|---|
| `thinking` / reasoning delta | **Reasoning** | append text; cap to last ~12 lines. |
| `tool_use` (start) | **Tool calls** + **Task plan** | add row `state=running`, risk by tool name; mark matching task running. |
| `tool_result` (end) | **Tool calls** | flip row to `done`, show result summary + duration. |
| `decima_optimize` launches SLURM | **Compute** | parse job id/partition; poll `squeue`/state; show queue vs run time. |
| optimizer writes `optimization_history.csv` | **ISM** + **Scores** | poll the CSV (as `ism_viewer.py` does today); update sequence, mutation log, bars, gap sparkline. |
| assistant final message | **ISM** (collapses to a result panel) + **footer `done`** | show final 200 bp + specificity/target/bg/naturalness + save paths + "how to use" next steps. |
| usage / cost deltas | **Footer** | turns, tokens, cost, model id. |

**Risk classification** lives where it is today in `stream.py` — keep that mapping; only the
colors come from the new theme.

---

## 8. Behavior & lifecycle

1. **Startup:** print banner (logo C). `--quiet` → one-liner (F). `--big` → full wordmark.
   Non-UTF/!color terminal → figlet-only fallback (A) + bracket labels.
2. **Run start:** banner row collapses to the status bar; dashboard mounts in `Live`.
3. **Phases** (drive the status bar text + which panel reads "live"):
   `reasoning → gathering evidence (tools) → optimizing (ISM) → QC → done`.
4. **Optimizing:** ISM panel is the focal point — accent border, live sequence + sparkline.
5. **Done:** ISM panel collapses to a **result** panel (ok border): final sequence, metrics,
   `saved → results/…/sequence.txt`, `methods → summary.md`, and next-step guidance. Footer
   flips to `● done`. Stop `Live`.
6. **Interrupt (Ctrl-C):** leave the last frame on screen; print where partial results were saved.

Refresh ~8/s. Don't thrash on every token — coalesce reasoning deltas.

---

## 9. Responsive degradation

- **≥ 100 cols:** full dashboard (§6).
- **< 100 cols:** collapse to a **single-column adaptive log** — scrolling transcript
  (reasoning + tool ticks) with a **pinned ISM strip** docked at the bottom while
  `decima_optimize` runs, collapsing to a one-line summary on convergence. (This is
  "Variation C" from the prototype; it's the graceful fallback, not a separate feature.)
- Expose `--layout dashboard|adaptive|calm` so users/recordings can force one.
- `watch` (standalone ISM viewer) keeps working as-is.

---

## 10. CLI flags to add (in `main.py`)

| Flag | Effect |
|---|---|
| `--layout {dashboard,adaptive,calm}` | force a streaming layout (default: auto by width, dashboard if wide). |
| `--quiet` | one-line banner; minimal chrome. |
| `--big` | full `agenticCRE` wordmark banner. |
| `--no-color` | disable color (also honor `NO_COLOR` env). |

---

## 11. Design tokens quick-reference (for code)

Everything is encoded in `snippets/theme.py` as `C` (hex dict) and `THEME` (Rich `Theme`).
Style names you'll use most: `agcre.accent`, `agcre.title`, `agcre.dim`, `agcre.reason`,
`agcre.risk.{high,med,low}`, `agcre.{A,T,G,C}`, `agcre.mut`, `agcre.bar.{target,bg,empty}`,
`agcre.spark`, `agcre.border{,.accent,.ok}`.

---

## 12. Files in this bundle

```
design_handoff_terminal_ui/
├─ README.md                      ← this document
├─ reference/
│  ├─ AgenticCRE Terminal Design.html   ← the interactive prototype (open in a browser)
│  ├─ tui.css                            ← all colors/palettes as CSS vars (source of truth for hex)
│  └─ stream.js, logos.js                ← prototype behavior + ASCII art generators
└─ snippets/                      ← paste-ready, Rich-correct Python
   ├─ theme.py                    ← colors + Rich Theme
   ├─ banner.py                   ← logo C, one-liner (F), fallback (A); run it to preview
   ├─ dashboard.py                ← Layout tree + Live skeleton
   ├─ render_helpers.py           ← sequence colorizer, bars, sparkline, risk pills, tool rows
   └─ banner_art.txt              ← verified ASCII art (helix + wordmarks)
```

Open the HTML in a browser to see the live animated dashboard and switch palettes. The
prototype palette switcher includes the violet, but **violet is the locked choice** — ignore
the others.

---

## 13. Implementation checklist

- [ ] Add `theme.py`; build all `Console`s with `Console(theme=THEME)`.
- [ ] Add `banner.py`; wire startup banner + `--quiet`/`--big`/fallback in `main.py`.
- [ ] Re-theme `display.py` panels; make each a returnable `Panel`/renderable (no direct prints).
- [ ] Add `dashboard.py` Layout; mount under `rich.live.Live` in the streaming path.
- [ ] In `stream.py`, build a `RunState` and map SDK events → panel updates (§7).
- [ ] Embed the ISM viewer's sequence/sparkline as the full-width ISM panel; keep `watch` working.
- [ ] Add `--layout` + adaptive (<100 col) fallback (§9).
- [ ] Update `demo_mode.py`/`demo_data.py` to drive the dashboard (for talks/recording).
- [ ] Verify on 80, 100, 140-col terminals; verify `NO_COLOR` and a non-UTF locale.

---

## 14. Open questions for the team

1. **Exact Biohub brand hex** — if available, we'll anchor accent/border to it and keep a lifted
   text variant. Current accent is a derived `#9d7bff`.
2. **pyfiglet dependency** — OK to add for the wordmark, or prefer the baked block art?
3. **Full-screen mode** — stay in `rich.live.Live` (scrollback preserved) or move to Textual
   (true full-screen app, mouse, scrollback panes)? Spec targets `Live` for now.
4. **Queue-time telemetry** — does the SLURM path already expose submit→start time, or do we
   poll `squeue` for it?
