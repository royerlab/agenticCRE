"""Encoding, masking, and reporting contract for the Ledidi integration.

Ledidi (Schreiber et al., "Ledidi: Designing genomic edits that induce functional
activity", bioRxiv 2020.05.21.109686) optimises a relaxed one-hot tensor and
reads a discrete sequence back out. Four invariants must hold or the sequence it
returns is not the sequence that was optimised:

1. the one-hot channel order must match the order the oracle was trained with,
   in both directions;
2. the edit-penalty reference must live in that same channel order;
3. the out-of-element position lock must actually pin those positions;
4. the mask channel must cover the same span during optimisation as during
   scoring.

All four failed before this module existed. Each test below was confirmed RED
against the pre-fix implementation; see
docs/reviews/optimizer-implementation-audit-2026-08-11.md section 7.
"""
from __future__ import annotations

import numpy as np
import pytest

from tests.grelu_stub import ensure_grelu

torch = pytest.importorskip("torch")
# gReLU is conda-only and pulls a GPU stack, so it is not a dependency of this
# package. A module-level importorskip here hid this file from every CI run.
# The stand-in reimplements the encoder helpers below on torch, checked
# channel-for-channel against gReLU; a gReLu env still gets the real package.
ensure_grelu()

from grelu.sequence.format import (  # noqa: E402
    BASE_TO_INDEX_HASH,
    STANDARD_BASES,
    strings_to_one_hot,
)

from agenticcre.sdk.tools import ledidi_tools as lt  # noqa: E402

SEQ_LEN = 200


def _seq(seed=0, n=SEQ_LEN):
    rng = np.random.RandomState(seed)
    return "".join(rng.choice(list("ACGT"), n))


# ── 1. channel order ───────────────────────────────────────────────────────

def test_ledidi_derives_its_base_order_from_grelu():
    """The module must not carry its own base-order literal.

    Hardcoding a corrected table fixes one instance. Deriving the order from
    gReLU removes the failure class, so a future gReLU change cannot silently
    re-break the decode.
    """
    assert lt._BASES == STANDARD_BASES == ["A", "C", "G", "T"]
    assert lt._BASE_TO_INDEX == {b: BASE_TO_INDEX_HASH[b] for b in STANDARD_BASES}


def test_encode_matches_grelu_channel_for_channel():
    seq = _seq(0)
    ours = lt._sequence_to_onehot(seq)[0]
    grelu = strings_to_one_hot(seq, add_batch_axis=False).float().numpy()
    assert ours.shape == grelu.shape
    assert np.array_equal(ours, grelu), "encode disagrees with gReLU"


def test_grelu_encode_then_ledidi_decode_is_the_identity():
    """The round trip that corrupted 155 of 200 positions before the fix.

    ``ledidi_edit`` optimises ``strings_to_one_hot`` output and decodes it with
    ``_onehot_to_sequence``. Composing them must return the input unchanged.
    """
    for seed in range(4):
        seq = _seq(seed)
        onehot = strings_to_one_hot(seq, add_batch_axis=False).float().numpy()
        assert lt._onehot_to_sequence(onehot) == seq
        assert lt._count_edits(seq, lt._onehot_to_sequence(onehot)) == 0


def test_ledidi_decode_inverts_ledidi_encode():
    seq = _seq(1)
    assert lt._onehot_to_sequence(lt._sequence_to_onehot(seq)) == seq


def test_ambiguous_bases_stay_uniform():
    onehot = lt._sequence_to_onehot("ACGTN")
    assert np.allclose(onehot[0, :, 4], 0.25)
    assert onehot[0, :, :4].sum() == 4.0


# ── 2. edit-penalty reference ─────────────────────────────────────────────

def test_edit_penalty_is_zero_at_zero_edits():
    """The wrapper compares a gReLU-ordered slice against ``original_element``.

    Before the fix the reference was built in A,T,C,G order, so the penalty read
    149.0 on an unedited 200 bp sequence and its gradient pushed toward the
    wrong encoding.
    """
    seq = _seq(2)
    reference = lt._sequence_to_onehot(seq)[0]
    current = strings_to_one_hot(seq, add_batch_axis=False).float().numpy()
    penalty = float(np.abs(current - reference).sum(0).sum() / 2.0)
    assert penalty == pytest.approx(0.0, abs=1e-6)


def test_edit_penalty_counts_one_per_changed_base():
    seq = _seq(3)
    edited = list(seq)
    changed = [5, 17, 42, 99]
    for i in changed:
        edited[i] = next(b for b in STANDARD_BASES if b != seq[i])
    reference = lt._sequence_to_onehot(seq)[0]
    current = strings_to_one_hot("".join(edited), add_batch_axis=False).float().numpy()
    penalty = float(np.abs(current - reference).sum(0).sum() / 2.0)
    assert penalty == pytest.approx(float(len(changed)), abs=1e-6)


# ── 3. the position lock ──────────────────────────────────────────────────

def test_position_lock_pins_positions_to_their_original_base():
    """A lock must single out the non-original bases.

    Ledidi samples ``softmax((log(X + eps) + W) / tau)`` over the base axis.
    Shifting all four bases at a position by the same constant cancels in the
    softmax, so the pre-fix ``initial_weights = -1000`` everywhere was inert:
    measured ``max|Δp| = 2.4e-07``.
    """
    eps, tau = 0.01, 1.0
    x = strings_to_one_hot("ACGT" * 8, add_batch_axis=True).float()

    weights = lt._build_position_lock(x, lock_value=-1000.0)
    locked = torch.softmax((torch.log(x + eps) + weights) / tau, dim=1)
    unlocked = torch.softmax((torch.log(x + eps) + torch.zeros_like(x)) / tau, dim=1)

    assert not torch.allclose(locked, unlocked, atol=1e-6), "lock had no effect"
    assert float(locked.max(dim=1).values.min()) > 0.999
    assert torch.equal(locked.argmax(dim=1), x.argmax(dim=1))


def test_position_lock_leaves_the_editable_window_free():
    eps, tau = 0.01, 1.0
    x = strings_to_one_hot("ACGT" * 8, add_batch_axis=True).float()
    weights = lt._build_position_lock(x, lock_value=-1000.0, editable=(4, 12))

    probs = torch.softmax((torch.log(x + eps) + weights) / tau, dim=1)
    free = probs[:, :, 4:12].max(dim=1).values
    pinned = torch.cat([probs[:, :, :4], probs[:, :, 12:]], dim=2).max(dim=1).values
    assert float(free.max()) < 0.999, "editable window was pinned"
    assert float(pinned.min()) > 0.999, "outside the window was not pinned"


# ── 4. the mask channel ───────────────────────────────────────────────────

def test_mask_covers_element_plus_cargo():
    """The optimisation mask must match what ``predict_activity`` scores.

    ``assemble_scaffolded_window`` marks the whole element+cargo insert. Before
    the fix the wrapper marked only the element, leaving 717 mismatched
    positions with the EBFP cargo.
    """
    window, tss_offset, elem_len, cargo_len = 4096, 512, 200, 717
    mask = lt._build_model_mask(window, tss_offset, elem_len, cargo_len)

    assert mask.shape == (1, window)
    assert float(mask.sum()) == float(elem_len + cargo_len)
    assert float(mask[0, tss_offset]) == 1.0
    assert float(mask[0, tss_offset + elem_len + cargo_len - 1]) == 1.0
    assert float(mask[0, tss_offset + elem_len + cargo_len]) == 0.0
    assert float(mask[0, tss_offset - 1]) == 0.0


def test_mask_matches_assemble_scaffolded_window():
    """Cross-check against the function the scoring path actually uses."""
    from agenticcre.tools.zebrafish_decima_tools import assemble_scaffolded_window

    window, tss_offset = 4096, 512
    element, cargo = _seq(4, 200), _seq(5, 717)
    background = _seq(6, window)

    _, reference = assemble_scaffolded_window(
        background, element, "", cargo, tss_offset, window)
    ours = lt._build_model_mask(window, tss_offset, len(element), len(cargo))
    assert np.array_equal(ours.numpy()[0], reference.astype(np.float32))


def test_mask_with_no_cargo_covers_the_element_only():
    mask = lt._build_model_mask(1024, 256, 200, 0)
    assert float(mask.sum()) == 200.0


def test_mask_follows_the_promoter_anchored_placement():
    """With a minimal promoter the insert moves upstream; the mask must move too.

    ``_build_model_mask`` used to start the insert at ``tss_offset`` whatever the
    scaffold, so on the real reporter Ledidi masked a span 129 bp downstream of
    the one ``predict_activity`` masks.
    """
    from agenticcre.tools.zebrafish_decima_tools import assemble_scaffolded_window

    window, tss_offset, elem_len, minp_len, cargo_len = 4096, 2048, 200, 129, 717
    mask = lt._build_model_mask(window, tss_offset, elem_len, cargo_len, minp_len)

    start = tss_offset - elem_len - minp_len
    assert float(mask.sum()) == float(elem_len + minp_len + cargo_len)
    assert float(mask[0, start]) == 1.0
    assert float(mask[0, start - 1]) == 0.0
    assert float(mask[0, tss_offset]) == 1.0, "cargo starts at the +1 and is masked"
    assert float(mask[0, tss_offset + cargo_len]) == 0.0

    # and it agrees with what the scoring path marks
    _, reference = assemble_scaffolded_window(
        _seq(7, window), _seq(8, elem_len), _seq(9, minp_len), _seq(10, cargo_len),
        tss_offset, window)
    assert np.array_equal(mask.numpy()[0], reference.astype(np.float32))


# ── 4b. the construct Ledidi optimizes ────────────────────────────────────

WINDOW_SMALL = 4096
TSS_SMALL = 2048


class _Recorder:
    """Stub for the ``ledidi`` package: records its input, flips one free base."""

    def __init__(self):
        self.seen = {}

    def __call__(self, model, X, y_bar, **kwargs):
        self.seen["X_full"] = X.detach().clone()
        weights = kwargs["initial_weights"]
        self.seen["editable"] = (
            (weights[0].abs().sum(dim=0) == 0).nonzero().flatten().tolist()
        )
        edited = X.detach().clone()
        pos = self.seen["editable"][0]
        col = edited[0, :, pos]
        cur = int(col.argmax())
        col.zero_()
        col[(cur + 1) % 4] = 1.0
        self.seen["flipped"] = pos
        return edited


def _drive_ledidi_edit(monkeypatch, background, element, minp, cargo):
    """Run ``ledidi_edit`` against stubs. Returns (result, recorder, tools)."""
    import sys
    import types

    n_tasks = 6

    class _Model(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.unused = torch.nn.Parameter(torch.zeros(1))

        def forward(self, x):
            return x[:, :4, :].mean(dim=2).sum(dim=1, keepdim=True).expand(-1, n_tasks)

    class _Tools:
        def __init__(self):
            self.tss_offset = TSS_SMALL
            self.window_size = WINDOW_SMALL
            self.chrom, self.tss_start = ("4", 29480218)
            self.minimal_promoter_seq = ""
            self.model = _Model()
            self.scored = []
            import pandas as pd
            self.task_df = pd.DataFrame({
                "cell_type": ["mhb", "mhb"] + [f"bg{i}" for i in range(n_tasks - 2)],
                "timepoint": ["16hpf"] * n_tasks,
            })

        def _load_model(self):
            pass

        def _get_full_sequence(self):
            return background

        def filter_celltypes(self, target_celltype, timepoint="16hpf"):
            m = self.task_df["cell_type"] == "mhb"
            return self.task_df[m], self.task_df[~m]

        def predict_activity(self, element_sequence, cargo_seq="", **kw):
            # record the construct the SCORER assembles, with the instance scaffold
            from agenticcre.tools.zebrafish_decima_tools import (
                assemble_scaffolded_window,
            )
            inserted, mask = assemble_scaffolded_window(
                self._get_full_sequence(), element_sequence,
                self.minimal_promoter_seq, cargo_seq,
                self.tss_offset, self.window_size)
            self.scored.append((element_sequence, inserted, mask))
            return np.linspace(1.0, 0.2, n_tasks)

    recorder = _Recorder()
    fake_pkg = types.ModuleType("ledidi")
    fake_pkg.ledidi = recorder
    fake_pkg.Ledidi = object
    monkeypatch.setitem(sys.modules, "ledidi", fake_pkg)
    monkeypatch.setattr(lt, "_ledidi_available", True)

    from agenticcre.sdk.tools import decima_tools as _dt
    tools = _Tools()
    monkeypatch.setattr(_dt, "get_tools_instance", lambda **kw: tools)

    result = lt.ledidi_edit(
        sequence=element,
        target_celltype="mhb",
        timepoint="16hpf",
        cargo_seq=cargo,
        minimal_promoter_seq=minp,
        max_iter=1,
        batch_size=1,
        objective_mode="log_gap",
        ratio_epsilon=0.1,
        verbose=False,
    )
    return result, recorder, tools


def test_ledidi_optimizes_the_construct_it_is_scored_in(monkeypatch):
    """The bytes Ledidi edits == the bytes ``predict_activity`` scores.

    Before the fix ``ledidi_edit`` spliced element+cargo in at ``tss_offset`` and
    masked from there, while the scoring path put element+minP upstream of the
    +1. On the real reporter that is a 129 bp offset, so the arm measured the
    offset instead of the optimizer.
    """
    background = _seq(11, WINDOW_SMALL)
    element, minp, cargo = _seq(12, 200), _seq(13, 129), _seq(14, 717)

    result, recorder, tools = _drive_ledidi_edit(
        monkeypatch, background, element, minp, cargo)
    assert "error" not in result, result.get("error")

    optimized = lt._onehot_to_sequence(recorder.seen["X_full"][0].numpy())
    scored_start = tools.scored[0][1]
    assert optimized == scored_start, (
        "Ledidi optimized a different construct than the scorer scores"
    )
    assert result["placement"]["start_construct_sha256"] == __import__(
        "hashlib").sha256(scored_start.encode()).hexdigest()


def test_ledidi_edits_land_in_the_promoter_anchored_element_window(monkeypatch):
    """The editable window, and the extraction, follow the scaffold.

    The recorder flips one base inside whatever span ``ledidi_edit`` declared
    editable. If the write window and the read window disagreed, the returned
    element would come back unedited.
    """
    background = _seq(15, WINDOW_SMALL)
    element, minp, cargo = _seq(16, 200), _seq(17, 129), _seq(18, 717)

    result, recorder, _ = _drive_ledidi_edit(
        monkeypatch, background, element, minp, cargo)

    expected_start = TSS_SMALL - len(element) - len(minp)
    assert recorder.seen["editable"][0] == expected_start
    assert recorder.seen["editable"][-1] == expected_start + len(element) - 1
    assert result["placement"]["element_start"] == expected_start
    assert result["placement"]["promoter_anchored"] is True

    # the flip the recorder made must be the edit that comes back out
    assert result["num_edits"] == 1
    assert result["edit_positions"][0]["position"] == 0
    assert result["edited_sequence"] != element
    assert result["edited_sequence"][1:] == element[1:]


def test_ledidi_legacy_placement_is_unchanged(monkeypatch):
    """An empty minimal promoter must still be element-at-TSS."""
    background = _seq(19, WINDOW_SMALL)
    element, cargo = _seq(20, 200), _seq(21, 717)

    result, recorder, tools = _drive_ledidi_edit(
        monkeypatch, background, element, "", cargo)

    assert result["placement"]["element_start"] == TSS_SMALL
    assert result["placement"]["promoter_anchored"] is False
    assert recorder.seen["editable"][0] == TSS_SMALL
    optimized = lt._onehot_to_sequence(recorder.seen["X_full"][0].numpy())
    assert optimized[TSS_SMALL:TSS_SMALL + len(element)] == element
    assert optimized == tools.scored[0][1]


# ── 5. reported score honours objective_mode ──────────────────────────────

def test_reported_score_honours_objective_mode():
    """``start_score`` and ``final_score`` were hardcoded to T-B.

    A caller optimising log_gap read a different quantity than the one being
    maximised. The benchmark harness sidestepped it by recomputing the score
    itself; this makes the returned value correct for the next caller.
    """
    t, b = 1.2, 0.3
    assert lt._score(t, b, "simple") == pytest.approx(t - b)
    assert lt._score(t, b, "log_gap", 0.1) == pytest.approx(
        np.log(t + 0.1) - np.log(b + 0.1))
    with pytest.raises(ValueError):
        lt._score(t, b, "not_a_mode")


def test_score_agrees_with_the_decima_objective_of_the_same_name():
    """One definition of log_gap, shared with the optimizer path.

    Three functions named log_gap disagreed by up to 4.07x. Ledidi's must match
    ``_compute_objective``, which is what every other arm is scored with.
    """
    from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

    preds = np.array([1.2, 1.4, 0.2, 0.3, 0.4, 0.5])
    tgt, bg = np.array([0, 1]), np.array([2, 3, 4, 5])
    expected, t, b = ZebrafishDecimaTools._compute_objective(
        None, preds, tgt, bg, "log_gap", 0.1)
    assert lt._score(t, b, "log_gap", 0.1) == pytest.approx(float(expected))


def test_neg_specificity_decreases_as_specificity_rises():
    """The loss the wrapper minimises. Guards against a future sign flip."""
    bg = torch.tensor(0.1)
    for mode in ("simple", "log_gap"):
        worse = lt._neg_specificity(torch.tensor(0.2), bg, mode, 0.1)
        better = lt._neg_specificity(torch.tensor(2.0), bg, mode, 0.1)
        assert better < worse, f"{mode}: loss did not fall as target rose"


# ── 6. the oracle must not be left in train mode ──────────────────────────

def test_ledidi_restores_eval_mode(monkeypatch):
    """``FullSequenceWrapper.__init__`` called ``train()`` and nothing undid it.

    Dropout then stayed active and BatchNorm kept mutating its running buffers
    for the rest of the process. Measured consequence in the published run: the
    same sequence scored T=0.0578 in train mode and T=0.0452 in eval mode, a
    27.9% overstatement.
    """
    import inspect
    source = inspect.getsource(lt)
    assert "_model.train()" not in source, (
        "the oracle is still switched to train mode"
    )
    assert "torch.no_grad" in source
