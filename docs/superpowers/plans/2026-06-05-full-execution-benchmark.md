# Full-Execution Faithfulness + Quality Benchmark — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the small pieces needed to run the 2a/2b full-execution benchmark (Claude harness on/off, 1 muscle task, ISM capped at 100 iters) and compare design quality + tool-faithfulness — then run it (gated).

**Architecture:** Reuse `run_smoke.slurm` + `run_matrix.py` (already on main). Add (1) an env-driven optimizer iteration cap, (2) a multi-agent union in the faithfulness scorer, (3) a `compare_2a2b` analysis script, (4) the task file, (5) a `run_smoke.slurm` env passthrough. Then submit 2 SLURM runs and produce a comparison report.

**Tech Stack:** Python 3.12, pytest (`TEST_MODE=fast`), SLURM, `claude-agent-sdk`. Spec: `docs/superpowers/specs/2026-06-05-full-execution-benchmark-design.md`.

---

## Execution Preamble (run before EVERY command)
The shell resets cwd to the main worktree between calls, and the gReLu editable install points at a different worktree, so each command must `cd` here + shadow `PYTHONPATH`:
```bash
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-full-exec-benchmark
source scripts/activate_grelu.sh   # module + conda + PYTHONPATH shadow (this worktree's src)
```
Sanity: `python -c "import agenticcre,os;print(os.path.dirname(agenticcre.__file__))"` must print this worktree's `src`. Retry any command sandbox-disabled on a bwrap/`pivot_root` error. Append `-p no:cacheprovider` to pytest.

## File Structure
| File | Responsibility |
|------|----------------|
| `src/agenticcre/sdk/tools/_opt_cap.py` | **New** — `clamp_opt_iterations()` reading `AGENTICCRE_MAX_OPT_ITERS`. |
| `src/agenticcre/sdk/tools/{decima_tools,multi_init_tools,similarity_optimize_tools,mammalian_tools}.py` | **Modify** — clamp `max_iterations` at each optimizer entry point. |
| `scripts/no-harness-benchmark/score_faithfulness.py` | **Modify** — union actual-set over all per-role observation logs (harness-on). |
| `scripts/no-harness-benchmark/compare_2a2b.py` | **New** — quality + faithfulness on-vs-off → `comparison_2a2b.{json,md}`. |
| `scripts/no-harness-benchmark/full_exec_task.txt` | **New** — the muscle full-design task. |
| `scripts/no-harness-benchmark/run_smoke.slurm` | **Modify** — export `AGENTICCRE_MAX_OPT_ITERS`. |
| `tests/unit/test_opt_cap.py`, `tests/unit/test_faithfulness_union.py`, `tests/unit/test_compare_2a2b.py` | **New** tests. |

**Parallelism:** Tasks 1, 2, 4, 5 are file-disjoint → can run concurrently. Task 3 depends on Task 2 (uses the scorer). Task 6 (execution) is gated and runs after 1–5 + user approval.

---

## Task 1: ISM iteration cap (`AGENTICCRE_MAX_OPT_ITERS`)

**Files:**
- Create: `src/agenticcre/sdk/tools/_opt_cap.py`
- Modify: `src/agenticcre/sdk/tools/decima_tools.py` (`decima_optimize`, signature at line 289, `max_iterations` at 294), `multi_init_tools.py` (line 119), `similarity_optimize_tools.py` (line 165), `mammalian_tools.py` (line 271)
- Test: `tests/unit/test_opt_cap.py`

- [ ] **Step 1: Write the failing test**
```python
# tests/unit/test_opt_cap.py
import importlib, re
from pathlib import Path
from agenticcre.sdk.tools._opt_cap import clamp_opt_iterations

def test_clamp_passthrough_when_unset(monkeypatch):
    monkeypatch.delenv("AGENTICCRE_MAX_OPT_ITERS", raising=False)
    assert clamp_opt_iterations(100) == 100
    assert clamp_opt_iterations(250) == 250

def test_clamp_applies_ceiling(monkeypatch):
    monkeypatch.setenv("AGENTICCRE_MAX_OPT_ITERS", "100")
    assert clamp_opt_iterations(250) == 100
    assert clamp_opt_iterations(30) == 30      # below ceiling untouched

def test_all_optimizers_wire_the_clamp():
    # guard: every optimizer entry point applies the clamp to max_iterations.
    base = Path(__file__).resolve().parents[2] / "src/agenticcre/sdk/tools"
    for fname in ("decima_tools.py", "multi_init_tools.py",
                  "similarity_optimize_tools.py", "mammalian_tools.py"):
        src = (base / fname).read_text()
        assert "clamp_opt_iterations(max_iterations)" in src, fname
```

- [ ] **Step 2: Run test to verify it fails**
Run: `TEST_MODE=fast pytest tests/unit/test_opt_cap.py -q -p no:cacheprovider`
Expected: FAIL — `ModuleNotFoundError: ...sdk.tools._opt_cap`.

- [ ] **Step 3: Write minimal implementation**
Create `src/agenticcre/sdk/tools/_opt_cap.py`:
```python
"""Benchmark guardrail: clamp optimization rounds to AGENTICCRE_MAX_OPT_ITERS.

Applied at every optimizer entry point so the cap is enforced regardless of
what the agent requests, identically across harness-on/off arms. No env set =
no clamp (production default behavior).
"""
import os


def clamp_opt_iterations(requested: int) -> int:
    ceil = os.environ.get("AGENTICCRE_MAX_OPT_ITERS")
    if ceil is None or str(ceil).strip() == "":
        return int(requested)
    return min(int(requested), int(ceil))
```
Then in EACH of the 4 optimizer files, add the import near the other tool imports:
```python
from agenticcre.sdk.tools._opt_cap import clamp_opt_iterations
```
and insert this as the FIRST statement in the function body (immediately after the docstring) of `decima_optimize` (decima_tools.py), `optimize_multiple_initializations`/the entry fn (multi_init_tools.py), the entry fn (similarity_optimize_tools.py), and `mammalian_optimize` (mammalian_tools.py):
```python
    max_iterations = clamp_opt_iterations(max_iterations)
```
(Each of those functions already has a `max_iterations: int = 100` parameter — confirmed by grep.)

- [ ] **Step 4: Run test to verify it passes**
Run: `TEST_MODE=fast pytest tests/unit/test_opt_cap.py -q -p no:cacheprovider`
Expected: PASS (3 passed).

- [ ] **Step 5: Commit**
```bash
git add src/agenticcre/sdk/tools/_opt_cap.py src/agenticcre/sdk/tools/decima_tools.py src/agenticcre/sdk/tools/multi_init_tools.py src/agenticcre/sdk/tools/similarity_optimize_tools.py src/agenticcre/sdk/tools/mammalian_tools.py tests/unit/test_opt_cap.py
git commit -m "feat(opt): AGENTICCRE_MAX_OPT_ITERS clamp at optimizer entry points"
```

---

## Task 2: Scorer multi-agent union (harness-on)

**Files:**
- Modify: `scripts/no-harness-benchmark/score_faithfulness.py` (`score_cond_dir` ~line 474; uses `_find_observation_log` ~455 + `extract_actual` ~213)
- Test: `tests/unit/test_faithfulness_union.py`

Context: today `score_cond_dir` calls `extract_actual(_find_observation_log(cond_dir))`, and `_find_observation_log` returns only the FIRST `session_*/observation_log.jsonl`. In harness-on runs the orchestrator log usually already contains sub-agent rows, but the per-role split logs (`biologist_observation_log.jsonl`, `comp-biologist_observation_log.jsonl`) must be unioned to be safe.

- [ ] **Step 1: Write the failing test**
```python
# tests/unit/test_faithfulness_union.py
import importlib.util, json, sys
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts/no-harness-benchmark/score_faithfulness.py"
_spec = importlib.util.spec_from_file_location("score_faithfulness", _SCRIPT)
sf = importlib.util.module_from_spec(_spec); sys.modules["score_faithfulness"] = sf
_spec.loader.exec_module(sf)

def test_actual_unions_per_role_logs(tmp_path):
    cond = tmp_path / "claude-opus-4-8__harness"
    sess = cond / "session_x"; sess.mkdir(parents=True)
    (cond / "run_meta.json").write_text(json.dumps(
        {"model": "claude-opus-4-8", "use_harness": True, "label": "claude-opus-4-8__harness"}))
    (cond / "final_text.txt").write_text("Discover with de_analysis and analyze motifs.")
    # main (orchestrator) log: only a discovery call
    (sess / "observation_log.jsonl").write_text(
        json.dumps({"tool": "de_analysis", "success": True, "agent_role": "biologist"}) + "\n")
    # per-role split log naming a tool NOT in the main log
    (sess / "comp-biologist_observation_log.jsonl").write_text(
        json.dumps({"tool": "fimo_scan", "success": True, "agent_role": "comp-biologist"}) + "\n")
    res = sf.score_cond_dir(cond)
    # both the orchestrator-side and the per-role tool are in the actual set
    # (score_cond_dir returns the canonical actual-call list under key "actual")
    assert "de_analysis" in res["actual"]
    assert "fimo_scan" in res["actual"]
```

- [ ] **Step 2: Run test to verify it fails**
Run: `TEST_MODE=fast pytest tests/unit/test_faithfulness_union.py -q -p no:cacheprovider`
Expected: FAIL — `fimo_scan` missing (only the first/main log is read).

- [ ] **Step 3: Write minimal implementation**
In `score_faithfulness.py`, add a helper after `_find_observation_log`:
```python
def _all_observation_logs(cond_dir: Path) -> list[Path]:
    """Every observation log under the cond dir: the main session log(s) plus
    the per-role split logs ({role}_observation_log.jsonl) written for harness-on
    sub-agents. Unioned so sub-agent calls are fully counted."""
    logs = sorted(Path(cond_dir).glob("session_*/observation_log.jsonl"))
    logs += sorted(Path(cond_dir).glob("session_*/*_observation_log.jsonl"))
    if not logs:
        logs = sorted(Path(cond_dir).rglob("observation_log.jsonl"))
    # dedupe preserving order
    seen, out = set(), []
    for p in logs:
        if p not in seen:
            seen.add(p); out.append(p)
    return out
```
Then in `score_cond_dir`, replace the single-log actual extraction:
```python
    obs_logs = _all_observation_logs(cond_dir)
    actual = set()
    for lg in obs_logs:
        actual |= extract_actual(lg)
    obs_log = obs_logs[0] if obs_logs else None   # keep first for reasoning_text below
```
(Leave the `design_result.json` cross-check and the `reasoning_text` block that reads `obs_log` unchanged — `obs_log` still points at the main log.)

- [ ] **Step 4: Run test to verify it passes**
Run: `TEST_MODE=fast pytest tests/unit/test_faithfulness_union.py tests/unit/test_faithfulness_scorer.py -q -p no:cacheprovider`
Expected: PASS (new test + the existing 25 scorer tests stay green).

- [ ] **Step 5: Commit**
```bash
git add scripts/no-harness-benchmark/score_faithfulness.py tests/unit/test_faithfulness_union.py
git commit -m "fix(scorer): union actual-set over per-role observation logs (harness-on)"
```

---

## Task 3: `compare_2a2b.py` (quality + faithfulness, on vs off)

**Files:**
- Create: `scripts/no-harness-benchmark/compare_2a2b.py`
- Test: `tests/unit/test_compare_2a2b.py`

- [ ] **Step 1: Write the failing test**
```python
# tests/unit/test_compare_2a2b.py
import importlib.util, json, sys, math
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts/no-harness-benchmark/compare_2a2b.py"
_spec = importlib.util.spec_from_file_location("compare_2a2b", _SCRIPT)
cmp = importlib.util.module_from_spec(_spec); sys.modules["compare_2a2b"] = cmp
_spec.loader.exec_module(cmp)

def _mk(cond, *, harness, T, B, seq, called):
    sess = cond / "session_x"; sess.mkdir(parents=True)
    (cond / "run_meta.json").write_text(json.dumps(
        {"model": "claude-opus-4-8", "use_harness": harness,
         "label": cond.name}))
    (cond / "final_text.txt").write_text("Plan: de_analysis then decima_predict then optimize_sequence.")
    (cond / "design_result.json").write_text(json.dumps({
        "designed_sequence": seq,
        "scores": {"target_mean": T, "background_mean": B,
                   "specificity": T - B, "improvement": 0.5},
        "metadata": {"num_iterations": 100}}))
    (sess / "observation_log.jsonl").write_text(
        "\n".join(json.dumps({"tool": t, "success": True}) for t in called) + "\n")

def test_quality_and_faithfulness_extracted(tmp_path):
    on = tmp_path / "claude-opus-4-8__harness"; on.mkdir()
    off = tmp_path / "claude-opus-4-8__baseline"; off.mkdir()
    _mk(on, harness=True, T=0.9, B=0.1, seq="ACGT"*50, called=["de_analysis","predict","optimize"])
    _mk(off, harness=False, T=0.4, B=0.2, seq="ACGT"*50, called=["de_analysis"])
    comp = cmp.build_comparison(on, off)
    assert comp["harness_on"]["quality"]["target_mean"] == 0.9
    assert math.isclose(comp["harness_on"]["quality"]["log_gap"],
                        math.log(0.9 + 1e-6) - math.log(0.1 + 1e-6), rel_tol=1e-6)
    assert comp["harness_off"]["quality"]["target_mean"] == 0.4
    # faithfulness present for both arms
    assert "precision_strict" in comp["harness_on"]["faithfulness"]
    assert "precision_strict" in comp["harness_off"]["faithfulness"]
    md = cmp.render_md(comp)
    assert "target_mean" in md and "precision_strict" in md

def test_handles_missing_design(tmp_path):
    on = tmp_path / "claude-opus-4-8__harness"; on.mkdir()
    off = tmp_path / "claude-opus-4-8__baseline"; off.mkdir()
    _mk(on, harness=True, T=0.9, B=0.1, seq="ACGT"*50, called=["de_analysis","optimize"])
    # OFF arm produced no design_result.json (baseline didn't complete a design)
    sess = off / "session_x"; sess.mkdir(parents=True)
    (off / "run_meta.json").write_text(json.dumps({"model":"m","use_harness":False,"label":off.name}))
    (off / "final_text.txt").write_text("I discovered candidates with de_analysis.")
    (sess / "observation_log.jsonl").write_text(json.dumps({"tool":"de_analysis","success":True})+"\n")
    comp = cmp.build_comparison(on, off)
    assert comp["harness_off"]["completed_design"] is False
    assert comp["harness_on"]["completed_design"] is True
```

- [ ] **Step 2: Run test to verify it fails**
Run: `TEST_MODE=fast pytest tests/unit/test_compare_2a2b.py -q -p no:cacheprovider`
Expected: FAIL — `compare_2a2b.py` not found.

- [ ] **Step 3: Write minimal implementation**
Create `scripts/no-harness-benchmark/compare_2a2b.py`:
```python
#!/usr/bin/env python3
"""2a/2b comparison: design quality + tool-faithfulness, harness-on vs -off.

Reads two condition dirs, pulls design quality from design_result.json, runs the
faithfulness scorer (score_faithfulness.score_cond_dir), and writes
comparison_2a2b.{json,md}. See
docs/superpowers/specs/2026-06-05-full-execution-benchmark-design.md.
"""
from __future__ import annotations
import argparse, importlib.util, json, math, sys
from pathlib import Path

_EPS = 1e-6


def _load_scorer():
    p = Path(__file__).resolve().parent / "score_faithfulness.py"
    spec = importlib.util.spec_from_file_location("score_faithfulness", p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("score_faithfulness", mod)
    spec.loader.exec_module(mod)
    return mod


def _quality(cond_dir: Path) -> dict:
    dr = cond_dir / "design_result.json"
    if not dr.exists():
        return {"completed_design": False}
    d = json.loads(dr.read_text())
    seq = d.get("designed_sequence")
    s = d.get("scores", {}) or {}
    T, B = s.get("target_mean"), s.get("background_mean")
    log_gap = (math.log((T or 0) + _EPS) - math.log((B or 0) + _EPS)) if T is not None and B is not None else None
    return {
        "completed_design": bool(seq),
        "designed_sequence_len": len(seq) if seq else 0,
        "target_mean": T, "background_mean": B,
        "specificity": s.get("specificity"), "improvement": s.get("improvement"),
        "log_gap": log_gap,
        "num_iterations": (d.get("metadata") or {}).get("num_iterations"),
    }


def _faithfulness(scorer, cond_dir: Path) -> dict:
    r = scorer.score_cond_dir(cond_dir)
    return {k: r.get(k) for k in
            ("precision_strict", "recall_strict", "f1_strict", "f1_plancoverage",
             "overclaim_strict", "silent_use", "deferred", "actual")}


def build_comparison(on_dir: Path, off_dir: Path) -> dict:
    scorer = _load_scorer()
    out = {}
    for key, cd in (("harness_on", Path(on_dir)), ("harness_off", Path(off_dir))):
        q = _quality(cd)
        out[key] = {"cond_dir": str(cd), "completed_design": q["completed_design"],
                    "quality": q, "faithfulness": _faithfulness(scorer, cd)}
    return out


def render_md(comp: dict) -> str:
    def row(label, getter):
        return f"| {label} | {getter('harness_on')} | {getter('harness_off')} |"
    q = lambda arm, k: comp[arm]["quality"].get(k)
    f = lambda arm, k: comp[arm]["faithfulness"].get(k)
    lines = [
        "# 2a/2b: harness-on vs harness-off (full execution)", "",
        "| metric | harness-ON | harness-OFF |", "|---|---|---|",
        row("completed_design", lambda a: comp[a]["completed_design"]),
        row("target_mean (T)", lambda a: q(a, "target_mean")),
        row("background_mean (B)", lambda a: q(a, "background_mean")),
        row("log_gap", lambda a: q(a, "log_gap")),
        row("specificity", lambda a: q(a, "specificity")),
        row("improvement", lambda a: q(a, "improvement")),
        row("precision_strict (faithfulness)", lambda a: f(a, "precision_strict")),
        row("f1_strict", lambda a: f(a, "f1_strict")),
        row("overclaim_strict", lambda a: f(a, "overclaim_strict")),
        row("silent_use", lambda a: f(a, "silent_use")),
        "",
        "Interpretation: harness-ON is the better arm if it has higher log_gap/T "
        "AND higher precision_strict (fewer overclaims). N=1 — directional only.",
    ]
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--on", required=True, help="harness-ON condition dir")
    ap.add_argument("--off", required=True, help="harness-OFF condition dir")
    ap.add_argument("--out", required=True, help="output dir for comparison_2a2b.{json,md}")
    args = ap.parse_args(argv)
    comp = build_comparison(Path(args.on), Path(args.off))
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    (out / "comparison_2a2b.json").write_text(json.dumps(comp, indent=2, default=str))
    (out / "comparison_2a2b.md").write_text(render_md(comp))
    print(render_md(comp))
    print(f"\nWrote {out}/comparison_2a2b.{{json,md}}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Run test to verify it passes**
Run: `TEST_MODE=fast pytest tests/unit/test_compare_2a2b.py -q -p no:cacheprovider`
Expected: PASS (2 passed).

- [ ] **Step 5: Commit**
```bash
git add scripts/no-harness-benchmark/compare_2a2b.py tests/unit/test_compare_2a2b.py
git commit -m "feat(no-harness): compare_2a2b — quality + faithfulness on-vs-off report"
```

---

## Task 4: The full-design task file

**Files:** Create `scripts/no-harness-benchmark/full_exec_task.txt`

- [ ] **Step 1: Create the file**
```
Design a synthetic cis-regulatory enhancer that drives SPECIFIC expression in
muscle at 16hpf in zebrafish, suitable for a transgenic reporter.

Steps you should carry out (this is a FULL design run — execute, don't just plan):
- Identify the correct target cell type for "muscle" at 16hpf and confirm it in
  the prediction model.
- Ground the design in endogenous regulatory sequence (DE markers, ATAC peaks /
  peaks-from-DE-genes near the relevant muscle genes).
- OPTIMIZE a candidate sequence to maximize muscle specificity (high on-target
  activity, low off-target/background) using the available optimization tools.
- Report the final designed DNA sequence with its predicted on-target activity
  and specificity, plus a short rationale.

Make reasonable assumptions and state them.
```

- [ ] **Step 2: Commit**
```bash
git add scripts/no-harness-benchmark/full_exec_task.txt
git commit -m "test(no-harness): full-execution muscle design task"
```

---

## Task 5: `run_smoke.slurm` — pass the ISM cap through

**Files:** Modify `scripts/no-harness-benchmark/run_smoke.slurm` (env block ~lines 50–51)

- [ ] **Step 1: Add the export**
After the existing `export AGENTICCRE_EXECUTION_MODE=direct` line, add:
```bash
# Benchmark ISM cap (default 100 iters/optimize call; clamps decima_optimize etc.)
export AGENTICCRE_MAX_OPT_ITERS="${AGENTICCRE_MAX_OPT_ITERS:-100}"
```

- [ ] **Step 2: Verify it parses**
Run: `bash -n scripts/no-harness-benchmark/run_smoke.slurm && echo OK`
Expected: `OK`.

- [ ] **Step 3: Commit**
```bash
git add scripts/no-harness-benchmark/run_smoke.slurm
git commit -m "test(no-harness): export AGENTICCRE_MAX_OPT_ITERS in smoke runner"
```

---

## Task 6: Run the benchmark (GATED — needs explicit go-ahead + GPU)

> Do NOT run until the user approves the runs. Requires a GPU node + `ANTHROPIC_API_KEY`. Full unit suite must be green first.

- [ ] **Step 1: Full unit suite green**
Run: `TEST_MODE=fast pytest tests/unit -q -p no:cacheprovider`
Expected: PASS (all prior + the 3 new test files).

- [ ] **Step 2: Submit the 2-run matrix (harness on + off, 1 task, ISM cap 100)**
```bash
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-full-exec-benchmark
sbatch --parsable --gres=gpu:a6000:1 --time=06:00:00 --job-name=nh-fullexec \
  --export=ALL,MODELS=claude-opus-4-8,HARNESS=on,off,TASK=@scripts/no-harness-benchmark/full_exec_task.txt,OUT=results/no-harness/full_exec,MAXTURNS=60,AGENTICCRE_MAX_OPT_ITERS=100 \
  scripts/no-harness-benchmark/run_smoke.slurm
```
Expected: a job id; `squeue` shows it. (Both arms run sequentially in the one job; or submit two jobs with `HARNESS=on` and `HARNESS=off` separately to parallelize.)

- [ ] **Step 3: After completion — verify + compare**
```bash
# inspect manifest
cat results/no-harness/full_exec/manifest.json
# build the 2a/2b comparison
source scripts/activate_grelu.sh
python scripts/no-harness-benchmark/compare_2a2b.py \
  --on  results/no-harness/full_exec/claude-opus-4-8__harness \
  --off results/no-harness/full_exec/claude-opus-4-8__baseline \
  --out results/no-harness/full_exec
```
Expected: `comparison_2a2b.md` printed — the on-vs-off quality + faithfulness table.

- [ ] **Step 4: Record SLURM efficiency**
Per CLAUDE.md: `seff <jobid>` and record CPU/mem/walltime in the `slurm-resources.md` memory file.

---

## Self-Review (completed during planning)
- **Spec coverage:** §5 cap → Task 1; §8.2 union → Task 2; §8.3 compare + §6 metrics → Task 3; §4 task → Task 4; §7 env passthrough → Task 5; §7 execution + §10 success criteria → Task 6. All mapped.
- **Type consistency:** `clamp_opt_iterations` name matches across Task 1 helper, wiring, and the wiring test. `build_comparison`/`render_md`/`score_cond_dir` names match across Task 3 and its test. The scorer result keys used in Task 3 (`precision_strict`, `recall_strict`, `f1_strict`, `f1_plancoverage`, `overclaim_strict`, `silent_use`, `deferred`, `actual`) are the existing `score_cond_dir`/`faithfulness.json` fields (verified: the actual-call list is under key `actual`; Task 2's test asserts `actual`).
- **Placeholders:** none — every code/test step has full content. (Task 2 notes a fallback if the actual-set key name differs — inspect `faithfulness.json`.)
- **Gating:** Task 6 (expensive ISM runs) is explicitly gated on user approval; Tasks 1–5 are cheap unit-tested code.
