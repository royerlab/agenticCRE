"""Golden pins for the canonical ``log_gap`` definition.

Fifteen sites in ``src/`` compute a target-vs-background log gap, and they
reduce to four distinct formulas. The name ``log_gap`` was attached to more than
one of them. This module pins the canonical definition so a change to any
formula fails a test rather than moving a published number quietly.

The count comes from this command, less the three continuation lines it counts
twice (``qc.py:372``, ``ledidi_tools.py:292``, ``zebrafish_decima_tools.py:3000``),
less ``zebrafish_decima_tools.py:2970``, which is a sequence entropy and not a
gap, plus ``decima_tools.py`` itself, which the pattern no longer matches:

    grep -rn "np\\.log(\\|math\\.log(\\|np\\.log2(\\|torch\\.log(" \\
      --include=*.py src/agenticcre/ | grep -v "_retired" \\
      | grep -iE "target|background|bg_mean|tm_vals"


Canonical definition, established by measurement rather than by assertion:

    log_gap = ln(target_mean + eps) - ln(background_mean + eps),  eps = 0.1

It is chosen because it is the only one of the four that reproduces the
``log_gap`` column of the flagship MHB campaign, whose values the paper reports.
Those seven (target_mean, background_mean, log_gap) triples are copied into
``PUBLISHED_ARMS`` below from
``analysis/mhb-optimizer-benchmark/sequences/si3_rederived.csv``, which stores
six decimal places. The same form is specified in
``docs/lessons/objective-function-evaluation-protocol.md`` and is the epsilon the
campaign ran (``analysis/mhb-optimizer-benchmark/si3_config.py``:
``RATIO_EPSILON = 0.1``).

Run:

    LD_LIBRARY_PATH=/home/yang-joon.kim/.conda/envs/gReLu/lib \\
      PYTHONPATH=src python -m pytest tests/regression -q -p no:randomly
"""

import math

import numpy as np
import pytest

from agenticcre.sdk.tools.decima_tools import (
    LOG_GAP_DEFINITION_ID,
    LOG_GAP_EPSILON,
    LOG_GAP_FORMULA,
    canonical_log_gap,
    log_gap_provenance,
)

# Tolerance for "reproduces the published column". The CSV stores six decimal
# places, so half a unit in the last place is 5e-7; 2e-6 leaves room for the
# rounding of the target_mean and background_mean columns as well.
PUBLISHED_TOL = 2e-6

#: (arm, target_mean, background_mean, published_log_gap) from
#: analysis/mhb-optimizer-benchmark/sequences/si3_rederived.csv.
PUBLISHED_ARMS = [
    ("sa_1_proposal", 2.028811, 0.521239, 1.231603),
    ("adalead_60k", 2.080905, 0.561779, 1.192563),
    ("ism", 1.289953, 0.416800, 0.989370),
    ("ledidi", 1.250003, 0.406210, 0.980911),
    ("fsp_ste", 1.101266, 0.352266, 0.976860),
    ("sa_best_of_32", 0.270174, 0.153887, 0.377084),
    ("fsp_gumbel", 0.184759, 0.167116, 0.063959),
]

#: (label, target_mean, background_mean, expected_log_gap) at eps = 0.1.
#: Full double precision, so any change to the base, the epsilon, or the
#: placement of the epsilon moves at least one of these.
CANONICAL_GOLDENS = [
    ("sa_1_proposal", 2.028811, 0.521239, 1.2316030158638374),
    ("adalead_60k", 2.080905, 0.561779, 1.1925635439089612),
    ("ism", 1.289953, 0.4168, 0.9893692601350343),
    ("ledidi", 1.250003, 0.40621, 0.980910490698798),
    ("fsp_ste", 1.101266, 0.352266, 0.9768607773428573),
    ("sa_best_of_32", 0.270174, 0.153887, 0.3770838792266673),
    ("fsp_gumbel", 0.184759, 0.167116, 0.06396018752032773),
    # Edge cases. A flat pair must give exactly zero, and the additive epsilon
    # must keep a zero background finite — the property the retired
    # clamp-and-divide form did not have.
    ("flat", 1.0, 1.0, 0.0),
    ("low_activity_a", 0.01, 0.001, 0.08535984895115689),
    ("low_activity_b", 0.001, 0.0001, 0.008950830520084274),
    ("zero_background", 1.0, 0.0, 2.3978952727983702),
    ("both_zero", 0.0, 0.0, 0.0),
]


# ---------------------------------------------------------------------------
# The canonical definition itself
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("label,t,b,expected", CANONICAL_GOLDENS)
def test_canonical_log_gap_golden_values(label, t, b, expected):
    """Pin ln(T+0.1) - ln(B+0.1) to full precision on fixed inputs."""
    assert canonical_log_gap(t, b) == pytest.approx(expected, abs=1e-12)


def test_canonical_constants_are_the_documented_ones():
    """The epsilon and the formula string are themselves part of the contract.

    A payload consumer branches on ``LOG_GAP_DEFINITION_ID``, so changing it is
    a breaking change and must be a deliberate one.
    """
    assert LOG_GAP_EPSILON == 0.1
    assert LOG_GAP_DEFINITION_ID == "ln_additive_eps"
    assert LOG_GAP_FORMULA == (
        "ln(target_mean + eps) - ln(background_mean + eps)"
    )


@pytest.mark.parametrize("arm,t,b,published", PUBLISHED_ARMS)
def test_canonical_reproduces_published_campaign(arm, t, b, published):
    """The canonical definition is the one behind the paper's numbers.

    This is the test that makes the choice of definition a measurement rather
    than a preference. If it fails, either the formula moved or the published
    table did, and the two must be reconciled before anything ships.
    """
    assert canonical_log_gap(t, b) == pytest.approx(published, abs=PUBLISHED_TOL)


def test_canonical_rejects_an_undefined_log_argument():
    """A non-positive log argument is raised, never clamped.

    Clamping is how the retired definition produced a value that grew without
    bound as the background approached zero.
    """
    with pytest.raises(ValueError, match="non-positive log argument"):
        canonical_log_gap(-1.0, 0.5)
    with pytest.raises(ValueError, match="epsilon must be > 0"):
        canonical_log_gap(1.0, 0.5, epsilon=0.0)


# ---------------------------------------------------------------------------
# The agent-facing payload names its definition
# ---------------------------------------------------------------------------

def test_provenance_block_identifies_the_canonical_definition():
    prov = log_gap_provenance()
    assert prov == {
        "log_gap_definition_id": "ln_additive_eps",
        "log_gap_formula": "ln(target_mean + eps) - ln(background_mean + eps)",
        "log_gap_epsilon": 0.1,
        "log_gap_log_base": "e",
        "log_gap_is_canonical": True,
    }


def test_provenance_flags_a_non_canonical_epsilon():
    """A run that used another epsilon must say so in the payload.

    Without this, a 0.01 run and a 0.1 run are indistinguishable downstream,
    and they differ by up to 1.4846x on the published pairs.
    """
    prov = log_gap_provenance(epsilon=0.01)
    assert prov["log_gap_epsilon"] == 0.01
    assert prov["log_gap_is_canonical"] is False
    assert prov["log_gap_definition_id"] == "ln_additive_eps"


class _FakeTaskFrame:
    """Minimal stand-in for the task DataFrame slice filter_celltypes returns."""

    def __init__(self, indices):
        import pandas as pd

        self.index = pd.Index(indices)


class _FakeDecimaTools:
    """Stand-in oracle with a fixed prediction vector.

    The real oracle needs the DanioDecima checkpoint and a GPU. The quantity
    under test is the arithmetic and the payload assembly, not the model, so
    the predictions are supplied directly: tasks 0 and 1 are the target, tasks
    2 to 4 the background.
    """

    def __init__(self, target_mean, background_mean):
        self._preds = np.array(
            [target_mean] * 2 + [background_mean] * 3, dtype=float
        )

    def predict_activity(self, **_kwargs):
        return self._preds

    def filter_celltypes(self, **_kwargs):
        return _FakeTaskFrame([0, 1]), _FakeTaskFrame([2, 3, 4])


def _predict_payload(monkeypatch, target_mean, background_mean):
    from agenticcre.sdk.tools import decima_tools

    monkeypatch.setattr(
        decima_tools,
        "get_tools_instance",
        lambda **_kw: _FakeDecimaTools(target_mean, background_mean),
    )
    return decima_tools.decima_predict(
        "ACGT" * 50,
        target_celltype="midbrain hindbrain boundary",
        timepoint="16hpf",
        legacy_scaffold=True,
    )


def test_decima_predict_payload_states_which_definition_it_carries(monkeypatch):
    """A real decima_predict payload, with the model replaced by fixed values.

    The payload must be self-describing: a consumer holding only this dict can
    tell which of the repository's formulas produced ``log_gap``.
    """
    t, b = 2.028811, 0.521239
    payload = _predict_payload(monkeypatch, t, b)

    assert payload["target_mean"] == pytest.approx(t, abs=1e-12)
    assert payload["background_mean"] == pytest.approx(b, abs=1e-12)
    assert payload["log_gap"] == pytest.approx(1.2316030158638374, abs=1e-12)
    for key, value in log_gap_provenance().items():
        assert payload[key] == value


def test_decima_predict_no_longer_returns_the_log2_form(monkeypatch):
    """Guard the specific regression this change closes.

    On this pair the retired formula gave 1.960618 and the canonical one gives
    1.231603, a factor of 1.5919. If the log2 form returns, this fails.
    """
    t, b = 2.028811, 0.521239
    payload = _predict_payload(monkeypatch, t, b)
    retired = float(np.log2(max(t, 1e-8) / max(b, 1e-8)))
    assert retired == pytest.approx(1.960618, abs=5e-7)
    assert payload["log_gap"] != pytest.approx(retired, abs=1e-3)


def test_decima_predict_omits_the_provenance_without_a_target(monkeypatch):
    """No log_gap means no log_gap provenance.

    A provenance block with no value beside it would invite a reader to attach
    it to some other number in the payload.
    """
    from agenticcre.sdk.tools import decima_tools

    monkeypatch.setattr(
        decima_tools,
        "get_tools_instance",
        lambda **_kw: _FakeDecimaTools(1.0, 0.5),
    )
    payload = decima_tools.decima_predict("ACGT" * 50, legacy_scaffold=True)
    assert "log_gap" not in payload
    for key in log_gap_provenance():
        assert key not in payload


def test_objective_formula_names_the_single_target_gap():
    from agenticcre.sdk.tools.decima_tools import _objective_formula

    assert _objective_formula("log_gap", multitarget=False) == LOG_GAP_FORMULA
    assert _objective_formula("simple", multitarget=False) == (
        "target_mean - background_mean"
    )
    # An unrecognised mode reports nothing rather than a guess.
    assert _objective_formula("two_phase", multitarget=False) is None


def test_objective_formula_names_the_multitarget_soft_min():
    """A K-target score is not a bare log_gap and must not be labelled as one.

    _compute_multitarget_objective takes a soft-min over per-target gaps, so
    the worst target dominates. Labelling that with the single-target formula
    would be a fresh mislabelling of the same kind this module guards against.
    """
    from agenticcre.sdk.tools.decima_tools import _objective_formula

    formula = _objective_formula("log_gap", multitarget=True)
    assert formula is not None
    assert formula.startswith("soft_min_over_targets")
    assert LOG_GAP_FORMULA in formula
    assert formula != LOG_GAP_FORMULA
    assert _objective_formula("two_phase", multitarget=True) is None


# ---------------------------------------------------------------------------
# Cross-path agreement: the paths that must hold the same quantity
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("arm,t,b,published", PUBLISHED_ARMS)
def test_optimizer_objective_equals_canonical(arm, t, b, published):
    """The optimizer's log_gap objective is the canonical quantity.

    This is the disagreement B10 exists to close: the agent-facing tool must
    return what the optimizer maximises. ``_compute_objective`` does not touch
    ``self``, so it is called unbound on a synthetic prediction vector whose
    target and background means are exactly t and b.
    """
    from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

    preds = np.array([t, t, b, b, b], dtype=float)
    score, target_mean, background_mean = (
        ZebrafishDecimaTools._compute_objective(
            None,
            preds,
            np.array([0, 1]),
            np.array([2, 3, 4]),
            objective_mode="log_gap",
            ratio_epsilon=LOG_GAP_EPSILON,
        )
    )
    assert target_mean == pytest.approx(t, abs=1e-12)
    assert background_mean == pytest.approx(b, abs=1e-12)
    assert float(score) == pytest.approx(canonical_log_gap(t, b), abs=1e-12)


@pytest.mark.parametrize("arm,t,b,published", PUBLISHED_ARMS)
def test_interpretation_report_entry_equals_canonical(arm, t, b, published):
    """sdk/result.py writes the canonical quantity into per_sequence entries."""
    from agenticcre.sdk.result import make_per_sequence_entry

    entry = make_per_sequence_entry(
        sequence_id=arm,
        source="endogenous",
        target_mean=t,
        background_mean=b,
    )
    assert entry["log_gap"] == pytest.approx(
        canonical_log_gap(t, b), abs=1e-12
    )


@pytest.mark.parametrize("arm,t,b,published", PUBLISHED_ARMS)
def test_pareto_ranker_equals_canonical(arm, t, b, published):
    """The Pareto ranker sorts on the canonical quantity."""
    from agenticcre.sdk.tools.pareto_tools import EPS, rank_pareto

    assert EPS == LOG_GAP_EPSILON
    ranked = rank_pareto(
        [{"seq_id": arm, "target_mean": t, "background_mean": b}]
    )
    row = ranked["ranked"][0]
    assert row["log_gap"] == pytest.approx(canonical_log_gap(t, b), abs=1e-12)


# ---------------------------------------------------------------------------
# Characterisation of the paths that still disagree
# ---------------------------------------------------------------------------
# These are NOT endorsements. They record, with numbers, the two remaining
# non-canonical live formulas and the retired one, so that the disagreement is
# a measured quantity in the test suite instead of a claim in an audit. Both
# live sites are outside this change's scope. Four hardcode eps = 0.01:
#   src/agenticcre/sdk/qc.py:371
#   src/agenticcre/cli/ism_viewer.py:199
#   src/agenticcre/cli/stream.py:748
#   src/agenticcre/tools/zebrafish_decima_tools.py:2787 (FastSeqProp default,
#       against 0.1 for optimize_sequence, so one source line at :2999 yields
#       two different quantities depending on the entry point)
# and one uses eps = 1e-6:
#   src/agenticcre/tools/grelu_tools.py:591
# The two CLI sites are what a user reads on screen during a run, so a
# displayed log_gap is up to 1.4846x the value the same run reports in its
# payload. If any of these is brought onto the canonical epsilon, these tests
# fail and should be deleted in the same commit.

def test_retired_log2_form_differs_from_canonical_by_a_measured_factor():
    """The form decima_predict used to return, and by how much it was wrong.

    A test asserting only that the two differ would pass even if the fix were
    reverted to a near-identical formula, so the multiplier is pinned.
    """
    multipliers = []
    for _arm, t, b, _pub in PUBLISHED_ARMS:
        retired = float(np.log2(max(t, 1e-8) / max(b, 1e-8)))
        multipliers.append(retired / canonical_log_gap(t, b))
    assert min(multipliers) == pytest.approx(1.5841, abs=5e-4)
    assert max(multipliers) == pytest.approx(2.2638, abs=5e-4)
    # Wider than the log base alone explains: 1 / ln(2) = 1.4427. The excess is
    # the clamp, which does not regularise a small background.
    assert min(multipliers) > 1.0 / math.log(2)


def test_non_canonical_epsilons_differ_from_canonical_by_a_measured_factor():
    """qc.py (eps=0.01) and grelu_tools.py (eps=1e-6) against canonical."""
    qc_mult, grelu_mult = [], []
    for _arm, t, b, _pub in PUBLISHED_ARMS:
        canon = canonical_log_gap(t, b)
        qc_like = math.log(max(t, 0) + 0.01) - math.log(max(b, 0) + 0.01)
        grelu_like = float(np.log(t + 1e-6) - np.log(b + 1e-6))
        qc_mult.append(qc_like / canon)
        grelu_mult.append(grelu_like / canon)
    assert max(qc_mult) == pytest.approx(1.4846, abs=5e-4)
    assert max(grelu_mult) == pytest.approx(1.5692, abs=5e-4)
    # Every non-canonical epsilon reads HIGH, so a mixed comparison flatters
    # whichever arm was scored with the smaller epsilon.
    assert min(qc_mult) > 1.0
    assert min(grelu_mult) > 1.0
