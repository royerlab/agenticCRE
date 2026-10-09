"""The four-bin start score must be a NUMBER, and a refused score must say why.

The defect this file pins, measured on this tree: ``decima_optimize`` in
``agenticcre.sdk.tools.decima_tools`` scored the starting sequence through
``_compute_multitarget_objective`` but omitted ``background_groups``. That
argument is not optional once a target group key is per-(cell type, stage),
which every multi-stage request makes it: the objective raises rather than
answer the pooled question, because a pooled background ranks the stage bins by
the global stage trend in expression level instead of by specificity. A
``except (ValueError, AttributeError)`` around the call then turned that loud
guard into ``start_score = None``, and ``improvement`` is computed from
``start_score``, so both came back null.

Measured before the change, on the real rep0 DanioCell head table (1047 heads,
152 labels, 14 stage bins) with notochord asked for across the four bins inside
10-48 hpf (``' 10-12' ' 14-21' ' 24-34' ' 36-46'``)::

    start_score  = None
    improvement  = None
    single stage = 1.5163474893680886   (the path that never took the branch)

That is the headline number of every report in the 12-design batch. After the
change the same call returns ``start_score = 1.096006657411127`` and
``improvement = 0.9039933425888731``, and the single-stage number is unchanged
to the last digit.

Two further holes are pinned here. A ``ValueError`` that genuinely refuses to
score (an objective with no K-target form, a bin whose target is its own only
head) must appear in the result as ``start_score_error``, because a null with
no reason attached reads exactly like a run that was never scored. And an
``AttributeError`` must propagate: it is a bug, not a refusal, and catching it
is what let a signature mismatch report itself as "no start score available".

The last five fields the runtime attaches (``zebrafish_decima_tools.py``
:1875-1880) must also survive into the agent-facing dict. The agent cannot
report a thin-background caveat it is never shown, and a gap measured against
two off-target heads reads exactly like a good gap.

No GPU and no checkpoint: the head table is a fixture shaped like the DanioCell
task axis, ``resolve_targets`` and ``_compute_multitarget_objective`` are the
real ones, and only the oracle forward pass and the ISM loop are stand-ins.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from agenticcre.sdk.tools import decima_tools
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

# The four DanioCell bins fully inside 10-48 hpf, in the padded spelling the
# checkpoint stores and `atlas_tools.DANIOCELL_STAGE_GROUPS` hands the agent.
FOUR_BINS = [" 10-12", " 14-21", " 24-34", " 36-46"]
TARGET = "notochord"
LATER_BIN = " 48-58"

# Eight off-target labels, which keeps every bin above
# MIN_GROUP_BACKGROUND_HEADS so the central tests are not entangled with the
# thin-background flag. The thin and empty cases get their own fixtures.
BG_LABELS = [
    "neural tube", "myotome", "epidermis", "hematopoietic vasculature",
    "pronephros", "periderm", "endoderm", "neural crest",
]

# A strong stage trend in the background level, which is what makes a pooled
# background and a same-stage background give different numbers. The target
# sits at the same multiplicative contrast in every bin.
BASELINE = {"10-12": 0.1, "14-21": 0.5, "24-34": 1.0, "36-46": 2.0}
CONTRAST = 5.0
SEQUENCE = "ACGT" * 50


def _task_df(bg_per_stage=None, target_stages=tuple(FOUR_BINS)) -> pd.DataFrame:
    """A (cell type, stage) head table shaped like the DanioCell task axis.

    One head per pair, which is what the real table has. `bg_per_stage` maps a
    trimmed stage to how many off-target labels that bin carries, so a bin can
    be made thin (2) or empty (0).
    """
    rows = []
    for stage in FOUR_BINS:
        if stage in target_stages:
            rows.append((TARGET, stage))
        key = stage.strip()
        n_bg = len(BG_LABELS) if bg_per_stage is None else bg_per_stage[key]
        for label in BG_LABELS[:n_bg]:
            rows.append((label, stage))
    # A later bin nobody asked for. It must not leak into any background.
    rows.append((TARGET, LATER_BIN))
    rows.append(("neural tube", LATER_BIN))
    return pd.DataFrame(rows, columns=["identity.super", "stage.group"])


def _predictions(df: pd.DataFrame) -> np.ndarray:
    """Off-target heads at their stage baseline, the target at 5x that."""
    stage = df["stage.group"].astype(str).str.strip()
    preds = np.zeros(len(df), dtype=float)
    for name, base in BASELINE.items():
        at = (stage == name).values
        preds[at] = base
        preds[at & (df["identity.super"] == TARGET).values] = CONTRAST * base
    preds[(stage == LATER_BIN.strip()).values] = 99.0
    return preds


class _Probe(ZebrafishDecimaTools):
    """Real target resolution and real objective; stand-in oracle and ISM loop.

    `optimize_sequence` attaches exactly the fields the runtime attaches when
    `resolution is not None` (zebrafish_decima_tools.py:1875-1880), so what the
    output dict drops is the wrapper's doing and not the fixture's.
    """

    def __init__(self, df: pd.DataFrame):
        self.task_df = df
        self.predictions = _predictions(df)
        self.minimal_promoter_seq = ''
        self.device = 'cpu'
        self.objective_calls: list[dict] = []

    def _load_model(self):
        return None

    def predict_activity(self, sequence, cargo_seq=''):
        return self.predictions

    def _compute_multitarget_objective(self, *args, **kwargs):
        self.objective_calls.append(dict(kwargs))
        return super()._compute_multitarget_objective(*args, **kwargs)

    def optimize_sequence(self, **kw):
        res = self.resolve_targets(kw["target_celltype"], kw["timepoint"])
        out = {
            "best_sequence": kw["start_sequence"],
            "best_score": 2.0,
            "num_iterations": 1,
            "target_mean": float(self.predictions[res["target_indices"]].mean()),
            "background_mean": float(
                self.predictions[res["background_indices"]].mean()
            ),
            "history": None,
            "objective_mode": kw.get("objective_mode"),
            "multitarget": res["n_resolved"] > 1,
            "softmin_beta": kw.get("softmin_beta"),
            "n_targets_requested": res["n_groups_requested"],
            "n_targets_optimized": res["n_resolved"],
            "n_target_groups": res["n_target_groups"],
            "n_celltypes_requested": res["n_requested"],
            "n_celltypes_optimized": res["n_celltypes_resolved"],
            "background_sizes": res["background_sizes"],
            "targets_requested": res["requested"],
            "targets_optimized": res["resolved"],
            "targets_dropped": res["unresolved"],
        }
        if res.get("background_thin"):
            out["background_thin"] = res["background_thin"]
        return out


def _install(monkeypatch, probe: _Probe) -> _Probe:
    monkeypatch.setattr(decima_tools, "get_tools_instance", lambda *a, **k: probe)
    return probe


@pytest.fixture
def probe(monkeypatch) -> _Probe:
    return _install(monkeypatch, _Probe(_task_df()))


def _optimize(timepoint, **kw):
    """The batch's own call shape: the DEFAULT scaffold, so no fp_name/cargo."""
    return decima_tools.decima_optimize(
        target_celltype=TARGET,
        timepoint=timepoint,
        start_sequence=SEQUENCE,
        max_iterations=1,
        verbose=False,
        **kw,
    )


# ---------------------------------------------------------------------------
# 1. The central test: a four-bin run reports a start score
# ---------------------------------------------------------------------------

def test_four_bin_start_score_is_a_number(probe):
    """Fails against the pre-fix wrapper, which returned None for all 12 designs."""
    out = _optimize(FOUR_BINS)

    assert out["multitarget"] is True
    assert out["n_target_groups"] == 4, "the fixture must give four target groups"
    assert out["start_score"] is not None, (
        "start_score came back null on a four-bin run: the objective's "
        "background_groups guard raised and the wrapper swallowed it"
    )
    assert isinstance(out["start_score"], float)
    assert np.isfinite(out["start_score"])
    assert out["start_score_error"] is None


def test_four_bin_improvement_is_a_number(probe):
    """`improvement` is the headline number and is derived from start_score."""
    out = _optimize(FOUR_BINS)

    assert out["improvement"] is not None
    assert out["improvement"] == pytest.approx(
        out["best_score"] - out["start_score"]
    )


def test_the_start_score_is_the_same_stage_number_not_the_pooled_one(probe):
    """Passing background_groups is the fix; catching and pooling is not.

    A fix that kept the catch and fell back to one pooled background would also
    return a number here, and that number is measurably different: with this
    fixture's 20x stage trend the pooled soft-min sits well below the same-stage
    one. Both are computed, not asserted.
    """
    out = _optimize(FOUR_BINS)
    res = probe.resolve_targets(TARGET, FOUR_BINS)
    preds = probe.predictions
    bg = np.array(res["background_indices"])

    same_stage = float(
        ZebrafishDecimaTools._compute_multitarget_objective(
            probe, preds, res["target_groups"], bg,
            objective_mode="log_gap", softmin_beta=4.0,
            background_groups=res["background_groups"],
        )[0]
    )
    # The pooled arithmetic written out: one background mean for every group.
    pooled_b = float(preds[bg].mean())
    pooled_gaps = [
        float(np.log(float(preds[idx].mean()) + 0.1) - np.log(pooled_b + 0.1))
        for idx in res["target_groups"].values()
    ]
    pooled = ZebrafishDecimaTools.soft_min(np.array(pooled_gaps), beta=4.0)

    assert out["start_score"] == pytest.approx(same_stage)
    assert same_stage != pytest.approx(pooled), (
        "fixture is not discriminating: make the stage trend stronger"
    )

    # And the wrapper passed the dict, rather than reconstructing something.
    assert probe.objective_calls, "the multi-target branch never ran"
    passed = probe.objective_calls[0].get("background_groups")
    assert passed is not None
    assert set(passed) == set(res["target_groups"])


def test_single_stage_start_score_is_unchanged(probe):
    """The K=1 path must not move: it is the number the batch's controls use."""
    out = _optimize(" 24-34")
    res = probe.resolve_targets(TARGET, " 24-34")

    expected = float(
        ZebrafishDecimaTools._compute_objective(
            probe, probe.predictions,
            np.array(res["target_indices"]),
            np.array(res["background_indices"]),
            objective_mode="log_gap",
        )[0]
    )

    assert out["multitarget"] is False
    assert out["start_score"] == pytest.approx(expected)
    assert out["start_score_error"] is None
    assert probe.objective_calls == [], (
        "a single stage must not reach the multi-target objective"
    )


# ---------------------------------------------------------------------------
# 2. A refusal must be recorded, not swallowed
# ---------------------------------------------------------------------------

def test_unsupported_multitarget_mode_is_recorded(probe):
    """hybrid_ratio has no K-target form, so the objective refuses it.

    The refusal is an answer, so start_score stays None — but the reason has to
    reach the reader. A null with no reason is indistinguishable from a run that
    was never scored.
    """
    out = _optimize(FOUR_BINS, objective_mode="hybrid_ratio")

    assert out["start_score"] is None
    assert out["improvement"] is None
    assert out["start_score_error"], (
        "the guard fired and left no trace in the result"
    )
    assert "hybrid_ratio" in out["start_score_error"]
    assert out["start_score_error"].startswith("ValueError")


def test_zero_background_group_is_recorded(monkeypatch):
    """A bin whose target is its own only head has an undefined gap."""
    df = _task_df(bg_per_stage={"10-12": 0, "14-21": 8, "24-34": 8, "36-46": 8})
    probe = _install(monkeypatch, _Probe(df))

    out = _optimize(FOUR_BINS)

    assert out["start_score"] is None
    assert out["start_score_error"], "the zero-background guard left no trace"
    assert "ZERO background heads" in out["start_score_error"]


def test_attribute_error_is_not_swallowed(monkeypatch):
    """A missing method is a bug, and must not report itself as "no score"."""
    probe = _install(monkeypatch, _Probe(_task_df()))
    monkeypatch.delattr(type(probe), "_compute_multitarget_objective")
    monkeypatch.setattr(
        ZebrafishDecimaTools, "_compute_multitarget_objective",
        property(lambda self: (_ for _ in ()).throw(
            AttributeError("_compute_multitarget_objective")
        )),
        raising=True,
    )

    with pytest.raises(AttributeError):
        _optimize(FOUR_BINS)


# ---------------------------------------------------------------------------
# 3. The structured fields the runtime produces must reach the agent
# ---------------------------------------------------------------------------

NEW_FIELDS = (
    "background_sizes", "background_thin", "n_target_groups",
    "n_celltypes_requested", "n_celltypes_optimized",
)


@pytest.mark.parametrize("field", NEW_FIELDS)
def test_new_field_reaches_the_output_dict(probe, field):
    out = _optimize(FOUR_BINS)
    assert field in out, f"{field} is produced by the runtime and dropped here"


def test_background_sizes_and_group_counts_are_the_runtime_values(probe):
    out = _optimize(FOUR_BINS)
    res = probe.resolve_targets(TARGET, FOUR_BINS)

    assert out["background_sizes"] == res["background_sizes"]
    assert set(out["background_sizes"]) == set(res["target_groups"])
    assert out["n_target_groups"] == res["n_target_groups"] == 4
    assert out["n_celltypes_requested"] == 1
    assert out["n_celltypes_optimized"] == 1
    # No bin is thin in this fixture, so the key is present and empty rather
    # than absent: an absent key cannot be told apart from an unshown caveat.
    assert out["background_thin"] is None


def test_thin_background_caveat_reaches_the_agent(monkeypatch):
    """Two off-target heads is one head's noise, and the agent must see it."""
    df = _task_df(bg_per_stage={"10-12": 2, "14-21": 8, "24-34": 8, "36-46": 8})
    probe = _install(monkeypatch, _Probe(df))

    out = _optimize(FOUR_BINS)

    assert out["start_score"] is not None
    thin = out["background_thin"]
    assert thin, "the thin-background caveat never reached the output dict"
    assert [d["group"] for d in thin] == [f"{TARGET} @ 10-12"]
    assert thin[0]["n_background"] == 2
    assert out["background_sizes"][f"{TARGET} @ 10-12"] == 2


def test_a_missing_bin_shows_up_in_the_group_counts(monkeypatch):
    """A cell type absent from one requested bin gives 3 groups out of 4.

    This is the real MHB case on the rep0 DanioCell table: 'midbrain-hindbrain
    boundary' has no head in ' 10-12', so its four-bin request resolves three
    groups. The start score must still be a number.
    """
    df = _task_df(target_stages=(" 14-21", " 24-34", " 36-46"))
    _install(monkeypatch, _Probe(df))

    out = _optimize(FOUR_BINS)

    assert out["n_target_groups"] == 3
    assert out["n_targets_requested"] == 4
    assert out["n_targets_optimized"] == 3
    assert out["start_score"] is not None
    # And WHICH bin went. The counts say 3 of 4; only this field names it.
    assert out["stages_missing"] == [{"celltype": TARGET, "stages": ["10-12"]}]


def test_stages_missing_is_none_on_a_complete_panel(probe):
    out = _optimize(FOUR_BINS)
    assert out["stages_missing"] is None


@pytest.fixture(autouse=True)
def _declare_daniocell_checkpoint(monkeypatch):
    """Every fixture in this module is shaped like the DanioCell head table.

    The stage-vocabulary gate in `sdk.tools.decima_tools` validates a stage
    against the CONFIGURED checkpoint, which defaults to zebrahub. Without this
    the DanioCell bins below are refused as out-of-vocabulary, which is the
    gate working correctly on a request that never said which checkpoint it
    meant. Declared per module rather than in the environment: the Zebrahub
    tests in this suite need the other vocabulary and fail under a global one.
    """
    monkeypatch.setenv("AGENTICCRE_ZEBRAFISH_CHECKPOINT", "daniocell")
