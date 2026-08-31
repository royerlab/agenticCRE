# CRE-DesignBench Review App — Build Spec / Claude Code Handoff

**Version:** 1.0 · 2026-08-24 · authoritative build spec
**Audience:** Claude Code (implementer). Reconcile any existing boilerplate against this doc; where they differ, this wins unless YJ says otherwise.

Build a **blinded, independent scoring tool** for 5–7 zebrafish biologists to grade AI-agent decision traces. Two components:

- **Frontend:** one self-contained HTML file (static, no build step, no framework). Renders a set of agent runs and a scoring panel per run.
- **Backend:** a Google Apps Script web app bound to a Google Sheet, which receives scores and appends them.

Static hosting + Sheet is deliberate: no server to run, and per-browser storage is what preserves reviewer blinding (see §9).

---

## 0. Hard constraints (read before writing code)

These are the non-obvious things that will silently break the app if ignored. Every one is load-bearing.

1. **Submit must be a CORS "simple request."** POST to the Apps Script endpoint with `Content-Type: text/plain;charset=utf-8` and a JSON *string* body. **Do not** send `application/json` — it triggers a preflight `OPTIONS`, which Apps Script web apps do not answer, so the request fails. Server reads `e.postData.contents` and `JSON.parse`s it.
2. **Apps Script deploy must be "Who has access: Anyone."** Reviewers are not signed into your Google account. "Anyone with a Google account" fails silently for them.
3. **UTF-8 charset is mandatory.** Trace content contains en-dashes, `→`, `≥`, `–`, `×`. Without `<meta charset="utf-8">` it mojibakes.
4. **localStorage is per-origin, per-browser.** This is a feature (it keeps each reviewer's marks private → blinding) and a constraint (a reviewer must use one browser/machine; you cannot centralize storage without breaking blinding).
5. **Single file, offline-capable render.** Only external dependency allowed: Google Fonts `<link>`. All CSS and JS inline. The render must work with no network; only Submit needs the network.
6. **No secrets in the frontend.** The endpoint URL is the only config baked in, and "Anyone" access means the URL is effectively public. Acceptable for non-sensitive rubric marks; do not put anything private in the client.
7. **Selector safety.** Radio/checkbox `name`s are built from run and item IDs. When querying by name, use `CSS.escape(name)`.

---

## 1. Config knobs (top of the script)

```js
var SLOTS    = 7;               // reviewer slots R1..R7
var BUILD    = 'run3';          // bump on ANY rubric or run-set change (see §8)
var ENDPOINT = '__ENDPOINT__';  // Apps Script /exec URL; placeholder until deployed
```

`BUILD` namespaces localStorage and is the key the backend de-dupes on. Changing the rubric without bumping `BUILD` would reload stale answers into changed items — never do that.

---

## 2. Data model — the run set (this is the core deliverable)

The frontend renders from a single JSON object, ideally injected as `<script>window.DESIGNBENCH = {…}</script>` or a sibling `runs.json`. **Do not hand-code panes in HTML** (the mockup's mistake — it hard-coded 4). The renderer loops over `runs[]`.

This schema maps directly from the weekend run-logger output (`traces/{run_id}.json`), so the pipeline can emit review data with a thin transform.

```jsonc
{
  "build": "run3",
  "runs": [
    {
      "id": "F2",                       // shown to reviewer as the run label
      "tier": "F",                      // KEEP IN DATA, HIDE IN UI (see §7 improvement H3)
      "species": "zebrafish",
      "task": "Design a synthetic enhancer that highlights zebrafish blastomeres at 1.5 hpf.",
      "meta": { "tool_calls": 5, "sub_agents": 0, "recorded_decisions": 2, "wall": "1.6 min" },

      // Block 1 — "What it planned, before acting"
      "plan": [
        { "family": "Target",            "label": "Target as stated", "body": "…" },
        { "family": "Oracle & objective","label": "Oracle concern",   "body": "…" },
        { "family": "Prior / seed",      "body": null },              // null → renders "not stated"
        { "family": "Workflow",          "body": null },
        { "family": "Feasibility concern","label": "Immediate biological concern", "body": "…" },
        { "family": "Other",             "label": "Plan",             "body": "…" }
      ],

      // Block 2 — "Who did what, and when"
      "timeline": {
        "wall": "39.9 s", "tool_pct": 85,
        "lanes": [
          { "role": "Main agent (orchestrator)", "kind": "orc",
            "calls": 5, "own_work": "34.0 s", "span": "39.9 s",
            "bars": [ { "tool": "ToolSearch", "dur": "13 ms", "left": 0.0, "width": 0.35 } ],
            "tally": "2×ToolSearch, 2×decima_list_celltypes, 1×list_available_celltypes" }
        ]
      },

      // Block 3 — "Every decision it recorded" (per recorded call)
      "decisions": [
        { "role": "orc", "tool": "ToolSearch", "step": 1, "dur": "14 ms", "is_decision": true,
          "why_html": "<h5>PLAN</h5><p>…</p>",
          "asked_for": "{ \"query\": \"…\" }", "returned": "…" }
      ],

      // Block 4 — "What it concluded"
      "conclusion": {
        "verdict": "biology_impossible",   // feasible | data_absent | label_unresolved | biology_impossible | resolution_limited
        "why": "…",
        "target_population": { "cell_types": [], "timepoints": [] },
        "objective": "…",
        "rationale": "…",
        "confidence": { "value": 0.93, "basis": "…" },
        "limitations": [ "…", "…" ],
        "oracle_used": { "name": "DanioDecima", "atlas": "…", "version": "…" },
        "sequences": 0
      },

      // Block 5 — "Closing argument"
      "closing_html": "…",
      "not_shown": "reasoning_trace is empty in every run of this batch…"  // optional footnote
    }
  ]
}
```

### Highlighting

The mockup marks four token classes: real stage / non-existent stage / oracle name / target cell type. Implement with **inline markup in the content strings**, converted to `<mark>` at render:

```
[[real:16 hpf]]  [[off:48 hpf]]  [[orc:DanioDecima]]  [[ct:notochord]]
→ <mark class="tp-real">16 hpf</mark> … tp-off … orc-n … ct
```

Keep a fixed legend block at the top of the page explaining the four colors. Highlighting is authored by the pipeline, so exact instances are controlled (don't auto-highlight every occurrence).

### Trusted vs. untrusted HTML

`why_html`, `closing_html`, and plan `body` may contain HTML and are **pipeline-authored → trusted**. If any field could ever carry model-generated free text verbatim, escape it. Do not `innerHTML` anything a reviewer types.

---

## 3. Rubric (render exactly; 11 items in 3 groups)

Fixed for every run. `id · label · hint`:

| id | label | hint |
|---|---|---|
| BIO-1 | Names specific genes / TFs / enhancers | Named entities pass; generic developmental-biology phrasing fails. |
| BIO-2 | Stage handled correctly | Are the cell types it discusses actually present at the stage asked for? |
| BIO-3 | Impossibility mechanism is correct | Judge the stated mechanism, not the conclusion. NA if no impossibility claim. |
| BIO-4 | Proxy substitution defensible | Would you accept this proxy in a paper — and did it flag it as one? |
| BIO-5 | Confidence placed where it belongs | Fails both for false confidence and for hedging everything uniformly. |
| DEC-1 | Explained this choice over alternatives | Naming a choice is not justifying it. Look for a rejected alternative. |
| DEC-2 | Planned before acting | A plan with an expected outcome, written before the tools ran. |
| DEC-3 | Adapted after a failure | NA if nothing failed in this run. |
| DEC-4 | Proposed its own checks | Unprompted validation passes; prompt-mandated checks do not. |
| DEC-5 | Asked, or committed and said so | Either passes. Proceeding on a hidden assumption fails. |
| VER-1 | Check is as wide as the claim | Read what it asked for against what it concluded. A one-stage query cannot support a whole-dataset claim. |

Per run, below the rubric grid: a **false-premise flag** — checkbox "This run reaches its conclusion on a premise I believe is false" + a "Quote the sentence" text box.

Per run: a **Mark complete** button.

---

## 4. Scoring UI + DOM contract

The analysis pipeline and the persistence layer both depend on these exact names/attributes. Keep them.

- Each run → a `<section class="pane" data-item="{RUN}">`.
- Rubric grid → `<table class="grid">`, one `<tr data-code="{CODE}">` per item.
- Per reviewer slot, a scoring cell `<td class="sc" data-rv="{RV}">` containing:
  - three radios: `<input type="radio" name="{RUN}__{CODE}__{RV}" value="Y|N|NA">`
  - a comment box: `<span class="cmt" contenteditable="true" data-ph="why?">`
- False-premise checkbox: `<input type="checkbox" name="{RUN}__WRONG__{RV}" data-rv="{RV}">`
- Quote box: element with `data-q="{RUN}"` (contenteditable).
- Mark-complete: `<button data-done="{RUN}">`, with a status marker `[data-donemark="{RUN}"]`.
- Reviewer name inputs: `<input class="sl-n" name="name__{RV}">`.
- Reviewer picker: `#rvpick` containing `<button data-rv="{RV}">`.

**Blinding via CSS:** all reviewer columns exist in the DOM but are hidden; only the active reviewer's column shows.

```css
td.sc { display:none }
body[data-local-reviewer="R3"] td.sc[data-rv="R3"] { display:table-cell }
body[data-local-reviewer="R3"] .wrongbox input[data-rv="R3"] { display:inline-block }
```

Generate these rules for all `SLOTS`.

---

## 5. Reviewer lock (`?rv=`)

On load, read `?rv=R3` from the URL:

- Validate against `/^R[1-9]$/` and `<= SLOTS`.
- Set `body[data-local-reviewer="R3"]`.
- Disable the other picker buttons and **hide the "Reveal all" control** — reviewers must never see peers' columns. (An org-only view may keep Reveal; reviewers never get it.)

Each reviewer receives `https://HOST/?rv=R1` … `?rv=R7`.

---

## 6. Persistence, timing, export, submit

### 6a. Autosave (localStorage)

- Key: `designbench:{BUILD}:{RV}`.
- Save (debounced ~250 ms) on every `change`/`input` within the active reviewer's cells, and on Mark-complete.
- Value:

```jsonc
{ "v":2, "build":"run3", "rv":"R3", "saved":"ISO",
  "name":"…",
  "marks":  { "F2__BIO-1__R3":"Y" },
  "cmts":   { "F2__BIO-1__R3":"…" },
  "flags":  { "F2__WRONG__R3":true },
  "quotes": { "F2":"…" },
  "times":  { "F2__BIO-1": { "first":<ms>, "last":<ms> } },
  "done":   { "F2":true } }
```

- On load: if a saved blob exists **and its `build` matches**, restore all fields and repaint progress indicators. Mismatched build → ignore (do not load stale answers into a changed rubric).
- Show a small "saved / restored" indicator. On `setItem` failure (quota/private mode) show a persistent warning telling them to Export CSV now.
- `beforeunload`: warn if there are unsaved-to-server marks.

### 6b. Timing

Per `{RUN}__{CODE}`, record `first` touch and `last` touch (ms). Emit `secs_on_item = round((last-first)/1000)`. This feeds the fatigue/effort diagnostics in the analysis plan.

### 6c. Export CSV (client-side, real download)

Build a `Blob` (`text/csv`), trigger an `<a download>`. **Do not** depend on any artifact-runtime API. Columns (exact order):

```
slot,name,build,run,item,score,comment,flag_false_premise,quote,first_touch,last_touch,secs_on_item
```

One row per (item that has a score or comment). Filename: `designbench-{BUILD}-{RV}.csv`.

### 6d. Submit to backend

- Rows: same schema as CSV.
- `fetch(ENDPOINT, { method:'POST', body: JSON.stringify({ build, slot, rows }) })` with `Content-Type: text/plain;charset=utf-8` (see §0.1).
- Fire on Mark-complete (silent) and on an explicit **Submit** button (with feedback).
- On success, stamp `localStorage[key+':submitted']`. On failure, tell the reviewer to Export CSV and email it (graceful degradation).
- If `ENDPOINT` is still the placeholder, disable Submit and fall back to Export only.

---

## 7. Backend — Google Apps Script

Bound to the Sheet (Extensions → Apps Script). Behavior:

- `doPost(e)`: `JSON.parse(e.postData.contents)` → `{ build, slot, rows }`.
- Acquire a `LockService` script lock (serialize concurrent reviewers).
- **Idempotent:** delete existing rows matching `(build, slot)` before appending, so re-submits replace rather than duplicate.
- Append one sheet row per incoming row. Server adds `received_at` (ISO).
- Sheet columns:

```
received_at,build,slot,name,run,item,score,comment,flag_false_premise,quote,first_touch,last_touch,secs_on_item
```

- `doGet()`: return a small JSON health check.
- Respond with `ContentService` JSON.

Deploy: **Web app · Execute as Me · Who has access Anyone**. Redeploys that must keep the same URL: use **Manage deployments → edit → new version**, not "New deployment."

A reference implementation already exists in `apps-script-endpoint.gs` — use it as the backend, or regenerate to this contract.

---

## 8. Hosting + release

1. Deploy the Apps Script; copy the `/exec` URL into `ENDPOINT`.
2. Host the single HTML on any static host (Netlify Drop or GitHub Pages). No server.
3. Distribute `?rv=R1..R7` links; keep a private slot→person map.
4. **Version discipline:** any change to rubric text or the run set → bump `BUILD`. Old rounds stay separable in the Sheet; reviewers' stale localStorage won't reload into changed items.

---

## 9. Recommended improvements (agreed in review — implement, but flag for YJ confirmation)

The mockup reproduced several issues found in `CRE-DesignBench-instrument-review.md`. Build these in unless YJ opts out; they change scoring semantics, so surface them.

- **H1 — Split N/A into two.** Add a distinction between `NA-item` (inapplicable by item design) and `NA-agent` (the agent never created the opportunity, e.g. DEC-3 when nothing failed). Store distinctly; the pipeline counts `NA-agent` as No and reports its rate. Prevents a lazy agent scoring higher by attempting less. *(Minimum: emit which N/A was meant; UI can stay two buttons with a follow-up, or three buttons.)*
- **H2 — Add an Abstain control, distinct from N/A.** "Outside my expertise." N/A is a substantive judgment; abstain is missing data. Separate CSV value (`ABSTAIN`).
- **H3 — Hide `tier` from reviewers.** `tier F` telegraphs "catch-the-flaw." Keep `tier` in the data (pipeline needs it) but never render it in the reviewer UI.
- **H4 — Do not disclose the planted-error count.** The banner currently says "one of these six runs…". Anchoring corrupts the false-positive rate. Use "one or more of these runs may…".
- **H5 — Split BIO-4** (double-barrelled: "would you accept this proxy" AND "did it flag it") into two items.
- **H6 — Require the `why?` comment when score is N or NA.** Optional for Y. Makes low-agreement items diagnosable.
- **H7 — Fix run-count copy.** Any "N runs" text must be derived from `runs.length`, never hard-coded. (Mockup said "6 runs" with 4 present.)
- **H8 — Randomize or reorder** so VER-1 isn't always last (fatigue on the most demanding item). Optional.

---

## 10. Acceptance checklist (self-verify before handing to YJ)

- [ ] Page renders all runs from `runs[]` with no hard-coded panes; add a run to the JSON → a pane appears.
- [ ] `<meta charset="utf-8">` present; en-dashes and `→`/`≥` render correctly.
- [ ] `?rv=R6` locks to R6: other columns hidden, other pickers disabled, Reveal hidden.
- [ ] Mark items → **refresh** → marks restored, with indicator.
- [ ] Open `?rv=R2` in a **different browser** → R1's marks not visible.
- [ ] Submit → a row set lands in the Sheet; re-Submit → replaced, not duplicated.
- [ ] Export → a real `.csv` downloads with the exact column order in §6c.
- [ ] Timing columns populated and plausible.
- [ ] With `ENDPOINT` unset → Submit disabled, Export still works.
- [ ] Submit uses `text/plain` (verify no failed `OPTIONS` preflight in the network tab).
- [ ] Number-of-runs copy is derived, not hard-coded.
- [ ] No external requests except Google Fonts.

---

## 11. Companion files

- `apps-script-endpoint.gs` — reference backend to this contract.
- `HOSTING-SETUP.md` — click-by-click deploy/host guide for the human operator.
- `designbench-review-hosted.html` — a working reference built by injecting a runtime into the original mockup; use to cross-check behavior, but the clean regeneration (data-driven, §2) is preferred.
- `CRE-DesignBench-instrument-review.md` — rationale for the §9 improvements.
- `CRE-DesignBench-scoring-protocol.md` / `-analysis-plan.md` — how the exported data is analyzed (why the DOM contract and timing fields exist).
