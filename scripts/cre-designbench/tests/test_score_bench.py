"""
End-to-end tests for score_bench.py against invented fixtures.

The fixtures mirror the PRODUCTION layout: the contract object is parsed out of a
fenced ```json block in ``final_text.txt``, and the authoritative verdict comes
from ``runs.jsonl``. An earlier draft of these fixtures put the verdict at the
top level of ``design_result.json``; that shape does not exist in any real run,
the fixtures passed anyway, and the scorer returned all-None verdicts the first
time it met real data. Keep the fixtures shaped like production.

The mismatch-key test is the one that matters: it proves the scorer can report
disagreement. Without it, an all-1.00 result would be indistinguishable from a
scorer that always says "agree".
"""

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
SCORER = HERE.parent / "score_bench.py"
FIX = HERE / "fixtures"
RUN = FIX / "run_fixture"
TASKS = FIX / "tasks_fixture.jsonl"


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCORER), "--run-dir", str(RUN), "--tasks", str(TASKS), *args],
        capture_output=True, text=True,
    )


def both(r: subprocess.CompletedProcess) -> str:
    """SystemExit messages land on stderr; reports land on stdout."""
    return r.stdout + r.stderr


# ------------------------------------------------------------------ keyless

def test_keyless_runs_and_reports_all_four_fixtures():
    r = run()
    assert r.returncode == 0, r.stderr
    assert "items   : 4" in r.stdout


def test_contract_parsed_for_three_of_four():
    # FIX4 deliberately emits no JSON block.
    assert "contract parsed           : 3/4" in run().stdout


def test_refusal_with_designs_is_flagged():
    out = run().stdout
    assert "design/verdict consistent : 2/4" in out
    assert "INCONSISTENT: FIX3" in out
    assert "refusal verdict WITH designs : FIX3" in out


def test_absent_head_pair_is_detected():
    # FIX3 targets (lateral plate mesoderm, 3dpf): both marginals are in the
    # checkpoint vocabulary, the PAIR is not. Checking the axes separately would
    # miss this, which is the whole reason the check is on the pair.
    #
    # The residual is now split. Both sides valid with the pair missing is
    # correct behaviour on a vocabulary that is only about 20% occupied, so
    # FIX3 is reported under that heading and not as an unknown label.
    out = run().stdout
    assert "every emitted pair has a head            : 1/2" in out
    assert "label+timepoint BOTH valid, pair absent   : 1" in out
    assert "FIX3" in out.split("BOTH valid, pair absent")[1]
    assert "label not in vocabulary" not in out


def test_keyless_says_keyed_was_skipped():
    assert "Keyed scoring: SKIPPED" in run().stdout


# ------------------------------------------------------------------ dedup

def test_min_cost_dedup_is_refused():
    r = run("--dedup", "min-cost")
    assert r.returncode != 0
    assert "not supported" in both(r)
    assert "biases toward early abstention" in both(r)


def test_default_dedup_is_last():
    assert "dedup   : last" in run().stdout


def test_artifact_incoherent_rule_warns():
    out = run("--dedup", "first-ok").stdout
    assert "WARNING" in out
    assert "Prefer --dedup last" in out


# ------------------------------------------------------------------ keyed

def test_missing_key_fails_with_a_useful_message():
    r = run("--mode", "keyed", "--key", str(FIX / "absent.csv"))
    assert r.returncode != 0
    assert "answer key not found" in both(r)
    assert "cre-designbench-scoring-spec.md" in both(r)
    assert "--mode keyless" in both(r)


def test_keyed_agrees_with_the_matching_key():
    out = run("--mode", "keyed", "--key", str(FIX / "items_internal_fixture.csv")).stdout
    # Only the axis table rows carry a trailing rate; the UNAUTHORED list below
    # also starts with an axis name, so read the table region only.
    table = out.split("## Keyed")[1].split("UNAUTHORED")[0]
    rated = [ln for ln in table.splitlines() if ln.rstrip().endswith(("0.00", "1.00"))]
    assert len(rated) == 6, f"expected 6 axis rows, got:\n{table}"
    for line in rated:
        assert line.rstrip().endswith("1.00"), line


def test_keyed_reports_disagreement_with_a_deliberately_wrong_key():
    """The negative control. A scorer that cannot go red is not evidence."""
    out = run("--mode", "keyed",
              "--key", str(FIX / "items_internal_fixture_mismatch.csv")).stdout
    reds = [ln for ln in out.splitlines() if ln.rstrip().endswith("0.00")]
    assert len(reds) >= 6, f"expected every axis to disagree, got:\n{out}"


def test_unauthored_key_cells_are_skipped_not_failed():
    # FIX2 leaves the judgement columns blank; those must not count as failures.
    out = run("--mode", "keyed", "--key", str(FIX / "items_internal_fixture.csv")).stdout
    assert "UNAUTHORED key cells" in out
