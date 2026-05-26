# Handoff for Critical Review — Mammalian Human/Mouse Track

Generated: 2026-05-25  
Worktree used: `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-mammalian`  
Current state when written: all mammalian PRs merged to `origin/main`; local worktree was synced clean after PR #164.

## Executive summary

This handoff covers the mammalian parallel-track implementation for human and mouse CRE design. The work adds:

1. Human/mouse annotation and Census helpers.
2. Mammalian SDK wrappers around gReLU, Census, known-CRE lookup, and native HF Decima prediction.
3. A dedicated mammalian MCP server and global registration.
4. Runtime agent access to the mammalian MCP namespace.
5. A native `Genentech/decima-model` loader following the HuggingFace model card.
6. Pre-ISM dry-run logs for human hepatocyte and mouse pancreatic beta-cell examples.

The highest-priority review areas are:

- `src/agenticcre/agent.py` — allowed-tool whitelist now includes `mcp__mammalian__*`.
- `src/agenticcre/sdk_agents.py` and `src/agenticcre/sdk/prompts.py` — runtime prompt routing now prefers mammalian wrappers for human/mouse.
- `src/agenticcre/mcp/mammalian_server.py` — new MCP server and optimization routing logic.
- `src/agenticcre/sdk/tools/mammalian_tools.py` — high-level mammalian dispatch behavior.
- `src/agenticcre/oracles/mammalian_decima.py` — native HF Decima loader.
- `src/agenticcre/tools/census_tools.py` — zero-count categorical label fix discovered during dry-run.

---

## PR timeline and what landed where

### Phase stack / consolidation

| PR | Title | Status | Purpose |
|---|---|---:|---|
| #150 | `feat(mammalian): bootstrap parallel-track skeleton` | merged to `main` | Phase 1 skeleton: packages, Decima env guard, initial tests. |
| #151 | `feat(mammalian): add known-CRE annotation lookups` | stacked merge | Phase 2 history branch; actual main landing later through #157. |
| #152 | `feat(mammalian): add Census atlas helpers` | stacked merge | Phase 3 history branch; actual main landing later through #157. |
| #154 | `feat(mammalian): add SDK tool wrappers` | stacked merge | Phase 4 history branch; actual main landing later through #157. |
| #156 | `feat(mammalian): harden Decima HF loader and env docs` | stacked merge | Phase 5 history branch; actual main landing later through #157. |
| #157 | `feat(mammalian): consolidate phases 2-5 onto main` | merged to `main` | Consolidated Phases 2–5 because earlier PRs merged into stack branches, not `main`. |
| #158 | `docs(mammalian): add workflow skill documents` | merged to `main` | Phase 6 mammalian workflow docs / SKILL blueprint. |
| #161 | `fix(mammalian): use native Decima HF loader` | merged to `main` | Corrected Decima loader to use native `decima.model.lightning.LightningModel` + `hf_hub_download`. |
| #162 | `feat(mammalian): add and register MCP server` | merged to `main` | Phases 7–8: mammalian MCP server, global registration, stdio runner. |
| #163 | `feat(mammalian): enable agent runtime access` | merged to `main` | Makes live `AgenticCREAgent` able to call `mcp__mammalian__*`; prompt/risk/hook wiring. |
| #164 | `fix(census): drop zero-count celltype categories` | merged to `main` | Fix discovered during mouse dry-run: Census categoricals included zero-count labels. |

Review tip:

```bash
gh pr view 157 --web
gh pr view 158 --web
gh pr view 161 --web
gh pr view 162 --web
gh pr view 163 --web
gh pr view 164 --web
```

For code review, focus on the final files on `main`, not only individual PRs, because #157 consolidated earlier stacked work.

---

## Files added/edited by subsystem

### 1. Mammalian Decima oracle

Files:

```text
src/agenticcre/oracles/__init__.py
src/agenticcre/oracles/mammalian_decima.py
docs/envs/grelu-decima-hf.md
scripts/envs/create_grelu_decima_hf.sh
tests/unit/mammalian/test_mammalian_decima_loader.py
tests/integration/test_mammalian_decima_smoke.py
```

Current behavior:

- Loads `Genentech/decima-model` via the native HF model-card pattern:

```python
from decima.model.lightning import LightningModel
from huggingface_hub import hf_hub_download

ckpt_path = hf_hub_download(repo_id="Genentech/decima-model", filename="rep0.ckpt")
model = LightningModel.load_from_checkpoint(ckpt_path)
model.eval()
```

- Supports `.safetensor(s)` via:

```python
LightningModel.load_safetensor(path)
```

- Requires:

```text
CONDA_DEFAULT_ENV == "gReLu-decima-hf"
```

- Supports HF options:
  - `revision`
  - `cache_dir`
  - `token`
  - `local_files_only`

Critical review questions:

- Does `pip install decima` in `scripts/envs/create_grelu_decima_hf.sh` actually install the correct package/version on the cluster?
- Does `LightningModel.load_from_checkpoint(rep0.ckpt)` work on an actual GPU/CPU node with the downloaded HF file?
- Should the environment be renamed? It is still called `gReLu-decima-hf`, but the Decima loader no longer depends on gReLU directly.
- Mouse Decima is not enabled. The user noted mouse checkpoints exist in the Genentech gReLU model zoo. Exact mouse repo/filename/task metadata still need validation before enabling.

---

### 2. Known-CRE annotation lookup

Files:

```text
src/agenticcre/annotations/__init__.py
src/agenticcre/annotations/gene_coords.py
src/agenticcre/annotations/encode_screen.py
src/agenticcre/annotations/ncbi_rfe.py
tests/unit/mammalian/test_gene_coords.py
tests/unit/mammalian/test_encode_screen.py
tests/unit/mammalian/test_ncbi_rfe.py
tests/unit/mammalian/test_known_cres.py
tests/fixtures/mammalian/encode_screen_sox2.json
tests/fixtures/mammalian/ncbi_rfe_sox2.gb
```

Main API:

```python
from agenticcre.annotations import fetch_known_cres

fetch_known_cres(
    gene_symbol="SOX2",
    species="human",
    sources=["encode_screen", "ncbi_rfe"],
    window_kb=100,
)
```

Returns a pandas DataFrame with columns:

```text
source, cre_id, chrom, start, end, biotype, evidence
```

Critical review questions:

- `gene_coords.py` uses NCBI Gene summaries to infer TSS windows. Confirm coordinate conventions (`ChrStart`, `ChrStop`, 0/1-based handling) against NCBI docs.
- `encode_screen.py` uses a defensive payload for SCREEN. Needs live endpoint validation; mocked tests pass but field names/API behavior may drift.
- `ncbi_rfe.py` parses GenBank `regulatory` features from an `efetch` interval. Review feature-coordinate mapping relative to fetched window.
- Entrez throttling is simple process-local throttling; review if concurrent calls could exceed NCBI policy.

---

### 3. Mammalian atlas/Census helpers

Files:

```text
src/agenticcre/data/mammalian_atlases.py
src/agenticcre/data/__init__.py
src/agenticcre/tools/census_tools.py
tests/unit/mammalian/test_mammalian_atlases.py
tests/unit/test_census_tools.py
```

Main helpers:

```python
normalise_mammalian_organism(...)
to_census_organism(...)
to_census_api_organism(...)
to_grelu_organism(...)
resolve_celltype(...)
tissue_to_celltypes(...)
list_tissues(...)
```

Important change:

- `agenticcre.data.__init__` was made lazy to avoid importing `profile_computer` and SciPy/HiGHS just to access `agenticcre.data.mammalian_atlases`.

Dry-run-discovered bug fixed in #164:

- `cellxgene_census.get_obs()` columns can be categorical.
- `value_counts()` included unused categories with `n_cells=0`.
- This caused a mouse pancreas query with `contains="beta"` to return zero-count `alpha-beta T cell` labels.
- Fix: drop `counts[counts > 0]` before `contains` filtering and emit explicit no-match guidance.

Critical review questions:

- The no-match guidance is string-based. Should synonym logic be added for common labels (`beta cell` → `type B pancreatic cell`, `alpha cell` → `pancreatic A cell`, `delta cell` → `pancreatic D cell`)?
- `list_tissues()` does a Census obs load; ensure this is acceptable performance-wise.
- `resolve_celltype()` uses dominance heuristics. Review thresholds and whether `dominant_fraction >= 0.7` is appropriate.

---

### 4. Mammalian SDK tools

Files:

```text
src/agenticcre/sdk/tools/mammalian_tools.py
tests/unit/mammalian/test_mammalian_tools.py
```

Main functions:

```python
mammalian_predict(...)
mammalian_optimize(...)
mammalian_known_cres(...)
mammalian_list_celltypes(...)
```

Behavior:

- Human/mouse organism normalization lives in `mammalian_atlases.py`.
- gReLU models delegate to existing `grelu_*` wrappers.
- Decima prediction delegates to `MammalianDecimaLoader`.
- Decima optimization is explicitly not implemented in v1.
- Mouse CATlas/MPRA/Decima rejected.
- Borzoi adds construct metadata (`AAVS1_human` / `Rosa26_mouse`) but does not synthesize full 524 kb flanks.

Critical review questions:

- `mammalian_optimize(model="borzoi")` reports safe-harbor metadata but does not construct a real 524 kb sequence. This is scientifically important: a run without real flanks may be a pipeline/debug candidate, not wet-lab-ready.
- Mammalian SDK tools are not registered in `src/agenticcre/sdk/tools/registry.py` as global SDK registry tools. MCP works without this, but direct `handle_tool_call("mammalian_predict", ...)` may not. Decide whether this should be added.
- `mammalian_predict(..., model="decima")` passes only `checkpoint`; selecting `filename` is currently done via `checkpoint="repo::filename"`. Review whether this API is sufficiently clear.

---

### 5. Mammalian MCP server and registration

Files:

```text
src/agenticcre/mcp/mammalian_server.py
src/agenticcre/mcp/__init__.py
src/agenticcre/mcp/server_runner.py
tests/unit/mammalian/test_mammalian_server.py
tests/unit/test_mcp_servers.py
tests/unit/test_imports.py
```

New MCP server key:

```text
mammalian
```

Exposed tools:

```text
mcp__mammalian__mammalian_predict
mcp__mammalian__mammalian_optimize
mcp__mammalian__mammalian_known_cres
mcp__mammalian__mammalian_list_celltypes
```

`create_all_servers()` and `get_stdio_mcp_configs()` now include:

```python
"mammalian"
```

Optimization routing detail:

- `mammalian_optimize_mcp()` routes gReLU optimization through the existing `grelu_optimize` SLURM path, rather than adding a new `mammalian_optimize` SLURM runner tool.
- For Decima optimization, it falls back to SDK wrapper behavior, which raises `NotImplementedError`.

Critical review questions:

- Review `mammalian_server._mammalian_to_grelu_optimize_payload()`: it uses internal helpers from `mammalian_tools.py` (`_normalise_model`, `_validate_model_organism`, `_resolve_borzoi_construct_metadata`). This is pragmatic but uses private helpers.
- Confirm whether mammalian optimization should be a separate SLURM-eligible tool or continue routing through `grelu_optimize`.
- Confirm that `execute_with_slurm("grelu_optimize", payload)` preserves all needed metadata and artifacts.

---

### 6. Runtime Agent integration

Files:

```text
src/agenticcre/agent.py
src/agenticcre/hooks.py
src/agenticcre/sdk/prompts.py
src/agenticcre/sdk_agents.py
tests/unit/test_agent.py
tests/unit/test_hooks.py
tests/unit/test_sdk_agents.py
tests/unit/test_schema_utils.py
```

Important: these are the original “hotspot” orchestration files. They were intentionally avoided during early phases, then touched only after user approval because they are required for live Agent usage.

Key changes:

- `AgenticCREAgent._build_options()` now includes:

```python
"mcp__mammalian__*"
```

- Risk tiers now include:

```python
"mammalian_optimize": "HIGH"
"mammalian_predict": "MEDIUM"
"mammalian_list_celltypes": "LOW"
"mammalian_known_cres": "LOW"
```

- Hook categorization now maps:

```text
mammalian_optimize      -> DESIGN
mammalian_predict       -> VALIDATION
mammalian_known_cres    -> DISCOVERY
mammalian_list_celltypes -> EXPLORATION
```

- Human/mouse prompt text now prefers mammalian wrappers.
- Role agents now receive mammalian tools:

```text
biologist-agent:
  mammalian_list_celltypes
  mammalian_known_cres
  mammalian_predict

ai-ml-scientist-agent:
  mammalian_predict
  mammalian_optimize
  mammalian_list_celltypes
  mammalian_known_cres

comp-biologist-agent:
  mammalian_predict
  mammalian_list_celltypes
```

Critical review questions:

- Does adding `mcp__mammalian__*` to allowed tools create any unintended permission exposure?
- Should the orchestrator directly call mammalian lookup tools, or always delegate? Current prompt says lookup-style tools may be called directly.
- Does the role-agent prompt over-specify mammalian behavior compared with the role-based philosophy?
- Does the current tool selection for human hepatocyte default to Borzoi too strongly? Should it ask whether user means primary hepatocyte expression vs HepG2 MPRA?

---

### 7. Mammalian skill docs

Files:

```text
src/agenticcre/skills/mammalian/SKILL.md
src/agenticcre/skills/mammalian/README.md
src/agenticcre/skills/mammalian/__init__.py
src/agenticcre/skills/mammalian/design-human-cre.md
src/agenticcre/skills/mammalian/design-mouse-cre.md
src/agenticcre/skills/mammalian/model-selection-mammalian.md
tests/unit/mammalian/test_mammalian_skill_docs.py
tests/unit/test_skills_loader.py
```

Status:

```yaml
status: not-yet-integrated
```

Therefore:

```python
load_skill("mammalian") == ""
```

The mammalian docs are discovery/review documentation, not injected prompt text. Runtime routing is currently handled by `sdk/prompts.py` and `sdk_agents.py`, not by loading the mammalian skill.

Critical review questions:

- Should `mammalian/SKILL.md` remain `not-yet-integrated`, or be promoted to `production` once reviewed?
- If promoted, should prompt duplication between `sdk/prompts.py`, `sdk_agents.py`, and mammalian skill docs be reduced?

---

## Dry-run/debug artifacts

Dry-run logs are local artifacts under:

```text
logs/mammalian_pre_ism_dry_runs/
```

Index:

```text
logs/mammalian_pre_ism_dry_runs/pre_ism_run_index.json
```

### Human hepatocyte pre-ISM dry-run

Session:

```text
logs/mammalian_pre_ism_dry_runs/session_20260523_154913_28943542
```

Observed tool sequence:

```text
1. ToolSearch
2. mcp__mammalian__mammalian_list_celltypes
```

Tool args:

```json
{
  "organism": "human",
  "model": "census",
  "contains": "hepatocyte",
  "max_rows": 10
}
```

Result summary:

```text
hepatocyte                         122,143 cells
periportal region hepatocyte        90,251 cells
centrilobular region hepatocyte     47,737 cells
midzonal region hepatocyte          22,063 cells
```

Agent reasoning outcome:

- Correctly uses mammalian MCP namespace.
- Chooses Borzoi as real design model for primary hepatocyte expression/regulatory readout.
- Does not call optimization.
- Skips known-CRE lookup because no gene was supplied.

### Mouse pancreatic beta-cell pre-ISM dry-run, initial

Session:

```text
logs/mammalian_pre_ism_dry_runs/session_20260523_155006_ff615838
```

Initial query:

```json
{
  "organism": "mouse",
  "model": "census",
  "tissue": "pancreas",
  "contains": "beta",
  "max_rows": 10
}
```

This exposed the zero-count categorical bug, fixed in #164.

### Mouse pancreatic beta-cell pre-ISM dry-run, refined after fix

Session:

```text
logs/mammalian_pre_ism_dry_runs/session_20260523_161450_3a568c91
```

Observed tool sequence:

```text
1. ToolSearch
2. mcp__mammalian__mammalian_list_celltypes  # contains="beta"
3. mcp__mammalian__mammalian_list_celltypes  # contains="pancreatic"
```

The agent recovered after no `beta` match and selected:

```text
type B pancreatic cell       127,288 cells  # beta target
pancreatic A cell             45,888 cells  # alpha off-target
pancreatic D cell             27,936 cells  # delta off-target
```

Agent reasoning outcome:

- Correctly detects Census nomenclature issue.
- Refines query to `contains="pancreatic"`.
- Identifies `type B pancreatic cell` as likely beta-cell label.
- Names `pancreatic A cell` and `pancreatic D cell` as off-targets.
- Chooses Borzoi mouse as real design model.
- Does not call optimization.

Inspect logs:

```bash
python - <<'PY'
import json
from pathlib import Path

session = Path("logs/mammalian_pre_ism_dry_runs/session_20260523_161450_3a568c91")
for line in (session / "observation_log.jsonl").read_text().splitlines():
    rec = json.loads(line)
    print("\nSTEP", rec["step"], rec["tool"], rec["risk_tier"], rec["success"])
    print("ARGS:", rec["args_summary"])
    print("REASONING:", rec["reasoning"][:500])
PY
```

Note: Claude SDK emitted repeated `Stream closed` hook callback warnings during dry-runs. The run completed; `observation_log.jsonl` was rebuilt from message-stream tool calls. For reasoning review, use `observation_log.jsonl` rather than only `reasoning_trace.json`.

---

## Test commands used

### Targeted mammalian/runtime suite

```bash
module load anaconda
module load data.science
conda activate gReLu
export LD_LIBRARY_PATH="${CONDA_PREFIX}/lib:/usr/lib/jvm/jre/lib/amd64/server:/usr/lib/jvm/jre/amd64:${LD_LIBRARY_PATH:-}"
bash -n scripts/envs/create_grelu_decima_hf.sh
TEST_MODE=fast PYTHONPATH=src pytest \
  tests/unit/test_agent.py \
  tests/unit/test_hooks.py \
  tests/unit/test_sdk_agents.py \
  tests/unit/test_schema_utils.py \
  tests/unit/mammalian \
  tests/unit/test_mcp_servers.py \
  tests/unit/test_synthesis_server.py \
  tests/unit/test_imports.py \
  tests/unit/test_skills_loader.py \
  tests/unit/test_grelu_tools.py \
  tests/unit/test_census_tools.py \
  tests/integration/test_mammalian_decima_smoke.py \
  -q
```

Latest targeted result before the dry-run bug fix: `378 passed, 1 skipped`.

### Census regression subset after #164

```bash
TEST_MODE=fast PYTHONPATH=src pytest \
  tests/unit/test_census_tools.py \
  tests/unit/mammalian/test_mammalian_tools.py \
  tests/unit/mammalian/test_mammalian_atlases.py \
  tests/unit/mammalian/test_mammalian_server.py \
  tests/unit/test_agent.py \
  tests/unit/test_sdk_agents.py \
  tests/unit/test_hooks.py \
  -q
```

Latest result: `168 passed`.

### Full unit-suite caveat

A full `TEST_MODE=fast PYTHONPATH=src pytest tests/unit -q` surfaced pre-existing stale assertions unrelated to mammalian runtime access:

1. `tests/unit/test_coda_tools.py` expects deprecated CODA tools to be globally registered, but registry intentionally no longer registers CODA by default.
2. `tests/unit/test_construct_registry.py` expected 3 insertion sites, but `AAVS1_human` and `Rosa26_mouse` now make 5.

Do not interpret those failures as mammalian-track regressions without first reviewing whether the tests should be updated.

---

## Known limitations / review-critical caveats

1. **No real ISM was run.** Dry-runs stopped before optimization.
2. **Borzoi flanking is not solved.** The mammalian wrapper reports safe-harbor metadata but does not synthesize real 524 kb AAVS1/Rosa26 flanks.
3. **Human Decima real load not validated in this session.** Unit tests mock native Decima + HF download; integration smoke is skipped unless `TEST_MODE=full` and `CONDA_DEFAULT_ENV=gReLu-decima-hf`.
4. **Mouse Decima not enabled.** User notes mouse Decima checkpoints exist in the Genentech model zoo; exact repo/filename/task metadata still need validation.
5. **Mammalian tools not in SDK global registry.** MCP path works; direct `handle_tool_call("mammalian_...")` may not unless registry is extended.
6. **SCREEN and NCBI live annotation APIs need smoke tests.** Current tests are mocked.
7. **Census label synonyms are not automated.** The dry-run showed `beta` → no match, while `pancreatic` exposes `type B pancreatic cell`. Consider a synonym layer for common endocrine labels.
8. **`ToolSearch` appears in observation logs.** The Claude SDK/CLI used `ToolSearch` to load schema references even though the explicit allowed set was constrained. Review whether this is acceptable/noisy.

---

## Suggested critical-review checklist

### Correctness

- [ ] Does the agent truly have permission to call `mcp__mammalian__*` in live runs?
- [ ] Do role agents have only appropriate mammalian tools?
- [ ] Is `mammalian_optimize` routed through SLURM safely?
- [ ] Are human-only model constraints correctly enforced?
- [ ] Are mouse constraints correctly enforced?
- [ ] Are Decima env errors actionable and accurate?

### Scientific validity

- [ ] Is Borzoi default appropriate for primary human hepatocyte expression?
- [ ] Should hepatocyte prompt ask primary hepatocyte vs HepG2 MPRA before choosing Borzoi?
- [ ] Is beta-cell label recovery (`type B pancreatic cell`) adequate?
- [ ] Should known-CRE lookup be suggested for specific genes only, or should it propose canonical genes automatically?
- [ ] Is AAVS1/Rosa26 reporting clear enough given missing real 524 kb flank synthesis?

### Robustness

- [ ] Live smoke test `mammalian_list_celltypes` for human and mouse.
- [ ] Live smoke test `mammalian_known_cres` for one human gene and one mouse gene.
- [ ] Full `gReLu-decima-hf` env creation and real `MammalianDecimaLoader().load()`.
- [ ] Confirm no unintended heavy model load during lookup-only flows.
- [ ] Confirm `observation_log.jsonl` contains meaningful reasoning for mammalian tools.

### API / maintainability

- [ ] Decide whether to register mammalian tools in `sdk/tools/registry.py`.
- [ ] Decide whether to promote `src/agenticcre/skills/mammalian/SKILL.md` from `not-yet-integrated` to `production`.
- [ ] Consider extracting model-zoo discovery into a separate future feature.
- [ ] Consider adding a synonym resolver in `mammalian_atlases.py` or `census_tools.py`.

---

## Exact commands for reviewer to reproduce pre-ISM dry-run style

The dry-run was done by constructing `AgenticCREAgent` with safe allowed tools only. A reviewer can either inspect the existing sessions above or rerun a similar script with:

```python
options.allowed_tools = [
    "Task",
    "AskUserQuestion",
    "Read",
    "mcp__synthesis__record_step",
    "mcp__mammalian__mammalian_list_celltypes",
    "mcp__mammalian__mammalian_known_cres",
    "mcp__mammalian__mammalian_predict",
]
```

Do **not** include:

```text
mcp__mammalian__mammalian_optimize
mcp__optimization__*
```

if the goal is to stop before ISM.

---

## Current status at handoff

- Mammalian phases 1–8 are merged to `main`.
- Native Decima loader correction is merged to `main`.
- Runtime agent mammalian access is merged to `main`.
- Census zero-count category fix is merged to `main`.
- No open mammalian/census/Decima PRs at last check.
- Local dry-run artifacts exist under `logs/mammalian_pre_ism_dry_runs/` in the mammalian worktree.
