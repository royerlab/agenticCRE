"""Guards for the SI-3 replication changes. CPU only, no DanioDecima checkpoint.

Run with:

    pytest analysis/mhb-optimizer-benchmark/test_si3_replication.py -q

NOTE: ``testpaths = ["tests"]`` in pyproject.toml, so a bare ``pytest`` does NOT
collect this file. It has to be named explicitly (see the theme README).

Every assertion here was mutation-tested: the thing it guards was broken and the
test was confirmed to go red. A check that cannot fail is not evidence.
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(HERE))

import si3_config as cfg                                          # noqa: E402
import make_start_sequences as mss                                # noqa: E402

# Recorded when the FASTA was generated. If this drifts, the 25 runs no longer
# share their starts and nothing is comparable.
START_FASTA_SHA256 = "b0a966a8cb2c406017c65922f8c9fdb501e02acc11547eaf7112e916f0c62bbc"


# --- scaffold resolution -----------------------------------------------------

def test_legacy_scaffold_reproduces_pre_change_constants():
    """Registry-resolved legacy == the constants run_optimizer.py used to hardcode."""
    from agenticcre.sdk.tools.decima_tools import EBFP_CARGO_SEQ

    spec = cfg.assert_legacy_matches_pre_change_constants()
    assert (spec.chromosome, spec.tss_start) == ("4", 29480218)
    assert spec.minimal_promoter_seq == ""
    assert spec.cargo_seq == EBFP_CARGO_SEQ
    assert len(spec.cargo_seq) == 717


def test_real_scaffold_resolves_to_the_wetlab_reporter():
    spec = cfg.resolve_scaffold("real")
    assert spec.insertion_site_name == "pIGLET14a"
    assert (spec.chromosome, spec.tss_start) == ("14", 32826253)
    assert spec.minimal_promoter_name == "beta_globin_min"
    assert len(spec.minimal_promoter_seq) == 129
    assert spec.fp_name == "mNeonGreen"
    assert spec.has_polya


def test_unknown_scaffold_kind_raises():
    with pytest.raises(ValueError):
        cfg.resolve_scaffold("realistic")


@pytest.mark.parametrize(
    "field,value",
    [
        ("fp_name", "eGFP"),
        ("minimal_promoter_name", "some_other_promoter"),
        ("insertion_site_name", "pIGLET24b"),
        ("minimal_promoter_seq", ""),
    ],
)
def test_real_scaffold_guard_rejects_a_substituted_component(field, value):
    """The guard must fire on each component the design spec locks."""
    import dataclasses
    good = cfg.resolve_scaffold("real")
    bad = dataclasses.replace(good, **{field: value})
    with pytest.raises(AssertionError):
        cfg._assert_scaffold(bad)


@pytest.mark.parametrize(
    "field,value",
    [
        ("tss_start", 29480219),
        ("chromosome", "14"),
        ("minimal_promoter_seq", "ACGT"),
        ("fp_name", "mNeonGreen"),
        ("cargo_seq", "A" * 717),   # SAME LENGTH: a length-only guard would miss it
    ],
)
def test_legacy_scaffold_guard_rejects_a_substituted_component(field, value):
    import dataclasses
    good = cfg.resolve_scaffold("legacy")
    bad = dataclasses.replace(good, **{field: value})
    with pytest.raises(AssertionError):
        cfg._assert_scaffold(bad)


# --- start sequences ---------------------------------------------------------

def test_start_fasta_checksum_is_stable():
    text = cfg.DEFAULT_START_FASTA.read_text()
    assert hashlib.sha256(text.encode()).hexdigest() == START_FASTA_SHA256


def test_start_fasta_is_regenerable_byte_for_byte():
    assert mss.render_fasta(mss.generate_starts()) == cfg.DEFAULT_START_FASTA.read_text()


def test_starts_are_five_distinct_200bp_acgt_sequences():
    entries = cfg.read_fasta(cfg.DEFAULT_START_FASTA)
    seqs = [s for _, s in entries]
    assert len(seqs) == 5
    assert len(set(seqs)) == 5
    assert all(len(s) == 200 for s in seqs)
    assert all(set(s) <= set("ACGT") for s in seqs)


def test_no_endogenous_starts_leaked_in():
    """Section 4: random starts only. Mixing triples the variance."""
    headers = [h for h, _ in cfg.read_fasta(cfg.DEFAULT_START_FASTA)]
    assert all("rng=numpy.default_rng" in h for h in headers)
    for name in ("mbd3b", "sox19a", "si:ch211"):
        assert not any(name in h for h in headers)


def test_start_index_is_honoured():
    for i in range(5):
        seq, prov = cfg.load_start_sequence(cfg.DEFAULT_START_FASTA, i)
        assert f"#{i} " in prov
        assert seq == cfg.read_fasta(cfg.DEFAULT_START_FASTA)[i][1]


def test_start_index_out_of_range_raises():
    with pytest.raises(ValueError):
        cfg.load_start_sequence(cfg.DEFAULT_START_FASTA, 5)


def test_start_index_without_fasta_raises():
    """The legacy seed42 config holds one sequence; an index is meaningless."""
    with pytest.raises(ValueError):
        cfg.load_start_sequence(None, 1)


# --- oracle metering ---------------------------------------------------------

WINDOW = 4096
OFFSET = 1024
N_TASKS = 6


def _fake_tools(element_len: int = 10):
    """A real ZebrafishDecimaTools with a stub model, so the REAL predict paths run."""
    import torch
    from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

    tools = ZebrafishDecimaTools(
        checkpoint_dir="/nonexistent", genome="GRCz11", tss_location=("4", 1),
        window_size=WINDOW, tss_offset=OFFSET, device="cpu",
    )
    rng = np.random.default_rng(0)
    tools.full_sequence = "".join(rng.choice(list("ACGT"), size=WINDOW))
    tools.task_df = pd.DataFrame({
        "zebrafish_anatomy_ontology_class_fine": [
            "midbrain hindbrain boundary", "notochord", "somite",
            "midbrain hindbrain boundary", "notochord", "somite",
        ],
        "timepoint": ["16hpf"] * 3 + ["24hpf"] * 3,
    })

    class _StubModel:
        def forward(self, x):
            n = x.shape[0] if x.dim() == 3 else 1
            # Deterministic pseudo-scores from the input, so ISM sees a landscape.
            base = x[..., OFFSET:OFFSET + element_len].sum(dim=-1).reshape(n, -1)
            vals = base[:, :1].repeat(1, N_TASKS) * 0.01
            vals = vals + torch.arange(N_TASKS, dtype=torch.float32) * 0.1
            return vals if x.dim() == 3 else vals[0]

    tools.model = _StubModel()
    tools._load_model = lambda: None
    return tools


def test_counter_increments_once_per_sequence():
    tools = _fake_tools()
    assert tools.oracle_calls == 0
    tools.predict_activity("ACGTACGTAC")
    assert tools.oracle_calls == 1
    tools.predict_activity_batch(["ACGTACGTAC"] * 7, batch_size=3)
    assert tools.oracle_calls == 8
    tools.predict_activity_batch([])
    assert tools.oracle_calls == 8
    tools.reset_oracle_calls()
    assert tools.oracle_calls == 0


def test_meter_counter_and_forward_rows_all_agree():
    tools = _fake_tools()
    target = np.array([0]); background = np.array([1, 2])
    fwd = cfg.ForwardPassCounter(tools.model)
    meter = cfg.OracleMeter(tools, target, background)
    with meter:
        tools.predict_activity("ACGTACGTAC")
        tools.predict_activity_batch(["ACGTACGTAC", "TTTTTTTTTT", "GGGGGGGGGG"],
                                     batch_size=2)
    fwd.uninstall()
    assert meter.n_calls == 4
    assert tools.oracle_calls == 4
    assert fwd.rows == 4
    assert fwd.calls == 3          # 1 single + 2 batches of size 2 and 1


def test_meter_restores_the_original_methods():
    """After uninstall the instance must not shadow the class methods."""
    tools = _fake_tools()
    assert "predict_activity" not in vars(tools)
    meter = cfg.OracleMeter(tools, np.array([0]), np.array([1]))
    with meter:
        assert "predict_activity" in vars(tools)
        assert "predict_activity_batch" in vars(tools)
    assert "predict_activity" not in vars(tools)
    assert "predict_activity_batch" not in vars(tools)
    # and the underlying counter still works through normal class dispatch
    before = tools.oracle_calls
    tools.predict_activity("ACGTACGTAC")
    assert tools.oracle_calls == before + 1
    assert meter.n_calls == 0                # the meter stopped recording


def test_ism_measured_calls_equal_the_analytic_formula():
    """The counter is checked against n_rounds x L x 3 on the real ISM loop.

    ISM is the one method whose formula is trustworthy, which is exactly why it
    is the cross-check for the measurement.
    """
    element_len = 10
    rounds = 3
    tools = _fake_tools(element_len)
    start = "ACGTACGTAC"
    assert len(start) == element_len

    meter = cfg.OracleMeter(tools, np.array([0]), np.array([1, 2]))
    with meter:
        tools.optimize_sequence(
            start_sequence=start,
            target_celltype="midbrain hindbrain boundary",
            timepoint="16hpf",
            max_iterations=rounds,
            early_stopping_patience=rounds + 1,
            objective_mode="log_gap",
            ratio_epsilon=0.1,
            verbose=False,
        )
    analytic = rounds * element_len * 3
    assert tools.oracle_calls == analytic
    assert meter.n_calls == analytic


def test_ladder_rungs_read_off_one_trajectory():
    meter = cfg.OracleMeter.__new__(cfg.OracleMeter)
    meter.scores = [0.0, 1.0, 0.5, 2.0, 1.5]
    assert meter.score_at_rung(1) == 0.0
    assert meter.score_at_rung(3) == 1.0
    assert meter.score_at_rung(5) == 2.0
    assert meter.score_at_rung(6) is None        # budget never reached


def test_ism_rejects_a_budget_that_is_not_a_whole_number_of_rounds():
    import run_optimizer
    with pytest.raises(ValueError, match="not a multiple"):
        run_optimizer.run_ism(None, "A" * 200, "", Path("/tmp"), 1801, 0)


def test_sa_rejects_a_budget_that_is_not_a_whole_number_of_steps():
    import run_optimizer
    with pytest.raises(ValueError, match="not a multiple"):
        run_optimizer.run_sa(None, "A" * 200, "", Path("/tmp"), 1801, 0,
                             proposals_per_step=8)


def test_every_ladder_rung_is_reachable_by_all_three_discrete_methods():
    """600 divides every rung, so ISM (600/round), SA (8) and AdaLead (8) land exactly."""
    for rung in cfg.LADDER_RUNGS:
        assert rung % cfg.ISM_CALLS_PER_ROUND == 0
        assert rung % 8 == 0
    assert cfg.LADDER_RUNGS[-1] == cfg.MATCHED_BUDGET


def test_celltype_panel_has_one_entry_per_head_at_the_timepoint():
    import run_optimizer
    tools = _fake_tools()
    tgt, bg = tools.filter_celltypes("midbrain hindbrain boundary", "16hpf")
    panel = run_optimizer.celltype_panel(tools, tgt, bg)
    assert panel["n_celltypes"] == 3            # the stub has 3 heads at 16hpf
    assert sum(panel["is_target"]) == 1
    assert panel["n_tasks_all_timepoints"] == 6
    assert len(panel["celltypes"]) == len(panel["task_indices"]) == 3
