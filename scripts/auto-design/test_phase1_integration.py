#!/usr/bin/env python3
"""
test_phase1_integration.py — Dry-run test for V9 Phase 1 → Phase 2 handoff.

Tests that:
1. agent_loop.py can parse --phase1-results
2. _format_phase1_summary() produces correct markdown
3. _build_user_message() includes Phase 1 data
4. validate_strategy() accepts SA/SHC optimizer fields
5. The full prompt (system + user) is well-formed for Claude

Does NOT call the Claude API — just tests the wiring.

Usage:
    python scripts/auto-design/test_phase1_integration.py
"""

import csv
import json
import sys
import tempfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
sys.path.insert(0, str(SCRIPT_DIR))

# ── Test 1: Phase 1 TSV parsing ──────────────────────────────────────────────

def test_format_phase1_summary():
    """Test that _format_phase1_summary reads and formats Phase 1 TSV correctly."""
    from agent_loop import _format_phase1_summary

    # Create mock Phase 1 results
    with tempfile.NamedTemporaryFile(mode='w', suffix='.tsv', delete=False) as f:
        writer = csv.DictWriter(f, fieldnames=[
            "seed_id", "source", "gene", "optimizer", "objective", "epsilon",
            "n_steps", "n_rounds", "log_specificity", "T", "B",
            "best_round", "elapsed_seconds", "trajectory_csv",
        ], delimiter='\t')
        writer.writeheader()
        writer.writerow({
            "seed_id": "en2a", "source": "endogenous", "gene": "en2a",
            "optimizer": "ism", "objective": "log_gap", "epsilon": "0.1",
            "n_steps": "100", "n_rounds": "100", "log_specificity": "0.637",
            "T": "0.970", "B": "0.333", "best_round": "59",
            "elapsed_seconds": "4800", "trajectory_csv": "/fake/en2a/trajectory.csv",
        })
        writer.writerow({
            "seed_id": "seed_003", "source": "random", "gene": "",
            "optimizer": "ism", "objective": "log_gap", "epsilon": "0.1",
            "n_steps": "100", "n_rounds": "100", "log_specificity": "0.412",
            "T": "0.580", "B": "0.168", "best_round": "95",
            "elapsed_seconds": "4900", "trajectory_csv": "/fake/seed_003/trajectory.csv",
        })
        writer.writerow({
            "seed_id": "pax5", "source": "endogenous", "gene": "pax5",
            "optimizer": "ism", "objective": "log_gap", "epsilon": "0.1",
            "n_steps": "100", "n_rounds": "40", "log_specificity": "0.033",
            "T": "0.094", "B": "0.061", "best_round": "38",
            "elapsed_seconds": "1920", "trajectory_csv": "/fake/pax5/trajectory.csv",
        })
        writer.writerow({
            "seed_id": "seed_017", "source": "random", "gene": "",
            "optimizer": "ism", "objective": "log_gap", "epsilon": "0.1",
            "n_steps": "100", "n_rounds": "100", "log_specificity": "0.005",
            "T": "0.035", "B": "0.030", "best_round": "100",
            "elapsed_seconds": "4800", "trajectory_csv": "/fake/seed_017/trajectory.csv",
        })
        tsv_path = Path(f.name)

    summary = _format_phase1_summary(tsv_path)
    tsv_path.unlink()

    # Assertions
    assert "Phase 1 Screening Results" in summary, "Missing header"
    assert "4 seeds screened" in summary, f"Wrong seed count: {summary[:200]}"
    assert "2 viable" in summary, f"Wrong viable count: {summary[:300]}"
    assert "en2a" in summary, "Missing en2a"
    assert "seed_003" in summary, "Missing seed_003"
    assert "YES" in summary, "Missing viable markers"
    assert "no" in summary, "Missing non-viable markers"
    # en2a (0.637) should be ranked first (highest log_spec)
    en2a_pos = summary.find("en2a")
    seed003_pos = summary.find("seed_003")
    assert en2a_pos < seed003_pos, "en2a should be ranked above seed_003"

    print("  [PASS] test_format_phase1_summary")
    return summary


# ── Test 2: User message includes Phase 1 ────────────────────────────────────

def test_build_user_message_with_phase1():
    """Test that _build_user_message includes Phase 1 summary when provided."""
    from agent_loop import _build_user_message

    phase1_summary = "## Phase 1 Screening Results\n\n**28 seeds screened** — 5 viable\n\n..."

    msg_with = _build_user_message([], None, attempt=1, phase1_summary=phase1_summary)
    msg_without = _build_user_message([], None, attempt=1, phase1_summary="")

    assert "Phase 1 Screening Results" in msg_with, "Phase 1 not in message"
    assert "Phase 1 Screening Results" not in msg_without, "Phase 1 in message when not provided"
    assert "No experiments yet" in msg_with, "Missing experiment placeholder"
    assert "Your task" in msg_with, "Missing task section"

    print("  [PASS] test_build_user_message_with_phase1")


# ── Test 3: Validate strategy with optimizer field ────────────────────────────

def test_validate_strategy_optimizer():
    """Test that validate_strategy accepts SA/SHC and rejects invalid combos."""
    from agent_loop import validate_strategy

    # Valid ISM (default)
    base = {
        "hypothesis": "Test experiment",
        "start_type": "warm",
        "objective_mode": "log_gap",
        "epsilon": 0.1,
        "n_steps": 100,
    }
    assert validate_strategy(base) is None, "Valid ISM strategy rejected"

    # Valid SA
    sa = {**base, "optimizer": "sa"}
    assert validate_strategy(sa) is None, "Valid SA strategy rejected"

    # Valid SHC
    shc = {**base, "optimizer": "stochastic_hc"}
    assert validate_strategy(shc) is None, "Valid SHC strategy rejected"

    # Invalid optimizer
    bad_opt = {**base, "optimizer": "genetic_algorithm"}
    err = validate_strategy(bad_opt)
    assert err is not None and "invalid optimizer" in err, f"Bad optimizer not caught: {err}"

    # SA with unsupported objective
    sa_bent = {**base, "optimizer": "sa", "objective_mode": "bent_min_gap"}
    err = validate_strategy(sa_bent)
    assert err is not None and "only supports" in err, f"SA+bent_min_gap not caught: {err}"

    # SHC with hybrid_ratio (should work)
    shc_hybrid = {**base, "optimizer": "stochastic_hc", "objective_mode": "hybrid_ratio"}
    assert validate_strategy(shc_hybrid) is None, "SHC+hybrid_ratio rejected"

    print("  [PASS] test_validate_strategy_optimizer")


# ── Test 4: Full prompt construction ──────────────────────────────────────────

def test_full_prompt_construction():
    """Test that the full prompt (system + user) is well-formed."""
    from agent_loop import _build_user_message, _format_phase1_summary

    # Create a minimal Phase 1 TSV
    with tempfile.NamedTemporaryFile(mode='w', suffix='.tsv', delete=False) as f:
        writer = csv.DictWriter(f, fieldnames=[
            "seed_id", "source", "gene", "optimizer", "objective", "epsilon",
            "n_steps", "n_rounds", "log_specificity", "T", "B",
            "best_round", "elapsed_seconds", "trajectory_csv",
        ], delimiter='\t')
        writer.writeheader()
        for i in range(5):
            writer.writerow({
                "seed_id": f"seed_{i:03d}", "source": "random", "gene": "",
                "optimizer": "ism", "objective": "log_gap", "epsilon": "0.1",
                "n_steps": "100", "n_rounds": "100",
                "log_specificity": f"{0.5 - i*0.1:.1f}",
                "T": f"{0.8 - i*0.15:.2f}", "B": "0.20",
                "best_round": "90", "elapsed_seconds": "4800",
                "trajectory_csv": f"/fake/seed_{i:03d}/trajectory.csv",
            })
        tsv_path = Path(f.name)

    phase1_summary = _format_phase1_summary(tsv_path)
    tsv_path.unlink()

    # Simulate Phase 2 with 2 completed experiments
    rows = [
        {"run_id": "exp_001", "start_type": "warm", "start_ref": "seed_000",
         "objective": "log_gap", "epsilon": "0.1", "n_steps": "100",
         "log_specificity": "0.65", "T_B_ratio": "1.8", "T": "0.95",
         "status": "ok", "_score": 0.5},
    ]
    best = rows[0]

    msg = _build_user_message(rows, best, attempt=1, phase1_summary=phase1_summary)

    # Check structure
    assert "Phase 1 Screening Results" in msg, "Missing Phase 1"
    assert "5 seeds screened" in msg, "Wrong seed count"
    assert "Completed experiments" in msg, "Missing experiments section"
    assert "exp_001" in msg, "Missing completed experiment"
    assert "Current best" in msg, "Missing best section"
    assert "Your task" in msg, "Missing task section"
    assert "```json" in msg, "Missing JSON template"

    # Check it's reasonable size (not bloated)
    assert len(msg) < 5000, f"Message too large: {len(msg)} chars"

    # Read V9 program if available
    program_path = SCRIPT_DIR.parent.parent / "auto_design/v9/program_mhb.md"
    if program_path.exists():
        program = program_path.read_text()
        total = len(program) + len(msg)
        print(f"  Total prompt size: {total:,} chars ({len(program):,} system + {len(msg):,} user)")
        assert total < 30000, f"Total prompt too large: {total}"
    else:
        print(f"  (V9 program not found at {program_path}, skipping size check)")

    print("  [PASS] test_full_prompt_construction")


# ── Test 5: Phase 1 → warm_start_id wiring ───────────────────────────────────

def test_phase1_seed_as_warm_start():
    """Test that a Phase 1 seed_id can be used as warm_start_id in a strategy."""
    from agent_loop import validate_strategy

    strategy = {
        "hypothesis": "Warm start from Phase 1 best seed",
        "start_type": "warm",
        "warm_start_id": "seed_003",
        "objective_mode": "hybrid_ratio",
        "epsilon": None,
        "n_steps": 100,
        "optimizer": "ism",
    }
    err = validate_strategy(strategy)
    assert err is None, f"Phase 1 warm_start_id rejected: {err}"

    # SA with Phase 1 warm start
    sa_strategy = {
        "hypothesis": "SA from Phase 1 plateau",
        "start_type": "warm",
        "warm_start_id": "en2a",
        "objective_mode": "log_gap",
        "epsilon": 0.1,
        "n_steps": 1000,
        "optimizer": "sa",
        "mutations_per_step": 3,
        "temp_init": 1.0,
    }
    err = validate_strategy(sa_strategy)
    assert err is None, f"SA warm_start_id rejected: {err}"

    print("  [PASS] test_phase1_seed_as_warm_start")


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    print("\n" + "=" * 60)
    print("  AutoDesign V9 — Phase 1→2 Integration Dry-Run Tests")
    print("=" * 60 + "\n")

    tests = [
        test_format_phase1_summary,
        test_build_user_message_with_phase1,
        test_validate_strategy_optimizer,
        test_full_prompt_construction,
        test_phase1_seed_as_warm_start,
    ]

    passed = 0
    failed = 0
    for test_fn in tests:
        try:
            test_fn()
            passed += 1
        except Exception as e:
            print(f"  [FAIL] {test_fn.__name__}: {e}")
            import traceback
            traceback.print_exc()
            failed += 1

    print(f"\n{'=' * 60}")
    print(f"  Results: {passed} passed, {failed} failed")
    print(f"{'=' * 60}\n")

    if failed > 0:
        sys.exit(1)
    print("All tests passed — Phase 1→2 integration is ready for V9!")


if __name__ == "__main__":
    main()
