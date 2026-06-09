# MHB Demo Agent Pipeline — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make `AgenticCREAgent` natively run the 4-step MHB@16hpf demo — biologist candidates → DanioDecima specificity/activity profiles → a same-seed multi-objective ISM sweep (parallel SLURM) → comp-bio profiles for **all** sequences → a Pareto front + the agent's own ranked judgement in the master report.

**Architecture:** The agent is a linear 3-role disk-handoff pipeline (orchestrator → biologist → ai-ml-scientist → comp-biologist → `_assemble_master_report`). Today it runs **one** objective/seed and the master report is a deterministic packer with no cross-sequence math. This plan adds (a) a `target_only` objective, (b) a per-seed `objective_mode` so one `decima_optimize_seeds` call fans out a seed×objective grid over SLURM, (c) a Pareto/ranking tool ported from the standalone `pareto_master_mhb` scripts, (d) schema + orchestration + prompt changes so the comp-biologist profiles both streams and the master report carries a Pareto front + the agent's ranked picks, and (e) a uniform re-score pass + a demo launcher.

**Tech Stack:** Python 3.10 (gReLu conda env), `claude-agent-sdk` MCP tools (`@tool` + `create_sdk_mcp_server`), dataclasses in `sdk/result.py`, pytest (`TEST_MODE=fast` mock path). DanioDecima on GPU via SLURM (`decima_optimize`).

**Decisions locked (2026-06-09):** objectives `{log_gap, simple, target_only(new)}`; seeds = 1 random + 1 endogenous (top biologist candidate via `start_sequence`), same seed across objectives → 2×3 = 6 ISM runs; insertion site `chr4 MHB_default`; 100 iterations; ~10–12 candidates carried forward; uniform re-score pass before Pareto = **yes**; Pareto = a reusable MCP **tool**; final ranking owned by the **orchestrator**.

**Run all tests with:** `cd <repo>; source scripts/activate_grelu.sh; TEST_MODE=fast pytest <path> -x -q` (the bwrap sandbox fails on this RHEL8 host — run with `dangerouslyDisableSandbox` if a command hits `pivot_root: Invalid argument`).

---

## Output persistence (scratch / results) — REQUIRED

Every run writes to a single durable, **shared-NFS** run directory — nothing important is left in a transient CWD (the memory gotcha: `AGENTICCRE_SLURM_OUTPUT_DIR` defaults to `"."`, which can be invisible to GPU nodes and lost on cleanup).

- **`RESULTS_ROOT`** (env `AGENTICCRE_MHB_RESULTS_ROOT`, default **`/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results`**, both verified writable) — shared NFS so the login node (polling) and GPU nodes (writing) see the same files. The repo's gitignored `results/` is an acceptable alternative target.
- **Per-run dir:** `$RESULTS_ROOT/mhb_16hpf_demo/<run_id>/` (run_id = timestamp+uuid, never overwritten), laid out as:

```
$RESULTS_ROOT/mhb_16hpf_demo/<run_id>/
├── ism_csv/                                  # ← AGENTICCRE_SLURM_OUTPUT_DIR
│   ├── seed_0_log_gap_<celltype>_<ts>_optimization.csv   # ISM trajectory, 1 per (seed,objective)
│   ├── seed_1_simple_<celltype>_<ts>_optimization.csv
│   └── ...                                                # 6 CSVs for the 2 seeds × 3 objectives grid
└── session_<ts>_<id>/                        # ← agent log_dir (FileLoggingHooks)
    ├── biologist_report.json, ml_prediction_report.json, interpretation_report.json
    ├── master_report.{json,md}               # contains sequences in JSON
    ├── ranked_candidates.csv                 # NEW (Task 7): full rank_pareto table
    ├── final_sequences.fasta                 # NEW (Task 7): every ranked seq (endogenous + all ISM designs)
    └── reasoning_trace.json, transcript.md, observation_log.jsonl, ...
```

- **Guarantee:** the ISM trajectory CSVs (`ism_csv/*.csv`) **and** the final designed sequences (`final_sequences.fasta` + `ranked_candidates.csv`, plus the embedded sequences in `master_report.json`) both persist on scratch/NFS, independent of the git worktree, and survive worktree cleanup. The launcher (Task 11) sets `AGENTICCRE_MHB_RESULTS_ROOT`, points `AGENTICCRE_SLURM_OUTPUT_DIR` at `…/<run_id>/ism_csv/`, and passes `log_dir=…/<run_id>/` to `AgenticCREAgent.run`.

---

## File Structure

| File | Responsibility | Change |
|---|---|---|
| `src/agenticcre/tools/zebrafish_decima_tools.py` | DanioDecima ISM/SA optimizers + objective scoring | Add `target_only`; make unknown-objective fail loud |
| `src/agenticcre/mcp/optimization_server.py` | `decima_optimize_seeds` MCP tool | Per-seed `objective_mode`; add `target_only` to enums; objective in CSV path |
| `src/agenticcre/sdk/tools/pareto_tools.py` | **NEW** — Pareto front + picks + MHB-grammar score (ported from `scripts/pareto_master_mhb/02,05`) | Create |
| `src/agenticcre/mcp/analysis_server.py` | analysis MCP server | Register new `pareto_rank` tool |
| `src/agenticcre/sdk/result.py` | role + master report dataclasses | `MasterReport` Pareto/ranking fields; `InterpretationReport` per-sequence profile builder |
| `src/agenticcre/agent.py` | orchestrator parent | Build candidate union + call Pareto in `_assemble_master_report` |
| `src/agenticcre/sdk_agents.py` | role agent prompts | ML-scientist: objective sweep; comp-bio: profile both streams |
| `src/agenticcre/sdk/prompts.py` | orchestrator prompts | `max→target_only` mapping; master-report Pareto-ranking substep |
| `src/agenticcre/sdk/tools/decima_tools.py` | `decima_predict` dispatcher | Celltype-aware target/background/log_gap (fidelity) |
| `scripts/e2e-tests/zebrafish_mhb_16hpf_demo.py` | **NEW** — production demo launcher | Create |
| `tests/unit/test_pareto_tools.py`, `test_objective_sweep.py`, `test_master_report_pareto.py` | **NEW** tests | Create |
| `$RESULTS_ROOT/mhb_16hpf_demo/<run_id>/` (scratch/NFS, runtime) | durable outputs: `ism_csv/*.csv` (trajectories) + `session_*/{final_sequences.fasta,ranked_candidates.csv,master_report.*}` | persistence target — see "Output persistence" |

**Execution order:** Phase A (objective + sweep) → Phase B (comp-bio union) → Phase C (Pareto + master report) → Phase D (fidelity + re-score) → Phase E (launcher). Phases A and C are independent and can be parallelized across subagents; B depends on nothing; D depends on C's tool; E depends on all.

---

## Phase A — Multi-objective same-seed ISM sweep (Step 2 gap)

### Task 1: Add the `target_only` objective + fail-loud on unknown

**Files:**
- Modify: `src/agenticcre/tools/zebrafish_decima_tools.py` (`_compute_objective` ~1097-1128; ISM objective dispatch ~688; FastSeqProp hard-eval ~2190-2203)
- Modify: `src/agenticcre/mcp/optimization_server.py:300-306` (enum) and the `decima_optimize` tool enum
- Modify: `src/agenticcre/sdk/prompts.py:410` (objective table)
- Test: `tests/unit/test_objective_sweep.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_objective_sweep.py
import numpy as np
import pytest
from agenticcre.tools.zebrafish_decima_tools import DanioDecimaDesigner  # adjust to actual class name

def _designer():
    # _compute_objective is pure (no model load); instantiate without _load_model.
    return DanioDecimaDesigner.__new__(DanioDecimaDesigner)

def test_target_only_scores_target_mean():
    d = _designer()
    preds = np.array([5.0, 5.0, 1.0, 1.0])
    score, t, b = d._compute_objective(preds, np.array([0, 1]), np.array([2, 3]),
                                       objective_mode="target_only")
    assert t == pytest.approx(5.0)
    assert score == pytest.approx(5.0)  # target_only ignores background

def test_unknown_objective_raises():
    d = _designer()
    preds = np.array([5.0, 1.0])
    with pytest.raises(ValueError, match="unknown objective_mode"):
        d._compute_objective(preds, np.array([0]), np.array([1]),
                             objective_mode="bogus_mode")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `TEST_MODE=fast pytest tests/unit/test_objective_sweep.py -x -q`
Expected: FAIL — `target_only` currently falls through to `score = target_mean - background_mean` (returns 4.0 not 5.0); `bogus_mode` returns 4.0 instead of raising.

- [ ] **Step 3: Implement — `_compute_objective` (replace lines 1118-1126)**

```python
        if objective_mode == "log_gap":
            score = np.log(target_mean + ratio_epsilon) - np.log(background_mean + ratio_epsilon)
        elif objective_mode == "simple":
            score = target_mean - background_mean
        elif objective_mode == "target_only":
            score = target_mean
        elif objective_mode == "hybrid_ratio" or objective_mode == "hybrid_weighted_ratio":
            score = target_mean / (background_mean + ratio_epsilon)
        else:
            raise ValueError(
                f"unknown objective_mode {objective_mode!r} in _compute_objective; "
                "supported: log_gap, simple, target_only, hybrid_ratio"
            )
```

- [ ] **Step 4: Implement — ISM dispatch (add after the `use_log_gap` block, ~line 692)**

```python
        # Target-only objective: maximize MHB activity, ignore background.
        use_target_only = (objective_mode == "target_only") and not use_temporal
        if use_target_only and verbose:
            print("Using target-only objective: score = target_mean")
```

Then locate the per-step score-assignment block (search the same method for where `use_log_gap` is consumed, i.e. `if use_log_gap:` / `elif use_log_gap` inside the optimization loop) and add a mirrored branch **before** the final fallback:

```python
                elif use_target_only:
                    score = target_mean
```

Also add the same branch to the FastSeqProp hard-eval dispatch (zebrafish_decima_tools.py ~2190-2203), before the `else`:

```python
                    elif objective_mode == "target_only":
                        hard_score = target_mean
```

- [ ] **Step 5: Implement — expose in MCP enums + prompt mapping**

`optimization_server.py:300-303` (and the identical enum on the `decima_optimize` tool):
```python
                "enum": [
                    "simple", "log_gap", "target_only", "similarity_weighted",
                    "min_gap", "hybrid_weighted_ratio", "two_phase",
                ],
```

`prompts.py:410`:
```text
| Objective        | log_gap                   | User requests pure max activity (→target_only) or specificity gap (→simple) |
```

- [ ] **Step 6: Run tests to verify they pass**

Run: `TEST_MODE=fast pytest tests/unit/test_objective_sweep.py -x -q`
Expected: PASS (2 tests).

- [ ] **Step 7: Commit**

```bash
git add src/agenticcre/tools/zebrafish_decima_tools.py src/agenticcre/mcp/optimization_server.py src/agenticcre/sdk/prompts.py tests/unit/test_objective_sweep.py
git commit -m "feat(objective): add target_only objective + fail loud on unknown mode"
```

> **Note for the implementer:** Step 4 requires reading the per-step scoring block (the long ISM method starting ~line 460). Add the `use_target_only` branch in the **same** if/elif chain that already handles `use_log_gap`/`use_min_gap`/etc. Do not guess its exact line — grep `use_log_gap` within the method and mirror its branch.

### Task 2: Per-seed `objective_mode` in `decima_optimize_seeds` (seed×objective fan-out)

**Files:**
- Modify: `src/agenticcre/mcp/optimization_server.py` (seeds[] item schema 268-285; fan-out loop 339-352)
- Test: `tests/unit/test_objective_sweep.py` (append)

- [ ] **Step 1: Write the failing test**

```python
# append to tests/unit/test_objective_sweep.py
import asyncio, json
from unittest.mock import patch, AsyncMock
from agenticcre.mcp import optimization_server as opt

def test_decima_optimize_seeds_fans_out_per_seed_objective():
    captured = []
    async def fake_exec(tool_name, args):
        captured.append(dict(args)); return {"ok": True}
    seeds = [
        {"start_sequence": "A"*200, "objective_mode": "log_gap"},
        {"start_sequence": "A"*200, "objective_mode": "simple"},
        {"start_sequence": "A"*200, "objective_mode": "target_only"},
    ]
    with patch.object(opt, "execute_with_slurm", side_effect=fake_exec):
        out = asyncio.get_event_loop().run_until_complete(
            opt.decima_optimize_seeds_mcp({
                "target_celltype": "midbrain hindbrain boundary",
                "seeds": seeds, "objective_mode": "log_gap",
            })
        )
    objs = sorted(a["objective_mode"] for a in captured)
    assert objs == ["log_gap", "simple", "target_only"]   # per-seed override wins
    assert len(captured) == 3
```

- [ ] **Step 2: Run test to verify it fails**

Run: `TEST_MODE=fast pytest tests/unit/test_objective_sweep.py::test_decima_optimize_seeds_fans_out_per_seed_objective -x -q`
Expected: FAIL — all three jobs share `objective_mode="log_gap"` (the base scalar), so `objs == ["log_gap","log_gap","log_gap"]`.

- [ ] **Step 3: Implement — add per-seed field to schema (after line 283, inside seeds[].items.properties)**

```python
                        "objective_mode": {
                            "type": "string",
                            "enum": [
                                "simple", "log_gap", "target_only",
                                "similarity_weighted", "min_gap",
                                "hybrid_weighted_ratio", "two_phase",
                            ],
                            "description": (
                                "Per-seed objective override. Omit to use the "
                                "top-level objective_mode. Set DIFFERENT objectives "
                                "across seeds that share a start_sequence to run a "
                                "same-seed objective sweep."
                            ),
                        },
```

- [ ] **Step 4: Implement — apply per-seed override in the fan-out loop (replace lines 342-352)**

```python
        seed_args = dict(base_args)
        seed_args["max_iterations"] = seed.get("max_iterations", 100)
        if "start_sequence" in seed:
            seed_args["start_sequence"] = seed["start_sequence"]
        # Per-seed objective override → enables a seed × objective grid.
        seed_obj = seed.get("objective_mode", base_args["objective_mode"])
        seed_args["objective_mode"] = seed_obj
        csv_path = seed.get(
            "output_csv",
            os.path.join(
                output_dir,
                f"seed_{i}_{seed_obj}_{target_celltype}_{timestamp}_optimization.csv",
            ),
        )
        seed_args["output_csv"] = csv_path
        csv_paths.append(csv_path)
        seed_args_list.append(seed_args)
```

- [ ] **Step 5: Run test to verify it passes**

Run: `TEST_MODE=fast pytest tests/unit/test_objective_sweep.py -x -q`
Expected: PASS (3 tests).

- [ ] **Step 6: Commit**

```bash
git add src/agenticcre/mcp/optimization_server.py tests/unit/test_objective_sweep.py
git commit -m "feat(optimize): per-seed objective_mode in decima_optimize_seeds (seed x objective grid)"
```

### Task 3: ML-scientist prompt — objective sweep at a fixed seed

**Files:**
- Modify: `src/agenticcre/sdk_agents.py` (`AI_ML_SCIENTIST_AGENT_PROMPT` Step 2, lines 396-417)
- Modify: `src/agenticcre/skills/ai-ml-scientist/SKILL.md` (mirror)

- [ ] **Step 1: Replace Step 2 (lines 396-417) with the objective-sweep instruction**

```text
### Step 2 — Objective sweep at fixed seed(s) (independent of Step 1)

ISM is a *separate* path from candidate evaluation. Run a SAME-SEED
OBJECTIVE SWEEP via ONE ``decima_optimize_seeds`` call: hold each seed
fixed and vary ``objective_mode`` so the objective is the only varying
axis. Default grid (2 seeds × 3 objectives = 6 parallel SLURM jobs):

- Seed R: a random 200 bp seed (omit ``start_sequence``).
- Seed E: the top biologist candidate's sequence (``start_sequence`` =
  ``BiologistReport.candidates[0].sequence`` — the only sanctioned
  warm-start, and only for this comparative demo).
- For EACH seed, emit three ``seeds[]`` entries with the SAME
  ``start_sequence`` (or both omitted, for the random seed) and
  ``objective_mode`` ∈ {``log_gap``, ``simple``, ``target_only``}.
- ``max_iterations``: 100 (25 for a quick test).

Then call ``decima_optimize_seeds_wait(run_id)``. Record one
``ism_designs`` entry per (seed, objective) with its ``objective`` and
``seed_source`` (``"random_seed"`` or ``"endogenous_warmstart"``).

Reasoning before the call: state the seed set, the 3 objectives, and
why a sweep (to expose the activity/specificity trade-off the Pareto
step will rank).
```

- [ ] **Step 2: Update the Step-3 output description (lines 430-432)** so `ism_designs` notes the per-entry `objective` and the two `seed_source` values.

- [ ] **Step 3: Verify the prompt still imports cleanly**

Run: `source scripts/activate_grelu.sh && python -c "import agenticcre.sdk_agents as s; assert 'objective sweep' in s.AI_ML_SCIENTIST_AGENT_PROMPT.lower(); print('ok')"`
Expected: `ok`

- [ ] **Step 4: Commit**

```bash
git add src/agenticcre/sdk_agents.py src/agenticcre/skills/ai-ml-scientist/SKILL.md
git commit -m "feat(ml-scientist): instruct same-seed multi-objective ISM sweep"
```

> **D-13/D-14 note:** this relaxes the "no endogenous warm-start" rule for the demo's Seed E arm only; the random Seed R arm preserves the clean baseline. Document this deviation in the launcher prompt (Task 11) and the demo doc.

---

## Phase B — Comp-biologist profiles both streams (Step 3 gap)

### Task 4: Comp-bio prompt union + `InterpretationReport` per-sequence profile builder

**Files:**
- Modify: `src/agenticcre/sdk_agents.py` (`COMP_BIOLOGIST_AGENT_PROMPT` Role 592-605, Step framing 609)
- Modify: `src/agenticcre/sdk/result.py` (`InterpretationReport` — add a builder + doc the new keys)
- Test: `tests/unit/test_master_report_pareto.py` (the builder)

- [ ] **Step 1: Write the failing test (the per-sequence builder)**

```python
# tests/unit/test_master_report_pareto.py
from agenticcre.sdk.result import make_per_sequence_entry

def test_per_sequence_entry_has_profile_fields():
    e = make_per_sequence_entry(
        sequence_id="ism_log_gap_seedR", source="ism",
        target_mean=7.0, background_mean=1.0,
        motifs=[], tfs=["pax2a"], off_target_celltypes=["telencephalon"],
    )
    assert e["source"] == "ism"
    assert e["target_mean"] == 7.0
    assert e["log_gap"] > 0
    assert e["off_target_flag"] is True
    assert e["sequence_id"] == "ism_log_gap_seedR"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `TEST_MODE=fast pytest tests/unit/test_master_report_pareto.py::test_per_sequence_entry_has_profile_fields -x -q`
Expected: FAIL — `ImportError: cannot import name 'make_per_sequence_entry'`.

- [ ] **Step 3: Implement the builder in `result.py` (add near `InterpretationReport`)**

```python
import math

def make_per_sequence_entry(
    sequence_id: str,
    source: str,                      # "endogenous" | "ism"
    target_mean: float,
    background_mean: float,
    motifs: Optional[List[Dict[str, Any]]] = None,
    tfs: Optional[List[str]] = None,
    tf_roles: Optional[List[Dict[str, Any]]] = None,
    off_target_celltypes: Optional[List[str]] = None,
    ratio_epsilon: float = 0.1,
) -> Dict[str, Any]:
    """Build one ``InterpretationReport.per_sequence`` entry with first-class
    profile fields so Step 3 produces a uniform, schematized profile for BOTH
    endogenous candidates and ISM designs (not ad-hoc keys on one sequence)."""
    offs = off_target_celltypes or []
    return {
        "sequence_id": sequence_id,
        "source": source,
        "motifs": motifs or [],
        "tfs": tfs or [],
        "tf_roles": tf_roles or [],
        "target_mean": float(target_mean),
        "background_mean": float(background_mean),
        "log_gap": math.log(target_mean + ratio_epsilon) - math.log(background_mean + ratio_epsilon),
        "off_target_flag": bool(offs),
        "off_target_celltypes": offs,
    }
```

Update the `InterpretationReport.per_sequence` docstring (lines 1170-1179) to list the new keys (`source`, `target_mean`, `background_mean`, `log_gap`).

- [ ] **Step 4: Implement the comp-bio prompt change**

Replace the Role intro (lines 592-594):
```text
You are an interpreter. You receive an ``MLPredictionReport`` carrying
TWO sequence streams: ``candidate_predictions`` (endogenous biologist
candidates) and ``ism_designs`` (optimized sequences). Build ONE union
list over BOTH streams and audit EVERY sequence — endogenous and ISM
alike. The number of ``per_sequence`` entries you emit MUST equal
len(candidate_predictions) + len(ism_designs); state that count
explicitly before you start.
```

Change line 609 (`For each ML-designed sequence, work through:`) to:
```text
For each sequence in the union (candidate_predictions ∪ ism_designs),
work through:
```

In the Output section (Required fields, ~729), require `make_per_sequence_entry`-shaped records with `source` set to `"endogenous"` for candidate_predictions and `"ism"` for ism_designs.

- [ ] **Step 5: Run tests + import check**

Run: `TEST_MODE=fast pytest tests/unit/test_master_report_pareto.py -x -q && python -c "import agenticcre.sdk_agents as s; assert 'union' in s.COMP_BIOLOGIST_AGENT_PROMPT.lower(); print('ok')"`
Expected: PASS + `ok`.

- [ ] **Step 6: Commit**

```bash
git add src/agenticcre/sdk_agents.py src/agenticcre/sdk/result.py tests/unit/test_master_report_pareto.py
git commit -m "feat(comp-bio): profile both candidate+ISM streams; schematized per-sequence profile"
```

---

## Phase C — Pareto front + agent judgement + master report (Step 4 gap)

### Task 5: New `pareto_tools` module + `pareto_rank` MCP tool

**Files:**
- Create: `src/agenticcre/sdk/tools/pareto_tools.py` (port `scripts/pareto_master_mhb/02_plot_scatter.py::pareto_indices`/`pick_topn` + `05_mhb_grammar_scan.py::classify_hit`)
- Modify: `src/agenticcre/mcp/analysis_server.py` (register `pareto_rank_mcp`)
- Test: `tests/unit/test_pareto_tools.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_pareto_tools.py
from agenticcre.sdk.tools.pareto_tools import rank_pareto, mhb_grammar_score

def test_rank_pareto_marks_front_and_picks():
    pop = [
        {"seq_id": "endo_low",  "sequence": "A"*200, "target_mean": 0.2, "background_mean": 0.2, "source": "endogenous"},
        {"seq_id": "ism_loggap","sequence": "C"*200, "target_mean": 7.0, "background_mean": 1.0, "source": "ism", "objective": "log_gap"},
        {"seq_id": "ism_simple","sequence": "G"*200, "target_mean": 6.0, "background_mean": 0.5, "source": "ism", "objective": "simple"},
        {"seq_id": "ism_target","sequence": "T"*200, "target_mean": 8.0, "background_mean": 5.0, "source": "ism", "objective": "target_only"},
    ]
    res = rank_pareto(pop, target_floor=0.5)
    ids = {r["seq_id"]: r for r in res["ranked"]}
    assert ids["endo_low"]["below_floor"] is True          # T<0.5 gated out of ranking
    assert ids["ism_target"]["on_pareto_log"] is True       # highest activity is on a front
    assert res["picks"]["max_activity"] == "ism_target"
    assert "simple_gap" in ids["ism_loggap"] and "log_gap" in ids["ism_loggap"]

def test_mhb_grammar_score_signs():
    hits = [{"tf_name": "PAX2"}, {"tf_name": "HOXA1"}, {"tf_name": "SOX2"}]
    s = mhb_grammar_score(hits)
    assert s["mhb_score"] == 3.0 - 2.0 + 1.0  # PAX +3, HOX -2, SOX +1
    assert s["n_positive"] == 2 and s["n_anti"] == 1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `TEST_MODE=fast pytest tests/unit/test_pareto_tools.py -x -q`
Expected: FAIL — module does not exist.

- [ ] **Step 3: Implement `src/agenticcre/sdk/tools/pareto_tools.py`**

```python
"""Cross-sequence Pareto ranking + MHB-grammar scoring.

Ported from the standalone scripts/pareto_master_mhb/{02_plot_scatter,
05_mhb_grammar_scan}.py so the agent can compute the frontier + ranked
picks itself (Step 4 of the MHB demo) instead of relying on offline scripts.
"""
from __future__ import annotations

import math
import re
from typing import Any, Dict, List

EPS = 0.1

# -- MHB-grammar pattern dictionary (from 05_mhb_grammar_scan.py) --------------
MHB_POSITIVE = [
    ("PAX",        re.compile(r"^PAX|^NPAS_PAX|^PAX_PHOX2", re.I), 3.0),
    ("MEIS_PKNOX", re.compile(r"^MEIS|^PKNOX",              re.I), 2.0),
    ("HES_BHLH",   re.compile(r"^HES|^BHLHE|^HEY|^NEUROD",  re.I), 2.0),
    ("LEF_TCF",    re.compile(r"^LEF|^TCF",                 re.I), 1.5),
    ("BARHL",      re.compile(r"^BARH",                     re.I), 1.5),
    ("LHX_ISL",    re.compile(r"^LHX|^ISL",                 re.I), 1.0),
    ("POU",        re.compile(r"^POU",                      re.I), 1.0),
    ("SOX",        re.compile(r"^SOX|^DMRT_SOX",            re.I), 1.0),
    ("IRX",        re.compile(r"^IRX",                      re.I), 1.0),
]
MHB_ANTI = [
    ("HOX",        re.compile(r"^HOX|^CDX|HOX[A-D]",        re.I), 2.0),
    ("GATA",       re.compile(r"^GATA",                     re.I), 1.5),
    ("RHOX_GFI",   re.compile(r"^RHOX|^GFI",                re.I), 1.0),
    ("IRF_NFKB",   re.compile(r"^IRF|^NFK|^REL",            re.I), 1.0),
]


def _classify_hit(tf_name: Any) -> float:
    if not isinstance(tf_name, str):
        return 0.0
    for _, pat, w in MHB_POSITIVE:
        if pat.search(tf_name):
            return +w
    for _, pat, w in MHB_ANTI:
        if pat.search(tf_name):
            return -w
    return 0.0


def mhb_grammar_score(motif_hits: List[Dict[str, Any]]) -> Dict[str, Any]:
    """mhb_score = sum(signed weights) over motif hits (tf_name keyed)."""
    weights = [_classify_hit(h.get("tf_name")) for h in (motif_hits or [])]
    return {
        "mhb_score": float(sum(weights)),
        "n_positive": int(sum(1 for w in weights if w > 0)),
        "n_anti": int(sum(1 for w in weights if w < 0)),
        "n_total": len(weights),
    }


def _pareto_front(points: List[tuple]) -> List[int]:
    """Indices not dominated on both axes (larger x AND larger y). Ported from
    02_plot_scatter.py::pareto_indices (no numpy dependency)."""
    keep = []
    for i, (xi, yi) in enumerate(points):
        dominated = any(xj > xi and yj > yi for j, (xj, yj) in enumerate(points) if j != i)
        if not dominated:
            keep.append(i)
    return keep


def rank_pareto(population: List[Dict[str, Any]], target_floor: float = 0.5,
                ratio_epsilon: float = EPS) -> Dict[str, Any]:
    """Compute simple_gap/log_gap, Pareto-front membership on both planes, and
    highlight picks. Applies a hard target_mean floor BEFORE ranking
    (feedback_grammar_t_gate). Each population item needs seq_id, target_mean,
    background_mean; optional sequence/source/objective/motif_hits."""
    ranked = []
    for p in population:
        t = float(p["target_mean"]); b = float(p["background_mean"])
        row = dict(p)
        row["simple_gap"] = t - b
        row["log_gap"] = math.log(t + ratio_epsilon) - math.log(b + ratio_epsilon)
        row["below_floor"] = t < target_floor
        if "motif_hits" in p:
            row.update(mhb_grammar_score(p["motif_hits"]))
        ranked.append(row)

    eligible = [r for r in ranked if not r["below_floor"]]
    for r in ranked:
        r["on_pareto_simple"] = False
        r["on_pareto_log"] = False
    for plane, flag in (("simple_gap", "on_pareto_simple"), ("log_gap", "on_pareto_log")):
        pts = [(r[plane], r["target_mean"]) for r in eligible]
        for idx in _pareto_front(pts):
            eligible[idx][flag] = True

    def _best(key):
        return max(eligible, key=lambda r: r[key])["seq_id"] if eligible else None

    picks = {
        "max_activity": _best("target_mean"),
        "max_log_gap": _best("log_gap"),
        "max_simple_gap": _best("simple_gap"),
    }
    if any("mhb_score" in r for r in eligible):
        picks["max_mhb_grammar"] = max(
            (r for r in eligible if "mhb_score" in r),
            key=lambda r: r["mhb_score"], default={"seq_id": None},
        )["seq_id"]

    return {"ranked": ranked, "picks": picks,
            "n_total": len(ranked), "n_above_floor": len(eligible)}
```

- [ ] **Step 4: Register the MCP tool in `analysis_server.py`** (add a `@tool` after `score_motif_windows_mcp`, ~line 870)

```python
@tool(
    "pareto_rank",
    enrich_description(
        "Rank a population of candidate sequences by a 2D Pareto front "
        "(specificity gap vs target activity), applying a target_mean floor "
        "before ranking, and return highlight picks (max activity / max log_gap "
        "/ max simple_gap / max MHB-grammar)",
        "pareto_rank",
        when_to_use="Use in the master-report step to rank endogenous + ISM sequences together",
        risk_tier="LOW",
    ),
    {
        "type": "object",
        "properties": {
            "population": {
                "type": "array",
                "description": "Each item: {seq_id, target_mean, background_mean, optional sequence/source/objective/motif_hits}",
                "items": {"type": "object"},
            },
            "target_floor": {"type": "number", "default": 0.5},
        },
        "required": ["population"],
    },
)
async def pareto_rank_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    from agenticcre.sdk.tools.pareto_tools import rank_pareto
    result = rank_pareto(args["population"], target_floor=args.get("target_floor", 0.5))
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}
```

Add `pareto_rank_mcp,` to the `tools=[...]` list in `create_analysis_server()` (line 906).

- [ ] **Step 5: Run tests + server import**

Run: `TEST_MODE=fast pytest tests/unit/test_pareto_tools.py -x -q && python -c "from agenticcre.mcp.analysis_server import create_analysis_server; create_analysis_server(); print('ok')"`
Expected: PASS (2 tests) + `ok`.

- [ ] **Step 6: Commit**

```bash
git add src/agenticcre/sdk/tools/pareto_tools.py src/agenticcre/mcp/analysis_server.py tests/unit/test_pareto_tools.py
git commit -m "feat(pareto): pareto_rank tool + MHB-grammar score ported from pareto_master_mhb"
```

### Task 6: Extend `MasterReport` with Pareto/ranking fields

**Files:**
- Modify: `src/agenticcre/sdk/result.py` (`MasterReport` dataclass 1287-1295; `to_dict` 1297-1313; `from_dict` 1319+)
- Test: `tests/unit/test_master_report_pareto.py` (append)

- [ ] **Step 1: Write the failing round-trip test**

```python
# append to tests/unit/test_master_report_pareto.py
from agenticcre.sdk.result import MasterReport

def test_master_report_roundtrips_pareto_fields():
    m = MasterReport(
        user_goal="MHB demo",
        pareto_front=[{"seq_id": "ism_loggap", "on_pareto_log": True}],
        ranked_candidates=[{"seq_id": "ism_loggap", "log_gap": 1.9}],
        final_picks=[{"seq_id": "ism_loggap", "why": "Pareto-optimal, high T"}],
    )
    d = m.to_dict()
    assert d["pareto_front"][0]["seq_id"] == "ism_loggap"
    m2 = MasterReport.from_dict(d)
    assert m2.final_picks[0]["why"].startswith("Pareto")
    assert m2.ranked_candidates[0]["log_gap"] == 1.9
```

- [ ] **Step 2: Run to verify it fails**

Run: `TEST_MODE=fast pytest tests/unit/test_master_report_pareto.py::test_master_report_roundtrips_pareto_fields -x -q`
Expected: FAIL — `TypeError: __init__() got an unexpected keyword argument 'pareto_front'`.

- [ ] **Step 3: Add the fields (after line 1294, before `master_report_schema_version`)**

```python
    pareto_front: List[Dict[str, Any]] = field(default_factory=list)
    ranked_candidates: List[Dict[str, Any]] = field(default_factory=list)
    final_picks: List[Dict[str, Any]] = field(default_factory=list)
```

Add to `to_dict` (after `"summary_markdown"`):
```python
            "pareto_front": [_normalize_for_json(r) for r in self.pareto_front],
            "ranked_candidates": [_normalize_for_json(r) for r in self.ranked_candidates],
            "final_picks": [_normalize_for_json(r) for r in self.final_picks],
```

Add to `from_dict` (in the constructor call):
```python
            pareto_front=[dict(r) for r in data.get("pareto_front", [])],
            ranked_candidates=[dict(r) for r in data.get("ranked_candidates", [])],
            final_picks=[dict(r) for r in data.get("final_picks", [])],
```

Bump `master_report_schema_version` default to `"1.1"`.

- [ ] **Step 4: Run to verify it passes**

Run: `TEST_MODE=fast pytest tests/unit/test_master_report_pareto.py -x -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/agenticcre/sdk/result.py tests/unit/test_master_report_pareto.py
git commit -m "feat(result): MasterReport pareto_front/ranked_candidates/final_picks (schema 1.1)"
```

### Task 7: Wire the Pareto into `_assemble_master_report`

**Files:**
- Modify: `src/agenticcre/agent.py` (`_assemble_master_report` 1151-1249; add a `_build_candidate_union` helper)
- Test: `tests/unit/test_master_report_pareto.py` (append; uses a fake session dir)

- [ ] **Step 1: Write the failing test**

```python
# append to tests/unit/test_master_report_pareto.py
from agenticcre.agent import AgenticCREAgent

def test_build_candidate_union_merges_streams():
    ml = type("ML", (), {})()
    ml.candidate_predictions = [{"sequence_id": "endo1", "sequence": "A"*200,
                                 "target_mean": 0.2, "background_mean": 0.2}]
    ml.ism_designs = [{"sequence_id": "ism_loggap", "sequence": "C"*200,
                       "target_mean": 7.0, "background_mean": 1.0, "objective": "log_gap"}]
    union = AgenticCREAgent._build_candidate_union(ml)
    sids = {u["seq_id"] for u in union}
    assert sids == {"endo1", "ism_loggap"}
    assert all("target_mean" in u and "background_mean" in u for u in union)
    assert next(u for u in union if u["seq_id"] == "endo1")["source"] == "endogenous"
    assert next(u for u in union if u["seq_id"] == "ism_loggap")["source"] == "ism"

def test_write_final_sequences_emits_fasta_and_csv(tmp_path):
    ranked = [
        {"seq_id": "ism_loggap", "sequence": "C"*200, "source": "ism", "objective": "log_gap",
         "target_mean": 7.0, "background_mean": 1.0, "simple_gap": 6.0, "log_gap": 1.9,
         "on_pareto_log": True, "on_pareto_simple": True, "below_floor": False},
        {"seq_id": "endo_low", "sequence": "A"*200, "source": "endogenous", "objective": None,
         "target_mean": 0.2, "background_mean": 0.2, "simple_gap": 0.0, "log_gap": 0.0,
         "on_pareto_log": False, "on_pareto_simple": False, "below_floor": True},
    ]
    AgenticCREAgent._write_final_sequences(
        tmp_path, ranked, [{"seq_id": "ism_loggap", "role": "max_log_gap"}])
    fasta = (tmp_path / "final_sequences.fasta").read_text()
    assert fasta.count(">") == 2 and "C"*200 in fasta and "pick=max_log_gap" in fasta
    csv_txt = (tmp_path / "ranked_candidates.csv").read_text()
    assert "ism_loggap" in csv_txt and "pick_role" in csv_txt and "below_floor" in csv_txt
```

- [ ] **Step 2: Run to verify it fails**

Run: `TEST_MODE=fast pytest tests/unit/test_master_report_pareto.py::test_build_candidate_union_merges_streams -x -q`
Expected: FAIL — `AttributeError: ... has no attribute '_build_candidate_union'`.

- [ ] **Step 3: Implement the helper (staticmethod on `AgenticCREAgent`)**

```python
    @staticmethod
    def _build_candidate_union(ml) -> List[Dict[str, Any]]:
        """Flatten candidate_predictions (endogenous) + ism_designs (optimized)
        into one population for pareto_rank. Tolerates missing means (skips)."""
        union: List[Dict[str, Any]] = []
        if ml is None:
            return union
        for src, rows in (("endogenous", ml.candidate_predictions),
                          ("ism", ml.ism_designs)):
            for r in rows:
                if r.get("target_mean") is None or r.get("background_mean") is None:
                    continue
                union.append({
                    "seq_id": r.get("sequence_id") or r.get("seq_id") or f"{src}_{len(union)}",
                    "sequence": r.get("sequence") or r.get("best_sequence") or "",
                    "target_mean": float(r["target_mean"]),
                    "background_mean": float(r["background_mean"]),
                    "source": src,
                    "objective": r.get("objective"),
                })
        return union
```

- [ ] **Step 4: Call it in `_assemble_master_report`** (after `revise_history` is computed, ~line 1190, before building `master`)

```python
        # Step 4 (MHB demo): cross-sequence Pareto + ranked picks.
        pareto_front: List[Dict[str, Any]] = []
        ranked_candidates: List[Dict[str, Any]] = []
        final_picks: List[Dict[str, Any]] = []
        union = self._build_candidate_union(ml)
        if union:
            try:
                from agenticcre.sdk.tools.pareto_tools import rank_pareto
                res = rank_pareto(union)
                ranked_candidates = res["ranked"]
                pareto_front = [r for r in res["ranked"]
                                if r.get("on_pareto_log") or r.get("on_pareto_simple")]
                final_picks = [{"seq_id": sid, "role": role}
                               for role, sid in res["picks"].items() if sid]
            except Exception as e:  # never let ranking break report assembly
                import sys
                print(f"[master-report] pareto_rank failed: {e}", file=sys.stderr)
```

Pass the three lists into the `MasterReport(...)` constructor (after `summary_markdown=summary_md,`):
```python
            pareto_front=pareto_front,
            ranked_candidates=ranked_candidates,
            final_picks=final_picks,
```

- [ ] **Step 4.5: Persist final sequences + ranked CSV to the durable session dir**

Add the static helper to `AgenticCREAgent`:

```python
    @staticmethod
    def _write_final_sequences(session_dir, ranked_candidates, final_picks):
        """Persist final designed sequences (endogenous + ISM) as FASTA + a
        ranked CSV next to the master report, so designs survive on disk
        independent of the JSON report (Output-persistence requirement)."""
        import csv as _csv
        pick_role = {p["seq_id"]: p.get("role", "") for p in (final_picks or [])}
        cols = ["seq_id", "source", "objective", "target_mean", "background_mean",
                "simple_gap", "log_gap", "on_pareto_simple", "on_pareto_log",
                "below_floor", "mhb_score", "pick_role"]
        with (session_dir / "ranked_candidates.csv").open("w", newline="") as f:
            w = _csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            for r in ranked_candidates:
                row = dict(r)
                row["pick_role"] = pick_role.get(r["seq_id"], "")
                w.writerow(row)
        with (session_dir / "final_sequences.fasta").open("w") as f:
            for r in ranked_candidates:
                seq = r.get("sequence") or ""
                if not seq:
                    continue
                f.write(
                    f">{r['seq_id']} source={r.get('source')} "
                    f"objective={r.get('objective')} "
                    f"T={float(r.get('target_mean', 0)):.4f} "
                    f"B={float(r.get('background_mean', 0)):.4f} "
                    f"log_gap={float(r.get('log_gap', 0)):.4f} "
                    f"on_pareto_log={r.get('on_pareto_log')} "
                    f"pick={pick_role.get(r['seq_id'], '')}\n"
                )
                f.write(seq + "\n")
```

In the existing `try:` block that writes `master_report.json`/`master_report.md` (agent.py ~1236-1240), add the export so it lands in the same durable session dir:

```python
            (session_dir / "master_report.json").write_text(master.to_json())
            (session_dir / "master_report.md").write_text(summary_md)
            if ranked_candidates:
                self._write_final_sequences(session_dir, ranked_candidates, final_picks)
```

- [ ] **Step 5: Run to verify it passes + full unit suite for the touched module**

Run: `TEST_MODE=fast pytest tests/unit/test_master_report_pareto.py -x -q`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/agenticcre/agent.py tests/unit/test_master_report_pareto.py
git commit -m "feat(agent): build candidate union + Pareto-rank in _assemble_master_report"
```

### Task 8: Master-report prompt — Pareto-ranking substep (relax "don't re-interpret" for ranking only)

**Files:**
- Modify: `src/agenticcre/sdk/prompts.py` (`MASTER_REPORT_ASSEMBLY` — Final assembly 478-507; Pitfalls 510-511)

- [ ] **Step 1: Add a ranking substep** after step 4 (line 506), before `### Pitfalls`:

```text
  5. **Pareto ranking (MHB demo, D-4 extension).** The parent has already
     computed a Pareto front over the union of endogenous candidates +
     ISM designs (``MasterReport.pareto_front`` / ``ranked_candidates`` /
     ``final_picks``). In your ``summary_markdown`` you MUST present the
     agent's own ranked top-3: pick one Pareto-optimal high-activity
     design, one MHB-grammar leader, and one balanced knee-point, and
     JUSTIFY each in 1-2 sentences from the per-sequence profiles and the
     Pareto position. This is the one place you DO reason across the
     population rather than relay.
```

- [ ] **Step 2: Scope the "don't re-interpret" pitfall** (lines 510-511):

```text
- Don't re-interpret the comp-biologist's per-sequence verdicts or its
  ``has_blocking_issues`` signal. EXCEPTION: the Step-5 Pareto ranking
  IS your own cross-population judgement — make it explicitly, citing
  the frontier and profiles.
```

- [ ] **Step 3: Verify import**

Run: `python -c "from agenticcre.sdk.prompts import MASTER_REPORT_ASSEMBLY as m; assert 'Pareto ranking' in m; print('ok')"`
Expected: `ok`

- [ ] **Step 4: Commit**

```bash
git add src/agenticcre/sdk/prompts.py
git commit -m "feat(prompts): master-report Pareto-ranking substep (agent's own judgement)"
```

---

## Phase D — Fidelity (Step 1) + uniform re-score (Pareto fairness)

### Task 9: Celltype-aware `decima_predict` (real MHB target-vs-background)

**Files:**
- Modify: `src/agenticcre/sdk/tools/decima_tools.py` (`decima_predict` ~167; reuse `decima_filter_tasks` ~238)
- Test: `tests/unit/test_decima_predict_celltype.py` (mock the model)

- [ ] **Step 1: Write the failing test** (mock the designer so no GPU; assert celltype-filtered means appear when `target_celltype`/`timepoint` are passed). Model the mock on `tests/unit/test_grelu_tools.py`.

```python
# tests/unit/test_decima_predict_celltype.py
from unittest.mock import patch
import numpy as np
from agenticcre.sdk.tools import decima_tools

def test_decima_predict_reports_celltype_specific_when_requested():
    # 4 tasks: 2 target (MHB), 2 background; preds high on target.
    with patch.object(decima_tools, "_get_designer") as gd:  # adjust accessor name
        designer = gd.return_value
        designer.predict_activity.return_value = np.array([7.0, 7.0, 1.0, 1.0])
        designer.filter_celltypes.return_value = (
            type("T", (), {"index": type("I", (), {"values": np.array([0, 1])})()})(),
            type("B", (), {"index": type("I", (), {"values": np.array([2, 3])})()})(),
        )
        out = decima_tools.decima_predict(
            "A"*200, target_celltype="midbrain hindbrain boundary", timepoint="16hpf")
    assert out["target_mean"] == 7.0
    assert out["background_mean"] == 1.0
    assert out["log_gap"] > 0
```

- [ ] **Step 2: Run to verify it fails**

Run: `TEST_MODE=fast pytest tests/unit/test_decima_predict_celltype.py -x -q`
Expected: FAIL — `decima_predict` returns only the global 304-task aggregate; `target_mean`/`log_gap` keys absent.

- [ ] **Step 3: Implement** — in `decima_predict`, when `target_celltype` is provided, after the forward pass call `decima_filter_tasks(target_celltype, timepoint)` (or the designer's `filter_celltypes`) to get target/background indices, compute `target_mean`/`background_mean`/`log_gap` over them, and add to the returned dict (keep the existing global aggregate keys for backward compat).

> **Implementer:** read `decima_predict` (decima_tools.py:167-237) and `decima_filter_tasks` (238+) first; reuse the existing index-extraction pattern (`target_tasks.index.values`). Mirror the accessor used elsewhere in the module (the test's `_get_designer` name is a placeholder — match the real one).

- [ ] **Step 4: Run to verify it passes**

Run: `TEST_MODE=fast pytest tests/unit/test_decima_predict_celltype.py -x -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/agenticcre/sdk/tools/decima_tools.py tests/unit/test_decima_predict_celltype.py
git commit -m "feat(decima): celltype-aware decima_predict (real MHB target/background/log_gap)"
```

### Task 10: Uniform re-score step before the Pareto

The fair-frontier requirement is satisfied by **routing the entire union through `decima_predict` (Task 9) at the same locus** before `rank_pareto` consumes it. Implement as a comp-biologist Step-3 mandate (it already re-predicts per sequence — make it authoritative for the Pareto means) rather than a separate tool.

**Files:**
- Modify: `src/agenticcre/sdk_agents.py` (`COMP_BIOLOGIST_AGENT_PROMPT` Step 3, lines 636-642)

- [ ] **Step 1: Strengthen Step 3** to require a uniform re-score:

```text
### Step 3 — Re-predict activity at a FIXED locus (uniform re-score)
- Call ``predict_activity`` (celltype-aware) on EVERY sequence in the
  union using the SAME model AND the SAME insertion site/locus
  (default chr4 MHB_default). These re-scored target_mean/background_mean
  are the AUTHORITATIVE numbers the master-report Pareto uses — do NOT
  mix them with each ISM run's own optimization-batch means (those are
  not cross-comparable; see docs/analysis/pareto_master_mhb.md caveat).
- Write target_mean/background_mean/log_gap into each per_sequence entry
  via the make_per_sequence_entry shape.
- Identify any cell type scoring > 50% of target → off-target flag.
```

- [ ] **Step 2: Verify import + sanity**

Run: `python -c "import agenticcre.sdk_agents as s; assert 'uniform re-score' in s.COMP_BIOLOGIST_AGENT_PROMPT.lower(); print('ok')"`
Expected: `ok`

- [ ] **Step 3: Commit**

```bash
git add src/agenticcre/sdk_agents.py
git commit -m "feat(comp-bio): uniform re-score at fixed locus feeds the Pareto means"
```

---

## Phase E — Demo launcher

### Task 11: Production MHB demo launcher

**Files:**
- Create: `scripts/e2e-tests/zebrafish_mhb_16hpf_demo.py` (model on `zebrafish_mhb_16hpf_pre_ism.py` + `m6_canonical/run_canonical_demo.py`)

- [ ] **Step 1: Create the launcher** with a GOAL prompt that (a) names chr4 MHB_default / 16hpf / EBFP, (b) carries the top ~10–12 biologist candidates, (c) mandates the same-seed sweep {log_gap, simple, target_only} × {random, endogenous} at 100 iterations, (d) routes endogenous + all ISM through the comp-biologist with a uniform re-score, (e) requires the master report to present the Pareto front + the agent's ranked top-3, and (f) **persists all outputs to the durable run dir** (see "Output persistence"). Concretely, before `AgenticCREAgent.run`:

```python
import os, uuid
from datetime import datetime
RESULTS_ROOT = os.environ.get(
    "AGENTICCRE_MHB_RESULTS_ROOT",
    "/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results",
)
RUN_ID = f"{datetime.now():%Y%m%d_%H%M%S}_{uuid.uuid4().hex[:8]}"   # stamp at runtime; not via Date in a workflow
RUN_DIR = os.path.join(RESULTS_ROOT, "mhb_16hpf_demo", RUN_ID)
ISM_CSV_DIR = os.path.join(RUN_DIR, "ism_csv")
os.makedirs(ISM_CSV_DIR, exist_ok=True)
os.environ["AGENTICCRE_SLURM_OUTPUT_DIR"] = ISM_CSV_DIR        # ISM trajectory CSVs land here (shared NFS)
# ... then: AgenticCREAgent.run(..., log_dir=RUN_DIR, ...)     # session_*/ + final_sequences.fasta + ranked_candidates.csv land here
```

Run with `clarify_at_start=False, confirm_design_plan=False`, `model="claude-opus-4-7"`, `AGENTICCRE_EXECUTION_MODE=direct` on a GPU node. At the end, print `RUN_DIR`, the master report's `final_picks` + `pareto_front`, and confirm `ism_csv/*.csv` (one per seed×objective) + `session_*/final_sequences.fasta` exist. **Verify `RESULTS_ROOT` is on shared NFS** (both the verified default scratch path and the gitignored repo `results/` qualify) so the login node sees the CSVs the GPU nodes write.

- [ ] **Step 2: Smoke it (no GPU) by importing + dry-printing the GOAL**

Run: `python -c "import importlib.util,pathlib; p='scripts/e2e-tests/zebrafish_mhb_16hpf_demo.py'; spec=importlib.util.spec_from_file_location('d',p); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); assert 'target_only' in m.GOAL and 'Pareto' in m.GOAL; print('ok')"`
Expected: `ok`

- [ ] **Step 3: Commit**

```bash
git add scripts/e2e-tests/zebrafish_mhb_16hpf_demo.py
git commit -m "feat(demo): MHB@16hpf production launcher (sweep + Pareto + ranked picks)"
```

- [ ] **Step 4: Full GPU demo run** (only after Tasks 1-10 pass): submit on a GPU node; expect 6 parallel `decima_optimize` jobs (~30-60 min each), then comp-bio re-score + Pareto, then `master_report.{json,md}` with `final_picks`. Render the trace with `render_mhb_trace_html.py`.

---

## Self-Review

**Spec coverage (4 user steps):**
- Step 1 (endogenous → DanioDecima profiles): Task 9 (fidelity) — the existing forward pass is native; Task 9 makes it MHB-specific. ✅
- Step 2 (multi-objective same-seed parallel ISM): Tasks 1 (target_only), 2 (per-seed objective fan-out), 3 (prompt). ✅
- Step 3 (all seqs through comp-bio): Tasks 4 (prompt union + builder), 10 (uniform re-score). ✅
- Step 4 (Pareto + judgement + master report): Tasks 5 (tool), 6 (schema), 7 (orchestration), 8 (prompt). ✅
- Launcher to exercise it all: Task 11. ✅
- Output persistence (ISM CSVs + final sequences on scratch/NFS, documented): "Output persistence" section + Task 7 Step 4.5 (`final_sequences.fasta` + `ranked_candidates.csv`) + Task 11 Step 1 (`AGENTICCRE_MHB_RESULTS_ROOT` / `AGENTICCRE_SLURM_OUTPUT_DIR` / `log_dir` → `$RESULTS_ROOT/mhb_16hpf_demo/<run_id>/`). ✅

**Placeholder scan:** Two steps intentionally defer exact code to a read-first instruction — Task 1 Step 4 (ISM per-step score block) and Task 9 Step 3 (`decima_predict` body) — because those blocks weren't quoted verbatim in planning. Both carry an explicit "read X then mirror pattern Y" instruction with the surrounding code identified; they are read-then-edit steps, not vague TODOs. Everything else has complete code.

**Type consistency:** `rank_pareto` output keys (`ranked`, `picks`, `on_pareto_log`, `on_pareto_simple`, `below_floor`, `simple_gap`, `log_gap`) are used identically in Tasks 5, 7. `make_per_sequence_entry` field names (`source`, `target_mean`, `background_mean`, `log_gap`, `off_target_flag`) match across Tasks 4, 10. `MasterReport` fields (`pareto_front`, `ranked_candidates`, `final_picks`) match across Tasks 6, 7. `_build_candidate_union` emits `seq_id`/`target_mean`/`background_mean`/`source`/`objective` — exactly `rank_pareto`'s expected input.

**Open risks flagged:** (1) Task 1 Step 4 ISM scoring-block location must be confirmed by grep. (2) Task 9 designer accessor name (`_get_designer`) is a placeholder to match the real module. (3) cross-objective `final_score` is not comparable across objectives — the Pareto MUST consume the uniform re-score (Task 10), never per-run `final_score`. (4) GPU burst: 6 concurrent jobs assumed; if the partition can't burst, the sweep serializes (longer wall time, same result).
