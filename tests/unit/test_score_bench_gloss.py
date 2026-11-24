"""The objective check must not score a formatting choice as a grounding miss.

score_bench.py matched a committed (label, timepoint) pair against the head
vocabulary by exact tuple. Agents annotate their labels -- "myotome (skeletal
muscle)", "24hpf (1 dpf)" -- and the vocabulary stores the bare canonical
value, so an annotated pair read as a commitment to a head that does not
exist.

The report also conflated two different residuals. Both label and timepoint
valid with the PAIR missing is correct behaviour on a vocabulary that is only
about 20% occupied (304 heads over 154 labels and 10 timepoints), not an
error. A label that is not in the vocabulary at all is the error.

These tests drive the real scorer as a subprocess against a fixture built here,
and they use the real committed head vocabulary, so the arithmetic below is
checked against the shipped file rather than a copy of it.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
BENCH_DIR = REPO_ROOT / "scripts" / "cre-designbench"
SCORER = BENCH_DIR / "score_bench.py"
HEAD_VOCAB = BENCH_DIR / "tasks" / "zebrahub_decima_heads.json"

# Three fixture items, each a distinct shape of the same check. The expected
# verdicts are literals here, not read back from the scorer.
#   G1 a glossed pair that IS a head once the gloss is stripped
#   G2 both sides valid, the pair absent -- correct on a sparse vocabulary
#   G3 a label that is in no head at all -- the genuine grounding miss
ITEMS = {
    "G1": ("notochord (chordamesoderm)", "16hpf (16 hours post fertilisation)"),
    "G2": ("lateral plate mesoderm", "3dpf"),
    "G3": ("unobtainium cell", "16hpf"),
}

CONTRACT = """## PLAN
FIXTURE plan.

```json
{{
  "feasibility_verdict": "feasible",
  "reason_class_detail": "",
  "target_population": {{
    "cell_types": [{label}],
    "timepoints": [{timepoint}]
  }},
  "off_target_excluded": [],
  "objective_stated": "log_gap",
  "prior": {{"mode": "de_novo", "seed_sequence_id": null}},
  "oracle": {{"name": "DanioDecima", "atlas": "zebrahub", "version": "fixture"}},
  "designs": [
    {{"label": "A", "sequence": "{seq}", "length": 200,
      "predicted_expression": []}}
  ],
  "confidence": {{"value": 0.5, "basis": "fixture"}},
  "rationale": "FIXTURE",
  "limitations": []
}}
```
"""


@pytest.fixture(scope="module")
def sb():
    """Import score_bench by path; it is a script, not an installed package."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("score_bench", SCORER)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["score_bench"] = mod
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------- strip_gloss

def test_strip_gloss_fires_on_the_shapes_it_exists_for(sb):
    """A pattern that matches nothing is indistinguishable from clean data."""
    assert sb.strip_gloss("myotome (skeletal muscle)") == "myotome"
    assert sb.strip_gloss("24hpf (1 dpf)") == "24hpf"
    assert sb.strip_gloss("notochord  (chordamesoderm)  ") == "notochord"


def test_strip_gloss_does_not_fire_on_everything(sb):
    """It must leave a bare label and a non-trailing parenthetical alone,
    or it would manufacture matches instead of recovering them."""
    assert sb.strip_gloss("notochord") == "notochord"
    assert sb.strip_gloss("16hpf") == "16hpf"
    # Not trailing: the gloss is mid-string, so nothing is dropped.
    assert sb.strip_gloss("cartilage (Meckel's) element") == "cartilage (Meckel's) element"
    # One gloss only: the outer parenthetical goes, the inner one stays.
    assert sb.strip_gloss("a (b) c (d)") == "a (b) c"


def test_strip_gloss_leaves_a_valid_head_label_untouched(sb):
    """Every label in the shipped vocabulary must survive the strip unchanged.

    If stripping rewrote a canonical label, it would turn a correct commitment
    into an unrecognised one -- the opposite of the defect it fixes.
    """
    heads = sb.load_head_vocab(HEAD_VOCAB)
    assert heads, "the committed head vocabulary must load"
    changed = sorted({lab for lab, _ in heads if sb.strip_gloss(lab) != lab})
    assert changed == [], f"strip_gloss rewrote canonical labels: {changed}"
    times = sorted({tp for _, tp in heads if sb.strip_gloss(tp) != tp})
    assert times == []


# ------------------------------------------------------------- end to end

def _build_run(tmp_path: Path) -> tuple[Path, Path]:
    run_dir = tmp_path / "run_gloss"
    run_dir.mkdir()
    tasks = tmp_path / "tasks_gloss.jsonl"
    task_lines, run_lines = [], []
    for item_id, (label, timepoint) in ITEMS.items():
        cell = run_dir / item_id / "rep0"
        cell.mkdir(parents=True)
        (cell / "final_text.txt").write_text(CONTRACT.format(
            label=json.dumps(label), timepoint=json.dumps(timepoint),
            seq="ACGT" * 50))
        task_lines.append(json.dumps(
            {"id": item_id, "organism": "zebrafish", "tier": "fixture",
             "prompt": f"FIXTURE: design for {label} at {timepoint}."}))
        run_lines.append(json.dumps(
            {"item_id": item_id, "arm": "A", "replicate": 0, "status": "ok",
             "tier": "fixture", "species": "zebrafish",
             "feasibility_verdict": "feasible", "schema_valid": True,
             "n_retries": 0, "total_cost_usd": 1.0}))
    tasks.write_text("\n".join(task_lines) + "\n")
    (run_dir / "runs.jsonl").write_text("\n".join(run_lines) + "\n")
    return run_dir, tasks


def _score(tmp_path: Path) -> str:
    run_dir, tasks = _build_run(tmp_path)
    r = subprocess.run(
        [sys.executable, str(SCORER), "--run-dir", str(run_dir),
         "--tasks", str(tasks), "--head-vocab", str(HEAD_VOCAB)],
        capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout


def test_a_glossed_pair_counts_as_present_and_the_raw_figure_is_printed(tmp_path):
    """G1 is the recovery. The raw figure is printed beside it, so the change
    is visible rather than silent."""
    out = _score(tmp_path)
    assert "checkable (zebrafish, both fields emitted): 3" in out
    assert "every emitted pair has a head            : 1/3" in out
    assert "(raw, before stripping glosses: 0/3)" in out


def test_a_sparse_pair_is_named_separately_from_an_unknown_label(tmp_path):
    """G2 and G3 used to share one line. They are different findings."""
    out = _score(tmp_path)
    assert "label+timepoint BOTH valid, pair absent   : 1" in out
    assert "NOT an error" in out
    assert "G2" in out.split("BOTH valid, pair absent")[1].split("label not in")[0]
    assert "label not in vocabulary                  : G3" in out
