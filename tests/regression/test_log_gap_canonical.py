"""Golden pins for the canonical ``log_gap`` definition.

Sixteen sites under ``src/agenticcre/`` compute a target-vs-background log gap.
The name ``log_gap`` was attached to more than one of the quantities they
produce. This module pins the canonical definition, and pins the inventory
itself, so a change to any formula fails a test instead of moving a published
number quietly.

The inventory comes from ``scripts/maintenance/audit_log_gap_sites.py``, which
parses the files. The tests below call it, so the count and every site's epsilon
are read out of the source at test time rather than restated here. Do not
re-derive them with grep: the grep this module used to document filtered the
matching lines for the words "target" or "background" and so dropped
``sdk/tools/pareto_tools.py``, whose operands are named ``t`` and ``b``.

Canonical definition, established by measurement rather than by assertion:

    log_gap = ln(target_mean + eps) - ln(background_mean + eps),  eps = 0.1

It is the only form that reproduces the ``log_gap`` column of the flagship MHB
campaign, whose values the paper reports.
``test_canonical_reproduces_published_campaign`` reads those rows out of the
committed artifact
``analysis/mhb-optimizer-benchmark/sequences/si3_rederived.csv`` at test time and
recomputes the column from the ``target_mean`` and ``background_mean`` columns
beside it, so the agreement is measured here and not transcribed. The same form
is specified in ``docs/lessons/objective-function-evaluation-protocol.md`` and is
the epsilon the campaign ran
(``analysis/mhb-optimizer-benchmark/si3_config.py``: ``RATIO_EPSILON = 0.1``).

Run:

    LD_LIBRARY_PATH=/home/yang-joon.kim/.conda/envs/gReLu/lib \\
      PYTHONPATH=src python -m pytest tests/regression -q -p no:randomly
"""

import csv
import importlib.util
import inspect
import textwrap
import math
import sys
from pathlib import Path

import numpy as np
import pytest

from agenticcre.sdk.tools.decima_tools import (
    LOG_GAP_DEFINITION_ID,
    LOG_GAP_EPSILON,
    LOG_GAP_FORMULA,
    canonical_log_gap,
    log_gap_provenance,
)

#: Repository root, found by walking up from this file. The artifacts and the
#: maintenance scripts are addressed from here so the tests do not depend on
#: the working directory pytest was started in.
REPO_ROOT = Path(__file__).resolve().parents[2]

#: The committed campaign table whose ``log_gap`` column the paper reports.
PUBLISHED_CSV = REPO_ROOT / "analysis/mhb-optimizer-benchmark/sequences/si3_rederived.csv"

#: The campaign config that records the epsilon the campaign ran.
PUBLISHED_CONFIG = REPO_ROOT / "analysis/mhb-optimizer-benchmark/si3_config.py"

#: Tolerance for "reproduces the published column". Five of the seven rows store
#: a full double repr and two store a shorter float32 repr, so the residual is
#: the rounding of the inputs. The observed maximum is 2.302e-08, which
#: ``scripts/maintenance/verify_published_log_gap.py`` prints.
PUBLISHED_TOL = 2e-6


def _load_script(name):
    """Import a scripts/maintenance module by path.

    ``scripts/`` is not a package, so this loads the file directly rather than
    adding a directory to ``sys.path`` for the rest of the session.
    """
    path = REPO_ROOT / "scripts/maintenance" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"_maint_{name}", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _read_published_arms():
    """Return (arm, target_mean, background_mean, published_log_gap) per row.

    Read from the committed CSV at test time. The earlier version of this
    module carried the numbers as literals, which meant the test could agree
    with a transcription rather than with the artifact.
    """
    with PUBLISHED_CSV.open(newline="") as handle:
        return [
            (
                record["short"],
                float(record["target_mean"]),
                float(record["background_mean"]),
                float(record["log_gap"]),
            )
            for record in csv.DictReader(handle)
        ]


PUBLISHED_ARMS = _read_published_arms()

#: (label, target_mean, background_mean, expected_log_gap) at eps = 0.1.
#: Full double precision, so any change to the base, the epsilon, or the
#: placement of the epsilon moves at least one of these. Independent of the CSV
#: on purpose: these pin the arithmetic even if the artifact is replaced.
CANONICAL_GOLDENS = [
    ("sa_1_proposal", 2.028811, 0.521239, 1.2316030158638374),
    ("adalead_60k", 2.080905, 0.561779, 1.1925635439089612),
    ("ism", 1.289953, 0.4168, 0.9893692601350343),
    ("ledidi", 1.250003, 0.40621, 0.980910490698798),
    ("fsp_ste", 1.101266, 0.352266, 0.9768607773428573),
    ("sa_best_of_32", 0.270174, 0.153887, 0.3770838792266673),
    ("fsp_gumbel", 0.184759, 0.167116, 0.06396018752032773),
    # Edge cases. A flat pair must give exactly zero, and the additive epsilon
    # must keep a zero background finite, which the retired clamp-and-divide
    # form did not.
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

    A payload consumer reads ``LOG_GAP_DEFINITION_ID`` and
    ``log_gap_epsilon``, so changing either is a breaking change and must be a
    deliberate one.
    """
    assert LOG_GAP_EPSILON == 0.1
    assert LOG_GAP_DEFINITION_ID == "ln_additive_eps"
    assert LOG_GAP_FORMULA == (
        "ln(target_mean + eps) - ln(background_mean + eps)"
    )


def test_the_published_csv_is_present_and_has_the_rows_we_think():
    """Guard the artifact this file's central claim is measured against.

    Without this, a missing or emptied CSV would make the parametrized
    comparison below collect zero cases and report green.
    """
    assert PUBLISHED_CSV.is_file()
    assert len(PUBLISHED_ARMS) == 7
    for arm, target_mean, background_mean, published in PUBLISHED_ARMS:
        assert arm
        assert target_mean > 0
        assert background_mean > 0
        assert published > 0


@pytest.mark.parametrize("arm,t,b,published", PUBLISHED_ARMS)
def test_canonical_reproduces_published_campaign(arm, t, b, published):
    """The canonical definition is the one behind the paper's numbers.

    This is the test that makes the choice of definition a measurement rather
    than a preference, and it is the check behind the claim that adopting the
    canonical definition moves no published value. If it fails, either the
    formula moved or the published table did, and the two must be reconciled
    before anything ships.
    """
    assert canonical_log_gap(t, b) == pytest.approx(published, abs=PUBLISHED_TOL)


def test_the_campaign_config_records_the_canonical_epsilon():
    """The campaign's own config is a second, independent witness."""
    verifier = _load_script("verify_published_log_gap")
    assert verifier.read_campaign_epsilon(PUBLISHED_CONFIG) == LOG_GAP_EPSILON


def test_the_verification_script_passes_on_this_tree():
    """One command a maintainer can run, and it is covered here.

    The PR body points a reader at
    ``scripts/maintenance/verify_published_log_gap.py``. If that script rots,
    the pointer is worse than no pointer, so its exit status is asserted.
    """
    verifier = _load_script("verify_published_log_gap")
    exit_code = verifier.main(
        ["--csv", str(PUBLISHED_CSV), "--config", str(PUBLISHED_CONFIG)]
    )
    assert exit_code == 0


def test_the_verification_script_fails_when_the_column_disagrees(tmp_path):
    """Ask what a passing verification would look like if it were broken.

    A verifier that cannot fail is telling you nothing. This feeds it a row
    whose ``log_gap`` does not match its own means and requires a non-zero
    exit.
    """
    verifier = _load_script("verify_published_log_gap")
    bad = tmp_path / "bad.csv"
    bad.write_text(
        "short,log_gap,target_mean,background_mean\n"
        "tampered,9.999999,2.028811,0.521239\n"
    )
    assert verifier.main(["--csv", str(bad), "--config", str(PUBLISHED_CONFIG)]) == 1


def test_canonical_rejects_an_undefined_log_argument():
    """A non-positive log argument is raised, never clamped.

    Clamping is what let the retired definition report a large value for a
    background of zero instead of refusing.
    """
    with pytest.raises(ValueError, match="non-positive log argument"):
        canonical_log_gap(-1.0, 0.5)
    with pytest.raises(ValueError, match="epsilon must be > 0"):
        canonical_log_gap(1.0, 0.5, epsilon=0.0)


# ---------------------------------------------------------------------------
# The inventory, read out of the source
# ---------------------------------------------------------------------------

def _audit_sites():
    auditor = _load_script("audit_log_gap_sites")
    return auditor, auditor.collect_sites(REPO_ROOT / "src/agenticcre")


def test_the_log_gap_site_inventory_is_what_the_comments_claim():
    """Pin the count and every site's written form.

    A new log gap, or a changed epsilon at any existing one, fails here. That
    is the point: a fifth quantity under this name is what the branch exists to
    stop, and the audit record the owner decides from was wrong about this
    count twice.
    """
    _auditor, sites = _audit_sites()
    # The gReLU trajectory fallback now uses its native-output difference,
    # matching the optimizer (#372); its former logarithmic site was removed.
    # The report claim gate independently recomputes the pinned metric (#338).
    # 15, not the 16 pinned before PR #436. That refactor moved the
    # subtraction into `_log_gap_guarded`, which made EIGHT real sites
    # invisible to this audit while the quantity at each was unchanged; the
    # auditor now counts the helper's call sites (see its `visit_Call`), which
    # recovers them. Do not "fix" a future mismatch by editing this number
    # until the inventory below has been read site by site.
    assert len(sites) == 15

    # The count is the weaker half. These two are the invariant: one log base
    # everywhere, and the same epsilon on both sides of every subtraction. A
    # site that logs in another base, or regularises the target differently
    # from the background, is a second quantity wearing this name.
    assert {site["log_base"] for site in sites} == {"ln"}
    for site in sites:
        assert site["target_epsilon"] == site["background_epsilon"], site

    forms = {}
    for site in sites:
        rel = str(Path(site["file"]).relative_to(REPO_ROOT))
        forms.setdefault(rel, set()).add(
            (site["log_base"], site["target_epsilon"], site["background_epsilon"])
        )

    assert forms == {
        # The canonical helper adds the epsilon before the call, so the
        # auditor sees a bare name inside each log.
        "src/agenticcre/sdk/tools/decima_tools.py": {
            ("ln", "(none in this call)", "(none in this call)")
        },
        # Canonical epsilon, named, after this change.
        "src/agenticcre/cli/ism_viewer.py": {
            ("ln", "LOG_GAP_EPSILON", "LOG_GAP_EPSILON")
        },
        "src/agenticcre/cli/stream.py": {
            ("ln", "ISM_LOG_GAP_EPSILON", "ISM_LOG_GAP_EPSILON")
        },
        # The deterministic claim gate pins parent-ranking epsilon independently.
        "src/agenticcre/report_integrity.py": {("ln", "0.1", "0.1")},
        # Its own epsilon, named and declared in its report.
        "src/agenticcre/sdk/qc.py": {("ln", "eps", "eps")},
        "src/agenticcre/sdk/result.py": {
            ("ln", "ratio_epsilon", "ratio_epsilon")
        },
        "src/agenticcre/sdk/tools/ledidi_tools.py": {
            ("ln", "ratio_epsilon", "ratio_epsilon")
        },
        "src/agenticcre/sdk/tools/pareto_tools.py": {
            ("ln", "ratio_epsilon", "ratio_epsilon")
        },
        # Both forms are `_log_gap_guarded` call sites: six add the epsilon in
        # the call, one receives arguments that already carry it.
        "src/agenticcre/tools/zebrafish_decima_tools.py": {
            ("ln", "ratio_epsilon", "ratio_epsilon"),
            ("ln", "(none in this call)", "(none in this call)"),
        },
    }


def test_no_site_computes_the_retired_log2_ratio_form():
    """The form this branch removed must not come back anywhere in src/.

    The auditor only sees a difference of two logs, so the retired
    ``log2(max(T,c) / max(B,c))`` is invisible to it. Parse for it directly:
    a log2 call whose single argument is a division. Parsing rather than
    grepping, because the comments in decima_tools.py quote the retired form
    on purpose and a text search matches its own documentation.
    """
    import ast

    hits = []
    for path in sorted((REPO_ROOT / "src/agenticcre").rglob("*.py")):
        if "_retired" in str(path):
            continue
        for node in ast.walk(ast.parse(path.read_text(), filename=str(path))):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            if not (isinstance(func, ast.Attribute) and func.attr == "log2"):
                continue
            if not node.args:
                continue
            arg = node.args[0]
            if not (isinstance(arg, ast.BinOp) and isinstance(arg.op, ast.Div)):
                continue
            # Require both operands to be clamps. That is the retired form
            # exactly, and it does not match the PWM information content at
            # sdk/tools/comp_bio_tools.py:1025, which is a log2 of a ratio for
            # an unrelated reason.
            clamps = [
                isinstance(side, ast.Call)
                and isinstance(side.func, ast.Name)
                and side.func.id == "max"
                for side in (arg.left, arg.right)
            ]
            if all(clamps):
                hits.append(
                    f"{path.relative_to(REPO_ROOT)}:{node.lineno}: "
                    f"{ast.unparse(node)}"
                )
    assert hits == []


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

    The definition id is the formula FAMILY and is shared by the 0.01 and 0.1
    variants on purpose, so ``log_gap_epsilon`` and ``log_gap_is_canonical``
    are the fields that separate them. Without those two, a 0.01 value and a
    0.1 value are indistinguishable downstream, and they differ by up to
    1.4846x on the published pairs.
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


# ---------------------------------------------------------------------------
# objective_formula: what best_score actually is
# ---------------------------------------------------------------------------

def test_objective_formula_names_the_single_target_gap():
    from agenticcre.sdk.tools.decima_tools import _objective_formula

    assert _objective_formula("log_gap", multitarget=False) == LOG_GAP_FORMULA
    assert _objective_formula("simple", multitarget=False) == (
        "target_mean - background_mean"
    )
    assert _objective_formula("target_only", multitarget=False) == "target_mean"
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


def test_objective_formula_names_the_temporal_objective():
    """A temporal run reports objective_mode="log_gap" and is not a log gap.

    ``optimize_sequence`` defines every ``use_<mode>`` flag with
    ``and not use_temporal``, so a temporal run bypasses the objective cascade
    and the stamping chain falls through to an else-branch that echoes the
    REQUESTED mode. With the default objective_mode the payload therefore says
    "log_gap" for a trajectory score. The formula must name what ran.
    """
    from agenticcre.sdk.tools.decima_tools import (
        TEMPORAL_OBJECTIVE_FORMULA,
        _objective_formula,
    )

    formula = _objective_formula("log_gap", multitarget=False, temporal=True)
    assert formula == TEMPORAL_OBJECTIVE_FORMULA
    assert formula != LOG_GAP_FORMULA
    assert "not a target-vs-background gap" in formula
    # Temporal wins over multi-target: both are true of some runs, and the
    # temporal branch is the one that actually scored them.
    assert (
        _objective_formula("log_gap", multitarget=True, temporal=True) == formula
    )


def test_the_hybrid_modes_refuse_to_name_one_formula_and_say_why():
    """best_score and start_score disagree for the hybrid modes.

    ``best_score`` comes from ``optimize_sequence``'s loop, which divides by a
    similarity-weighted background (zebrafish_decima_tools.py:1317).
    ``start_score`` comes from ``_compute_objective``, which divides by the
    plain background mean (:1709). ``improvement`` is their difference, so it
    subtracts two different quantities. Naming a single formula for that would
    be the mislabelling this module exists to remove.
    """
    from agenticcre.sdk.tools.decima_tools import (
        OBJECTIVE_FORMULA_CAVEATS,
        OBJECTIVE_FORMULAS,
        _objective_formula,
    )

    for mode in ("hybrid_ratio", "hybrid_weighted_ratio", "two_phase"):
        assert mode not in OBJECTIVE_FORMULAS
        assert _objective_formula(mode, multitarget=False) is None
        assert mode in OBJECTIVE_FORMULA_CAVEATS
        assert "weighted_bg" in OBJECTIVE_FORMULA_CAVEATS[mode]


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


def test_optimizer_objective_is_canonical_without_being_told_the_epsilon():
    """The test above supplies the epsilon, so it cannot catch a moved default.

    ``decima_optimize`` never passes ``ratio_epsilon`` to the optimizer, so the
    quantity an agent gets is whatever the signature defaults say. Pin the
    defaults of every entry point that feeds the agent-facing tool, called with
    no epsilon at all.
    """
    from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

    t, b = 2.028811, 0.521239
    preds = np.array([t, t, b, b, b], dtype=float)
    score, _tm, _bm = ZebrafishDecimaTools._compute_objective(
        None,
        preds,
        np.array([0, 1]),
        np.array([2, 3, 4]),
        objective_mode="log_gap",
    )
    assert float(score) == pytest.approx(canonical_log_gap(t, b), abs=1e-12)

    def default_of(func, name):
        return inspect.signature(func).parameters[name].default

    assert default_of(ZebrafishDecimaTools._compute_objective, "ratio_epsilon") == (
        LOG_GAP_EPSILON
    )
    assert default_of(ZebrafishDecimaTools.optimize_sequence, "ratio_epsilon") == (
        LOG_GAP_EPSILON
    )
    assert default_of(ZebrafishDecimaTools._compute_objective, "objective_mode") == (
        "log_gap"
    )
    assert default_of(ZebrafishDecimaTools.optimize_sequence, "objective_mode") == (
        "log_gap"
    )
    # The FastSeqProp entry point is the documented exception: one shared source
    # line yields 0.01 from here and 0.1 from optimize_sequence. Pinned so the
    # divergence cannot be closed or widened unnoticed.
    assert default_of(
        ZebrafishDecimaTools.optimize_sequence_gradient, "ratio_epsilon"
    ) == 0.01


def test_the_optimizer_scoring_expressions_are_pinned_verbatim():
    """Pin the source of the two expressions that produce best_score.

    The agreement test above calls ``_compute_objective``, which is the helper
    ``start_score`` uses. ``best_score`` comes from a second, independent
    expression inside ``optimize_sequence``'s own scoring loop, and no test
    that needs no model can call that loop. So pin its source: the assignment
    is parsed and unparsed, which normalises whitespace and line breaks but not
    the arithmetic. Adding a term, changing the base, or moving the epsilon
    changes the string and fails here.
    """
    import ast

    source = (
        REPO_ROOT / "src/agenticcre/tools/zebrafish_decima_tools.py"
    ).read_text()
    # PR #436 replaced the inlined `np.log(T + e) - np.log(B + e)` with a call
    # to `_log_gap_guarded`, which refuses a non-positive argument instead of
    # letting np.log manufacture a nan that then reads as a measurement. The
    # arguments below are what makes the quantity identical to the inlined
    # form: the same epsilon, added to both sides, before the log.
    expected = ["target_mean + ratio_epsilon", "background_mean + ratio_epsilon"]

    found = {}
    for func in ast.walk(ast.parse(source)):
        if not isinstance(func, ast.FunctionDef):
            continue
        if func.name not in ("optimize_sequence", "_compute_objective"):
            continue
        for node in ast.walk(func):
            if not isinstance(node, ast.Call):
                continue
            callee = node.func
            name = (
                callee.id if isinstance(callee, ast.Name)
                else getattr(callee, "attr", None)
            )
            if name == "_log_gap_guarded":
                found.setdefault(func.name, []).append(
                    [ast.unparse(arg) for arg in node.args]
                )

    # Every call site passes the SAME pair, so the epsilon lands on both sides
    # and the quantity is the one `expected` spells out.
    assert found == {
        "optimize_sequence": [expected, expected, expected],
        "_compute_objective": [expected],
    }

    # The subtraction itself now lives in one helper rather than being inlined
    # at each site. Pin it there too, or this test would pass while the helper
    # quietly computed something else.
    helper = next(
        node for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.FunctionDef) and node.name == "_log_gap_guarded"
    )
    returned = [
        ast.unparse(node.value) for node in ast.walk(helper)
        if isinstance(node, ast.Return) and node.value is not None
    ]
    assert any("t_log - b_log" in form for form in returned), returned


def test_decima_optimize_does_not_override_the_optimizer_epsilon():
    """The claim the payload's epsilon rests on.

    ``_resolved_objective_epsilon`` falls back to ``LOG_GAP_EPSILON`` when the
    optimizer echoed nothing, which is only honest while ``decima_optimize``
    passes no ``ratio_epsilon`` of its own.
    """
    import ast

    from agenticcre.sdk.tools import decima_tools

    source = inspect.getsource(decima_tools.decima_optimize)

    # `decima_optimize` now takes and forwards a ratio_epsilon (PR #436), so
    # "the word does not appear" is no longer the invariant. The invariant is
    # that it INVENTS no epsilon: its default defers to
    # `default_ratio_epsilon()`, which reads the optimizer's own signature, so
    # the value forwarded is the one the optimizer would have used anyway.
    assert "default_ratio_epsilon()" in source, (
        "decima_optimize no longer defers to the optimizer's own default"
    )
    for node in ast.walk(ast.parse(textwrap.dedent(source))):
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name) and target.id == "ratio_epsilon":
                assert not isinstance(node.value, ast.Constant), (
                    f"decima_optimize hardcodes an epsilon: "
                    f"{ast.unparse(node)}"
                )

    # The fallback in `_resolved_objective_epsilon` reports LOG_GAP_EPSILON
    # when the optimizer echoed nothing. That is only honest while the two
    # agree.
    assert decima_tools.default_ratio_epsilon() == decima_tools.LOG_GAP_EPSILON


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


def test_pareto_ranker_declares_its_definition_in_the_payload():
    """A ranked frontier is compared against numbers from elsewhere.

    ``rank_pareto`` used to return bare log gaps, so a caller could not tell
    from the payload which epsilon ordered the frontier.
    """
    from agenticcre.sdk.tools.pareto_tools import rank_pareto

    ranked = rank_pareto(
        [{"seq_id": "a", "target_mean": 2.0, "background_mean": 0.5}]
    )
    for key, value in log_gap_provenance().items():
        assert ranked[key] == value

    non_canonical = rank_pareto(
        [{"seq_id": "a", "target_mean": 2.0, "background_mean": 0.5}],
        ratio_epsilon=0.01,
    )
    assert non_canonical["log_gap_epsilon"] == 0.01
    assert non_canonical["log_gap_is_canonical"] is False


def test_the_cli_display_epsilons_match_the_optimizer():
    """The terminal recomputes the curve, so its epsilon must be the run's.

    Both CLI modules keep their own constant rather than importing the tool
    layer, so this is where the two are held equal.
    """
    from agenticcre.cli.ism_viewer import LOG_GAP_EPSILON as VIEWER_EPS
    from agenticcre.cli.stream import ISM_LOG_GAP_EPSILON as STREAM_EPS

    assert VIEWER_EPS == LOG_GAP_EPSILON
    assert STREAM_EPS == LOG_GAP_EPSILON


def test_the_ism_viewer_label_names_its_epsilon():
    """An on-screen "log_gap" with no epsilon reads as the paper's metric."""
    from agenticcre.cli.ism_viewer import ISMViewer

    viewer = ISMViewer.__new__(ISMViewer)
    viewer.metric = "log_gap"
    assert viewer._metric_label == "Specificity (log_gap, eps=0.1)"
    assert viewer._compute_metric(2.028811, 0.521239) == pytest.approx(
        canonical_log_gap(2.028811, 0.521239), abs=1e-12
    )
    viewer.metric = "simple"
    assert viewer._metric_label == "Specificity"


# ---------------------------------------------------------------------------
# The quality gate keeps its own epsilon and declares it
# ---------------------------------------------------------------------------

def test_qc_declares_the_epsilon_it_used():
    """The gate reports a 0.01 variant, so its report has to say so.

    ``compute_qc`` is the production entry point and is called here directly:
    a test that reimplemented the formula locally would pass unchanged if
    ``qc.py`` moved.
    """
    from agenticcre.sdk.qc import (
        QC_LOG_GAP_EPSILON,
        QC_LOG_GAP_FORMULA,
        compute_qc,
    )

    assert QC_LOG_GAP_EPSILON == 0.01
    t, b = 2.028811, 0.521239
    report = compute_qc("ACGT" * 50, target_mean=t, background_mean=b)
    metrics = report.to_dict()["metrics"]

    expected = math.log(t + QC_LOG_GAP_EPSILON) - math.log(b + QC_LOG_GAP_EPSILON)
    assert metrics["log_gap"] == pytest.approx(expected, abs=1e-12)
    assert metrics["log_gap_epsilon"] == QC_LOG_GAP_EPSILON
    assert metrics["log_gap_formula"] == QC_LOG_GAP_FORMULA
    assert metrics["log_gap_is_canonical"] is False
    assert metrics["log_gap_definition_id"] == "ln_additive_eps"
    # And the rendered table names the formula rather than printing a bare
    # "log_gap" row.
    markdown = report.to_markdown()
    assert f"| log_gap [{QC_LOG_GAP_FORMULA}] |" in markdown


def test_qc_epsilon_reads_high_against_canonical_by_a_measured_factor():
    """How far the gate's quantity sits from the paper's, on the real rows.

    Derived from the committed CSV through the production ``compute_qc``, so
    changing ``qc.py``'s epsilon fails here. The sub-score deltas are what
    justify leaving the gate on 0.01 until its anchor is re-derived: moving the
    epsilon retunes every specificity score.
    """
    from agenticcre.sdk.qc import _score_specificity, compute_qc

    multipliers, deltas = [], []
    for _arm, t, b, _published in PUBLISHED_ARMS:
        canonical = canonical_log_gap(t, b)
        qc_value = compute_qc(
            "ACGT" * 50, target_mean=t, background_mean=b
        ).metrics.log_gap
        multipliers.append(qc_value / canonical)
        deltas.append(
            _score_specificity(qc_value) - _score_specificity(canonical)
        )

    assert min(multipliers) == pytest.approx(1.0872, abs=5e-4)
    assert max(multipliers) == pytest.approx(1.4846, abs=5e-4)
    # Every row reads high, so a mixed comparison flatters the arm scored with
    # the smaller epsilon.
    assert min(multipliers) > 1.0
    assert min(deltas) == pytest.approx(0.0207, abs=5e-4)
    assert max(deltas) == pytest.approx(0.1061, abs=5e-4)


def test_the_synthesis_report_does_not_print_qc_log_gap_under_the_paper_name():
    """The generated markdown report is a reporting surface, not a tool surface.

    It used to print the gate's 0.01 value as "log_gap specificity", which is
    the paper's metric name on a different quantity.
    """
    from agenticcre.mcp import synthesis_server

    source = inspect.getsource(synthesis_server._build_design_report)
    assert "log_gap specificity" not in source
    assert "log_gap_formula" in source
    assert "log_gap_is_canonical" in source


# ---------------------------------------------------------------------------
# Characterisation of the paths that still disagree
# ---------------------------------------------------------------------------
# These are NOT endorsements. They record, with numbers read out of the source,
# the remaining non-canonical formulas, so the disagreement is a measured
# quantity in the test suite instead of a claim in an audit.

def test_the_non_canonical_epsilons_are_still_where_we_say_they_are():
    """Read the remaining non-canonical epsilons out of the source.

    The earlier version of this section hardcoded a local ``qc_like`` and
    ``grelu_like`` and never called or inspected either production file, so
    bringing one of them onto the canonical epsilon would have left these
    assertions passing. The auditor reads the source instead.
    """
    _auditor, sites = _audit_sites()
    by_path = {}
    for site in sites:
        rel = str(Path(site["file"]).relative_to(REPO_ROOT))
        by_path.setdefault(rel, []).append(site)

    # gReLU's legacy log_gap alias is explicitly a native-output difference.
    # Neither that optimizer nor its CSV fallback should introduce logarithms.
    assert "src/agenticcre/tools/grelu_tools.py" not in by_path

    from agenticcre.sdk.qc import QC_LOG_GAP_EPSILON

    assert QC_LOG_GAP_EPSILON == 0.01
    qc_sites = by_path["src/agenticcre/sdk/qc.py"]
    assert len(qc_sites) == 1
    assert qc_sites[0]["target_epsilon"] == "eps"

    from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

    assert (
        inspect.signature(
            ZebrafishDecimaTools.optimize_sequence_gradient
        ).parameters["ratio_epsilon"].default
        == 0.01
    )


def test_the_grelu_optimizer_score_is_not_a_log_gap_at_all():
    """gReLU difference and its deprecated log_gap alias use native outputs.

    The optimizer builds a Specificity transform with compare_func="subtract"
    and off_aggfunc="max" and returns its prediction_score: target mean minus
    the LARGEST background, with no logarithm. The signed-output and CSV
    regressions in test_grelu_objective_semantics.py exercise that behavior.
    """
    grelu_source = (
        REPO_ROOT / "src/agenticcre/tools/grelu_tools.py"
    ).read_text()
    assert 'compare_func = "subtract"' in grelu_source
    assert 'off_aggfunc="max"' in grelu_source
    assert 'best_score = float(best_row["prediction_score"])' in grelu_source


def test_retired_log2_form_differs_from_canonical_by_a_measured_factor():
    """The form decima_predict used to return, and by how much it was wrong.

    A test asserting only that the two differ would pass even if the fix were
    reverted to a near-identical formula, so the multiplier is pinned. Read
    from the committed CSV through the same helper the verification script
    uses, so the two report the same numbers.
    """
    verifier = _load_script("verify_published_log_gap")
    multipliers = [
        verifier.retired_log2_form(t, b) / canonical_log_gap(t, b)
        for _arm, t, b, _published in PUBLISHED_ARMS
    ]
    assert min(multipliers) == pytest.approx(1.5841, abs=5e-4)
    assert max(multipliers) == pytest.approx(2.2638, abs=5e-4)
    # Wider than the log base alone explains: 1 / ln(2) = 1.4427. The excess is
    # the clamp, which does not regularise a small background.
    assert min(multipliers) > 1.0 / math.log(2)


def test_the_retired_clamp_saturates_rather_than_diverging():
    """Correct the record on why the retired form was wrong.

    The comments on this branch said it was "unbounded as B -> 0". For a fixed
    T it is not: ``max(B, 1e-8)`` bounds the denominator, so the value
    saturates at log2(T / 1e-8). At T = 1 that is 26.5754247591, for every
    background at or below 1e-8 including exactly zero. The retired form is the
    wrong quantity because of its shape at small B, not because it diverges.
    """
    verifier = _load_script("verify_published_log_gap")
    saturated = math.log2(1.0 / 1e-8)
    assert saturated == pytest.approx(26.5754247591, abs=1e-9)
    for background in (0.0, 1e-30, 1e-12, 1e-8):
        assert verifier.retired_log2_form(1.0, background) == pytest.approx(
            saturated, abs=1e-12
        )
    # The canonical form at the same inputs stays small and finite.
    assert canonical_log_gap(1.0, 0.0) == pytest.approx(
        2.3978952727983702, abs=1e-12
    )


@pytest.fixture(autouse=True)
def _pin_zebrahub_checkpoint(monkeypatch):
    """Pin the CONFIGURED checkpoint so a stage default exists at all.

    One test here calls a stage-taking tool. Without a checkpoint,
    `default_stage()` returns None and the call raises
    StageCheckpointUndeterminedError, which is the PR #436 guard working
    correctly. CI configures no checkpoint. The log-gap quantity this file
    pins does not depend on which checkpoint is chosen.
    """
    monkeypatch.setenv("AGENTICCRE_ZEBRAFISH_CHECKPOINT", "zebrahub")
