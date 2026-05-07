# AgenticCRE Development Context

This file provides context for AI assistants working on this codebase.

## Project Overview

AgenticCRE is an agentic toolkit for cis-regulatory element (CRE) design using Claude AI. It provides:
- **SDK** (`src/agenticcre/sdk/`): Python client for programmatic access
- **Skills** (`src/agenticcre/skills/`): Claude Code slash commands for interactive use
- **Tools**: Decima predictions (zebrafish), gReLU predictions (human/mouse via Borzoi + ATAC-CATlas + MPRA-Gosai), CZ CELLxGENE Census discovery (celltype/tissue/DE genes), motif analysis, sequence optimization. (CODA/Malinois deprecated — use `grelu_optimize(model='mpra-gosai')`.)

## Key Architecture

```
src/agenticcre/
├── agent.py               # AgenticCREAgent - primary entry point (SDK-native)
├── sdk_agents.py          # SDK AgentDefinition role-based agents
│                          # (biologist / ai-ml-scientist / comp-biologist + retired aliases)
├── hooks.py               # ReasoningCaptureHooks, FileLoggingHooks
├── mcp/                   # MCP server wrappers for all tools
│   ├── prediction_server.py   # 8 tools: 3 Decima + 2 gReLU + 3 D-1 dispatchers
│   ├── optimization_server.py # 13 tools: all optimizers + optimize_sequence dispatcher
│   ├── analysis_server.py     # 13 tools: motif/polygraph/tfmodisco/qc
│   └── discovery_server.py    # 13 tools: atlas/atac/de/promoter/census
├── sdk/
│   ├── client.py          # AgenticCREClient (legacy, still functional)
│   ├── result.py          # DesignResult + role-based workflow schemas (PR-B)
│   ├── prompts.py         # CLARIFICATION_AT_START, EXPERIMENT_OBJECTIVE_TABLE, ...
│   ├── agent_definitions.py  # Legacy agent configs
│   ├── execution.py       # SLURM execution routing
│   └── tools/             # Tool implementations (unchanged)
├── _retired/              # Retired task-typed specialists (D-3, reference only)
│   └── specialists.py     # Old design/analysis/validation factories
└── skills/                # Claude Code skills (slash commands; PR-D)
```

## Environment Setup

```bash
module load anaconda
module load data.science
conda activate gReLu
```

### DanioCell Decima — V3 task schema PYTHONPATH override

The DanioCell-trained Decima checkpoint uses task metadata columns
(`identity.super`, `stage.group`) that the gReLu env's editable
`agenticcre` install (currently pointing at `agenticCRE-support-mammalian`)
does not recognise. The V3-aware
`agenticcre.tools.zebrafish_decima_tools` lives in the
`agenticCRE-ISM-design-daniocell` worktree. To use DanioCell predictions
without changing the shared editable install (e.g. from
`agenticCRE-peaks-parts-list`), prepend that worktree's `src/` to
`PYTHONPATH` in any SLURM script or shell that needs it:

```bash
export PYTHONPATH=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ISM-design-daniocell/src:${PYTHONPATH:-}
```

This shadows the installed package for the current shell only and leaves
other worktrees / sessions unaffected. The Zebrahub-trained checkpoint
works with either source — the override is harmless when running Zebrahub.

## Reference Data Paths

**Zebrafish Genome (GRCz11):**
```
Base: /hpc/reference/sequencing_alignment/alignment_references/zebrafish_genome_GRCz11/
├── genes/genes.gtf.gz    # Gene annotations (Ensembl)
├── fasta/genome.fa       # Genome sequence (with .fai index)
└── reference.json        # Metadata
```

**Zebrahub Multiome ATAC Data:**
```
Base: /hpc/projects/data.science/yangjoon.kim/zebrahub_multiome/data/annotated_data/objects_v2/
├── all_peaks_annotated.csv          # 640K ATAC peaks with per-celltype accessibility (28 ct, 6 tp)
├── all_peaks_leiden_clusters.csv    # Peak cluster assignments (leiden_coarse_renumbered)
├── leiden_by_pseudobulk.csv         # Cluster × celltype_timepoint pseudobulk matrix (243 features)
├── leiden_by_motifs_maelstrom.csv   # TF motif enrichment z-scores per cluster (~150 motifs × 36 clusters)
└── info_cisBP_v2_danio_rerio_motif_factors_consensus.csv  # CisBP motif-to-TF mapping
```

**DanioDecima Model Checkpoint (Zebrafish):**
```
/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0
```

**CODA/Malinois Model (Human MPRA):**
```
Artifact: /hpc/scratch/group.data.science/yang-joon.kim/coda/malinois_artifacts__20211113_021200__287348.tar.gz
Source: gs://tewhey-public-data/CODA_resources/malinois_artifacts__20211113_021200__287348.tar.gz
```

**CODA Environment Variables:**
```bash
export CODA_ARTIFACT_PATH="/hpc/scratch/group.data.science/yang-joon.kim/coda/malinois_artifacts__20211113_021200__287348.tar.gz"
export CODA_CACHE_DIR="/hpc/scratch/group.data.science/yang-joon.kim/coda/"
export BODA_PATH="/path/to/boda2"  # Optional: path to boda2 repository if not installed
```

## Construct Registry (Fluorescent Proteins & Insertion Sites)

Central registry replacing hardcoded EBFP sequences and insertion site coordinates. Sequences stored in FASTA files, metadata in YAML.

**Available Fluorescent Proteins (11):**
EBFP, GFP, eGFP, sfGFP, mStayGold, mNeonGreen, mCherry, mKate2, mScarlet3, tdTomato, iRFP670

**Insertion Sites:**
| Name | Species/Assembly | Location | Description |
|------|------|----------|-------------|
| `MHB_default` | zebrafish/GRCz11 | chr4:29480218 | Default MHB locus (original Decima optimization) |
| `pIGLET14a` | zebrafish/GRCz11 | chr14:32826253 | Safe harbor attP site |
| `pIGLET24b` | zebrafish/GRCz11 | chr24:26386749 | Safe harbor attP site |
| `AAVS1_human` | human/hg38 | chr19:55,627,143 | AAVS1 (PPP1R12C intron 1) — canonical human knock-in safe harbor (PR #90) |
| `Rosa26_mouse` | mouse/mm10 | chr6:113,076,028 | Gt(ROSA)26Sor — canonical mouse safe-harbor locus (PR #90) |

`InsertionSite` dataclass extended with `species`, `assembly`, `source` fields (PR #90, backward-compatible — defaults preserve zebrafish behavior).

**Usage:**
```python
from agenticcre.construct import build_construct, get_fp_sequence, list_fps

# Simple cargo lookup (replaces hardcoded EBFP_seq constants)
cargo = get_fp_sequence("EBFP")  # 717bp string

# Full construct with UTR at pIGLET site
construct = build_construct(fp_name="eGFP", insertion_site="pIGLET14a", include_utr=True)
construct.cargo_sequence  # eGFP + SV40 polyA (852bp)
construct.tss_location    # ("14", 32826253)

# In SDK tools — fp_name replaces cargo_seq
result = decima_optimize(target_celltype="MHB", fp_name="EBFP", insertion_site="pIGLET14a")
result = decima_predict(sequence, fp_name="mCherry")
```

**API parameter conflict — `cargo_seq` vs `fp_name`**: `decima_predict` and
`decima_optimize` accept either `fp_name` (preferred, resolves through the
registry) or `cargo_seq` (legacy). `cargo_seq` has a *non-None default*
(EBFP_CARGO_SEQ), so passing both raises `"Cannot specify both fp_name and
cargo_seq"`. For EBFP at any insertion site, pass only `insertion_site=` and
omit `fp_name` and `cargo_seq` (the default cargo path already yields EBFP).

**Data files:**
- `data/fluorescent_proteins.fa` — 11 FP sequences (source: lab ref + EBFP from codebase)
- `data/utr_sequences.fa` — SV40 polyA signal (135bp)
- `configs/constructs.yaml` — Metadata, insertion sites, defaults

## Running Tests

Multi-level testing framework with mock infrastructure:

```bash
# Fast feedback loop (< 1 sec) - during development
TEST_MODE=fast pytest tests/unit -x -q

# Before committing (< 2 min)
pytest tests/ -m "not e2e and not slow" -v

# Full E2E on GPU (submit as SLURM job)
sbatch tests/run_e2e_slurm.sh
```

Test modes (set via `TEST_MODE` env var):
- **fast**: Mock everything (default)
- **standard**: Mock GPU tools only, run real CPU tools
- **full**: Run everything real (requires GPU + API key)

See `tests/README.md` for full documentation.

---

## Current Focus (Mar 2026)

### Recently Completed: Role-Based Agent Refactor — PR-C (May 2026)

PR-C lands the largest piece of the role-based agent refactor specified
in `docs/design/role-based-agent-refactor-DECISIONS.md`. The legacy
`{design,analysis,validation}-specialist` taxonomy is retired; the new
agents are role-typed (matching real wet-lab workflow):

| Old (retired)            | New (active 2026-05-07)              | Scope                          |
|--------------------------|--------------------------------------|--------------------------------|
| `design-specialist`      | `ai-ml-scientist-agent` (code-only)* | Prediction + optimization      |
| `analysis-specialist`    | `comp-biologist-agent`               | Motif + interpretation + OOD   |
| `validation-specialist`  | `comp-biologist-agent` (folded in)   | QC merged into comp-biologist  |
| _(no equivalent)_        | `biologist-agent` (new)              | Discovery + read-only predict  |

*`ai-ml-scientist-agent` is a CODE-INTERNAL identifier only. Manuscript
artifacts use "ML coordinator" / "computational designer" per §3 of
the DECISIONS doc.

**Decisions enforced:** D-1, D-3, D-6.

**Tool dispatchers (D-1):** Three new model-agnostic dispatchers in the
prediction server (`predict_activity`, `filter_celltypes`,
`list_celltypes`) and one in the optimization server
(`optimize_sequence`). Pick the underlying oracle via the `model=`
kwarg (`decima`, `daniodecima`, `grelu-borzoi`, `grelu-catlas`,
`grelu-mpra-gosai`). Native `decima_*` tools stay registered under one-
release deprecation aliases that emit `DeprecationWarning`. `grelu_*`
names are exempt from rename — gReLU is a *family* of models, the
native names already carry model selection. CODA aliases are NOT added
(coda_tools.py already deprecated since 2026-04-23).

**Clarification gate (D-6):** New `clarify_at_start: bool = True`
parameter on `AgenticCREAgent.__init__` and `AgenticCREAgent.run()`.
When True, the orchestrator opens the session with a single
`AskUserQuestion` call asking four questions: organism, celltype +
timepoint, downstream experiment, specificity tolerance. The
experiment -> objective decision table is the single source of truth
in `EXPERIMENT_OBJECTIVE_TABLE`. M6 batch wires `M6_CLARIFY=0` env var
+ `--no-clarify` CLI flag (mirrors PR #109's `M6_CONFIRM` /
`--no-confirm` pattern).

**Retired specialists preserved at** `src/agenticcre/_retired/specialists.py`
for reference and legacy callers (per NIT-1: prompts AND tool constants
land together).

**What this unblocks:**
- PR-D (Skills tree wiring under `src/agenticcre/skills/`)
- PR-E.2 (comp-biologist-only MCP tools: `fimo_scan`, `classify_tfs`)
- PR-F (master report assembly + revise loop, D-4)

### Recently Completed: Pareto-Master MHB Pipeline (May 2026)

Worktree: `agenticCRE-pareto-mhb` on branch `pareto-master-mhb`.
Plan doc: `docs/analysis/pareto_master_mhb.md`.
Outputs: `analysis/pareto_master_mhb/`.

146 unique candidate sequences aggregated from 4 schemes (AutoDesign V5/V7/V9
phase1+exploit/exploit2, ISM seed-exploration, ISM-pareto-sweep 4-objective ×
20-seed, ISM-locus cross-locus pIGLET14a/24b) and scored on
(target_mean, log_gap, MHB-grammar). 3 final picks for wet-lab handoff at
`analysis/pareto_master_mhb/picked3/picked3.fasta`:

| pick | seq_id | T | log_gap | MHB score |
|---|---|---|---|---|
| 1 | ISM-random_seed42 | 4.94 | 0.72 | −2.5 (Pareto-optimal, motif-mixed) |
| 2 | ISMps-simple-seed_888 | 3.12 | 0.73 | +22.5 (grammar leader) |
| 3 | AD-exploit-her5_c1_C | 2.85 | 0.96 | +19.0 (her5 basin) |

**MHB-grammar score** (`scripts/pareto_master_mhb/05_mhb_grammar_scan.py`) —
weighted FIMO motif count: positive (PAX, MEIS_PKNOX, HES/BHLHE/HEY/NEUROD,
LEF/TCF, BARHL, LHX/ISL, POU, SOX, IRX) minus anti (HOX/CDX, GATA, RHOX/GFI,
IRF/NFKB).

**V3 motif-map plot style + family classifier**:
`zebrahub-multiome-analysis/scripts/utils/rank_synthetic_enhancers.py`
(`plot_peak_motif_map` lines 292-369; `FAMILY_COLORS` + `tf_family` lines 58-96).
Reusable directly.

**Motif DB caveat (gReLu env)**: `jvierstra_consensus_pwms.meme` is **absent**
from `/home/yang-joon.kim/.conda/envs/gReLu/lib/python3.10/site-packages/grelu/resources/meme/`
(only `jaspar_2024_consensus.meme` + H12CORE/H13CORE present). Always override
the peaks-parts-list `motif_scanner.py` default with
`--motifs /home/yang-joon.kim/.conda/envs/gReLu/lib/python3.10/site-packages/grelu/resources/meme/jaspar_2024_consensus.meme`
or the scanner crashes with a confusing FileNotFoundError. JASPAR2024 has
no explicit OTX/EN/GBX/LMX/DMBX motifs — they collapse into generic
homeodomain consensus (see memory `feedback_jaspar_mhb_motif_gaps.md`).

**Key findings**:
- Most Pareto-optimal sequences by (target, log_gap) are NOT MHB-grammar-clean.
- Pareto-sweep `simple` (T-B) objective produced higher-grammar candidates
  than log_gap optimization (counter-intuitive — see memory
  `feedback_simple_gap_better_grammar.md`).
- AutoDesign V9 phase1 has motif-rich, expression-quiet sequences
  (mhb_score=22 with T=0.15) — gate any grammar-based ranking on T > 0.5.
- pIGLET log_gap is mechanically inflated vs chr4 because B is much smaller
  there; never compare cross-locus log_gap directly.

**Scripts**: `scripts/pareto_master_mhb/01_build_manifest.py` through
`07_picked3_export.py` (manifest, master scatter, motif maps, family-vs-activity
heatmap, full-manifest grammar scan, score scatter, picked-3 export).

**Deferred**: per-celltype 16hpf-only `frac_50pct` GPU re-scoring;
endogenous MHB enhancer (en2a, pax2a) positive controls; FIMO p-value-weighted
grammar score.

### Recently Completed: Multi-Seed ISM Viewer (Mar 2026)

PR #48 (`ism-multi-viewer`) added parallel seed submission and live multi-viewer terminal UI.

**New MCP tools** (`optimization_server.py`):
- `decima_optimize_seeds` — non-blocking: fires `asyncio.create_task()` per seed, returns `{run_id, csv_paths}` immediately so the terminal UI can start polling before jobs finish
- `decima_optimize_seeds_wait(run_id)` — awaits stored tasks, returns ranked `{seeds, best_seed}`

**New CLI** (`cli/main.py`):
- `agenticcre seeds-demo <results_dir>` — replay N parallel trajectory CSVs simultaneously; all compact until `LEAD_LOCK_ROUND=10`, then best seed expands to full render (permanently)

**`StreamingUI` upgrades** (`cli/stream.py`):
- `_ism_viewers: Dict[str, ISMViewer]` replaces single `_ism_viewer`
- Background `asyncio.create_task(_poll_viewers_background())` wakes every 2 s independently of SDK messages (fixes zero-polling during SLURM blocking)
- `_render_ism_viewers()` — lead locked at round 10, full render for lead, compact for others

**`ISMViewer` compact mode** (`cli/ism_viewer.py`):
- `label`, `compact`, `initial_timeout=300s`, `stale_timeout=60s` params
- `render_compact()` — 3-line panel: label, round #, specificity + arrow, sparkline

**Documentation**: `docs/architecture/execution-model.md` (login-node vs SLURM routing, `AGENTICCRE_SLURM_OUTPUT_DIR`)
**Tests**: `tests/unit/test_ism_multi_viewer.py` — 16 tests

**Key env var**: `AGENTICCRE_SLURM_OUTPUT_DIR` must point to shared NFS path so login node (polling) and GPU nodes (writing) access the same CSVs. Defaults to `.` (may fail silently if unset).

### Recently Completed: Objective Function Benchmark (Mar 2026)

8-way comparison of ISM objective functions for MHB @ 16hpf (25 celltypes). Key result: **log_gap is the best objective for lightsheet imaging** — only 4/24 off-targets >50% of target, stable convergence, no off-target exceeds target.

**Documentation**:
- `docs/research/MHB-benchmark.md` - Full 8-way comparison with trajectories
- `docs/lessons/objective-function-evaluation-protocol.md` - **MANDATORY** per-celltype analysis protocol
- `docs/research/objective-function-lit-search.md` - Literature review (13 papers)

**Objective modes in `optimize_sequence()`**: simple, similarity_weighted, min_gap, hybrid_ratio, two_phase, bent_min_gap, bent_mean_gap, bent_offtarget_gap, log_gap

**Critical lesson**: Never evaluate objectives using only aggregate metrics. Always run per-celltype profile analysis — aggregate gap/ratio can be deeply misleading (see bent_mean_gap failure case).

### Recently Completed: Orchestration Improvements

Implemented guided autonomy, better tool selection, and transparent reasoning for reproducibility and paper-ready audit trails.

**Documentation**: `docs/archive/pre-sdk-migration/ORCHESTRATION_IMPLEMENTATION.md` (archived; current architecture: `docs/architecture/sdk-architecture.md`)

**Key additions**:
- `ReasoningStep` / `ReasoningTrace` dataclasses in `result.py`
- `ToolCallHooks`, `ReasoningParser`, `ReasoningLogger` in `client.py`
- Tool selection decision tree and deviation guardrails in `prompts.py`
- Coordination patterns (`should_delegate`, `select_agent_for_task`) in `agent_definitions.py`
- Comprehensive test suite in `tests/test_reasoning.py`

### Recently Completed: Architecture Analysis (Jan 2025)

Compared agenticCRE with protein-design-skills framework to identify improvement opportunities.

**Documentation**:
- `docs/archive/pre-sdk-migration/FRAMEWORK_COMPARISON.md` - Comprehensive architecture comparison (archived)
- `docs/design/P0_IMPROVEMENT_PLAN.md` - Prioritized improvement roadmap

**Key insights**:
- protein-design-skills uses documentation-driven orchestration (no central agent code)
- agenticCRE has stronger reasoning infrastructure (ReasoningTrace, hooks) but lacks domain-specific QC intelligence
- Priority gaps identified: QC framework, sample outputs in skills, cross-skill references
- Campaign health assessment deferred to production phase

### Recently Completed: LLM Backend Abstraction (Feb 2025)

Implemented multi-provider LLM support enabling use of open-source models alongside Claude.

**Documentation**: `docs/design/LLM_BACKEND_ABSTRACTION.md`

**Key additions**:
- `src/agenticcre/llm/` - Backend abstraction layer (types, factory, backends, config)
- Supports Claude, OpenAI, Ollama providers
- HPC vLLM endpoint support via `ANTHROPIC_BASE_URL`
- Configuration via env vars and YAML files
- Backend injection for testing

**Usage**:
```python
# Default (Claude)
client = AgenticCREClient(organism="zebrafish")

# OpenAI
client = AgenticCREClient(provider="openai", model="gpt-4-turbo")

# HPC open-source models (LiteLLM proxy - use OpenAI provider)
# export OPENAI_BASE_URL=http://sam.clusternet:8000/v1
from agenticcre.llm import create_backend
backend = create_backend(
    "openai",
    "ollama/qwen2.5-coder:32b",
    base_url="http://sam.clusternet:8000/v1"
)
```

See `configs/hpc_models.yaml` for available HPC models.

### Recently Completed: Claude Agent SDK Migration (Mar 2026)

Replaced the custom 1300-line agent loop with the Claude Agent SDK (`claude-agent-sdk>=0.1.45`).

**Key changes**:
- `src/agenticcre/agent.py` — `AgenticCREAgent`, the new primary entry point
- `src/agenticcre/sdk_agents.py` — 3 specialist `AgentDefinition`s (design/analysis/validation)
- `src/agenticcre/hooks.py` — `ReasoningCaptureHooks` + `FileLoggingHooks` for SDK hooks
- `src/agenticcre/mcp/` — 4 in-process MCP servers wrapping all 39 tool functions
- `src/agenticcre/_retired/` — old `client.py`, `registry.py`, `llm/` preserved for reference

**Usage (new)**:
```python
from agenticcre.agent import AgenticCREAgent

# Batch mode
result = await AgenticCREAgent.run("Design a muscle-specific enhancer at 16hpf")

# Interactive mode
async with AgenticCREAgent(organism="zebrafish") as agent:
    await agent.start("Design a muscle-specific enhancer at 16hpf")
    async for msg in agent.stream():
        print(msg)
```

**What we gain**: Native sub-agents (Task tool), interactive UX (AskUserQuestion), session persistence, model switching, and ~3300 lines of retired infrastructure.

**Backward compat**: `AgenticCREClient` still importable from `agenticcre.sdk.client`. `MetaAgentCompat(use_sdk="legacy")` routes to old client.

### Recently Completed: Bug Fixes — DesignResult Scores, Hook IPC, AskUserQuestion (Mar 2026)

PR #50 (`fix/design-result-scores`) resolved the remaining E2E blockers from the SDK migration.

**Bug 1 — `DesignResult.scores` always zero (commit b21769a)**:
- `_process_message()` was not handling `ToolResultBlock` inside `UserMessage.content` — the primary SDK delivery path for tool results
- `_extract_results_from_tool_calls()` used `isinstance(tool_output, dict)` but the SDK delivers results as JSON strings or content block lists
- Fix: added `UserMessage` branch to `_process_message()` and new `_parse_tool_output()` helper in `agent.py` that normalizes dict / JSON string / content-block-list forms

**Bug 2 — Hook IPC "Stream closed" (commit a741958)**:
- `query()` one-shot mode closes the IPC socket before hook callbacks fire, leaving `tool_calls.jsonl` empty and `ReasoningTrace` unpopulated
- Fix: `rebuild_from_tool_calls()` method added to both `ReasoningCaptureHooks` and `FileLoggingHooks`; `AgenticCREAgent.get_reasoning_trace()` calls it after each run — no-op if IPC hooks already populated the trace
- Documented in `docs/architecture/hook-ipc-modes.md` (3 options: bidirectional `ClaudeSDKClient`, post-hoc rebuild [chosen], local socket)

**Bug 3 — `AskUserQuestion` always sees empty response (commit af9ef59)**:
- `query()` one-shot mode cannot inject answers back into the Claude subprocess stdin (stream-JSON protocol pipe, not a terminal)
- Fix: `StreamingUI.run_agent()` switched to `ClaudeSDKClient` bidirectional mode with a turn-loop; detects `AskUserQuestion` via `_should_handle_question()`, prompts user, injects answer via `client.query()` as the next turn

**Test debt fixed (commits 9b66429, 6b8aabf)**:
- 6 `TestBuildOptions` tests patched `create_all_servers` (renamed to `get_stdio_mcp_configs` in SDK migration) — all fixed
- `test_hooks.py::test_post_tool_use_failure` called wrong method; `test_subagent_start_records_delegation` used wrong input/assertion keys
- `test_mcp_servers.py::test_optimization_server_tool_count` expected 10 tools (now 12 after PR #46)

### Recently Completed: AutoDesign Pipeline — V3 Results (Mar 2026)

Branch/worktree: `auto-design` at `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design`

AutoDesign is a two-level optimization system: LLM fanout agents propose ISM strategy configs;
ISM evaluates each strategy on DanioDecima. V3 ran 8 agents with externally-assigned diverse
seeds and achieved 73% of the hand-tuned ISM baseline.

**V3 result**: seed=73, log_gap ε=0.1, 100 steps → log_gap=0.972 (baseline: 1.324)

**Key findings from V1–V3**:
- Seed basin is the dominant variable — 4× spread in log_gap from seed alone, larger than
  the spread across different objective functions
- ε=0.01 vs ε=0.1 for log_gap produces 5× difference in final quality (same seed)
- LLM objective convergence cannot be fixed by prompting — agents always choose log_gap ε=0.1
- External seed assignment via `flock` counter successfully creates basin diversity

**Bug fixes this session**:
- `score_trajectory.py`: now computes log_gap from raw `target_mean`/`background_mean` columns,
  not the `specificity` CSV column (which stores raw objective value for non-log_gap objectives)
- `report_run.py`: seed display now reads `strategy.json` (actual seed), not `strategy_original.json`
  (always shows seed=0, the LLM's unoverwritten placeholder)

**Infrastructure (working)**:
- `scripts/auto-design/submit_fanout_eval.sh` — 8 agents, 1 round, 100 steps, 14h SLURM job
- `scripts/auto-design/report_run.py` — auto-generates `report.md` at run completion

**Documentation**:
- `docs/auto-design/STATUS.md` — single entry point for resuming (start here)
- `docs/auto-design/v2_v3_conclusions.md` — detailed V2/V3 findings
- `docs/auto-design/v4_design.md` — Phase 1/2 pipeline design (not yet implemented)

**Next experiment**: Run seed=73 with ε=0.01 (100 steps). Given the 5× ε effect, this
could plausibly reach log_gap ~1.1–1.3, matching or beating the baseline.

### Recently Completed: ATAC Peak Seeds — Negative Result (Mar 2026)

Branch/worktree: `ATAC-peak-seeds` at `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ATAC-peak-seeds`. PR #75.

Scored 640K zebrahub ATAC peaks for cell-type accessibility specificity across 5 tissue types. Extracted 250 seed sequences (top 50/tissue). Ran DanioDecima validation on top 10 seeds for MHB and adaxial.

**Key negative result**: ATAC accessibility specificity does NOT predict DanioDecima expression specificity.
- MHB: ATAC log-gap 2.2–3.2 → DanioDecima log-gap **-0.06** (worse than random seed r0)
- Adaxial: ATAC log-gap 3.6–4.0 → DanioDecima log-gap **0.19** (vs ISM final ~3.3)
- Compared against seed exploration baselines (5 random + 3 endogenous seeds, 100 rounds ISM)

**Why the disconnect**: 524kb Decima window makes 200bp element a tiny fraction; ATAC measures chromatin openness ≠ transcriptional output; insertion site (chr4) ≠ native peak locus.

**Paper value**: Important negative result — motivates expression-model-guided optimization (ISM) over naive ATAC seed transfer. Include as negative control / baseline.

**Pipeline** (`scripts/peak_seeds/`): `01` peak specificity scoring, `02` sequence extraction, `03` DanioDecima validation, `04` ISM polishing, `05` analysis, `ga/` genetic algorithm module. Config: `configs/celltype_mapping_atac_to_decima.yaml`.

**Documentation**: `docs/design/peak-seed-analysis.md`

### Recently Completed: gReLU Mammalian Support (Apr 2026)

PR #90 (`support-mammalian`, **merged**) added human + mouse enhancer design via the Genentech gReLU HF model zoo.

**Models wired (4)**: Borzoi human (7,611 tracks, 524kb), Borzoi mouse (2,608 tracks, 524kb — only viable mouse model), ATAC-CATlas (human, 204 cell types), MPRA-Gosai (human, K562/HepG2/SKNSH — replaces deprecated CODA/Malinois).
**New tools (3)**: `grelu_predict`, `grelu_list_celltypes`, `grelu_optimize` (mirrors Decima/CODA shape; `evolve(method="ism")` + `Specificity` transform writes the same trajectory CSV the multi-seed ISM viewer reads).
**Construct registry**: AAVS1 (hg38) + Rosa26 (mm10) safe-harbor sites added.
**Decima dropped** from MVP — PyPI `decima` 0.6.2 hard-pins gReLU ≤1.0.10 which strips the HF zoo. **Do not `pip install decima` in the `gReLu` env.** Mouse Decima also doesn't exist on Genentech's HF.
**Docs**: `docs/reference/grelu-doc.md`, `docs/reference/grelu-smoke-test-plan.md`. Smoke test on real Borzoi checkpoint **not yet run** (P0).

### Recently Completed: CZ CELLxGENE Census Discovery Tools (Apr 2026)

PR #91 (`census-integration`, open) and PR #92 (`census-de-tools`, stacked on #91, open) added three Census-backed celltype/expression tools.

**Tools (3)**:
- `census_browse` — single tool, 4 modes (tissue-only / celltype-only / joint / atlas-wide). Always returns a deterministic `guidance` string the orchestrator uses to pick `AskUserQuestion` vs auto-proceed.
- `census_validate_expression` — population mean/var of an Ensembl gene list in a target celltype (sanity-check designed sequences).
- `census_de_genes` — Wilcoxon top-N markers via `get_anndata` + `scanpy.tl.rank_genes_groups` (subsamples to `max_cells`).

**Atlas size**: ~125M cells, 903 human / 492 mouse celltypes, 1,845 datasets. LTS pin defaults to `2025-11-08` via `AGENTICCRE_CENSUS_VERSION` env var.
**Validated against real biology**: hepatocyte/T-cell APOA1 mean ratio = ~3,600×; top hepatocyte DE markers are APOB, FGB, FGG, TF, ALB, etc. (textbook liver-secreted proteins).
**Docs**: `docs/reference/census-doc.md`, `docs/design/census-integration-plan.md`.

### Priority Tasks (P0)

1. **Comprehensive QC Framework** - Create `src/agenticcre/sdk/qc.py` with composite scoring for CRE designs (expression, specificity, motif preservation, synthesis complexity)
2. **Add Sample Outputs to Skills** - Enhance all SKILL.md files with example outputs and interpretation guides
3. **Cross-Skill References** - Add `related_skills` and `next_steps` to SKILL.md frontmatter for workflow awareness
4. **E2E test with real Claude** — First successful run: MHB enhancer, specificity 0.0024→0.1512 in 10 ISM rounds on H200. All three original blockers resolved in PR #50: hooks `rebuild_from_tool_calls()` fallback, `DesignResult.scores` extraction via `_parse_tool_output()`, and `AskUserQuestion` turn-loop in `StreamingUI`. Remaining: first clean GPU E2E run to confirm fixes hold under real conditions.
5. **Merge PR #51** (`fix/test-debt-cleanup`) — open, 0 commits ahead of main, zero-risk merge. Fixes lazy init in `MetaAgentCompat` + structural test invariants from PR #50 test debt.

### Next Up (P1)

1. **Create qc-evaluate skill** - Expose QC framework to Claude for interactive use
3. **Interactive deviation approval** - Pause for user confirmation on high-risk deviations via AskUserQuestion
4. **Test HPC open-source models** - Validate tool calling works with Llama/Qwen models on sam.clusternet

### Future Work (P2)

1. **Threshold-aware objective** - Incorporate microscope detection threshold into objective function
2. **Temporal multi-timepoint optimization** - Optimize for specificity across developmental timepoints
3. **Additional LLM backends** - AWS Bedrock, Azure OpenAI, Google Vertex AI
4. **Model-specific prompt optimization** - Adapt prompts for open-source models with different capabilities

### Key Files to Know

| File | Purpose |
|------|---------|
| `src/agenticcre/agent.py` | **AgenticCREAgent** — primary SDK-native entry point; `_parse_tool_output()` normalizes SDK tool result formats; `_process_message()` captures `ToolResultBlock` from `UserMessage.content` |
| `src/agenticcre/sdk_agents.py` | SDK AgentDefinition specialists (design/analysis/validation) |
| `src/agenticcre/hooks.py` | ReasoningCaptureHooks, FileLoggingHooks — SDK hooks + `rebuild_from_tool_calls()` IPC-free fallback |
| `src/agenticcre/mcp/` | 4 MCP servers wrapping all tool functions |
| `src/agenticcre/sdk/result.py` | ReasoningStep, ReasoningTrace, DesignResult, enums |
| `src/agenticcre/sdk/prompts.py` | TOOL_RISK_CLASSIFICATION, ORGANISM_CONTEXT, prompt components |
| `src/agenticcre/sdk/execution.py` | ExecutionRouter for SLURM routing |
| `src/agenticcre/sdk/tools/` | All 14 tool modules (functions called unchanged) |
| `src/agenticcre/sdk/client.py` | Legacy AgenticCREClient (still works, superseded by agent.py) |
| `src/agenticcre/sdk/agent_definitions.py` | Legacy agent configs (superseded by sdk_agents.py) |
| `tests/unit/test_mcp_servers.py` | MCP server wrapper tests |
| `tests/unit/test_hooks.py` | SDK hooks tests |
| `tests/unit/test_agent.py` | AgenticCREAgent construction + result extraction tests |
| `tests/integration/test_sdk_full_workflow.py` | Full workflow integration tests |
| `src/agenticcre/cli/stream.py` | StreamingUI — multi-viewer dict, background polling, lead-lock logic, `ClaudeSDKClient` turn-loop for `AskUserQuestion` |
| `src/agenticcre/cli/ism_viewer.py` | ISMViewer — compact mode, label/timeout params, `_COLUMN_MAP` normalization |
| `docs/architecture/execution-model.md` | Login-node vs SLURM routing diagram and `ExecutionRouter` behaviour |
| `docs/architecture/hook-ipc-modes.md` | Hook IPC options: why `query()` causes "Stream closed" and how `rebuild_from_tool_calls()` works around it |
| `tests/unit/test_ism_multi_viewer.py` | 16 tests for compact render, multi-viewer state, lead-lock |

### Development Notes

- MCP tool names use `mcp__<server>__<tool>` format (e.g., `mcp__prediction__decima_predict`)
- `_strip_mcp_prefix()` in hooks.py converts MCP names back to bare tool names for risk lookup
- Pattern matching in legacy `select_agent_for_task()` is order-sensitive
- File-based logging creates session directories under `logs/session_YYYYMMDD_HHMMSS_{id}/`
- `AGENTICCRE_EXECUTION_MODE` env var controls `ExecutionRouter` mode in `slurm_wrapper.py`. Values: `slurm` (default), `direct`, `auto`. Set to `direct` when the MCP server already runs on a GPU node to bypass inner SLURM job submission (inner jobs fail because `/tmp` job dirs are node-local).
- SLURM scripts must use `SLURM_SUBMIT_DIR` (not `BASH_SOURCE[0]`) to detect repo root — SLURM copies scripts to `/var/spool`.
- `asyncio` polling inside `async for msg in query(...)` is effectively dead during long blocking tool calls (e.g., 30-min SLURM jobs yield zero messages). Use `asyncio.create_task()` for any timed side-effect concurrent with the SDK stream.
- Python silently uses the **last** definition when a function is defined twice in the same module (no error). After any rebase that touches large files, check for duplicates: `grep -n "^async def\|^def " <file> | awk '{print $2}' | sort | uniq -d`.
- `decima_optimize_seeds` manages its own SLURM submission and is intentionally **absent** from `SLURM_ELIGIBLE_TOOLS` in `execution.py`. Follow with `decima_optimize_seeds_wait(run_id)` to collect final scores.
- **`cellxgene_census.get_anndata()` `adata.var.index` is positional, not Ensembl**. Returns `'0','1','2',...` as the index — scanpy operations downstream emit those as gene names. Always run `adata.var_names = adata.var["feature_id"]` immediately after `get_anndata`. Also: `column_names=` kwarg is deprecated; use `obs_column_names` + `var_column_names`.
- **Census version pinning**: always pass an explicit dated LTS string (`census_version="2025-11-08"`), never `"stable"` or `"latest"`. Override default via `AGENTICCRE_CENSUS_VERSION` env var. Pointers resolve to different snapshots over time and break reproducibility.
- The Claude Agent SDK delivers MCP tool results in **three formats** depending on SDK version and run mode: `dict` (unit tests / old SDK), `str` (JSON string, most common in real `query()` runs), or `list` of content blocks `[{"type": "text", "text": "...JSON..."}]`. Always use `_parse_tool_output()` in `agent.py` to normalize — never use `isinstance(tool_output, dict)` alone.
- **`ToolResultBlock` appears inside `UserMessage.content`**, not as a top-level message. `_process_message()` must handle the `UserMessage` branch to capture tool outputs — checking only `AssistantMessage` misses all tool results in `query()` mode.
- **`AskUserQuestion` in `query()` / one-shot mode always receives an empty answer** — the Claude subprocess stdin is the stream-JSON protocol pipe, not a terminal. Use `ClaudeSDKClient` bidirectional mode with a turn-loop (see `StreamingUI.run_agent()`) to inject user answers via `client.query()` as the next conversation turn.
- Claude Code skill `.md` files with `` !`command` `` pre-fetch patterns run via a **separate `bwrap` sandbox** that ignores `sandbox.enabled: false` in `~/.claude/settings.json`. On RHEL8 HPC (Linux 4.18.x, no user namespaces), these fail silently with `pivot_root: Invalid argument`. Fix: replace all `` !`backtick` `` patterns with explicit Bash tool calls in a Step 0 "Gather Context" instructions block. Skill files exist in **3 locations** — all must be updated: `~/.claude/commands/`, `~/.claude/plugins/cache/`, `~/.claude/plugins/marketplaces/`.

---

## CODA/Malinois Tools (Human MPRA Model)

### Overview

CODA/Malinois is a human MPRA-trained model that predicts regulatory activity in K562 (blood), HepG2 (liver), and SKNSH (neural) cell lines. It complements the zebrafish-focused Decima tools.

**Reference:**
> Gosai, S.J., Castro, R.I., Fuentes, N. et al. "Machine-guided design of cell-type-targeting cis-regulatory elements." Nature 634, 1211-1220 (2024).

### Available Tools

| Tool | Description |
|------|-------------|
| `coda_predict` | Predict activity for 200bp sequence in K562, HepG2, SKNSH |
| `coda_list_celltypes` | List available cell types with descriptions |
| `coda_optimize` | Optimize sequence for cell-type specificity using FastSeqProp |

### Usage Examples

```python
from agenticcre.sdk.tools.coda_tools import coda_predict, coda_optimize, coda_list_celltypes

# List cell types
celltypes = coda_list_celltypes()
print(celltypes['descriptions'])

# Predict activity
result = coda_predict("ATCG" * 50)
print(f"K562: {result['K562']:.3f}")
print(f"HepG2: {result['HepG2']:.3f}")
print(f"SKNSH: {result['SKNSH']:.3f}")
print(f"Most active: {result['most_active_celltype']}")

# Optimize for liver specificity
result = coda_optimize(target_celltype="HepG2", n_steps=100)
print(f"Best sequence: {result['best_sequence'][:50]}...")
print(f"Specificity gap: {result['specificity_gap']:.3f}")
```

### Cross-Species Validation Workflow

Test whether human-optimized sequences transfer to zebrafish:

```bash
# Run cross-species transfer test
python scripts/cross-species/test_cross_species_transfer.py --celltype HepG2

# Quick test with fewer iterations
python scripts/cross-species/test_cross_species_transfer.py --celltype SKNSH --quick

# Test all cell types
python scripts/cross-species/test_cross_species_transfer.py --all
```

**Cell Type Mappings:**
| CODA (Human) | Decima (Zebrafish) | Conserved TFs |
|--------------|-------------------|---------------|
| HepG2 (liver) | hepatocyte, liver | HNF4A, FOXA2, CEBPA |
| SKNSH (neural) | neural, neural_crest | NEUROD1, SOX2, ASCL1 |
| K562 (blood) | erythrocyte, hematopoietic | GATA1, TAL1, KLF1 |

---

## Session Learnings (Jan 2025)

### 1. Genomepy Cache Directory
Create per-run cache directories to avoid corruption:
```
/hpc/mydata/yang-joon.kim/cache/genomepy/{run_id}/
```
Each optimization run should use its own subdirectory.

### 2. API Timeout for Long Tools
Set `max_tool_time=600` in `AgenticCREClient`. Tools like `decima_optimize` (100 iterations) can take 10+ minutes.

### 3. SLURM Time Limits
Agentic runs need **6+ hours** (not 2). The agent may try multiple tools, retry with different parameters, and run multiple optimization cycles.

### 4. Optimization History Logging
All optimization tools auto-generate CSV logs (`optimization_history_{tool}_{celltype}_{timestamp}.csv`). Always log intermediate results - essential for debugging and trajectory analysis.

---

## Git Worktree Workflow

This project uses git worktrees for parallel development on multiple branches.

### Branch Update Strategy

**Don't rebase constantly** - only rebase a feature branch when:
- You're about to open a PR
- You need changes from `main` (new features, bug fixes)
- There are conflicts you want to resolve early

```bash
# In your feature branch worktree
git fetch origin
git rebase origin/main
```

### Keeping Worktrees in Sync

```bash
# In main worktree - update regularly
cd /path/to/main-worktree
git pull origin main

# In feature worktrees - only update when needed
cd /path/to/feature-worktree
git fetch origin
# Check how far behind you are:
git log --oneline HEAD..origin/main
# Check commits unique to your branch (truly ahead — not just merge topology):
git log origin/main..HEAD
# Note: `git rev-list --left-right --count origin/main...HEAD` can show misleading
# "N ahead" for branches merged via merge commits (not rebase). Use the above instead.
# Rebase only if needed:
git rebase origin/main
```

### Best Practices

- **Main worktree**: Pull frequently (stays current)
- **Feature worktrees**: Fetch often, rebase only before PR or when needed
- **Don't** rebase after every PR merge (too much churn)
- **Don't** merge `main` into feature branches (creates messy history)

### After PR is Merged

```bash
# Option 1: Remove worktree if done
git worktree remove /path/to/feature-worktree

# Option 2: Rebase to continue work on that branch
cd /path/to/feature-worktree
git fetch origin
git rebase origin/main
```

### Claude's Role

When working in a feature branch worktree, Claude should:
1. Check if branch is significantly behind `main` before major work
2. Suggest rebasing if there might be conflicts with recent `main` changes
3. Before creating a PR, remind to rebase onto `origin/main`

---

## AutoDesign Pipeline (this worktree)

This worktree (`auto-design` branch) contains the AutoDesign pipeline: a two-level
optimization system where LLM agents propose ISM strategy configs and ISM evaluates them.

> **Resuming work?** Read `docs/auto-design/STATUS.md` first — it is the single entry point.

### Quick Start

```bash
# Submit a new run (8 agents, 1 round, 100 steps, 14h SLURM job)
./scripts/auto-design/submit_fanout_eval.sh

# Re-generate report for a completed run
python scripts/auto-design/report_run.py \
    --log-dir logs/auto-design/run_YYYYMMDD_HHMMSS
```

### Key Scripts

| Script | Purpose |
|--------|---------|
| `scripts/auto-design/submit_fanout_eval.sh` | SLURM job wrapper (14h, H200) |
| `scripts/auto-design/fanout_run.sh` | fanout invocation (-p 1, Pareto, 2 evaluators) |
| `scripts/auto-design/eval_strategy.sh` | Evaluator 1: runs ISM, assigns seed via flock counter |
| `scripts/auto-design/eval_expression.sh` | Evaluator 2: reads same trajectory, scores expression |
| `scripts/auto-design/run_strategy.py` | Calls `get_tools_instance().optimize_sequence()` |
| `scripts/auto-design/score_trajectory.py` | Computes log_gap from raw T/B columns |
| `scripts/auto-design/report_run.py` | Auto-generates markdown report with baseline comparison |
| `scripts/auto-design/task_mhb.txt` | MHB @ 16hpf task prompt (seeds externally assigned) |

### Run History Summary (as of 2026-03-22)

| Run | SLURM Job | Best log_gap | vs baseline (1.324) |
|-----|-----------|-------------|---------------------|
| V1 | 28679196 | 0.288 | 22% |
| V2 | 28684762 | 0.339 | 26% |
| V3 | 28696842 | **0.972** | **73%** |

Best known: seed=73, log_gap ε=0.1, 100 steps. **Next experiment: seed=73 + ε=0.01.**

### Critical Implementation Notes

- **Seed assignment:** External via `flock` counter (`AUTODESIGN_SEED_COUNTER_DIR=${LOG_DIR}`).
  The LLM's `seed_value` in strategy JSON is **overridden** before ISM runs. The LLM's original
  proposal is saved as `strategy_original.json` and always shows `seed=0` — this is expected.
  The actual seed used is in `strategy.json`.

- **Scoring:** `score_trajectory.py` always computes `log_gap` from raw `target_mean` and
  `background_mean` columns — **never** from the `specificity` column. For non-log_gap
  objectives (min_gap, bent_*) the `specificity` column stores the raw objective value, not a
  T/B log-ratio. Using the `specificity` column directly was the V1/V2 scoring bug.

- **Baseline comparison:** `report_run.py` reads ISM baseline trajectories from
  `../agenticCRE-obj-functions/results/` (sibling worktree). Baselines must exist there.

- **AGENTICCRE_EXECUTION_MODE:** Set to `direct` in eval_strategy.sh — the eval already runs
  on the GPU node, so no inner SLURM job should be submitted.

- **SLURM job template:** The working pattern (`set -e`, PATH prepend, `set +e` around
  `.bashrc` source) is in `logs/auto-design/run_20260319_160254/job.sh`. Do NOT use
  `set -euo pipefail` or `conda activate` in batch scripts — both fail silently.

### Key Findings

1. Seed basin is the dominant variable — 4× log_gap spread from seed alone (V3: 0.25→0.97)
2. ε=0.01 vs ε=0.1 gives 5× difference in log_gap for the same seed (seed=42 benchmark)
3. LLM objective convergence cannot be fixed by prompting — agents always choose log_gap ε=0.1
4. External seed enforcement (flock counter) successfully creates diversity

### V4 Direction

Data-driven 2-phase pipeline: Phase 1 screens 16 seeds for 20 steps each; Phase 2 runs
8 seeds for 100 steps with LLM agents reasoning from Phase 1 trajectory data.
See `docs/auto-design/v4_design.md` for full design and `docs/auto-design/STATUS.md` for status.
