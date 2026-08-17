# Design: AgenticCRE Terminal UI Redesign

- **Date:** 2026-06-30
- **Branch / worktree:** `ui-redesign` @ `agenticCRE-ui-redesign`
- **Status:** Approved design (brainstorming output) → next step: implementation plan (`writing-plans`)
- **Design source:** Claude Design project `agent-DNA-design`, imported to `docs/design/terminal-ui-handoff/`
- **Approach:** A (shared `theme.py` + minimal-invasion Rich `Live`/`Layout`), phased; the phase split is the PR boundary.

---

## 1. Goal & scope

Restyle the AgenticCRE CLI to a single coherent identity and reorganize the live agent run into a
"mission control" dashboard. **Three things change — banner, color theme, streaming layout — agent
logic, tools, and data flow do NOT change.**

Primary purpose (chosen): **both live HPC runs and paper/demo recordings, shared identity first.**
Build the shared theme + helix banner so *every* surface (stream, demo, legacy, watch) looks coherent;
then layer the dashboard onto the SDK-native `stream` path.

### Non-goals
- No Textual rewrite (documented future upgrade path only).
- No change to agent reasoning, tool selection, risk classification *semantics*, or data flow.
- No fix of stale model-default strings (`claude-opus-4-6` / `claude-sonnet-4-5`) beyond noting them — out of scope unless trivial and requested.
- No `pyfiglet` dependency (decided: baked art only).

---

## 2. Locked decisions

| Axis | Decision | Source |
|---|---|---|
| Logo | **C — DNA helix + wordmark**; one-liner (F) for `--quiet`; figlet (A) as no-fancy-glyph fallback | handoff §0 |
| Palette | **Biohub violet** `#9d7bff` on near-black; DNA base colors (A/T/G/C) + HIGH/MED/LOW risk colors **unchanged** (exact hexes refreshed to handoff values) | handoff §5 |
| Banner deps | **Baked ASCII art only** — drop the `pyfiglet` code path; ship the verified art from `banner_art.txt`. Zero new deps. | this brainstorm |
| Streaming layout | **Dashboard (B)** the build target; default = **auto by width** (≥100 cols → dashboard, <100 → adaptive C); `--layout {dashboard,adaptive,calm}` exposes all three | handoff §0/§9 reconciled |
| Rendering engine | **`rich.live.Live` + `rich.layout.Layout`** — no Textual, no new dep | handoff §2 + codebase map |
| Accent hex | `#9d7bff` default; swap to official Biohub brand purple if/when provided (anchor accents/borders, keep lifted text variant) | handoff §14.1 |
| Implementation | **Approach A, phased**; phase = PR boundary | this brainstorm |

---

## 3. Codebase reality (grounded against `src/agenticcre/cli/`)

The handoff §4 file-map is directionally right but missed one load-bearing fact:

- **Two separate renderers exist:**
  - `cli/stream.py` → **`StreamingUI`** (SDK-native, async, `AgenticCREAgent` via `ClaudeSDKClient`; used by `agenticcre stream` and `design --engine sdk`). `_render()` returns a `Group`; one `Live`; `threading.Lock` guards display state; background poller for ISM viewers.
  - `cli/display.py` → **`AgenticCREDisplay`** (legacy `AgenticCREClient` path via `cli/orchestrator.py`; **also** what `cli/demo_mode.py` drives). `_render_*` helpers already return renderables; `live_context()`; `rich.layout.Layout` is imported but unused.
- **CLI is Typer** (`cli/main.py`): `print_banner()` (L42-54) is the single banner chokepoint, called from 6 commands; module-level `console = Console()` (L39) is the single theming attach point. Subcommands: design, predict, list-celltypes, watch, ism-demo, stream, seeds-demo, review, replay, version, + fetch-data.
- **No `rich.theme.Theme` anywhere.** Color is ad-hoc inline markup in three scattered sources: `RISK_STYLES` (stream.py L44-48), `ICONS`/`STATUS_LABELS` (display.py L165-179), `BASE_COLORS`/`MUTATION_STYLE` (ism_viewer.py L33-41).
- **Reusable ISM primitives already exist** in `cli/ism_viewer.py`: `render_sequence` (colorizer + `▲` caret), `render_specificity_sparkline` (8-level), target/bg bars (inline — needs extraction), `render_round_log` (mutation log), `poll_once` (offset-based CSV tail).
- **Dependencies** (`pyproject.toml`): `rich>=13.0.0` ✅, `typer>=0.9.0` ✅. **`pyfiglet` ❌, `textual` ❌ absent.** No `requirements.txt`.
- **Render pattern is favorable:** live frames return renderables (the seam to swap `Group`→`Layout`); only chrome/prompts/final output use `console.print` with `live.stop()/start()` bracketing — which must be preserved.

### Gotchas to respect
- `threading.Lock` guards all `StreamingUI` display state (background poller + main loop both call `live.update`).
- Interactive prompts (`AskUserQuestion`), REPL, and final result print use `console.print` with `live.stop()/start()` bracketing.
- `AskUserQuestion` is detected on the **tool call** (`block.name == 'AskUserQuestion'`); prose-form questions bypass it.
- `display.py`: `animate_reasoning` is blocking (`time.sleep`) and overwrites `reasoning_steps`; `_render_reasoning` shows only the last step; the `Progress` bar is created but never added to `_render` (orphaned).
- `ism_viewer.py`: trend-arrow color map is duplicated verbatim (L395, L578) — retheme both; `render_round_log` does an O(n) `.index()` per row.
- Stale model defaults: `claude-opus-4-6` (`__init__`/orchestrator), `claude-sonnet-4-5` (stream.py default).

---

## 4. Architecture

### 4.1 New modules

| Module | Phase | Responsibility |
|---|---|---|
| `cli/theme.py` | 1 | Single source of color truth. Exports `C` (hex dict) + `THEME` (`rich.theme.Theme` of `agcre.*` styles, verbatim from `snippets/theme.py`) + `make_console(no_color: bool = None) -> Console` factory that builds a themed `Console` and honors `--no-color` / `NO_COLOR`. |
| `cli/banner.py` | 1 | Baked-art helix + wordmark (logo C), one-liner (F), figlet fallback (A). **No pyfiglet.** Public: `render_banner(console, big=False)`, `render_oneliner(console)`, `print_startup_banner(console, *, quiet=False, big=False, no_fancy=False)`. Baked constants from `banner_art.txt`. |
| `cli/dashboard.py` | 2 | `build_dashboard() -> Layout` (region tree per `snippets/dashboard.py`), `panel(renderable, title, *, accent, ok)` helper, `NARROW_THRESHOLD = 100`, and a shared `bar()` helper (extracted from `ism_viewer`'s inline target/bg bar). Composes existing `ism_viewer` primitives into cells; does NOT re-implement the colorizer/sparkline. **Defines the `RunState` dataclass**; `StreamingUI` owns one instance and populates it from SDK events. |

### 4.2 Phase 1 — shared identity (all renderers)
- Replace each bare `Console()` with `make_console()` (single factory → uniform `--no-color`/`NO_COLOR`).
- Migrate scattered color literals to named `agcre.*` styles (style-string changes only, no control flow):
  - `stream.py`: `RISK_STYLES` → `agcre.risk.{high,med,low}`; per-panel cyan/blue/green/yellow borders → `agcre.border{,.accent,.ok}`.
  - `display.py`: `ICONS`/`STATUS_LABELS` colors, slurm `status_color`, header cyan → named styles.
  - `ism_viewer.py`: `BASE_COLORS` → handoff DNA hexes via `agcre.{A,T,G,C}`; `MUTATION_STYLE` → `agcre.mut`; both duplicated trend-arrow maps → one named set; borders → named.
  - `main.py`: `print_banner()` → `banner.print_startup_banner(...)`; `console` → `make_console()`.
- Wire Typer options `--quiet` / `--big` / `--no-color` (see §4.5).
- **Unchanged:** DNA base + risk-tier *semantics*; only exact hexes refresh to the locked palette.

### 4.3 Phase 2 — dashboard on the `stream` path
- `StreamingUI._render()` returns a **`Layout`** (`build_dashboard()`) instead of a `Group`. `live.update(self._render())` call sites and the `threading.Lock` are unchanged.
- A **`RunState`** dataclass formalizes the display state the panels read: reasoning lines (cap ~12) · tool events · task plan · slurm job · score history (for the gap sparkline) · ism rounds · footer stats. `StreamingUI` already holds most of these; `_process_ui_message` keeps mapping SDK events into `RunState`.
- `--layout` **auto-by-width** inside `_render()`: `console.size.width ≥ NARROW_THRESHOLD` → dashboard `Layout`; `< NARROW_THRESHOLD` → adaptive single-column (the current stacked view + pinned ISM strip); `calm` and any forced mode honored from the flag.
- **ISM panel reuses** `ism_viewer.render_sequence` / `render_specificity_sparkline` / `render_round_log` (extract the inline target/bg bar into one shared helper, e.g. `theme`/`dashboard`-level `bar()`), placed into the `ism` + `scores` cells. `watch` (`run_standalone`) keeps working unchanged.

### 4.4 Dashboard region tree (Variation B)
```
root
├─ status   (size 1)          run status / breadcrumb (banner at t=0, then collapses)
├─ body     (ratio 1)
│  ├─ left  (ratio 2)  → reasoning (ratio 1) + tools (ratio 1)
│  └─ right (ratio 1)  → tasks (ratio 2) + slurm (size 5) + scores (ratio 2)
├─ ism      (size 12)  → seq (ratio 2) + mutlog (ratio 1)   [FULL WIDTH]
└─ footer   (size 1)          ● live/done · turns · tokens · cost · model
```
Panels: `box.ROUNDED`, `title_align="left"`, title `agcre.title`; border `agcre.border` normally; Reasoning + ISM use `agcre.border.accent`; Scores uses `agcre.border.ok` when gap > 0.

### 4.5 CLI flags (`main.py`)
| Flag | Effect | Wiring |
|---|---|---|
| `--layout {dashboard,adaptive,calm}` | force streaming layout (default: auto by width) | global callback option → `ctx.obj` → `StreamingUI` |
| `--quiet` | one-line banner (F); must suppress **all 6** `print_banner()` call sites | global callback option → `ctx.obj` |
| `--big` | full `agenticCRE` wordmark banner | global callback option → `ctx.obj` |
| `--no-color` | disable color (also honor `NO_COLOR` env) | toggles `make_console(no_color=True)` |

### 4.6 Data flow (SDK event → `RunState` → panel)
```
thinking delta        → reasoning (cap ~12 lines)        → Reasoning
tool_use (start)      → tool_events[running] + task run  → Tool calls + Task plan
tool_result (end)     → flip done + summary + duration   → Tool calls
decima_optimize→SLURM → job id/partition/status          → Compute
optimization_history  → sequence/log/bars/gap sparkline  → ISM + Scores   (existing poll_once)
ResultMessage / final → result panel + footer "done"     → ISM + Footer
usage / cost          → turns·tokens·cost·model          → Footer
```
Risk classification stays in `ToolEvent` via `TOOL_RISK_CLASSIFICATION`; only colors come from the theme.

---

## 5. Error handling, lifecycle, responsive degradation
- `NO_COLOR` / `--no-color` → glyph-only differentiation + bracket labels (`[HIGH]`, `✓ ▲ ⚠`); nothing load-bearing depends on color alone.
- `< 100` cols → adaptive single-column (never a broken Layout).
- Non-UTF / no-fancy-glyph terminal → figlet fallback banner (A) + ASCII-safe glyphs.
- Ctrl-C → leave the last frame on screen + print where partial results were saved (preserve existing behavior).
- Preserve `live.stop()/start()` bracketing around `AskUserQuestion`, the REPL, and the final result print; those `console.print` sections adopt the theme too.

---

## 6. Testing (all `TEST_MODE=fast`, no GPU/API key)
Rich output is testable via `Console(record=True)` → `export_text()` / capture.
- **Unit — theme:** every `agcre.*` style name resolves; `make_console` honors `no_color` arg + `NO_COLOR` env (no ANSI when disabled).
- **Unit — banner:** `render_banner` (big/default) + `render_oneliner` + fallback render without error; baked-art line-width consistency (helix block, wordmark blocks each uniform width).
- **Unit — dashboard:** `build_dashboard()` returns a `Layout` exposing the named regions (`status`/`reasoning`/`tools`/`tasks`/`slurm`/`scores`/`seq`/`mutlog`/`footer`); colorizer marks mutated vs current positions; sparkline length == input length; bar fill clamps to `[0, width]`; risk-pill mapping HIGH/MED/LOW.
- **Width matrix:** render a canned `RunState` at `Console(width=80/100/140)` → no exception + correct layout branch (dashboard vs adaptive); `NO_COLOR` path emits no ANSI.
- **Demo smoke:** drive the dashboard from `demo_mode` canned data (non-GPU) — also the recording path.
- **Regression:** existing `cli` unit tests stay green.

---

## 7. PR boundary (phased)
- **PR 1 — Phase 1 (shared identity):** `theme.py` + `banner.py` + retheme `stream.py`/`display.py`/`ism_viewer.py`/`main.py` + `--quiet`/`--big`/`--no-color` + unit tests. Independently shippable; no layout change.
- **PR 2 — Phase 2 (dashboard):** `dashboard.py` + `StreamingUI._render()`→`Layout` + `--layout` auto-by-width + ISM-panel composition + adaptive fallback + `demo_mode` drives the dashboard + width-matrix tests.

---

## 8. Open items (resolved during implementation; not design blockers)
1. **SLURM submit→start queue time** — show queue vs run time separately if the path exposes it; otherwise show combined elapsed and note the gap. (`display.set_slurm_status` carries a status string + `elapsed_seconds`.)
2. **Official Biohub brand hex** — default `#9d7bff`; re-anchor accents/borders if provided.
3. **Stale model defaults** — note only; out of scope.

---

## 9. References
- Handoff bundle: `docs/design/terminal-ui-handoff/` (`README.md`, `snippets/{theme,banner,dashboard,render_helpers}.py`, `reference/{tui.css,stream.js,logos.js,*.html}`, `screenshots/dash_clean.png`).
- Codebase map: this session's `map-cli-for-ui-redesign` workflow (6 modules + deps).
- Project memory: `[[ui-redesign-terminal]]`, `[[cli_engine_split]]`.
