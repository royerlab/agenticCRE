# AgenticCRE Development Context

This file provides context for AI assistants working on this codebase.

## Project Overview

AgenticCRE is an agentic toolkit for cis-regulatory element (CRE) design using Claude AI.
- **SDK** (`src/agenticcre/sdk/`): Python client for programmatic access
- **Skills** (`src/agenticcre/skills/`): 12 role/model SDK skills (biologist, comp-biologist, ai-ml-scientist + per-model: decima, daniodecima, borzoi, grelu-*, alphagenome, enformer, model-selection). Loaded by `AgenticCREAgent` via `SkillRegistry`. *Note*: an older root-level `skills/` directory with task-typed slash commands was archived to `_archive/plugin-skills-2026-01/` on 2026-05-19 — no code depended on it.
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
│   ├── analysis_server.py     # 16 tools: motif/polygraph/tfmodisco/qc + score_motif_windows (PR #166)
│   ├── discovery_server.py    # 14 tools: atlas/atac/de/promoter/census + peaks_from_de_genes (PR #166)
│   └── synthesis_server.py    # 2 tools: report_subagent + verification_subagent (PR #107)
├── sdk/
│   ├── client.py          # AgenticCREClient (legacy, still functional)
│   ├── result.py          # DesignResult + role-based workflow schemas
│   ├── prompts.py         # CLARIFICATION_AT_START, EXPERIMENT_OBJECTIVE_TABLE, ...
│   ├── agent_definitions.py  # Legacy agent configs
│   ├── execution.py       # SLURM execution routing
│   └── tools/             # Tool implementations
├── _retired/              # Retired task-typed specialists (reference only)
│   └── specialists.py     # Old design/analysis/validation factories
└── skills/                # 12 role/model SDK skills loaded by AgenticCREAgent
                           # (not slash commands — the root-level `skills/`
                           # task-typed plugin was archived to
                           # `_archive/plugin-skills-2026-01/`)
```

## Environment Setup

```bash
module load anaconda
module load data.science
conda activate gReLu
```

### DanioCell Decima — V3 task schema PYTHONPATH override

The DanioCell-trained Decima checkpoint uses task metadata columns (`identity.super`, `stage.group`)
that the gReLu env's editable `agenticcre` install (currently pointing at
`agenticCRE-support-mammalian`) does not recognise. The V3-aware
`agenticcre.tools.zebrafish_decima_tools` lives in the `agenticCRE-ISM-design-daniocell` worktree.
Prepend that worktree's `src/` to `PYTHONPATH` in any SLURM script or shell that needs it:

```bash
export PYTHONPATH=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ISM-design-daniocell/src:${PYTHONPATH:-}
```

Shadows the installed package for the current shell only. Harmless when running the Zebrahub checkpoint.

**Mammalian tools — same issue, different worktree**: the same stale-editable-install pattern affects new mammalian code that has landed in `main` since the editable install was last refreshed. If `mammalian_list_celltypes`, `mammalian_known_cres`, or the `mammalian` MCP server is reported missing, run `pip show agenticcre` to see what path the env is actually loading; if it points at a non-`main` worktree, shadow with the main worktree's `src/`:

```bash
export PYTHONPATH=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/src:${PYTHONPATH:-}
```

Alternatively, `source scripts/activate_grelu.sh` (added 2026-05-31) does the module + conda + LD_LIBRARY_PATH + PYTHONPATH dance in one step.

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

## Construct Registry (Fluorescent Proteins & Insertion Sites)

Central registry replacing hardcoded EBFP sequences and insertion site coordinates. Sequences in FASTA files, metadata in YAML.

**Available Fluorescent Proteins (11):** EBFP, GFP, eGFP, sfGFP, mStayGold, mNeonGreen, mCherry, mKate2, mScarlet3, tdTomato, iRFP670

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

cargo = get_fp_sequence("EBFP")  # 717bp string
construct = build_construct(fp_name="eGFP", insertion_site="pIGLET14a", include_utr=True)
construct.cargo_sequence  # eGFP + SV40 polyA (852bp)
construct.tss_location    # ("14", 32826253)

# In SDK tools — fp_name replaces cargo_seq
result = decima_optimize(target_celltype="MHB", fp_name="EBFP", insertion_site="pIGLET14a")
result = decima_predict(sequence, fp_name="mCherry")
```

**API parameter conflict — `cargo_seq` vs `fp_name`**: `decima_predict` and `decima_optimize` accept either `fp_name` (preferred, resolves through the registry) or `cargo_seq` (legacy). `cargo_seq` has a *non-None default* (EBFP_CARGO_SEQ), so passing both raises `"Cannot specify both fp_name and cargo_seq"`. For EBFP at any insertion site, pass only `insertion_site=` and omit `fp_name` and `cargo_seq` (the default cargo path already yields EBFP).

**Data files:**
- `data/fluorescent_proteins.fa` — 11 FP sequences
- `data/utr_sequences.fa` — SV40 polyA signal (135bp)
- `configs/constructs.yaml` — Metadata, insertion sites, defaults

## Running Tests

```bash
# Fast feedback loop (< 1 sec) - during development
TEST_MODE=fast pytest tests/unit -x -q

# Before committing (< 2 min)
pytest tests/ -m "not e2e and not slow" -v

# Full E2E on GPU (submit as SLURM job)
sbatch tests/run_e2e_slurm.sh
```

Test modes (`TEST_MODE` env var): `fast` (mock everything, default), `standard` (mock GPU only), `full` (real, requires GPU + API key). See `tests/README.md`.

---

## Recent Milestones

| Date | Milestone | Doc |
|------|-----------|-----|
| 2026-05 | Census disambiguation gate (PRs #172/#174, merged 2026-05-31): `mammalian_list_celltypes(model="census")` now returns per-celltype `stage_breakdown` + `predominant_stage` + `cell_type_ontology_term_id` and a top-level `coverage_summary` (`matched_fraction`, `stage_mix`, `predominant_stage_overall`). Backed by a schema probe (28 obs columns) and a prefix-based HsapDv/MmusDv classifier (no OBO traversal). `sdk/prompts.py` mandates `AskUserQuestion` (loaded via `ToolSearch`) on low coverage / stage skew / single low-count match. Validated on 4 pre-ISM dry-runs: cardiomyocyte (ambiguous — Census uses "cardiac muscle cell" CL:0000746 for fetal heart, not "cardiomyocyte") fires the gate; CD8 T cell / hepatocyte / cortical neuron do not. PR #174 fixes F821 in `coda_tools.py` via `TYPE_CHECKING` import. | `src/agenticcre/tools/census_tools.py`, `src/agenticcre/sdk/prompts.py`, `tests/unit/test_census_clarification.py`, `scripts/e2e-tests/mammalian_pre_ism_dry_run.py` |
| 2026-05 | Biologist peaks-distal (PR #166, merged 2026-05-27): two new MCP tools — `discovery.peaks_from_de_genes` (zebrafish; wraps Zebrahub-Multiome V3 peak-metadata cache; default `peak_type_keep=["intergenic","promoter"]`, `min_z=2.0`, `max_distance_bp=50_000`; strand-aware via internal GTF lookup — `distance_to_tss` in the V3 cache is ABSOLUTE, direction comes from the tool's new `side` field) and `analysis.score_motif_windows` (sliding-window scoring; zebrafish → cisBP_v2 115-motif consensus regex closing the JASPAR2024 OTX/EN/GBX/LMX/DMBX gap; human/mouse → JASPAR2024 via existing `jaspar_scan`). Biologist SKILL Q3 split into Q3a/b/c. Validation: pax2a recovery Jaccard 0.81/0.92 vs hand-curated panel; DanioDecima forward-pass on 14 candidates surfaces 4 Pareto picks (pax2a×2, wnt1, her5); endogenous T-ceiling ≈ 0.2 vs ISM/AutoDesign T ≈ 7.0 confirms the optimization-pipeline floor. DanioCell-vs-Zebrahub agreement is limited to top-3 by activity; log-gap signs flip on most endogenous candidates. Open follow-up: v2 biologist runs emit a custom candidate schema diverging from `CandidateSequence` — orchestration-side report-construction needs alignment. | `docs/research/biologist-peaks-distal-*.md`, `docs/superpowers/specs/2026-05-26-biologist-peaks-distal-design.md` |
| 2026-05 | Mammalian (human + mouse) v1 sprint (PRs #150–#164, May 20–23): 8-phase plan executed in ~3 days. New `oracles/mammalian_decima.py` (HF Decima loader, separate `gReLu-decima-hf` env), `annotations/{encode_screen,ncbi_rfe,gene_coords}.py` (ENCODE SCREEN + NCBI RFE), `data/mammalian_atlases.py` (Census wrapper + organism-string translation), `sdk/tools/mammalian_tools.py` (`mammalian_{predict,optimize,list_celltypes,known_cres}`), `mcp/mammalian_server.py` (registered globally), `skills/mammalian/` (3 workflow SKILL.md). Agent runtime wired (PR #163) — biologist gets full kit, ai-ml-scientist/comp-biologist get read-only subset. Caveat: Borzoi 524 kb flank synthesis not yet automatic. | `docs/reference/mammalian-caveats.md` |
| 2026-05 | Repo refactor pass (PRs #140, #141, #143–#147, #149, #155, #160): REPL+log-dir CLI; docs reorg; scripts archive (13 dormant subdirs → `_archive/scripts-2026-05/` with sub-agent role grouping in READMEs); plugin-skills archive (root `skills/` + `plugin-manifest.json` → `_archive/plugin-skills-2026-01/`); CLAUDE.md trim 795→~250 lines + accuracy fixes; worktree-doc rule | `_archive/scripts-2026-05/README.md`, `_archive/plugin-skills-2026-01/README.md` |
| 2026-05 | M6 review pipeline (PR #137 + #139): `agenticcre review` with tight-loop collapse (27%→96% effective visibility on the production MHB bundle), deterministic `has_blocking_issues` gate, "Reasoning visibility ≠ scientific performance" framing + Scientific output section. Default model bumped to `claude-opus-4-7` for the 3 active role agents. | `src/agenticcre/cli/review.py`, `src/agenticcre/sdk_agents.py` |
| 2026-05 | Role-based agent refactor (PR-C): biologist / ai-ml-scientist / comp-biologist; D-1 tool dispatchers (`predict_activity`, `filter_celltypes`, `list_celltypes`, `optimize_sequence`); D-6 clarification gate | `docs/design/role-based-agent-refactor-DECISIONS.md` |
| 2026-05 | Pareto-Master MHB: 146 candidates × 4 schemes; 3 wet-lab picks | `docs/analysis/pareto_master_mhb.md` |
| 2026-04 | gReLU mammalian support (PR #90, merged): Borzoi human/mouse, ATAC-CATlas, MPRA-Gosai. CODA/Malinois deprecated. | `docs/reference/grelu-doc.md` |
| 2026-04 | CZ CELLxGENE Census tools (PR #91/#92): `census_browse`, `census_validate_expression`, `census_de_genes` | `docs/reference/census-doc.md` |
| 2026-03 | Multi-Seed ISM Viewer (PR #48): parallel seed submission + live multi-viewer terminal UI | `docs/architecture/execution-model.md` |
| 2026-03 | Objective Function Benchmark: 8-way comparison; log_gap is best for lightsheet imaging | `docs/research/MHB-benchmark.md`, `docs/lessons/objective-function-evaluation-protocol.md` |
| 2026-03 | Claude Agent SDK migration: replaced 1300-line custom loop with `claude-agent-sdk>=0.1.45` | `docs/architecture/sdk-architecture.md` |
| 2026-03 | AutoDesign V3 → V9 (worktree `agenticCRE-auto-design`): LLM fanout + ISM, 2-phase pipeline | `docs/auto-design/STATUS.md` |
| 2026-03 | ATAC peak seeds — negative result (PR #75): ATAC specificity ≠ Decima expression specificity | `docs/design/peak-seed-analysis.md` |
| 2026-03 | Bug fixes (PR #50, merged): `DesignResult.scores`, hook IPC, `AskUserQuestion` turn-loop | `docs/architecture/hook-ipc-modes.md` |
| 2026-02 | LLM Backend Abstraction (`src/agenticcre/llm/`): Claude, OpenAI, Ollama; HPC vLLM via `ANTHROPIC_BASE_URL` | `docs/design/LLM_BACKEND_ABSTRACTION.md` |

**Objective modes available in `optimize_sequence()`**: simple, similarity_weighted, min_gap, hybrid_ratio, two_phase, bent_min_gap, bent_mean_gap, bent_offtarget_gap, log_gap.

**Critical lesson**: Never evaluate objectives using only aggregate metrics. Always run per-celltype profile analysis — aggregate gap/ratio can be deeply misleading (see `bent_mean_gap` failure case in `docs/lessons/objective-function-evaluation-protocol.md`).

## Priority Tasks

Current paper-focused direction (NeurIPS 2026, 5 target tissue types, wet-lab sequences to Vera) is tracked in the project memory file under "Strategic Direction" and in GitHub Issues (Sprint 2026-W12: #53–#70).

Non-paper improvements are frozen until submission: QC framework (#55), skills enhancements (#57–#59), LLM backends (#63). Future P2 candidates (post-submission): threshold-aware objective for microscope detection, temporal multi-timepoint optimization, additional LLM backends (AWS Bedrock / Azure OpenAI / Vertex AI), model-specific prompt optimization.

## Key Files to Know

| File | Purpose |
|------|---------|
| `src/agenticcre/agent.py` | **AgenticCREAgent** — primary entry; `_parse_tool_output()` normalizes SDK tool result formats; `_process_message()` captures `ToolResultBlock` from `UserMessage.content` |
| `src/agenticcre/sdk_agents.py` | SDK AgentDefinition specialists (biologist / ai-ml-scientist / comp-biologist) |
| `src/agenticcre/hooks.py` | ReasoningCaptureHooks, FileLoggingHooks — SDK hooks + `rebuild_from_tool_calls()` IPC-free fallback |
| `src/agenticcre/mcp/` | 5 MCP servers (prediction, optimization, analysis, discovery, synthesis) wrapping all tool functions |
| `src/agenticcre/sdk/result.py` | ReasoningStep, ReasoningTrace, DesignResult, enums |
| `src/agenticcre/sdk/prompts.py` | TOOL_RISK_CLASSIFICATION, ORGANISM_CONTEXT, EXPERIMENT_OBJECTIVE_TABLE |
| `src/agenticcre/sdk/execution.py` | ExecutionRouter for SLURM routing |
| `src/agenticcre/sdk/tools/` | All 18 tool modules |
| `src/agenticcre/cli/review.py` | **agenticcre review** — turns per-role observation logs into M7 grading artifacts (per-role review MD, summary, CSV). Tight-loop collapse: same tool + identical args + leader-with-reasoning → followers inherit reasoning. **Visibility ≠ scientific performance** (it measures gradeability, not quality). |
| `src/agenticcre/mcp/synthesis_server.py` | `record_step` MCP tool — sub-agent reasoning capture (Option 1). Each sub-agent calls before every non-trivial tool. Tightened protocol: identical-args tight-loop exemption ONLY; per-candidate iteration is NOT a tight loop. |
| `src/agenticcre/cli/stream.py` | StreamingUI — multi-viewer dict, background polling, lead-lock, `ClaudeSDKClient` turn-loop for `AskUserQuestion` |
| `src/agenticcre/cli/ism_viewer.py` | ISMViewer — compact mode, label/timeout params, `_COLUMN_MAP` normalization |
| `docs/architecture/execution-model.md` | Login-node vs SLURM routing diagram |
| `docs/architecture/hook-ipc-modes.md` | Hook IPC options: why `query()` causes "Stream closed" and how `rebuild_from_tool_calls()` works around it |

## Development Notes (Active Gotchas)

- MCP tool names use `mcp__<server>__<tool>` format (e.g., `mcp__prediction__decima_predict`). `_strip_mcp_prefix()` in hooks.py converts MCP names back to bare names for risk lookup.
- `AGENTICCRE_EXECUTION_MODE` (in `slurm_wrapper.py`) values: `slurm` (default), `direct`, `auto`. Set to `direct` when the MCP server already runs on a GPU node to bypass inner SLURM submission (inner jobs fail because `/tmp` job dirs are node-local).
- SLURM scripts must use `SLURM_SUBMIT_DIR` (not `BASH_SOURCE[0]`) to detect repo root — SLURM copies scripts to `/var/spool`.
- `async for msg in query(...)` polling is dead during long blocking tool calls (30-min SLURM jobs yield zero messages). Use `asyncio.create_task()` for any timed side-effect concurrent with the SDK stream.
- Python silently uses the **last** definition when a function is defined twice in the same module (no error). After any rebase touching large files: `grep -n "^async def\|^def " <file> | awk '{print $2}' | sort | uniq -d`.
- `decima_optimize_seeds` manages its own SLURM submission and is intentionally **absent** from `SLURM_ELIGIBLE_TOOLS` in `execution.py`. Follow with `decima_optimize_seeds_wait(run_id)`.
- `AGENTICCRE_SLURM_OUTPUT_DIR` must be a shared NFS path so login node (polling) and GPU nodes (writing) access the same CSVs. Defaults to `.` and may fail silently if unset.
- `cellxgene_census.get_anndata()` `adata.var.index` is **positional, not Ensembl**. Always run `adata.var_names = adata.var["feature_id"]` immediately after `get_anndata`. Also: `column_names=` kwarg is deprecated; use `obs_column_names` + `var_column_names`.
- **Census version pinning**: always pass an explicit dated LTS string (`census_version="2025-11-08"`), never `"stable"` or `"latest"`. Override via `AGENTICCRE_CENSUS_VERSION`.
- Claude Agent SDK delivers MCP tool results in **three formats**: `dict`, `str` (JSON, most common in real `query()`), or `list` of content blocks `[{"type":"text","text":"...JSON..."}]`. Always use `_parse_tool_output()` in `agent.py` — never `isinstance(tool_output, dict)` alone.
- **`ToolResultBlock` appears inside `UserMessage.content`**, not as a top-level message. `_process_message()` must handle the `UserMessage` branch — checking only `AssistantMessage` misses all tool results in `query()` mode.
- **`AskUserQuestion` is a deferred tool** — the agent must load it via `ToolSearch` before the first call, otherwise the call resolves to "tool not found" even when permitted. Use `ToolSearch(query="select:AskUserQuestion", max_results=1)` first. The Census disambiguation protocol in `sdk/prompts.py` (PR #172) mandates this sequence explicitly. When validating prompt-driven AskUserQuestion behavior in dry-runs, the agent goal must be permissive (state the biological objective only); a goal that prescribes a tool plan (e.g., "make one refined call with broader `contains=`") will override the system-prompt gate and silently skip the clarification.
- **`AskUserQuestion` in `query()` / one-shot mode always receives empty answer** — the Claude subprocess stdin is the stream-JSON protocol pipe, not a terminal. Use `ClaudeSDKClient` bidirectional mode with a turn-loop (see `StreamingUI.run_agent()`).
- Claude Code skill `.md` files with `` !`command` `` pre-fetch patterns run via a **separate `bwrap` sandbox** that ignores `sandbox.enabled: false`. On RHEL8 HPC, these fail silently with `pivot_root: Invalid argument`. Fix: replace `` !`backtick` `` with explicit Bash calls in a Step 0 "Gather Context" block. Skill files live in **3 locations** — all must be updated: `~/.claude/commands/`, `~/.claude/plugins/cache/`, `~/.claude/plugins/marketplaces/`.
- Logging session dirs land at `logs/session_YYYYMMDD_HHMMSS_{id}/`.
- Set `max_tool_time=600` in `AgenticCREClient` for long optimizations (`decima_optimize` 100 iters can take 10+ min). Agentic SLURM runs need 6+ hours, not 2.
- **Before `git commit`, run `git diff --cached --name-only`** and verify the staged file list matches every file the commit message describes. `Edit`-tool changes are NOT auto-staged — `git commit` will silently succeed without them. Especially dangerous when the commit also includes many auto-staged `git mv` renames, which crowd out modified-file entries in `git status` output. (See: PR #147 originally shipped without its CLAUDE.md edits because of this; required a rebase amendment.)
- **`agenticcre review` tight-loop rule**: the collapse exemption (same tool, identical args → followers inherit reasoning) applies ONLY to truly identical repeated calls. Per-candidate iteration — even with the same tool name — must produce an independent `record_step` per call. Collapsing those would inflate visibility artificially. The comp-biologist prompt has a per-candidate-iteration addendum spelling this out.
- **`has_blocking_issues` gate (comp-biologist)** is deterministic: `True` iff at least one entry in `blocking_issues` has `severity == HIGH` AND a redesign could plausibly fix it. Judgement calls, "the run was OK overall", or recording an issue as a caveat do NOT override this rule. The "uniform endogenous weakness" pattern (predictor cannot discriminate across the panel) records as `model_resolution_uniform` MEDIUM — does NOT fire blocking. Background: pre-fix runs diverged True+47 vs False+0 on identical input (jobs 32797549 vs 32956440); deterministic rule landed in PR #139.
- **`distance_to_tss` in the Zebrahub-Multiome V3 peak cache is ABSOLUTE** (peak-center → TSS, always positive). Never filter with `distance_to_tss < 0` to get upstream peaks — that returns the empty set. `peaks_from_de_genes` (PR #166) handles this internally via GTF strand lookup and exposes the resolved direction in the per-peak `side` field (`upstream` / `downstream` / `different_chrom`). When working with the raw cache CSV, do the strand lookup yourself.
- **Endogenous MHB enhancer activity ceiling ≈ T 0.2 on DanioDecima** (Zebrahub Decima ceiling for endogenous reaches ~T 0.2 too); ISM/AutoDesign synthetic sequences reach T ≈ 7.0 (~30× higher). This is the expected biological floor — not a model pathology, not a pipeline bug. It is the central result that motivates the optimization step. Don't flag low endogenous T as a failure. DanioCell and Zebrahub Decima agree only on the top-3 endogenous picks by activity; log-gap signs flip on the majority of the panel.
- **Biologist agent live runs emit a custom candidate schema** that diverges from the canonical `CandidateSequence` dataclass. The v2 agent writes a Python helper that populates top-level fields (`anchor_gene`, `chrom`, `start`, `end`, `candidate_type`, `atac_peak_score`, `distance_to_tss`) plus a rich `provenance` dict instead of `gene` / `coords` / `peak_metadata`. Downstream consumers must handle both forms (see `scripts/biologist_peaks_distal/03_validate_candidates_daniodecima.py` `_candidate_row` for the dual-schema reader pattern). Open orchestration-side issue: agent's report-construction code should be aligned with `CandidateSequence`.

## Git Worktree Workflow

This project uses git worktrees for parallel development on multiple branches.

**Don't rebase constantly.** Only rebase a feature branch when: opening a PR, you need changes from `main`, or there are conflicts you want to resolve early.

```bash
# Main worktree: pull frequently
cd /path/to/main-worktree && git pull origin main

# Feature worktree: fetch often, rebase only when needed
cd /path/to/feature-worktree
git fetch origin
git log --oneline HEAD..origin/main          # how far behind
git log origin/main..HEAD                    # commits unique to this branch (reliable)
git rebase origin/main                       # only if needed
```

Note: `git rev-list --left-right --count origin/main...HEAD` can show misleading "N ahead" for merge-commit-merged branches (not rebase). Use `git log origin/main..HEAD` — empty means truly nothing ahead.

**Don't** rebase after every PR merge (too much churn). **Don't** merge `main` into feature branches (messy history).

When working in a feature branch worktree:
1. Check if branch is significantly behind `main` before major work
2. Suggest rebasing if there might be conflicts with recent `main` changes
3. Before creating a PR, remind to rebase onto `origin/main`

### Documentation output rule (worktree → main)

When a session in a **feature-branch worktree** (anything other than the root `agenticCRE/` main-tracking worktree) produces:
- `.md` analysis/report files
- `.pptx` slide decks (e.g., output of `/generate-slides`, `/prep-report`)
- Lessons-learned, architecture, reference, or handoff docs

**Always pause and ask the user: "Should we move this `.md` / `.pptx` to the main branch?"**

Rationale: Without this prompt, documentation and slide decks accumulate in feature-branch worktrees and become hard to find later. Main should be the single source of truth for shared documentation.

Output that **does** belong in the worktree (don't ask):
- Run artifacts (trajectory CSVs, figures generated as part of an experiment)
- Worktree-local working notes (`docs/weekly/`, `.worktree-context.md` — already gitignored)
- Branch-scoped scratch that is intentionally isolated

When unsure, ask. Cost of asking is one extra prompt; cost of silently leaving a paper-ready document in the wrong worktree is finding it months later.

### Artifact promotion rule (worktree → main at PR time)

When wrapping up a feature worktree / opening a PR, run the finish-worktree skill (`scripts/sync_worktree_artifacts.py`) to promote durable knowledge onto the **feature branch** so the PR carries it into `main`:
- **Analysis docs** — theme README local in `analysis/<theme>/README.md`; cross-cutting lessons → `docs/`.
- **Curated headline figures** → `analysis/<theme>/figures/`.
- **Small design bundles** (`final_sequences.fasta`, `master_report.*`, `ranked_candidates.csv`) → `analysis/<theme>/sequences/`.

Heavy regenerable data (npz / h5ad / large CSV / SLURM logs) stays gitignored in the worktree under `analysis/<theme>/outputs/` (rule: `analysis/*/outputs/`) and is recorded in the theme README with a regen command.

Promotion **copies** (never moves) artifacts; worktrees are **never** deleted.

Spec: `docs/superpowers/specs/2026-06-11-worktree-artifact-promotion-design.md`.
