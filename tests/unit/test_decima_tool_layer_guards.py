"""Guards for the Decima tool layer's success-shaped wrong answers (D06).

Three holes, all of which returned an ok/success shape in Run3:

1. Stage lookups match by exact string on the task table, so "18hpf" /
   "48hpf" / "1.5hpf" selected zero heads and each tool returned count 0 as a
   clean success, indistinguishable from a real but empty bin. In
   ``decima_predict`` the same hole empties both frames and makes
   ``target_mean`` / ``background_mean`` / ``log_gap`` NaN.
2. A celltype label that matches nothing returned ``target_count`` 0 next to a
   full background count with no signal that the panel had collapsed, and no
   pointer to the stages where that label DOES exist.
3. ``start_score`` was a raw T-B difference while ``best_score`` came from the
   selected objective, so ``improvement`` subtracted a linear gap from a log
   ratio. The ceiling behind ``converged`` never appeared in the return.

The fake below reproduces the PRODUCTION keying of the objective cascade in
``zebrafish_decima_tools.optimize_sequence`` (:769-1400), not the sibling
``_compute_objective`` (:1681-1716) that the ISM loop never calls for one
target. That fidelity is load-bearing, and what it has to track moved: main's
PR #282 sent BOTH ``"hybrid_ratio"`` and ``"hybrid_weighted_ratio"`` to the
weighted-background ratio branch (:1028-1030), where before only the second
spelling went there and the first fell to the linear final ``else``. The
cascade still divides by a similarity-floor-weighted background while
``_compute_objective`` divides by the plain mean, so the two still disagree and
the sibling is still the wrong authority. Whenever that keying changes again,
change the fake with it -- a fake that scores those strings differently from
production lets check B pass for a reason production does not have.

For MORE than one target the sibling ``_compute_multitarget_objective``
(:1748-1801) IS the authority: the cascade calls it (:1275-1288). The fake
borrows the real method there rather than copying it.

All fakes here. No checkpoint, no GPU.
"""

import math

import numpy as np
import pandas as pd
import pytest

from agenticcre.sdk.tools import decima_tools


# --- fake Zebrahub task table ------------------------------------------------
# The 32 real labels present at 24hpf, from
# results/run4-triage/zebrahub_head_vocabulary.json (checkpoint: Zebrahub, 304
# heads, 154 labels, 10 timepoints). Copied in rather than read, because that
# file lives in the triage worktree and is not part of the package.
_LABELS_24HPF = [
    "blood island", "blood vasculature", "cardiac muscle cell", "diencephalon",
    "endoderm", "epidermal cell", "fin", "floor plate neural tube", "gut",
    "hatching gland cell", "head mesenchyme", "hematopoietic system",
    "hindbrain", "lateral line ganglion", "midbrain hindbrain boundary",
    "muscle pioneer", "myotome", "neural crest", "neuron", "notochord",
    "optic cup", "otic vesicle", "periderm", "pharyngeal arch 3-7",
    "pigment cell", "primitive heart tube", "solid lens vesicle", "somite",
    "spinal cord", "tail bud", "telencephalon", "trigeminal ganglion",
]

# Enough of the other stages to exercise the label_timepoints signal. Real
# occupancy from the same file: 'primordial germ cell' only at 12hpf/14hpf
# (which blocked L2), 'retinal rod cell' only at 3dpf/10dpf (P5 asked at
# 24hpf), 'dermal bone' only at 5dpf (which blocked N1/N2).
_OTHER_STAGES = [
    ("12hpf", ["primordial germ cell", "notochord", "tail bud"]),
    ("14hpf", ["primordial germ cell", "lateral plate mesoderm", "notochord"]),
    ("16hpf", ["midbrain hindbrain boundary", "notochord", "myotome"]),
    ("2dpf", ["midbrain hindbrain boundary", "notochord", "optic cup"]),
    ("3dpf", ["retinal rod cell", "notochord", "optic cup"]),
    ("5dpf", ["dermal bone", "notochord"]),
    ("10dpf", ["retinal rod cell", "dermal bone", "notochord"]),
]

_CT_COL = "zebrafish_anatomy_ontology_class_fine"


def _build_task_df():
    labels, stages = [], []
    for stage, rows in _OTHER_STAGES[:3]:          # 12hpf, 14hpf, 16hpf
        labels.extend(rows)
        stages.extend([stage] * len(rows))
    labels.extend(_LABELS_24HPF)
    stages.extend(["24hpf"] * len(_LABELS_24HPF))
    for stage, rows in _OTHER_STAGES[3:]:          # 2dpf .. 10dpf
        labels.extend(rows)
        stages.extend([stage] * len(rows))
    return pd.DataFrame({_CT_COL: labels, "timepoint": stages})


_TASKS = _build_task_df()

# The whole panel sits at 0.2 except MHB@16hpf at 4.0, so the start prediction
# at 16hpf is T=4.0 / B=0.2 exactly, as in the owner's red proof.
_MHB_16HPF_ROW = int(
    _TASKS.index[(_TASKS[_CT_COL] == "midbrain hindbrain boundary")
                 & (_TASKS["timepoint"] == "16hpf")][0]
)

# The fake optimizer's end state, shared by every objective branch below.
_BEST_T, _BEST_B = 9.0, 0.5
# Weighted background for the hybrid_weighted_ratio branch. Production clamps
# similarity weights to a floor and divides by the weighted mean
# (zebrafish_decima_tools.py:1311-1318), which is NOT the plain background mean;
# a distinct value here is what makes that branch's score unreadable against a
# linear start_score.
_BEST_WEIGHTED_B = 0.30


class _FakeTools:
    """Enough of ZebrafishDecimaTools for the tool-layer wrappers."""

    def __init__(self, task_df=None):
        self.task_df = _TASKS if task_df is None else task_df
        self.minimal_promoter_seq = ""
        self.compute_objective_calls = 0
        preds = np.full(len(self.task_df), 0.2)
        if _MHB_16HPF_ROW < len(preds):
            preds[_MHB_16HPF_ROW] = 4.0
        self._preds = preds

    def _load_model(self):
        pass

    def filter_celltypes(self, target_celltype, timepoint="16hpf"):
        # Same AND-on-both-columns shape as zebrafish_decima_tools.py:414-423.
        df = self.task_df
        tp_col = "timepoint" if "timepoint" in df.columns else "stage.group"
        at_tp = df[tp_col] == timepoint
        return (
            df[(df[_CT_COL] == target_celltype) & at_tp],
            df[(df[_CT_COL] != target_celltype) & at_tp],
        )

    def resolve_targets(self, target_celltypes, timepoint="16hpf", **kw):
        """Mirrors zebrafish_decima_tools.resolve_targets (:572-700).

        decima_optimize resolves targets through this method since main's
        multi-target work (PR #282); it used to call filter_celltypes. Same
        bare-string equality on the stage column, which is why the tool layer
        must validate the stage BEFORE calling it. No near-miss scoring and no
        auto-substitution here: these tests assert stage guards and start-score
        parity, never resolution's own suggestion policy.
        """
        df = self.task_df
        tp_col = "timepoint" if "timepoint" in df.columns else "stage.group"
        at_tp = df[df[tp_col] == timepoint]
        requested = (
            [target_celltypes] if isinstance(target_celltypes, str)
            else list(target_celltypes)
        )
        groups, unresolved = {}, []
        for name in requested:
            idx = [int(i) for i in at_tp.index[at_tp[_CT_COL] == name]]
            if idx:
                groups[name] = idx
            else:
                unresolved.append(name)
        target_indices = sorted({i for g in groups.values() for i in g})
        background_indices = sorted(
            int(i) for i in at_tp.index if int(i) not in set(target_indices)
        )
        return {
            "target_groups": groups,
            "target_indices": target_indices,
            "background_indices": background_indices,
            "requested": requested,
            "resolved": list(groups),
            "unresolved": unresolved,
            "n_requested": len(requested),
            "n_resolved": len(groups),
            "timepoint": timepoint,
            "available_celltypes": sorted(
                str(v) for v in at_tp[_CT_COL].dropna().unique()
            ),
        }

    def predict_activity(self, *a, **k):
        return self._preds

    def _compute_objective(self, predictions, target_indices, background_indices,
                           objective_mode="log_gap", ratio_epsilon=0.1):
        """The WRONG authority, present so a test can prove it is not consulted.

        Mirrors zebrafish_decima_tools._compute_objective (:1681-1716), which
        the ISM loop never calls and which disagrees with the cascade: it scores
        BOTH 'hybrid_ratio' and 'hybrid_weighted_ratio' as T/(B+eps) over the
        PLAIN background mean, where the cascade divides by a
        similarity-floor-weighted background (:1311-1318). Same disagreement
        after main's PR #282 aligned which strings take that branch; only the
        set of affected strings grew.
        """
        self.compute_objective_calls += 1
        t = float(predictions[target_indices].mean())
        b = float(predictions[background_indices].mean())
        if objective_mode == "log_gap":
            return math.log(t + ratio_epsilon) - math.log(b + ratio_epsilon), t, b
        if objective_mode == "simple":
            return t - b, t, b
        if objective_mode == "target_only":
            return t, t, b
        if objective_mode in ("hybrid_ratio", "hybrid_weighted_ratio"):
            return t / (b + ratio_epsilon), t, b
        raise ValueError(f"unknown objective_mode {objective_mode!r}")

    def _compute_multitarget_objective(self, *a, **kw):
        """The REAL implementation, borrowed rather than reimplemented.

        For K>1 the cascade calls this same method
        (zebrafish_decima_tools.py:1275-1288), so it IS the authority for
        best_score there -- unlike the single-target case, where the cascade
        scores inline and _compute_objective disagrees. Delegating keeps the
        parity assertion a check on production arithmetic rather than on a
        second copy of it. A bare __new__ instance is enough: the method reads
        only MULTITARGET_OBJECTIVES (a class attribute) and soft_min (a
        staticmethod).
        """
        from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools
        real = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)
        return ZebrafishDecimaTools._compute_multitarget_objective(real, *a, **kw)

    def optimize_sequence(self, start_sequence, target_celltype,
                          timepoint="16hpf", max_iterations=100,
                          objective_mode="log_gap", ratio_epsilon=0.1,
                          temporal_pattern=None, **kw):
        t, b = _BEST_T, _BEST_B
        use_temporal = temporal_pattern is not None
        # Production keying, verbatim in structure: zebrafish_decima_tools.py
        # :1028 (hybrid), :1386 (log_gap), :1391 (target_only), :1397 (else).
        # BOTH hybrid spellings reach the ratio branch since main's PR #282
        # (:1028-1030); before it, "hybrid_ratio" fell through to the linear
        # else. This line must keep tracking that keying: if the fake and
        # production disagree, the comparability assertions below pass for a
        # reason production does not have.
        use_hybrid_ratio = (
            objective_mode in ("hybrid_ratio", "hybrid_weighted_ratio")
        ) and not use_temporal
        use_log_gap = (objective_mode == "log_gap") and not use_temporal
        use_target_only = (objective_mode == "target_only") and not use_temporal
        if use_hybrid_ratio:
            score = t / (_BEST_WEIGHTED_B + ratio_epsilon)
        elif use_log_gap:
            score = math.log(t + ratio_epsilon) - math.log(b + ratio_epsilon)
        elif use_target_only:
            score = t
        else:
            # Every other string, the bent_*/min_gap family included, reaches
            # the linear final else. The bent_*/min_gap branches do have their
            # own closed forms in production; this test asserts only their
            # comparability flag, never their score.
            score = t - b
        return {
            "best_sequence": start_sequence,
            "best_score": float(score),
            "history": None,
            "num_iterations": max_iterations,
            "target_mean": t,
            "background_mean": b,
        }


@pytest.fixture
def fake_tools(monkeypatch):
    tools = _FakeTools()
    monkeypatch.setattr(decima_tools, "get_tools_instance", lambda *a, **k: tools)
    return tools


def _optimize(**kw):
    args = dict(
        target_celltype="midbrain hindbrain boundary",
        start_sequence="A" * 200,
        timepoint="16hpf",
        max_iterations=20,
        verbose=False,
        output_csv="/dev/null",
    )
    args.update(kw)
    return decima_tools.decima_optimize(**args)


# --- A. out-of-vocabulary stages must not succeed ----------------------------
# The six strings below are the ones Run3 agents actually invented (48hpf,
# 72hpf, 96hpf, 120hpf, 1.5hpf, 4dpf). "18hpf" came from the Run3 system
# prompt's phantom vocabulary, already repaired at prompts.py:860; the tool
# guard is defence in depth for that one, not its fix.

@pytest.mark.parametrize("bad", ["18hpf", "1.5hpf", "4dpf", "96hpf"])
def test_list_celltypes_rejects_out_of_vocabulary_timepoint(fake_tools, bad):
    with pytest.raises(ValueError) as e:
        decima_tools.decima_list_celltypes(timepoint=bad)
    # The message must name the legal values or the caller cannot recover.
    assert "16hpf" in str(e.value) and "2dpf" in str(e.value)


@pytest.mark.parametrize("bad", ["18hpf", "1.5hpf", "4dpf"])
def test_filter_tasks_rejects_out_of_vocabulary_timepoint(fake_tools, bad):
    with pytest.raises(ValueError):
        decima_tools.decima_filter_tasks("notochord", timepoint=bad)


def test_optimize_rejects_out_of_vocabulary_timepoint(fake_tools):
    with pytest.raises(ValueError):
        _optimize(timepoint="48hpf")


def test_list_celltypes_publishes_the_vocabulary_on_success(fake_tools):
    out = decima_tools.decima_list_celltypes(timepoint="24hpf")
    assert out["count"] == 32
    # Developmental order, not lexical: a lexical sort puts 10dpf second.
    assert out["available_timepoints"] == [
        "12hpf", "14hpf", "16hpf", "24hpf", "2dpf", "3dpf", "5dpf", "10dpf",
    ]
    assert out["timepoint_validated"] is True


def test_hpf_spelling_of_a_dpf_stage_raises_with_a_suggestion(fake_tools):
    """48hpf IS 2dpf, but the tool must not silently move the design's stage.

    The ruling's item 6: raise with the suggestion and let the agent re-issue
    the call. A silent substitution would change the stage a design was scored
    at without the agent ever naming it.
    """
    with pytest.raises(ValueError) as e:
        decima_tools.decima_list_celltypes(timepoint="48hpf")
    msg = str(e.value)
    assert "did you mean" in msg.lower()
    assert "2dpf" in msg


def test_a_stage_with_no_equivalent_raises_without_a_suggestion(fake_tools):
    # 96hpf / 4dpf are absent from the ten-value Zebrahub vocabulary under any
    # spelling, so there is nothing to suggest.
    with pytest.raises(ValueError) as e:
        decima_tools.decima_list_celltypes(timepoint="96hpf")
    assert "did you mean" not in str(e.value).lower()


# --- B. objective parity: never flag a mixed-formula improvement readable ----

def test_hybrid_ratio_is_not_flagged_comparable_and_keeps_its_linear_units(fake_tools):
    """The tool layer must not derive start_score from _compute_objective.

    That sibling divides by the PLAIN background mean; the cascade divides by a
    similarity-floor-weighted background (zebrafish_decima_tools.py:1311-1318),
    so deriving start_score from it would introduce the very unit mix this
    defect is about while flagging the result readable.

    The reason this string is off the allowlist changed with main's PR #282 and
    the conclusion did not. Before it, :1028 keyed the ratio branch on the
    literal "hybrid_weighted_ratio" alone, so "hybrid_ratio" fell to the linear
    else and BOTH sides happened to be linear. Main now sends both spellings to
    the weighted ratio, so a linear start_score cannot be subtracted from
    best_score for either. Either way, improvement_comparable is False.
    """
    out = _optimize(objective_mode="hybrid_ratio")
    # The tool layer must not consult _compute_objective at all. It is the
    # sibling the ISM loop never calls, and for this string it returns
    # T/(B_plain+eps) = 13.33 where the cascade divides by the weighted mean.
    assert fake_tools.compute_objective_calls == 0
    assert out["start_score"] == pytest.approx(4.0 - 0.2, abs=1e-9)
    assert out["start_score_objective"] == "simple"
    assert out["improvement_comparable"] is False
    # A ratio minus a linear gap. The number is published so the reader can see
    # the run's endpoints; improvement_comparable is what says not to read it
    # as a gain.
    assert out["improvement"] == pytest.approx(
        _BEST_T / (_BEST_WEIGHTED_B + 0.1) - 3.8, abs=1e-9
    )


def test_hybrid_weighted_ratio_is_not_flagged_comparable(fake_tools):
    out = _optimize(objective_mode="hybrid_weighted_ratio")
    assert fake_tools.compute_objective_calls == 0
    assert out["start_score_objective"] == "simple"
    assert out["improvement_comparable"] is False
    # best_score is a ratio against a weighted background; a linear start
    # score cannot be subtracted from it, which is what the flag says.
    assert out["best_score"] == pytest.approx(_BEST_T / (_BEST_WEIGHTED_B + 0.1), abs=1e-9)


@pytest.mark.parametrize(
    "mode",
    ["min_gap", "two_phase", "similarity_weighted", "bent_min_gap",
     "bent_mean_gap", "bent_offtarget_gap", "an_unrecognised_mode"],
)
def test_every_off_allowlist_mode_declares_improvement_unreadable(fake_tools, mode):
    out = _optimize(objective_mode=mode)
    assert out["improvement_comparable"] is False
    assert out["start_score_objective"] == "simple"


def test_temporal_objective_declares_improvement_unreadable(fake_tools):
    out = _optimize(temporal_pattern="increasing",
                    timepoints=["16hpf", "24hpf"])
    assert out["improvement_comparable"] is False


# --- C. positive parity on the allowlist ------------------------------------

def test_log_gap_start_score_matches_the_cascade_formula(fake_tools):
    out = _optimize(objective_mode="log_gap")
    assert fake_tools.compute_objective_calls == 0
    expected = math.log(4.0 + 0.1) - math.log(0.2 + 0.1)
    assert out["start_score"] == pytest.approx(expected, abs=1e-12)
    assert out["start_score_objective"] == "log_gap"
    assert out["improvement_comparable"] is True
    assert out["improvement"] > 0, (
        f"improvement {out['improvement']} is negative on a monotone "
        "trajectory - start_score and best_score are in different units"
    )


def test_simple_start_score_matches_the_cascade_formula(fake_tools):
    out = _optimize(objective_mode="simple")
    assert out["start_score"] == pytest.approx(4.0 - 0.2, abs=1e-12)
    assert out["start_score_objective"] == "simple"
    assert out["improvement_comparable"] is True
    assert out["improvement"] > 0


def test_target_only_start_score_matches_the_cascade_formula(fake_tools):
    out = _optimize(objective_mode="target_only")
    assert out["start_score"] == pytest.approx(4.0, abs=1e-12)
    assert out["start_score_objective"] == "target_only"
    assert out["improvement_comparable"] is True
    assert out["improvement"] > 0


def test_multitarget_start_score_is_the_soft_min_the_cascade_uses(fake_tools):
    """K>1 takes its start_score from _compute_multitarget_objective.

    This is the one case where the sibling method IS the authority: the
    cascade's multi-target branch calls it (zebrafish_decima_tools.py
    :1275-1288), so reproducing the formula locally would be the copy that
    drifts. MULTITARGET_OBJECTIVES is the same three modes as
    _START_SCORE_ALLOWLIST, so no mode reaches this branch off the allowlist --
    optimize_sequence refuses it first at :973-978.
    """
    targets = ["midbrain hindbrain boundary", "notochord"]
    out = _optimize(target_celltype=targets, objective_mode="log_gap")

    resolution = fake_tools.resolve_targets(targets, "16hpf")
    expected = fake_tools._compute_multitarget_objective(
        fake_tools.predict_activity(),
        resolution["target_groups"],
        np.array(resolution["background_indices"]),
        objective_mode="log_gap",
        softmin_beta=6.0,
    )[0]

    assert out["start_score"] == pytest.approx(expected, abs=1e-12)
    assert out["start_score_objective"] == "log_gap"
    assert out["improvement_comparable"] is True
    # The soft-min is dragged down by the dark target (notochord sits at
    # background), so it must be BELOW the single-target MHB gap. A start_score
    # equal to the MHB-alone gap would mean the second target was ignored.
    mhb_alone = math.log(4.0 + 0.1) - math.log(0.2 + 0.1)
    assert out["start_score"] < mhb_alone


def test_converged_false_reports_the_ceiling_that_caused_it(fake_tools, monkeypatch):
    """The ceiling behind `converged` must be in the return.

    Run3 carried 68 paired (num_iterations, converged) occurrences and not one
    true. 65 of them ran at the CALLER'S own max_iterations=1, so this is not a
    clamp story; only L4 and T2 requested 100 and were capped to 20. Both cases
    need the ceiling reported, which is why both fields are here.
    """
    monkeypatch.setenv("AGENTICCRE_MAX_OPT_ITERS", "20")
    out = _optimize(max_iterations=100)
    assert out["converged"] is False
    assert out["max_iterations"] == 20
    assert out["max_iterations_requested"] == 100
    assert out["stop_reason"] == "iteration_cap"


# --- D. decima_predict is guarded -------------------------------------------

def test_predict_rejects_out_of_vocabulary_timepoint(fake_tools):
    """An unguarded stage empties both frames and NaNs the whole readout.

    The label is legal; only the stage is not. Before the guard this returned
    target_mean / background_mean / log_gap as NaN with a success shape.
    """
    with pytest.raises(ValueError):
        decima_tools.decima_predict(
            "A" * 200,
            target_celltype="midbrain hindbrain boundary",
            timepoint="18hpf",
        )


def test_predict_log_gap_matches_the_optimizer_definition(fake_tools):
    out = decima_tools.decima_predict(
        "A" * 200,
        target_celltype="midbrain hindbrain boundary",
        timepoint="16hpf",
    )
    t, b = out["target_mean"], out["background_mean"]
    expected = math.log(t + 0.1) - math.log(b + 0.1)
    assert out["log_gap"] == pytest.approx(expected, abs=1e-12), (
        "decima_predict's log_gap must use the optimizer's definition "
        "(natural log, epsilon 0.1), not log2 with epsilon 1e-8"
    )


# --- E. the corrected zero-target signal ------------------------------------

def test_zero_target_count_names_the_stages_where_the_label_exists(fake_tools):
    out = decima_tools.decima_filter_tasks("retinal rod cell", timepoint="24hpf")
    assert out["target_count"] == 0
    assert out["background_count"] == 32
    assert sorted(out["available_celltypes"]) == sorted(_LABELS_24HPF)
    # The field that would have unblocked L2, N1 and N2: the stages where this
    # label DOES exist. P5 asked for rod photoreceptors at 24hpf; the label
    # lives at 3dpf and 10dpf, in developmental order.
    assert out["label_timepoints"] == ["3dpf", "10dpf"]
    assert "warning" in out, "target_count 0 returned with no signal"
    # Protects the ruling's narrative correction: the old warning asserted the
    # label exists under a different spelling at this stage. That is false for
    # retinal rod cell, lateral plate mesoderm, chondrocyte and osteoblast, and
    # it pushes an agent off a correct abstention. The token is asserted here
    # only as a proxy for that claim being absent - if the sentence is reworded,
    # re-read it against zebrahub_head_vocabulary.json rather than restoring
    # the token.
    assert "is not the same as the cell type being absent" not in out["warning"]


def test_a_label_absent_everywhere_says_so(fake_tools):
    # No 'chondrocyte' label exists at any stage of this checkpoint under any
    # spelling (N2 asked for it), so label_timepoints must be empty - not a
    # false lead.
    out = decima_tools.decima_filter_tasks("chondrocyte", timepoint="24hpf")
    assert out["target_count"] == 0
    assert out["label_timepoints"] == []


def test_matched_celltype_carries_no_warning(fake_tools):
    """Both-ways control: this must pass before and after the fix."""
    out = decima_tools.decima_filter_tasks("notochord", timepoint="16hpf")
    assert out["target_count"] == 1
    assert "warning" not in out


# --- F. the unknown-schema fallthrough is visible, not silent ---------------

def test_unknown_stage_schema_is_permissive_but_declared(monkeypatch):
    """Neither 'timepoint' nor 'stage.group' present: stay permissive, say so.

    Publishing available_timepoints: [] beside a real celltype list reads to an
    agent as "this checkpoint has no stages", which is a new instance of the
    defect being fixed. Unknown and empty must be distinguishable.
    """
    df = pd.DataFrame({_CT_COL: ["notochord", "myotome"], "era": ["x", "y"]})
    tools = _FakeTools(task_df=df)
    monkeypatch.setattr(decima_tools, "get_tools_instance", lambda *a, **k: tools)
    out = decima_tools.decima_list_celltypes(timepoint="16hpf")
    assert out["timepoint_validated"] is False
    assert "available_timepoints" not in out
    assert sorted(out["celltypes"]) == ["myotome", "notochord"]
