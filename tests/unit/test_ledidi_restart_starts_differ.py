"""``ledidi_optimize``'s restarts must begin from different molecules.

The loop carried the comment "Use different random initialization for each
restart" and did the opposite. ``generate_random_sequence``'s ``seed`` defaults
to 42 and was never passed, so every restart after the first started from the
same sequence. Measured on this tree before the fix: four consecutive calls at
length 160 return one md5, ``82a6ef1cf8f847934dd755cdb8efb656``.

So ``n_restarts=8`` explored one basin eight times and differed only by Gumbel
and batch noise, while the return advertised eight restarts and said nothing
about their starts. This is the same defect class already recorded for
``decima_optimize`` and ``decima_optimize_seeds``.

It matters more since the zero-edit guard landed: ``ledidi_optimize`` raises
only when EVERY restart fails, which makes restarts the mechanism that rescues
a marginal configuration. Identical starts make their outcomes correlated, so
the rescue was largely illusory.

The expected counts below are literals. They are not read from the code under
test, so changing the seeding cannot drag the expectation along with it.
"""
from __future__ import annotations

import sys
import types

import numpy as np
import pytest

from tests.grelu_stub import ensure_grelu

torch = pytest.importorskip("torch")
ensure_grelu()

from agenticcre.sdk.tools import ledidi_tools as lt  # noqa: E402

WINDOW = 4096
TSS = 2048
N_TASKS = 6
ELEMENT_LEN = 160


def _install(monkeypatch, record):
    background = "".join(np.random.RandomState(1).choice(list("ACGT"), WINDOW))

    class _Model(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.unused = torch.nn.Parameter(torch.zeros(1))

        def forward(self, x):
            per_seq = x[:, :4, :].mean(dim=2).sum(dim=1)
            return per_seq[:, None, None].expand(-1, N_TASKS, 1)

    class _Tools:
        def __init__(self):
            self.tss_offset = TSS
            self.window_size = WINDOW
            self.chrom, self.tss_start = ("4", 29480218)
            self.minimal_promoter_seq = ""
            self.model = _Model()

        def _load_model(self):
            pass

        def _get_full_sequence(self):
            return background

        def filter_celltypes(self, target_celltype, timepoint="16hpf"):
            import pandas as pd
            df = pd.DataFrame({
                "cell_type": ["mhb", "mhb"] + [f"bg{i}" for i in range(N_TASKS - 2)],
                "timepoint": ["16hpf"] * N_TASKS,
            })
            m = df["cell_type"] == "mhb"
            return df[m], df[~m]

        def predict_activity(self, element_sequence, cargo_seq="", **kw):
            return np.linspace(1.0, 0.2, N_TASKS)

    def _edits_one_base(model, X, y_bar, **kwargs):
        """Record the element handed in, then flip one editable base."""
        weights = kwargs["initial_weights"]
        free = (weights[0].abs().sum(dim=0) == 0).nonzero().flatten()
        pos = int(free[0])
        edited = X.detach().clone()
        col = edited[0, :, pos]
        cur = int(col.argmax())
        col.zero_()
        col[(cur + 1) % 4] = 1.0
        record.append(lt._onehot_to_sequence(
            X[0, :, pos:pos + ELEMENT_LEN].cpu().numpy()))
        return edited

    fake = types.ModuleType("ledidi")
    fake.ledidi = _edits_one_base
    fake.Ledidi = object
    monkeypatch.setitem(sys.modules, "ledidi", fake)
    monkeypatch.setattr(lt, "_ledidi_available", True)
    from agenticcre.sdk.tools import decima_tools as _dt
    monkeypatch.setattr(_dt, "get_tools_instance", lambda **kw: _Tools())


def test_generate_random_sequence_is_constant_without_a_seed():
    """Pins the upstream behaviour this fix has to work around.

    If this ever stops being true, the seeding below can be simplified -- but
    it must be a deliberate change, not a silent one.
    """
    from agenticcre.sdk.tools.decima_tools import generate_random_sequence

    seqs = [generate_random_sequence(ELEMENT_LEN) for _ in range(4)]
    assert len(set(seqs)) == 1, "unseeded generate_random_sequence now varies"


def test_three_restarts_use_three_different_starts(monkeypatch):
    """RED before the fix: all three starts were one molecule."""
    record: list[str] = []
    _install(monkeypatch, record)
    start = "".join(np.random.RandomState(7).choice(list("ACGT"), ELEMENT_LEN))

    result = lt.ledidi_optimize(
        target_celltype="mhb", start_sequence=start, timepoint="16hpf",
        max_iter=1, n_restarts=3, verbose=False,
    )

    md5s = [r["start_md5"] for r in result["restart_starts"]]
    assert len(md5s) == 3
    assert len(set(md5s)) == 3, (
        f"restarts began from {len(set(md5s))} distinct molecules, expected 3: {md5s}"
    )


def test_restart_zero_still_uses_the_callers_sequence(monkeypatch):
    """The caller's start must not be replaced by a generated one."""
    import hashlib

    record: list[str] = []
    _install(monkeypatch, record)
    start = "".join(np.random.RandomState(8).choice(list("ACGT"), ELEMENT_LEN))

    result = lt.ledidi_optimize(
        target_celltype="mhb", start_sequence=start, timepoint="16hpf",
        max_iter=1, n_restarts=2, verbose=False,
    )
    first = result["restart_starts"][0]
    assert first["seed"] is None
    assert first["start_md5"] == hashlib.md5(start.encode()).hexdigest()


def test_an_explicit_seed_is_reproducible(monkeypatch):
    """Same seed, same starts; different seed, different starts."""
    start = "".join(np.random.RandomState(9).choice(list("ACGT"), ELEMENT_LEN))

    def run(seed):
        record: list[str] = []
        _install(monkeypatch, record)
        r = lt.ledidi_optimize(
            target_celltype="mhb", start_sequence=start, timepoint="16hpf",
            max_iter=1, n_restarts=3, seed=seed, verbose=False,
        )
        return [x["start_md5"] for x in r["restart_starts"]]

    a, b, c = run(100), run(100), run(200)
    assert a == b, "same seed produced different starts"
    assert a[1:] != c[1:], "different seeds produced the same generated starts"
