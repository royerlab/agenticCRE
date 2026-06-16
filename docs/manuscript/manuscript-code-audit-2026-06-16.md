# Manuscript ↔ Code Audit — AgenticCRE (Nature Methods Brief Communication)

**Date:** 2026-06-16
**Manuscript:** `/hpc/projects/data.science/yangjoon.kim/github_repos/manuscript-agentic-reg-seq-design/` (commit `e48a795`, "update as of 6/16/2026")
**Code repo:** `agenticCRE` @ `main` (`1374482`)
**Method:** 13-agent adversarial workflow — 6 code-verification streams (each *investigate → adversarially re-check its own contradictions*) + 1 completion inventory. Every flagged contradiction was independently re-verified against source; **none survived as a false alarm**. All `file:line` citations are in the `agenticCRE` repo unless prefixed with `sections/` (manuscript).

---

## How to read this document

- **Part 1** — completion status: what's done, what's not, figure inventory, manuscript hygiene.
- **Part 2** — adversarial technical review of the *agent build* (loop, hooks, sub-agents, MCP/tools, oracles, numbers, model versions), grouped by severity.
- **Part 3** — prioritized fix list for submission.

**Severity legend:** 🔴 HIGH = a reviewer with repo access could call the claim false / the experiment un-runnable · 🟡 MEDIUM = misleading or stale number/naming / internal inconsistency · 🟢 LOW = cosmetic/wording.

**Verdict legend:** SUPPORTED · PARTIALLY_SUPPORTED · OUTDATED (true once, code has since changed) · CONTRADICTED (code says otherwise) · UNVERIFIABLE.

**Headline:** prose is draft-complete across all six sections, but the manuscript is **evidence-incomplete** and its description of *how the agent is built* has drifted out of sync with the code — several load-bearing Methods/Results passages describe the **retired pre-SDK architecture**. 15 HIGH-severity findings, all confirmed.

---

# Part 1 — Completion status

## 1.1 ✅ Completed (data in hand)

| Analysis | Status | Evidence | Manuscript role |
|---|---|---|---|
| **Objective-function benchmark** (8-way @ MHB 16hpf) | Done — needs Supp-fig assembly | `docs/research/MHB-benchmark.md` (log_gap row: T=1.68, B=0.44, **3.74×**, **4/24** >50%T) + `docs/lessons/objective-function-evaluation-protocol.md` | Methods *Objective functions* (numbers already inlined); planned **Supp Fig S1** |
| **Reproducibility eval** (3 targets × 10 seeds) | Done — needs figure | `agenticCRE-eval-run/docs/evaluation/reproducibility-v2-results-2026-05-20.md` (Sonnet 27/30, Opus **30/30** agreement) | Methods *Reproducibility* + Supp. *seq edit-distance distribution not yet in doc.* |
| **Cross-model portability** (Sonnet/Opus + GPT-5 routing) | Done | `cross-model-reproducibility-2026-05-20.md`; `agenticCRE-no-harness-baseline/results/no-harness/trace_{gpt5,claude}_off` | Strengthens reproducibility/Discussion |
| **Plan-quality Tier-1** (deterministic axis-match) | **Partial** | `agenticCRE-eval-run/docs/evaluation/first-eval-results-2026-05-20.md` — 10/10 standard targets correct on oracle/objective/seed, **15** targets (not 10–20), Sonnet 4.5 strict mode | Fig 2a *Outcome quality* (all `\red{XX}`). **LLM-judge scoring + 2 harness-ablation baselines NOT run.** |
| **Per-cell-type profile lesson** (aggregate metrics mislead) | Done | `docs/lessons/objective-function-evaluation-protocol.md` | Methods 5-metric reporting; planned Supp S6 |
| **Fig.1a architecture cartoon** | Done — embedded | `manuscript/figures/Fig_agent_architecture/Fig1_agent_architecture_cartoon.pdf` (real, .png + .afdesign source present) | Fig.1a — the **only** figure actually `\includegraphics`'d |
| **Fig.1b MHB worked example** | Figure done — **provenance caveat (1.2)** | `agenticCRE-mhb-agent-demo/docs/design/pareto-analysis-mhb.md`; biologist trace `.../demos/mhb-16hpf-biologist-reasoning-trace.md` | Fig.1b |

## 1.2 ⚠️ Fig.1b worked-example provenance caveat

The polished Fig.1b numbers (T=4.21, B=0.94, "log_gap 3.27", 2/23 off-targets) are a **best-pick aggregate** from `pareto-analysis-mhb.md`, **not a single clean end-to-end agent run**. The only *full role-based* MHB demo on disk — `examples/canonical_mhb_role_based_smoke/master_report.md` — is an explicit `max_iterations=1` **smoke test that FAILED QC** (log_gap 0.074, 88.5% off-targets, score 0.239 FAIL). Additional mismatches:
- Caption marker **`en2a`** ≠ the real biologist trace, which anchored on **`en2b` / `pax2a`** (also `otx2b`, `her5`).
- Caption says **2/23** off-targets; the figure image shows **3/23**.
- `figure-provenance.md` records **nothing** for this figure (TBD source/commit) → numbers currently have no recorded provenance.

## 1.3 ❌ Not done (blocks Fig.2 and the abstract headline)

| Missing item | Blocks | Status detail |
|---|---|---|
| **Cross-oracle demo** DanioDecima ↔ CODA/Malinois (SKNSH) | Fig 2c; Methods *Cross-oracle*; Discussion L14–15 | **No run anywhere — and not runnable as written** because CODA is deprecated (see §2.4). *Single biggest hole.* paper-plan open Q#4 (CODA vs Borzoi-zebrafish) still unresolved. |
| **Clarifying-dialogue quality eval (Eval 2)** | Methods subsection; Supp S2 | No data. Only a qualitative note that the agent paused at `AskUserQuestion` on 8/15 targets in interactive mode. |
| **No-harness scored ablation** | Fig 2a two-baseline claim | Infra DONE (`use_harness` toggle, cross-provider routing, matrix runner) but only **null-output smoke traces** (`designed_sequence=null`); no harness-on-vs-off comparison table. |
| **LLM-judge plan scoring + 20% expert calibration** | Results *Outcome quality*; Methods *Plan-quality scoring* | Not implemented — current Tier-1 scoring is deterministic axis-matching vs gold-standard YAMLs (`score_plans.py`), not a held-out LLM judge. |
| **Process-quality expert rating** (k raters, N traces, Krippendorff α) | Fig 2b | **Scaffolding only** — 60 plans exported (opus+sonnet × 3 targets × 10 runs), `scoring_template.csv` generated with **every rater cell empty**, no α computed. |
| **In-vivo zebrafish validation** (June 2026 cohort, 3-timepoint lightsheet, blinded scoring) | Methods *In vivo validation*; Discussion forward-look (L35) | Not done (correctly future-tense). `figures/Fig_lab_validation/` is placeholder-only. |
| **Fig.2 assembled figure** (`fig:evaluation`) | The entire second main figure | **Does not exist** → broken ref ×10 (see 1.5). 2a partially has data; 2b and 2c have none. |

## 1.4 🖼 Figure inventory

| Figure | File present | Referenced as | Status | Issue |
|---|---|---|---|---|
| `Fig_agent_architecture/Fig1_agent_architecture_cartoon.pdf` | ✅ | `\label{fig:framework}` | REAL, used | Caption issues (1.2): `en2a` vs `en2b/pax2a`; "2/23" caption vs "3/23" image; best-pick aggregate not single run |
| `Fig_agent_architecture/Fig_agent_architecture.pdf` (20 MB) + `_V2.pdf/.png` | ✅ | — | REAL, unused | Alternate renders; superseded by the cartoon |
| `Fig_agent_ concept/Fig_agent_overview.pdf` + `Fig_hybrid_workflow.pdf` | ✅ | — | REAL, unused | BioRender concept figs. **Dir name has a literal space** → would break `\includegraphics` if referenced |
| `Fig_MHB_design/Fig_MHB_zebrafish_design.pdf` | ✅ | — | REAL, unused | Possible Fig.2c / Supp candidate |
| `Fig_directed_evolution/figure_format.pdf` | ❌ | — | PLACEHOLDER ONLY | Byte-identical to the template; no real figure |
| `Fig_lab_validation/figure_format.pdf` | ❌ | — | PLACEHOLDER ONLY | In-vivo figure doesn't exist (experiment not done) |
| **Fig.2 / `fig:evaluation`** | ❌ | `\ref{fig:evaluation}` ×10 | **MISSING / BROKEN REF** | No file, no `\label` → all refs compile to "??" |

## 1.5 🧹 Manuscript hygiene

- **`\ref{fig:evaluation}` — BROKEN, cited 10×** (results.tex L86,94,112,127,139–142; discussion.tex L15). No `\label{fig:evaluation}` anywhere.
- **`\ref{alg:agenticcre}` — BROKEN.** Referenced at methods.tex:70, but `\label{alg:agenticcre}` (methods.tex:93) is **inside a `\begin{comment}` block** (L69–95) so it's never emitted.
- **Stray `y`** on its own line at **methods.tex:96** (renders as a stray character).
- **14 `\red{XX}` numeric placeholders** — abstract headline ("experts rate its decisions as `\red{XX}`", abstract.tex:5) plus essentially all of Fig.2/eval Results (results.tex L89–90, 95–96, 98–101, 106, 113, 115, 119–120, 132, 134, 145; discussion.tex:32).
- **~24 `\todo{cite ...}`** markers (Agent SDK, SpatialAgent, CellVoyager, CellBench, Enformer/Avsec, Borzoi/Linder, Decima/Lal, DanioDecima/Voges, Zebrahub, JASPAR 2024, TF-MoDISco, pIGLET/Mosimann, Bischof φC31, Sakana/co-scientist/Robin, "confirm public GitHub URL"). Resolving keys in `paperpile.bib`: Gosai2024-pm, Lal2025-gq, Lal2024-yx, Lal2025-wk, Lalanne2024-rf, Taskiran2024-kn, Sasse2024-kl, Johansen2025-rp, Uehara2024-ti.
- **`paper-plan.md` (2026-05-03) is materially stale** vs the 2026-06-16 tex: still calls Methods/Discussion/Supplementary "empty stubs" (now full prose); lists Fig 2 as "Not started" (data now partially exists); open Q#4 (cross-oracle pairing) and Q#5 (wet-lab inclusion) have been *silently committed to* in the tex (CODA/SKNSH; June 2026) without backing runs.
- **`figure-provenance.md` is stale** — documents only the old overview/hybrid/architecture PDFs (all TBD source/commit), none of the currently-used `Fig1_agent_architecture_cartoon.pdf`.

---

# Part 2 — Adversarial technical review (agent build)

## 2.1 🔴 HIGH — "Reasoning blocks + hooks + Deviation events" describes the *retired* pre-SDK system

| | |
|---|---|
| **Manuscript** | methods.tex:50–55 (restated results.tex:49–50): *"emits structured `[REASONING]`, `[TOOL SELECTION]`, and `[EXPECTED]` blocks before every tool call. Hooks parse these blocks post-hoc into ReasoningStep records, flag departures from the tool-selection decision tree as Deviation events."* |
| **Verdict** | CONTRADICTED |
| **Code reality** | This is the legacy `AgenticCREClient` / `ReasoningParser` (`sdk/client.py:153`), which `AgenticCREAgent` explicitly **replaces** (`agent.py:4`). (a) **No prompt** instructs the model to emit bracketed blocks — the strings exist only in `client.py` and `docs/archive/`; the live prompt asks for free-form reasoning (`prompts.py:598`; "Explain your reasoning in natural language" `prompts.py:542`). (b) SDK hooks build `ReasoningStep` from PreToolUse/PostToolUse **events + captured model text** (`hooks.py:240,404`; `agent.py:726`), never regex-parsing blocks. (c) The **"tool-selection decision tree" was explicitly removed** for free-form `REASONING_PATTERNS` (`prompts.py:15,84,91`). (d) **Deviation events are dead code** — `is_deviation` defaults `False` (`result.py:141`); `DeviationRecord` is constructed only in legacy `client.py:294`. |
| **Fix** | Rewrite the *Planning* paragraph: the orchestrator records **free-form** natural-language reasoning before each tool call, which SDK PreToolUse/PostToolUse hooks capture into structured `ReasoningStep` records (risk tier, tool, rationale, outcome). Drop the decision-tree and Deviation-event claims. |

## 2.2 🔴 HIGH — Sub-agent roster is the retired `design/analysis/validation` taxonomy; manuscript contradicts itself

| | |
|---|---|
| **Manuscript** | methods.tex:57–61 *and* results.tex:62–63: *"design (optimisation), analysis (motif/saliency), validation (QC)"* — but **Fig.1 caption uses the correct names** (results.tex:17–23: Biologist / AI/ML Research Scientist / Comp Biologist). |
| **Verdict** | OUTDATED + CONTRADICTED (internal inconsistency) |
| **Code reality** | `design/analysis/validation` factories were **retired 2026-05-07 (D-3)**, moved to `_retired/specialists.py`; `get_all_specialists()` now raises `DeprecationWarning` and is unwired. Live agents are **`biologist-agent` / `ai-ml-scientist-agent` / `comp-biologist-agent`** via `get_all_agents()` (`sdk_agents.py:1400–1404`), bound into `ClaudeAgentOptions(agents=...)` (`agent.py:409`). The Task-tool dispatch + per-agent scoping claim **is correct** (`agent.py:129,409,788`; `sdk_agents.py:1288–1304,261–309`) — only the **names** are wrong. |
| **Also (🟢 LOW)** | The code **forbids** the public name "AI/ML Research Scientist" in publication artifacts ("code-internal name; never use ... per PI directive" — `sdk_agents.py:9–12,354–358,560–562,1229–1234`). Sanctioned public label: **"ML coordinator"** or **"computational designer."** Fig.1 violates this. |
| **Fix** | Use role names (biologist / ML-coordinator / comp-biologist) everywhere; fix **both** methods.tex:57–61 and results.tex:62–63 to match the Fig.1 caption. |

## 2.3 🔴 HIGH — MCP server & tool counts are stale and undercounted

| | |
|---|---|
| **Manuscript** | "thirty-nine tools through **four** in-process MCP servers" (methods.tex:63; results.tex:32,51; supplementary.tex:20) |
| **Verdict** | CONTRADICTED |
| **Code reality** | `create_all_servers()` registers **six** servers (`mcp/__init__.py:38` docstring: "all 6 MCP servers"): **prediction(8), optimization(13), analysis(17), discovery(15), synthesis(3), mammalian(4) = ~60 tools** (53 across just the four named servers). All Supp. Table S1 per-server counts (5/10/12/12) are wrong. |
| **Table S1 specifics** | • Lists deprecated **`coda_predict` / `coda_list_celltypes` / `coda_optimize`** — none are registered. • **`motif_scan` / `motif_interpret`** marked "[placeholder] not yet implemented" — actually **removed Apr 2026** (`analysis_server.py:570`). • **Omits**: `grelu_predict/list_celltypes/optimize`, D-1 dispatchers (`predict_activity/filter_celltypes/list_celltypes/optimize_sequence`), `decima_optimize_seeds(_wait)`, `quick_ood_score`, `batch_ood_analysis`, `compute_qc_score`, `fimo_scan`, `classify_tfs`, `score_motif_windows`, `pareto_rank`, `census_browse`, `peaks_from_de_genes`, `extract_genomic_sequences`, all 4 `mammalian_*`, all 3 synthesis tools (`report_subagent`, `verification_subagent`, **`record_step`** — central to the provenance story). |
| **Evidence** | `prediction_server.py:541`, `optimization_server.py:1030`, `analysis_server.py:916,570`, `discovery_server.py:685`, `synthesis_server.py:691`, `mammalian_server.py:282`, `mcp/__init__.py:38,44–49` |
| **Fix** | Recount to six servers / true total; rebuild Table S1 from the actual `create_sdk_mcp_server` tool lists; remove CODA rows and the placeholder caption clause. If intentionally describing only the four core science servers, say so and state synthesis/mammalian are excluded by design. |

## 2.4 🔴 HIGH — The CODA/Malinois human-oracle + cross-oracle story rests on a deprecated, unregistered tool

| | |
|---|---|
| **Manuscript** | methods.tex:104–105, 115–116, 221–229; results.tex:122–134; supplementary.tex:32–42 — CODA/Malinois as the human (K562/HepG2/SKNSH) oracle, FastSeqProp on "the differentiable interface (CODA)", and the cross-oracle DanioDecima ↔ CODA/SKNSH demo. |
| **Verdict** | OUTDATED + CONTRADICTED |
| **Code reality** | CODA/Malinois **DEPRECATED 2026-04-23**; `registry.py:474` comments out `register_coda_tools()` ("use `grelu_optimize(model='mpra-gosai')`"). Live human/SKNSH oracle = **MPRA-Gosai via gReLU** ("CODA replacement", `grelu_tools.py:15`; `tools/grelu_tools.py:9-10`). **FastSeqProp ≠ CODA**: FastSeqProp is implemented only on **DanioDecima** (`zebrafish_decima_tools.py:1833,1994,2065`); the human `grelu_optimize` is **ISM directed evolution, not gradient** (`grelu_tools.py:9`) — the attribution is backwards. **Cross-oracle is un-run and un-runnable as written**: no result dir, correlations still `\red{X.XX}` (results.tex:131–134), and running it requires reviving CODA from a separate `boda2`/`agenticCRE-CODA-model` worktree (archived `run_coda_integration_test.sh`). The only CODA artifacts on disk (`results/coda-design/`) are Feb 2026, pre-deprecation. The project's own positioning doc specs this demo as **DanioDecima ↔ Enformer/Borzoi**. |
| **Fix (recommended)** | Re-spec the cross-oracle demo as **DanioDecima ↔ gReLU(Borzoi / MPRA-Gosai) SKNSH**, run it, fill placeholders. Replace all CODA/Malinois human-oracle prose with the gReLU MPRA-Gosai path. If the *benchmark* used CODA pre-deprecation, state that and note CODA is retired from the released toolkit. |

## 2.5 🔴 HIGH — Fig.1b mislabels the simple gap as "log_gap"

| | |
|---|---|
| **Manuscript** | results.tex:28–29 (Fig.1b caption): *"target 4.21, background mean 0.94, **log_gap 3.27**, 2/23 off-targets above 50%."* |
| **Verdict** | CONTRADICTED |
| **Code reality** | `3.27 = 4.21 − 0.94` is the **simple** objective (`zebrafish_decima_tools.py:945`). The actual log-gap = `log(T+ε) − log(B+ε)` (`:931`) ≈ **1.46** (ε=0.1) / 1.50 (ε=0). No base or ε makes `log(4.21)−log(0.94)` approach 3.27 — only the raw difference does. A reviewer recomputing the formula in methods.tex:158 catches this in a main figure. |
| **Fix** | Relabel `3.27` as the simple gap (T−B) and add the true log_gap (~1.46), or recompute the panel. |

## 2.6 🔴 HIGH — Model-version claim is wrong on both halves

| | |
|---|---|
| **Manuscript** | methods.tex:50: *"orchestrator (Claude Sonnet 4.5 by default; Opus 4.6 for high-stakes targets)."* (positioning doc / manuscript CLAUDE.md say "Opus 4.6".) |
| **Verdict** | CONTRADICTED |
| **Code reality** | Primary `AgenticCREAgent` defaults to **`claude-opus-4-7`** (`agent.py:200,398,520`; CLI `main.py:199`). **No default-vs-high-stakes opus/sonnet split** exists. Sonnet 4.5 is a default only in the secondary REPL launcher (`stream.py:178`). Opus 4.6 survives only as legacy/dry-run fallback (`main.py:199`; `llm/config.py:84`; `sdk/client.py:640`). The 3 role agents carry the `"opus"` alias (`sdk_agents.py:346,571,868`), not a pinned literal. |
| **Fix** | "The orchestrator runs on Claude Opus (default `claude-opus-4-7`); the model is configurable." Matches the model-agnostic framing. Drop "Opus 4.6 for high-stakes." |

## 2.7 🟡 MEDIUM — internal-consistency & provenance

| Claim | Verdict | Reality / Fix |
|---|---|---|
| **"eight scored functions"** (methods.tex:140) vs nine enumerated (146–159) | PARTIALLY_SUPPORTED | Code has 9 non-temporal modes; benchmark table (`MHB-benchmark.md:13–22`) has 8 rows with only **2** bent variants (`bent_offtarget_gap` implemented but not tabled). "Eight" only works by collapsing 3 bents to 1; prose names "three bent variants." **Fix:** make the count and the enumeration agree. |
| **Fig.1b vs benchmark are different runs, unflagged** | PARTIALLY_SUPPORTED | 23 vs 24 off-targets; 4.48× (4.21/0.94) vs 3.74×; 2 vs 4 above-50%. **Fix:** one sentence distinguishing the agentic worked-example from the controlled benchmark; reconcile the 23/24 denominator. |
| **Five evaluation metrics** (SI, FCS, SWSS, similarity-activity Pearson, suppression ratio) (methods.tex:174–180) | PARTIALLY_SUPPORTED | Formula-accurate but live **only in an archived script** (`_archive/scripts-2026-05/consolidation/compute_specificity_metrics.py`) + archived `docs/archive/OBJECTIVE_FUNCTIONS.md`; **zero hits** in the live tool layer. **Fix:** state they're computed by an offline eval script, or wire them into the comp-biologist/report path. |
| **"304 task heads spanning 14 cell-type groupings"** (methods.tex:102–103) | PARTIALLY_SUPPORTED / UNVERIFIABLE | 304 corroborated as a *doc string* (`sdk_agents.py:884`, `prediction_server.py:58`, `skills/decima/SKILL.md`), loaded at runtime from `data_params['tasks']` — not a hard constant. **"14 groupings" cannot be confirmed from any source file.** Repo itself inconsistently says "304 cell types" vs "304 celltype×timepoint pairs". **Fix:** verify 304/14 against the checkpoint metadata CSV; "304 cell types" in Supp/Fig.1 is likely a mislabel (a head = celltype×timepoint). |

## 2.8 🟢 LOW

| Claim | Verdict | Reality / Fix |
|---|---|---|
| "524 kb **centred** on the TSS ... offset 163,840 bp" (methods.tex:133–135) | PARTIALLY_SUPPORTED | 524288 bp / 163840 offset exactly right (`zebrafish_decima_tools.py:83`, `genome_wide_predictor.py:75`), but 163840/524288 = 0.3125 → TSS at ~31%, **not centred**. **Fix:** "with the TSS placed 163,840 bp from the window start." |
| bent variants pass through "a **sigmoid** non-linearity" (methods.tex:156–157) | CONTRADICTED | Actually `g(x)=x−c(e^{−x}−1)`, an exponential bend (`zebrafish_decima_tools.py:643`). **Fix:** rename to "exponential bending function." |

## 2.9 ✅ Claims verified correct (affirm with confidence)

- Built on the **Claude Agent SDK** (`agent.py:34,396`).
- **Semantic memory** components all exist: `ORGANISM_CONTEXT` (`prompts.py:838`), `TOOL_RISK_CLASSIFICATION` (`prompts.py:35`), Deviation Guardrails section (`prompts.py:543`), construct registry (`construct/registry.py`).
- **Episodic memory files** `tool_calls.jsonl` / `reasoning_trace.json` / `methods_summary.md` all written by `FileLoggingHooks` (`hooks.py:577,709,719`).
- **`AskUserQuestion`** for under-specification (`prompts.py:236,303,945`). *(Caveat: deferred tool requiring `ToolSearch`; empty answer in one-shot `query()` mode.)*
- **Task-tool dispatch with per-agent tool scoping** (`agent.py:129,409,788`; `sdk_agents.py:261–309,789–821`).
- **ISM defaults**: 200 bp seed, 100 iterations, patience 50, min-improvement 0.001 (`zebrafish_decima_tools.py:399`).
- **Decima window** 524288 bp / offset 163840 (`zebrafish_decima_tools.py:83`).
- **log_gap 3.74× / 4/24 off-targets** reproduce from `docs/research/MHB-benchmark.md:22`.

---

# Part 3 — Priority fixes before submission

## Blocking (a reviewer with repo access fails the paper otherwise)

- [ ] **2.1** — Rewrite Methods *Agent architecture* "Planning" paragraph: remove `[REASONING]`/`[TOOL SELECTION]`/`[EXPECTED]` blocks, decision-tree, and Deviation events; describe SDK hook capture of free-form reasoning.
- [ ] **2.2** — Unify sub-agent names (biologist / ML-coordinator / comp-biologist) across methods.tex:57–61, results.tex:62–63, and Fig.1; remove "AI/ML Research Scientist" and "design/analysis/validation."
- [ ] **2.4** — Re-spec **and run** the cross-oracle demo on a live oracle (gReLU Borzoi / MPRA-Gosai), or retire the CODA framing. Unblocks Fig.2c.
- [ ] **2.5** — Fix the Fig.1b "log_gap 3.27" mislabel; fix `en2a`→`en2b/pax2a` and 2/23-vs-3/23; record provenance (1.2).
- [ ] **2.6** — Fix the model-default sentence (→ `claude-opus-4-7`, configurable).
- [ ] **2.3** — Rebuild Supp. Table S1 (six servers, real tool list, no CODA, no placeholders).
- [ ] **1.5** — Build Fig.2 (or remove `\ref{fig:evaluation}`); fix the `alg:agenticcre` ref; delete the stray `y` (methods.tex:96).

## Data still needed to retire the `\red{XX}` placeholders

- [ ] Process-quality rater scores + Krippendorff α (scaffolding exists; template empty).
- [ ] The two harness-ablation baselines (infra exists; not run/scored).
- [ ] LLM-judge plan scoring + 20% expert calibration.
- [ ] Clarifying-dialogue quality eval (Eval 2).
- [ ] Cross-oracle correlations (after re-spec, 2.4).
- [ ] *Already largely in hand → mostly figure-assembly + transcription:* reproducibility eval, plan-quality Tier-1, objective benchmark (Supp S1).

## Housekeeping

- [ ] Refresh `paper-plan.md` and `figure-provenance.md` (both stale vs the 2026-06-16 tex).
- [ ] Resolve the ~24 `\todo{cite}` markers in `paperpile.bib`.
- [ ] Reword 2.7 (eight-vs-nine, two-runs note, five-metrics location, 304/14) and 2.8 (centred, sigmoid).

---

*Generated by a 13-agent adversarial verification workflow on 2026-06-16. Each HIGH/MEDIUM contradiction was independently re-checked against source before inclusion.*
