"""Mock-oracle probes for the non-ISM optimizers.

The optimizers under test are AdaLead, Simulated Annealing (SA), and
FastSeqProp (straight-through and Gumbel variants). Every probe drives the
REAL optimizer code in ``agenticcre.tools.zebrafish_decima_tools`` against a
mock oracle whose optimum is known analytically. No GPU and no Decima
checkpoint are needed.

The oracle plants a hidden 48 bp sequence. Target activity is the fraction of
element positions that match the plant, so the landscape is additive,
separable, and maximised by exactly one sequence. Background activity is a
constant. A correct maximiser must climb this landscape; failure to climb it
is a property of the optimizer, not of the problem.

Each probe asserts that a MECHANISM fires, not only that a number moved. Read
``docs/reviews/optimizer-implementation-audit-2026-08-11.md`` for the
red-then-green evidence that each assertion can fail.
"""
from __future__ import annotations

import numpy as np
import pytest

from tests.grelu_stub import ensure_grelu

torch = pytest.importorskip("torch")
# gReLU is conda-only and pulls a GPU stack, so it is not a dependency of this
# package. A module-level importorskip here hid this file from every CI run.
# The stand-in reimplements the one-hot helpers these probes use on torch,
# checked channel-for-channel against gReLU; a gReLu env still gets the real
# package.
ensure_grelu()

from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools  # noqa: E402

# ── problem geometry ────────────────────────────────────────────────────────
ELEMENT_LEN = 48
WINDOW = 1024
TSS_OFFSET = 256
N_TASKS = 6
TARGET_IDX = (0, 1)
BG_CONST = 0.1
RATIO_EPS = 0.1


def _rand_seq(rng, n):
    return "".join(rng.choice(list("ACGT"), n))


class _RecordingMockOracle(torch.nn.Module):
    """Differentiable stand-in for Decima with an analytically known optimum.

    ``forward`` accepts the (5, W) or (batch, 5, W) tensor the real prediction
    helpers build, reads the element window, and scores it by overlap with the
    planted one-hot. Every element string it is asked about is recorded, which
    gives exact oracle-call accounting.
    """

    def __init__(self, planted_onehot: torch.Tensor):
        super().__init__()
        self.register_buffer("planted", planted_onehot)  # (4, ELEMENT_LEN)
        self.calls = 0
        self.seen: list[str] = []
        # a parameter so .train()/.eval() and .parameters() behave like a real model
        self.unused = torch.nn.Parameter(torch.zeros(1))

    def forward(self, x):
        squeezed = x.dim() == 2
        if squeezed:
            x = x.unsqueeze(0)
        elem = x[:, :4, TSS_OFFSET:TSS_OFFSET + ELEMENT_LEN]  # (b, 4, L)

        # fraction of positions matching the plant, in [0, 1], differentiable
        overlap = (elem * self.planted.unsqueeze(0)).sum(dim=(1, 2)) / ELEMENT_LEN

        self.calls += elem.shape[0]
        with torch.no_grad():
            idx = elem.argmax(dim=1)
            for row in idx:
                self.seen.append("".join("ACGT"[i] for i in row.tolist()))

        out = torch.full((x.shape[0], N_TASKS), BG_CONST,
                         device=x.device, dtype=overlap.dtype)
        out = out.clone()
        for t in TARGET_IDX:
            out[:, t] = overlap
        return out.squeeze(0) if squeezed else out


def make_tools(seed=0):
    """A ZebrafishDecimaTools wired to the mock oracle. No checkpoint, no GPU."""
    rng = np.random.RandomState(seed)
    planted = _rand_seq(rng, ELEMENT_LEN)
    background = _rand_seq(rng, WINDOW)

    from grelu.sequence.format import strings_to_one_hot
    planted_oh = strings_to_one_hot(planted, add_batch_axis=False).float()

    tools = ZebrafishDecimaTools.__new__(ZebrafishDecimaTools)
    tools.checkpoint_dir = "<mock>"
    tools.genome = "<mock>"
    tools.chrom, tools.tss_start = ("1", 1000)
    tools.window_size = WINDOW
    tools.tss_offset = TSS_OFFSET
    tools.device = torch.device("cpu")
    tools.minimal_promoter_seq = ""
    tools.full_sequence = background
    tools.model = _RecordingMockOracle(planted_oh)
    tools.data_params = {}
    tools.task_df = __import__("pandas").DataFrame({
        "cell_type": ["mhb", "mhb"] + [f"bg{i}" for i in range(N_TASKS - 2)],
        "timepoint": ["16hpf"] * N_TASKS,
    })
    tools._load_model = lambda: None          # checkpoint load is a no-op
    tools._get_full_sequence = lambda: background
    return tools, planted


def score_of(tools, seq):
    """log_gap of a hard sequence, via the same path every optimizer scores with."""
    preds = tools.predict_activity(seq, "")
    s, _, _ = tools._compute_objective(
        preds, np.array(TARGET_IDX), np.arange(2, N_TASKS), "log_gap", RATIO_EPS
    )
    return float(s)


def optimum_score():
    return float(np.log(1.0 + RATIO_EPS) - np.log(BG_CONST + RATIO_EPS))


def frac_of_optimum(tools, seq, start_seq):
    """Where a sequence lands between the start score and the analytic optimum."""
    lo, hi = score_of(tools, start_seq), optimum_score()
    return (score_of(tools, seq) - lo) / (hi - lo)


# ═══════════════════════════════════════════════════════════════════════════
# Sanity: the mock landscape is climbable and its optimum is where we say
# ═══════════════════════════════════════════════════════════════════════════

def test_mock_oracle_optimum_is_the_planted_sequence():
    tools, planted = make_tools()
    rng = np.random.RandomState(1)
    assert score_of(tools, planted) == pytest.approx(optimum_score(), abs=1e-6)
    for _ in range(20):
        other = _rand_seq(rng, ELEMENT_LEN)
        if other != planted:
            assert score_of(tools, other) < score_of(tools, planted)


def test_mock_oracle_is_monotone_in_hamming_distance_to_plant():
    """Single-base steps toward the plant must never lower the score."""
    tools, planted = make_tools()
    rng = np.random.RandomState(2)
    seq = list(_rand_seq(rng, ELEMENT_LEN))
    prev = score_of(tools, "".join(seq))
    for i in range(ELEMENT_LEN):
        if seq[i] != planted[i]:
            seq[i] = planted[i]
            cur = score_of(tools, "".join(seq))
            assert cur >= prev - 1e-9
            prev = cur
    assert "".join(seq) == planted


# ═══════════════════════════════════════════════════════════════════════════
# AdaLead — Sinai et al., arXiv:2010.02141
# ═══════════════════════════════════════════════════════════════════════════

def test_adalead_legacy_mode_reproduces_the_pre_fix_accounting():
    """``kappa=None, rollout=False`` restores the earlier fixed spend.

    Kept so the pre-2026-08-12 behaviour stays reachable and the budget confound
    behind the published 0.0414 remains reproducible: the head-to-head ran 8 x 30
    = 240 oracle calls against ISM's 60,000.
    """
    tools, _ = make_tools()
    rng = np.random.RandomState(3)
    start = _rand_seq(rng, ELEMENT_LEN)
    tools.model.calls = 0

    tools.optimize_sequence_adalead(
        start_sequence=start, target_celltype="mhb", timepoint="16hpf",
        n_population=8, n_generations=5, objective_mode="log_gap",
        ratio_epsilon=RATIO_EPS, verbose=False, seed=42,
        kappa=None, rollout=False,
    )
    # 8 to score the initial population, then exactly 8 per generation
    assert tools.model.calls == 8 + 8 * 5, (
        f"expected {8 + 8 * 5} oracle calls, measured {tools.model.calls}"
    )


def test_adalead_greedy_rollout_extends_improving_lineages():
    """Algorithm 1's rollout is present: oracle calls per generation vary.

    The paper mutates a child, scores it with the MODEL, and keeps extending that
    child while the score improves. Rollout length is data dependent, so the
    number of sequences scored per generation cannot be constant. Before
    2026-08-12 it was always exactly n_population, which is how the absence was
    detected.
    """
    tools, _ = make_tools()
    rng = np.random.RandomState(4)
    start = _rand_seq(rng, ELEMENT_LEN)

    batch_sizes = []
    orig = tools.predict_activity_batch

    def counting(seqs, *a, **kw):
        batch_sizes.append(len(seqs))
        return orig(seqs, *a, **kw)

    tools.predict_activity_batch = counting
    res = tools.optimize_sequence_adalead(
        start_sequence=start, target_celltype="mhb", timepoint="16hpf",
        n_population=6, n_generations=6, objective_mode="log_gap",
        ratio_epsilon=RATIO_EPS, verbose=False, seed=7,
    )

    # more batches than generations+1, because each rollout depth is one batch
    assert len(batch_sizes) > 6 + 1, (
        f"only {len(batch_sizes)} batches for 6 generations: no rollout happened"
    )
    # and lineages die off as they stop improving, so depths shrink within a run
    assert len(set(batch_sizes)) > 1, (
        f"batch size never varied ({set(batch_sizes)}): rollout is not data dependent"
    )
    hist = res["history"]
    assert "rollout_depth" in hist.columns
    assert (hist["rollout_depth"] >= 1).all()
    assert hist["rollout_depth"].max() > 1, "no generation ever extended a lineage"


def test_adalead_rollout_only_extends_children_that_improved():
    """A lineage must survive exactly while it beats its own previous score.

    Checked by construction rather than by outcome: on the planted landscape the
    surviving count at each depth can never exceed the number that improved at
    the previous depth.
    """
    tools, _ = make_tools()
    rng = np.random.RandomState(24)
    start = _rand_seq(rng, ELEMENT_LEN)

    batches = []
    orig = tools.predict_activity_batch

    def capture(seqs, *a, **kw):
        out = orig(seqs, *a, **kw)
        batches.append((list(seqs), out))
        return out

    tools.predict_activity_batch = capture
    tools.optimize_sequence_adalead(
        start_sequence=start, target_celltype="mhb", timepoint="16hpf",
        n_population=8, n_generations=3, objective_mode="log_gap",
        ratio_epsilon=RATIO_EPS, verbose=False, seed=31, recombination_rate=0.0,
    )

    # within one generation the batch size is non-increasing across depths
    sizes = [len(s) for s, _ in batches]
    runs, cur = [], [sizes[0]]
    for n in sizes[1:]:
        if n > cur[-1]:
            runs.append(cur); cur = [n]
        else:
            cur.append(n)
    runs.append(cur)
    for run in runs:
        assert run == sorted(run, reverse=True), (
            f"a rollout grew instead of shrinking: {run}"
        )
    assert any(len(r) > 1 for r in runs), "no multi-depth rollout observed"


def test_adalead_respects_max_oracle_calls():
    """The hard budget cap, required for a budget-matched rerun.

    Rollout makes the spend data dependent, so a matched comparison needs an exact
    ceiling rather than an arithmetic prediction.
    """
    tools, _ = make_tools()
    rng = np.random.RandomState(25)
    start = _rand_seq(rng, ELEMENT_LEN)

    cap = 120
    tools.model.calls = 0
    res = tools.optimize_sequence_adalead(
        start_sequence=start, target_celltype="mhb", timepoint="16hpf",
        n_population=8, n_generations=1000, objective_mode="log_gap",
        ratio_epsilon=RATIO_EPS, verbose=False, seed=13,
        max_oracle_calls=cap,
    )
    assert tools.model.calls <= cap, (
        f"cap {cap} exceeded: measured {tools.model.calls}"
    )
    assert res["oracle_calls"] == tools.model.calls, (
        f"reported {res['oracle_calls']} but oracle saw {tools.model.calls}"
    )
    # the cap, not n_generations, is what stopped it
    assert res["num_generations"] < 1000


def test_adalead_recombination_produces_children_unlike_both_parents():
    """Crossover must actually fire and must actually mix the two parents."""
    tools, _ = make_tools()
    a, b = "A" * ELEMENT_LEN, "T" * ELEMENT_LEN
    tools.model.seen.clear()

    tools.optimize_sequence_adalead(
        start_sequence=[a, b], target_celltype="mhb", timepoint="16hpf",
        n_population=2, n_generations=6, mutations_per_offspring=1,
        recombination_rate=1.0, top_k=2, objective_mode="log_gap",
        ratio_epsilon=RATIO_EPS, verbose=False, seed=11,
    )
    # a recombinant of all-A and all-T carries both bases in bulk
    mixed = [s for s in tools.model.seen
             if s.count("A") >= 4 and s.count("T") >= 4]
    assert mixed, "recombination never produced a child mixing both parents"


def test_adalead_climbs_the_planted_landscape_given_a_matched_budget():
    """With an ISM-comparable budget AdaLead makes real progress.

    This separates "AdaLead is broken" from "AdaLead was starved". ISM spends
    3*L per round; the budget here is ~3*L*40 element-equivalents.
    """
    tools, _ = make_tools()
    rng = np.random.RandomState(5)
    start = _rand_seq(rng, ELEMENT_LEN)

    res = tools.optimize_sequence_adalead(
        start_sequence=start, target_celltype="mhb", timepoint="16hpf",
        n_population=48, n_generations=120, mutations_per_offspring=2,
        recombination_rate=0.2, top_k=12, objective_mode="log_gap",
        ratio_epsilon=RATIO_EPS, verbose=False, seed=13,
    )
    got = frac_of_optimum(tools, res["best_sequence"], start)
    assert got > 0.5, f"AdaLead reached only {got:.1%} of the optimum"


# ═══════════════════════════════════════════════════════════════════════════
# Simulated Annealing — Kirkpatrick et al., Science 220:671 (1983)
# ═══════════════════════════════════════════════════════════════════════════

def _sa(tools, start, proposals, iters, seed=17, temp_init=1.0):
    return tools.optimize_sequence_sa(
        start_sequence=start, target_celltype="mhb", timepoint="16hpf",
        max_iterations=iters, mutations_per_step=2, proposals_per_step=proposals,
        objective_mode="log_gap", ratio_epsilon=RATIO_EPS,
        temp_init=temp_init, verbose=False, seed=seed,
    )


def test_sa_accepts_uphill_moves_when_it_proposes_one_at_a_time():
    """Textbook SA must sometimes accept a worse state. With one proposal per
    step it does, which shows the Metropolis test itself is wired correctly."""
    tools, _ = make_tools()
    rng = np.random.RandomState(6)
    start = _rand_seq(rng, ELEMENT_LEN)
    hist = _sa(tools, start, proposals=1, iters=300)["history"]

    walk = hist.iloc[:-1]                      # last row is the appended best-ever
    uphill = walk[(walk["delta"] < 0) & (walk["accepted"])]
    assert len(uphill) > 0, "SA never accepted a worse move: not annealing at all"


def test_sa_uphill_acceptance_rate_falls_as_temperature_drops():
    """The cooling schedule must bite, holding the size of the uphill step fixed.

    An earlier version of this probe compared early against late acceptance over
    all worse-offered steps. That version stayed green when the temperature was
    pinned constant, because ``delta`` itself drifts as the walk climbs, so the
    trend was not evidence about temperature. Conditioning on a narrow delta
    band removes that confound: within the band the offered penalty is
    equivalent, so any remaining early/late gap comes from T.

    Measured in band (-0.1, 0]: n=292, early accept 0.527 at mean T 0.090,
    late accept 0.315 at mean T 0.045.
    """
    tools, _ = make_tools()
    rng = np.random.RandomState(7)
    start = _rand_seq(rng, ELEMENT_LEN)
    hist = _sa(tools, start, proposals=1, iters=600)["history"].iloc[:-1]

    assert hist["temperature"].is_monotonic_decreasing, "temperature never cooled"

    band = hist[(hist["delta"] > -0.1) & (hist["delta"] < 0)]
    assert len(band) >= 50, f"only {len(band)} steps in the delta band"
    half = len(band) // 2
    early, late = band.iloc[:half], band.iloc[half:]
    assert early["temperature"].mean() > late["temperature"].mean()
    assert early["accepted"].mean() > late["accepted"].mean() + 0.10, (
        f"acceptance did not cool at fixed delta "
        f"(early {early['accepted'].mean():.3f} at T={early['temperature'].mean():.3f}, "
        f"late {late['accepted'].mean():.3f} at T={late['temperature'].mean():.3f})"
    )


def test_sa_best_of_batch_biases_the_proposal_distribution():
    """Best-of-batch breaks the symmetric-proposal assumption Metropolis needs.

    Metropolis-Hastings accepts with ``exp(delta/T)`` only when the proposal is
    symmetric. Taking the argmax of 32 draws makes the proposal an order
    statistic biased upward, so the walk is offered a worse state far less
    often and the acceptance test rarely runs. Measured on the planted
    landscape: 46.5% of steps offered a worse state at one proposal, 15.0% at
    32, 5.8% at 128.
    """
    tools, _ = make_tools()
    rng = np.random.RandomState(8)
    start = _rand_seq(rng, ELEMENT_LEN)

    offered_worse = {}
    for p in (1, 32):
        hist = _sa(tools, start, proposals=p, iters=250)["history"].iloc[:-1]
        offered_worse[p] = float((hist["delta"] < 0).mean())

    assert offered_worse[32] < 0.5 * offered_worse[1], (
        f"best-of-batch did not bias the proposal upward "
        f"(offered-worse: 1 proposal {offered_worse[1]:.3f}, "
        f"32 proposals {offered_worse[32]:.3f})"
    )


def test_sa_temperature_is_inert_in_the_shipped_batched_configuration():
    """The defining SA parameter has no effect at the shipped default.

    This is the load-bearing probe for the SA arm. Sweeping ``temp_init`` over
    five orders of magnitude changes the outcome substantially when one
    proposal is drawn per step, and barely at all with the shipped 32. An
    implementation that annealed would respond to its own temperature in both
    regimes.

    Measured best log_gap over temp_init in {1e-3, 1e-1, 1, 1e2}:
        proposals=1   ->  1.6053 / 1.5841 / 1.0986 / 0.8650   (spread 0.740)
        proposals=32  ->  1.6856 / 1.7047 / 1.6661 / 1.6661   (spread 0.039)
    """
    tools, _ = make_tools()
    rng = np.random.RandomState(18)
    start = _rand_seq(rng, ELEMENT_LEN)
    temps = (0.001, 100.0)

    spread = {}
    for p in (1, 32):
        bests = [_sa(tools, start, proposals=p, iters=250, temp_init=t)["best_score"]
                 for t in temps]
        spread[p] = max(bests) - min(bests)

    assert spread[1] > 0.2, (
        f"single-proposal SA was insensitive to temperature (spread {spread[1]:.3f}); "
        "the probe cannot distinguish the two regimes"
    )
    assert spread[32] < 0.25 * spread[1], (
        f"temperature was NOT inert at the shipped default "
        f"(spread: 32 proposals {spread[32]:.3f} vs 1 proposal {spread[1]:.3f})"
    )


def test_sa_reports_the_best_ever_sequence_not_the_walk_endpoint():
    """The appended final row must carry the best score the walk ever saw."""
    tools, _ = make_tools()
    rng = np.random.RandomState(9)
    start = _rand_seq(rng, ELEMENT_LEN)
    res = _sa(tools, start, proposals=4, iters=200)

    hist = res["history"]
    assert res["best_score"] == pytest.approx(hist["best_score"].max())
    assert hist.iloc[-1]["specificity"] == pytest.approx(res["best_score"])
    assert score_of(tools, res["best_sequence"]) == pytest.approx(
        res["best_score"], abs=1e-6
    )


# ═══════════════════════════════════════════════════════════════════════════
# FastSeqProp — Linder & Seelig, BMC Bioinformatics 22:510 (2021)
# ═══════════════════════════════════════════════════════════════════════════

def _fsp_step_grad(tools, start, *, use_gumbel, entropy_weight, temp=1.0,
                   logit_normalization=True, seed=0):
    """One hand-rolled FastSeqProp step mirroring optimize_sequence_gradient.

    Returns (grad_total, grad_objective_only, grad_entropy_only) on the logits.
    Mirroring the loop body is what lets a probe separate the objective
    gradient from the entropy gradient, which the shipped loop adds together.
    """
    import torch.nn.functional as F
    from grelu.sequence.format import strings_to_one_hot

    torch.manual_seed(seed)
    oh = strings_to_one_hot(start, add_batch_axis=False).float()
    logits = torch.nn.Parameter(oh.clone() * 5.0)

    def forward(entropy_w):
        if logits.grad is not None:
            logits.grad = None
        if logit_normalization:
            normed = (logits - logits.mean(0, keepdim=True)) / (
                logits.std(0, keepdim=True) + 1e-8)
        else:
            normed = logits
        soft = torch.softmax(normed / temp, dim=0)
        if use_gumbel:
            ste = F.gumbel_softmax(normed, tau=temp, hard=True, dim=0)
        else:
            hard = F.one_hot(soft.argmax(0), 4).T.float()
            ste = hard.detach() + soft - soft.detach()
        full = tools._build_gradient_input(ste.unsqueeze(0), "")
        pred = tools.model.forward(full).squeeze()
        loss = tools._compute_gradient_objective(
            pred, np.array(TARGET_IDX), np.arange(2, N_TASKS),
            "log_gap", ratio_epsilon=RATIO_EPS)
        if entropy_w > 0:
            ent = -(soft * torch.log(soft + 1e-10)).sum()
            loss = loss - entropy_w * ent
        loss.backward()
        return logits.grad.detach().clone()

    g_obj = forward(0.0)
    g_total = forward(entropy_weight)
    return g_total, g_obj, (g_total - g_obj)


def test_fsp_mirror_reproduces_the_real_loop_gradient():
    """Pin ``_fsp_step_grad`` to ``optimize_sequence_gradient``.

    The probes above use a hand-rolled copy of the loop body so they can
    separate the objective gradient from the entropy gradient. A copy can drift
    from the original and then prove nothing. This test captures the gradient
    the REAL optimizer puts on its own logits after one step and requires the
    mirror to match it.
    """
    tools, _ = make_tools()
    rng = np.random.RandomState(30)
    start = _rand_seq(rng, ELEMENT_LEN)

    captured = {}
    real_adam = torch.optim.Adam

    def spy_adam(params, **kw):
        captured["params"] = list(params)
        return real_adam(captured["params"], **kw)

    torch.optim.Adam = spy_adam
    try:
        tools.optimize_sequence_gradient(
            start_sequence=start, target_celltype="mhb", timepoint="16hpf",
            max_iterations=1, eval_every=1, objective_mode="log_gap",
            ratio_epsilon=RATIO_EPS, entropy_weight=0.0,
            temperature=1.0, temperature_anneal=0.995,
            logit_normalization=True, use_gumbel=False, verbose=False,
        )
    finally:
        torch.optim.Adam = real_adam

    real_grad = captured["params"][0].grad.detach().clone()
    _, mirror_grad, _ = _fsp_step_grad(
        tools, start, use_gumbel=False, entropy_weight=0.0, temp=1.0)

    assert torch.allclose(real_grad, mirror_grad, atol=1e-6), (
        "the mirror no longer matches optimize_sequence_gradient; "
        f"max abs diff {float((real_grad - mirror_grad).abs().max()):.3e}"
    )


def _real_loop_grad(tools, start, **kw):
    """The gradient the shipped loop puts on its own logits after one step."""
    captured = {}
    real_adam = torch.optim.Adam

    def spy_adam(params, **kwargs):
        captured["params"] = list(params)
        return real_adam(captured["params"], **kwargs)

    torch.optim.Adam = spy_adam
    try:
        tools.optimize_sequence_gradient(
            start_sequence=start, target_celltype="mhb", timepoint="16hpf",
            max_iterations=1, eval_every=1, objective_mode="log_gap",
            ratio_epsilon=RATIO_EPS, verbose=False, **kw,
        )
    finally:
        torch.optim.Adam = real_adam
    return captured["params"][0].grad.detach().clone()


def test_fastseqprop_ste_passes_gradient_through_the_argmax():
    """The straight-through estimator must deliver a non-zero input gradient.

    A discrete argmax has zero gradient. If the ``hard.detach() + soft -
    soft.detach()`` term at zebrafish_decima_tools.py:2201 were dropped or
    mis-signed, this gradient would be exactly zero and the optimizer could not
    move. Asserted against the real loop, not the mirror.
    """
    tools, _ = make_tools()
    rng = np.random.RandomState(10)
    start = _rand_seq(rng, ELEMENT_LEN)
    grad = _real_loop_grad(tools, start, entropy_weight=0.0, use_gumbel=False)

    assert torch.isfinite(grad).all()
    assert grad.abs().max() > 0, "STE delivered a zero gradient: argmax not bypassed"


def test_fastseqprop_hard_decode_uses_the_grelu_base_order():
    """The decode table must match gReLU, or the scored sequence is not the
    sequence that was optimised. This is the check Ledidi fails."""
    from grelu.sequence.format import BASE_TO_INDEX_HASH
    assert [b for b, _ in sorted(BASE_TO_INDEX_HASH.items(), key=lambda kv: kv[1])
            ][:4] == ["A", "C", "G", "T"]

    # optimize_sequence_gradient decodes with this table at :2234
    tools, _ = make_tools()
    from grelu.sequence.format import strings_to_one_hot
    rng = np.random.RandomState(11)
    seq = _rand_seq(rng, ELEMENT_LEN)
    oh = strings_to_one_hot(seq, add_batch_axis=False).float()
    decoded = "".join(["A", "C", "G", "T"][i] for i in oh.argmax(0).tolist())
    assert decoded == seq


def test_fastseqprop_entropy_regulariser_is_inert_under_logit_normalisation():
    """``entropy_weight`` is dead code at the shipped default, and a live trap off it.

    I expected this term to compete with the objective, because summed over 48
    positions its raw magnitude is comparable. It does not. Logit normalisation
    forces per-position mean 0 and unit standard deviation, and its Jacobian
    annihilates almost the whole entropy gradient. Measured norms:

        logit_normalization=True   |g_obj| 1.12e-02  |g_ent| 3.02e-09  ratio 2.7e-07
        logit_normalization=False  |g_obj| 5.68e-03  |g_ent| 7.77e-03  ratio 1.37

    So the shipped setting makes the regulariser a no-op, and turning
    normalisation off would silently hand the entropy term more pull than the
    objective. Both halves are asserted so the pair cannot drift apart.
    """
    tools, _ = make_tools()
    rng = np.random.RandomState(12)
    start = _rand_seq(rng, ELEMENT_LEN)

    _, g_obj_n, g_ent_n = _fsp_step_grad(
        tools, start, use_gumbel=False, entropy_weight=0.01,
        logit_normalization=True)
    _, g_obj_u, g_ent_u = _fsp_step_grad(
        tools, start, use_gumbel=False, entropy_weight=0.01,
        logit_normalization=False)

    ratio_normed = float(g_ent_n.norm() / g_obj_n.norm())
    ratio_unnormed = float(g_ent_u.norm() / g_obj_u.norm())

    assert ratio_normed < 1e-4, (
        f"entropy term was NOT inert under normalisation (ratio {ratio_normed:.3e})"
    )
    assert ratio_unnormed > 0.5, (
        f"entropy term did not dominate without normalisation "
        f"(ratio {ratio_unnormed:.3e}); the stated mechanism is wrong"
    )


def test_fastseqprop_temperature_annealing_saturates_the_ste_gradient():
    """Annealing the softmax temperature toward zero kills the STE gradient.

    The shipped schedule multiplies temperature by 0.995 for 500 steps, ending
    near 0.08. As temperature falls the softmax saturates and d(soft)/d(logits)
    goes to zero, so late steps carry almost no signal. FastSeqProp's own
    remedy for saturation is logit normalisation, not annealing.
    """
    tools, _ = make_tools()
    rng = np.random.RandomState(13)
    start = _rand_seq(rng, ELEMENT_LEN)

    _, g_hot, _ = _fsp_step_grad(tools, start, use_gumbel=False,
                                 entropy_weight=0.0, temp=1.0)
    end_temp = 1.0 * (0.995 ** 500)
    _, g_cold, _ = _fsp_step_grad(tools, start, use_gumbel=False,
                                  entropy_weight=0.0, temp=end_temp)

    assert end_temp < 0.1
    assert g_cold.norm() < 0.5 * g_hot.norm(), (
        f"gradient did not shrink with temperature "
        f"(hot {g_hot.norm():.3e} -> cold {g_cold.norm():.3e})"
    )


def test_gumbel_single_sample_gradient_is_high_variance():
    """Gumbel draws one sample per step, so its gradient is noisy.

    FastSeqProp averages several samples per step to control this. The shipped
    ``batch_size`` argument is documented as "currently unused, reserved", so
    the variance is never averaged down. STE is deterministic at fixed logits;
    Gumbel is not.
    """
    tools, _ = make_tools()
    rng = np.random.RandomState(14)
    start = _rand_seq(rng, ELEMENT_LEN)

    ste = [_fsp_step_grad(tools, start, use_gumbel=False, entropy_weight=0.0,
                          seed=s)[1] for s in range(4)]
    gum = [_fsp_step_grad(tools, start, use_gumbel=True, entropy_weight=0.0,
                          seed=s)[1] for s in range(8)]

    ste_spread = max(float((a - ste[0]).abs().max()) for a in ste)
    gum_stack = torch.stack(gum)
    gum_spread = float(gum_stack.std(0).mean())

    assert ste_spread == pytest.approx(0.0, abs=1e-12), "STE should be deterministic"
    assert gum_spread > 0, "Gumbel gradient showed no sampling noise at all"


def test_fastseqprop_never_puts_the_oracle_in_train_mode():
    """Every forward pass, gradient and hard-eval alike, must run in eval().

    Before 2026-08-12 the optimizer called ``self.model.train()`` at :2141 and did
    not restore ``eval()`` until :2413, so dropout was active and BatchNorm used
    batch statistics while mutating its running buffers — which
    ``requires_grad = False`` does not prevent. Two measured consequences:

    - absolute activity inflated ~95% (T 0.082716 -> 0.161456 on a control), which
      cancels in log_gap only when T and B move together and did NOT cancel on the
      optimizer's own output (FSP-STE log_gap 0.535 -> 0.861 once re-measured);
    - eval-mode log_gap drifted -0.020359 after 40 train-mode forwards,
      cumulatively, against a 0.01 threshold — so the periodic hard evaluation
      at :2238, which runs inside that window, selected a best score against a
      moving target.
    """
    tools, _ = make_tools()
    rng = np.random.RandomState(15)
    start = _rand_seq(rng, ELEMENT_LEN)

    tools.model.train()                      # start in the wrong mode on purpose
    seen = []
    real_forward = tools.model.forward

    def spy(x):
        seen.append(tools.model.training)
        return real_forward(x)

    tools.model.forward = spy
    tools.optimize_sequence_gradient(
        start_sequence=start, target_celltype="mhb", timepoint="16hpf",
        max_iterations=3, eval_every=1, objective_mode="log_gap",
        ratio_epsilon=RATIO_EPS, verbose=False,
    )
    assert seen, "no forward pass was observed"
    assert not any(seen), (
        f"{sum(seen)}/{len(seen)} forward passes ran in train mode"
    )
    # The caller arrived in train mode, so the contract is to hand it back that
    # way. An earlier version of this test asserted the model ends in eval, which
    # contradicted the restore behaviour rather than testing it.
    assert tools.model.training, "the caller's mode was not restored"


def test_fastseqprop_leaves_an_eval_mode_caller_in_eval_mode():
    """The common case: caller in eval, optimizer runs, caller still in eval."""
    tools, _ = make_tools()
    rng = np.random.RandomState(28)
    start = _rand_seq(rng, ELEMENT_LEN)

    tools.model.eval()
    tools.optimize_sequence_gradient(
        start_sequence=start, target_celltype="mhb", timepoint="16hpf",
        max_iterations=3, eval_every=1, objective_mode="log_gap",
        ratio_epsilon=RATIO_EPS, verbose=False,
    )
    assert not tools.model.training, "the oracle was left in train mode"


def test_fastseqprop_restores_the_callers_mode_on_exception():
    """Mode is state on a shared singleton, so it must be restored even on error.

    ``get_tools_instance`` hands out one instance per process, so leaking a mode
    change contaminates every later prediction in that process.
    """
    tools, _ = make_tools()
    rng = np.random.RandomState(27)
    start = _rand_seq(rng, ELEMENT_LEN)

    tools.model.train()                      # caller's mode, deliberately unusual
    boom = RuntimeError("forced failure inside the loop")

    def explode(x):
        raise boom

    tools.model.forward = explode
    with pytest.raises(RuntimeError):
        tools.optimize_sequence_gradient(
            start_sequence=start, target_celltype="mhb", timepoint="16hpf",
            max_iterations=3, eval_every=1, objective_mode="log_gap",
            ratio_epsilon=RATIO_EPS, verbose=False,
        )
    assert tools.model.training, (
        "the caller's train mode was not restored after an exception"
    )


# ═══════════════════════════════════════════════════════════════════════════
# Naming fidelity: is each implementation entitled to its paper's name?
#
# The performance questions are settled elsewhere in this file. These probes ask
# a different one, for the manuscript's sake: does the code do what the paper
# whose name it carries specifies? Each deviation is pinned here so the report's
# deviation list is machine-checked. If someone later adds a missing feature,
# the corresponding probe goes RED and the report must be updated rather than
# quietly drifting out of date.
# ═══════════════════════════════════════════════════════════════════════════

def _params(fn):
    import inspect
    return set(inspect.signature(fn).parameters)


def test_the_parameter_predicate_answers_both_ways():
    """Guard the guard, so the source-level probes below cannot be vacuous."""
    def sample(a, b=1, *, c=2):
        pass
    assert _params(sample) == {"a", "b", "c"}
    assert "a" in _params(sample)
    assert "zzz" not in _params(sample)


def test_adalead_parent_set_is_the_adaptive_kappa_threshold():
    """Algorithm 1's relative threshold is present and its pool size adapts.

    The paper selects parents as ``{s : f(s) >= (1 - kappa) * max f}``, whose SIZE
    tracks the score distribution — that adaptivity is the "Ada" in AdaLead. The
    implementation writes it sign-safely as ``best - kappa*|best|``, which equals
    ``(1-kappa)*best`` for positive scores and stays well defined for the negative
    log_gap values that occur early.
    """
    tools, _ = make_tools()
    params = _params(tools.optimize_sequence_adalead)
    assert "kappa" in params, "the adaptive threshold is missing"
    assert "top_k" in params, "the legacy fixed-count path should remain reachable"

    rng = np.random.RandomState(26)
    start = _rand_seq(rng, ELEMENT_LEN)

    wide = tools.optimize_sequence_adalead(
        start_sequence=start, target_celltype="mhb", timepoint="16hpf",
        n_population=12, n_generations=6, objective_mode="log_gap",
        ratio_epsilon=RATIO_EPS, verbose=False, seed=5, kappa=0.5,
    )["history"]
    narrow = tools.optimize_sequence_adalead(
        start_sequence=start, target_celltype="mhb", timepoint="16hpf",
        n_population=12, n_generations=6, objective_mode="log_gap",
        ratio_epsilon=RATIO_EPS, verbose=False, seed=5, kappa=0.001,
    )["history"]

    assert "n_parents" in wide.columns
    # a looser threshold admits more parents; a fixed top_k could not respond
    assert wide["n_parents"].mean() > narrow["n_parents"].mean(), (
        f"kappa did not change the parent-pool size "
        f"(kappa=0.5 mean {wide['n_parents'].mean():.2f}, "
        f"kappa=0.001 mean {narrow['n_parents'].mean():.2f})"
    )
    # and the pool is not pinned to one value, i.e. it tracks the distribution
    assert wide["n_parents"].nunique() > 1 or narrow["n_parents"].nunique() > 1


def test_adalead_kappa_threshold_is_sign_safe():
    """``best - kappa*|best|`` must equal ``(1-kappa)*best`` when best > 0, and
    must still admit the best sequence when best < 0.

    log_gap is negative for a poor starting sequence, where a literal
    ``(1-kappa)*max`` would raise the bar above the maximum and empty the pool.
    """
    for best, kappa in ((2.0, 0.05), (0.5, 0.2), (-0.3, 0.05), (-1.7, 0.5)):
        thresh = best - kappa * abs(best)
        assert thresh <= best, f"threshold {thresh} excludes the best score {best}"
        if best > 0:
            assert thresh == pytest.approx((1 - kappa) * best)


def test_adalead_mutates_a_fixed_count_not_a_per_position_rate():
    """Deviation 3. The paper flips each position independently with rate mu.

    Here exactly ``mutations_per_offspring`` distinct positions change, and each
    is forced to a DIFFERENT base. The paper's mutate() can redraw the same base,
    so its realised edit count is Binomial(L, mu) rather than a constant.
    """
    tools, _ = make_tools()
    params = _params(tools.optimize_sequence_adalead)
    assert "mutations_per_offspring" in params
    for rate in ("mutation_rate", "mu", "per_position_rate"):
        assert rate not in params, f"{rate!r} appeared; update the report"

    # Behavioural, on the INITIAL population only. Those are the one generation
    # whose parent is known to be the start sequence, so the realised edit count
    # is directly observable: the paper's Binomial(L, mu) would spread, a fixed
    # count cannot.
    #
    # An earlier version of this probe read every sequence the oracle saw across
    # 4 generations and asserted a constant 3 edits from the start sequence. That
    # was wrong and it failed, correctly: mutations ACCUMULATE, because each
    # generation mutates the previous generation's survivors, so counts ran
    # 3, 6, 7, 9, 10, 11, 12. "Exactly 3" holds against the PARENT, not against
    # the original. Restricting to generation 0 is what makes the parent known.
    n_pop = 6
    a = "A" * ELEMENT_LEN
    tools.model.seen.clear()
    tools.optimize_sequence_adalead(
        start_sequence=a, target_celltype="mhb", timepoint="16hpf",
        n_population=n_pop, n_generations=1, mutations_per_offspring=3,
        recombination_rate=0.0, top_k=2, objective_mode="log_gap",
        ratio_epsilon=RATIO_EPS, verbose=False, seed=3,
    )
    initial = tools.model.seen[:n_pop]          # [start] + n_pop-1 mutants of it
    counts = sorted({ELEMENT_LEN - s.count("A") for s in initial})
    assert counts == [0, 3], (
        f"expected the start sequence plus mutants at exactly 3 edits, saw {counts}"
    )


def test_sa_applies_metropolis_to_the_batch_maximum():
    """The deviation that decides whether "simulated annealing" is honest.

    Textbook SA draws ONE proposal from a symmetric distribution and accepts with
    ``min(1, exp(delta/T))``. This implementation draws
    ``proposals_per_step`` and applies the test to the argmax. Pinned two ways:
    the recorded ``batch_best_score`` must equal the best of the batch, and an
    accepted step must adopt exactly that candidate.
    """
    tools, _ = make_tools()
    rng = np.random.RandomState(21)
    start = _rand_seq(rng, ELEMENT_LEN)

    n_prop, n_iter = 8, 40
    tools.model.seen.clear()
    hist = _sa(tools, start, proposals=n_prop, iters=n_iter)["history"].iloc[:-1]

    assert "batch_best_score" in hist.columns
    assert set(hist["n_proposals"].unique()) == {n_prop}

    # The load-bearing check: recompute each step's batch from the sequences the
    # oracle actually saw and require the recorded batch_best_score to be their
    # MAXIMUM. Asserting only that an accepted step adopts the candidate it
    # scored would hold however the candidate was picked, so it would not
    # distinguish argmax from a uniform draw.
    seen = tools.model.seen[1:]                       # [0] is the initial score
    assert len(seen) == n_prop * n_iter
    for step in range(n_iter):
        batch = seen[step * n_prop:(step + 1) * n_prop]
        best = max(score_of(tools, s) for s in batch)
        assert hist.iloc[step]["batch_best_score"] == pytest.approx(best, abs=1e-9), (
            f"step {step}: recorded batch_best_score "
            f"{hist.iloc[step]['batch_best_score']:.6f} is not the batch maximum "
            f"{best:.6f} -- Metropolis is not being applied to the argmax"
        )

    accepted = hist[hist["accepted"]]
    assert len(accepted) > 0
    assert np.allclose(accepted["specificity"], accepted["batch_best_score"])


def test_sa_spends_proposals_per_step_oracle_calls_each_step():
    """SA's budget is max_iterations x proposals_per_step, measured."""
    tools, _ = make_tools()
    rng = np.random.RandomState(22)
    start = _rand_seq(rng, ELEMENT_LEN)

    tools.model.calls = 0
    _sa(tools, start, proposals=8, iters=20)
    # 1 initial single-sequence score, then 8 per step
    assert tools.model.calls == 1 + 8 * 20, (
        f"expected {1 + 8 * 20} oracle calls, measured {tools.model.calls}"
    )


def test_gumbel_draws_one_sample_per_step_regardless_of_batch_size():
    """FastSeqProp averages several samples per step; this draws one.

    Linder & Seelig reduce the variance of the straight-through estimator by
    sampling k sequences per update and averaging. ``batch_size`` is documented
    "currently unused, reserved", so the variance measured in
    ``test_gumbel_single_sample_gradient_is_high_variance`` is never averaged
    down. Pinned behaviourally: raising ``batch_size`` changes nothing.
    """
    tools, _ = make_tools()
    rng = np.random.RandomState(23)
    start = _rand_seq(rng, ELEMENT_LEN)
    assert "batch_size" in _params(tools.optimize_sequence_gradient)

    calls = {}
    for bs in (1, 8):
        tools.model.calls = 0
        tools.optimize_sequence_gradient(
            start_sequence=start, target_celltype="mhb", timepoint="16hpf",
            max_iterations=4, eval_every=2, objective_mode="log_gap",
            ratio_epsilon=RATIO_EPS, use_gumbel=True, batch_size=bs,
            entropy_weight=0.0, verbose=False,
        )
        calls[bs] = tools.model.calls

    assert calls[1] == calls[8], (
        f"batch_size now changes the work done ({calls}); it may have been "
        "wired up, so the report's deviation list needs updating"
    )


# ═══════════════════════════════════════════════════════════════════════════
# Task indexing: label-based indices are consumed positionally
# ═══════════════════════════════════════════════════════════════════════════

def test_filter_celltypes_indices_are_only_valid_on_a_default_range_index():
    """``filter_celltypes`` returns pandas LABELS that every optimizer then uses
    as POSITIONS into the prediction vector.

    ``_compute_objective`` does ``predictions[target_indices]`` on a numpy
    array, which is positional. ``filter_celltypes`` supplies
    ``task_df[mask].index.values``, which are labels. The two agree only because
    ``task_df`` is built by ``pd.DataFrame(data_params['tasks'])`` and keeps a
    default RangeIndex aligned to model output order. Nothing checks that
    invariant, and if it ever breaks the optimizer silently maximises the wrong
    cell types instead of raising.
    """
    tools, _ = make_tools()
    target, background = tools.filter_celltypes("mhb", "16hpf")

    # the invariant the whole scoring path rests on
    assert list(tools.task_df.index) == list(range(len(tools.task_df)))
    assert list(target.index.values) == [0, 1]

    # break only the index labels, leaving row ORDER untouched
    shifted = tools.task_df.copy()
    shifted.index = shifted.index + 100
    tools.task_df = shifted
    target_shifted, _ = tools.filter_celltypes("mhb", "16hpf")

    assert list(target_shifted.index.values) == [100, 101], (
        "labels did not follow the reindex; premise wrong"
    )
    preds = tools.predict_activity(_rand_seq(np.random.RandomState(20), ELEMENT_LEN), "")
    with pytest.raises(IndexError):
        # the same call the optimizers make -- now out of bounds rather than wrong
        _ = preds[target_shifted.index.values]


# ═══════════════════════════════════════════════════════════════════════════
# Cross-path consistency: the gradient path must score what ISM scores
# ═══════════════════════════════════════════════════════════════════════════

def test_gradient_input_matches_the_discrete_prediction_path_without_scaffold():
    """With no minimal promoter the two placements agree. Baseline for the next test."""
    tools, _ = make_tools()
    from grelu.sequence.format import strings_to_one_hot
    rng = np.random.RandomState(16)
    seq = _rand_seq(rng, ELEMENT_LEN)

    oh = strings_to_one_hot(seq, add_batch_axis=False).float().unsqueeze(0)
    grad_input = tools._build_gradient_input(oh, "")

    from agenticcre.tools.zebrafish_decima_tools import assemble_scaffolded_window
    inserted, mask = assemble_scaffolded_window(
        tools._get_full_sequence(), seq, "", "", TSS_OFFSET, WINDOW)
    disc = torch.cat(
        (strings_to_one_hot(inserted, add_batch_axis=False).float(),
         torch.tensor(mask.reshape(1, -1)).float()), dim=0).unsqueeze(0)

    assert torch.equal(grad_input, disc)


def test_gradient_path_uses_the_minimal_promoter_scaffold():
    """With a scaffold set, the gradient path builds the construct the scorer scores.

    Inverts the test that used to document the defect. ``_build_gradient_input``
    started the element AT ``tss_offset`` and dropped the promoter, while
    ``assemble_scaffolded_window`` ends element+minP AT ``tss_offset``. On the
    real reporter that is a 129 bp offset the optimizer never saw: FastSeqProp
    optimised one construct and its own hard evaluation scored another.
    """
    tools, _ = make_tools()
    from grelu.sequence.format import strings_to_one_hot
    from agenticcre.tools.zebrafish_decima_tools import assemble_scaffolded_window
    rng = np.random.RandomState(17)
    seq = _rand_seq(rng, ELEMENT_LEN)
    minp = _rand_seq(rng, 32)
    cargo = _rand_seq(rng, 64)
    tools.minimal_promoter_seq = minp

    oh = strings_to_one_hot(seq, add_batch_axis=False).float().unsqueeze(0)
    grad_input = tools._build_gradient_input(oh, cargo)

    inserted, mask = assemble_scaffolded_window(
        tools._get_full_sequence(), seq, minp, cargo, TSS_OFFSET, WINDOW)
    disc = torch.cat(
        (strings_to_one_hot(inserted, add_batch_axis=False).float(),
         torch.tensor(mask.reshape(1, -1)).float()), dim=0).unsqueeze(0)

    assert torch.equal(grad_input, disc), (
        "the gradient path no longer builds the construct the scoring path scores"
    )


def test_gradient_path_anchors_the_element_upstream_of_the_promoter():
    """Pin WHERE the element lands, so a silent revert to legacy placement is red.

    The previous test compares against ``assemble_scaffolded_window``. If both
    paths regressed together that comparison would still pass, so the offset is
    asserted here as a number: element+minP ends at the +1.
    """
    tools, _ = make_tools()
    from grelu.sequence.format import strings_to_one_hot
    rng = np.random.RandomState(18)
    seq = _rand_seq(rng, ELEMENT_LEN)
    minp = _rand_seq(rng, 32)
    tools.minimal_promoter_seq = minp

    oh = strings_to_one_hot(seq, add_batch_axis=False).float().unsqueeze(0)
    grad_input = tools._build_gradient_input(oh, "")

    expected_start = TSS_OFFSET - ELEMENT_LEN - len(minp)
    placed = grad_input[0, :4, expected_start:expected_start + ELEMENT_LEN]
    assert torch.equal(placed, oh[0]), "element is not at tss_offset - len(element+minP)"

    # and it is NOT at the legacy offset
    legacy = grad_input[0, :4, TSS_OFFSET:TSS_OFFSET + ELEMENT_LEN]
    assert not torch.equal(legacy, oh[0]), "element still sits at the legacy +1 offset"

    # the mask covers element+minP and stops at the +1 (no cargo here)
    assert float(grad_input[0, 4, expected_start]) == 1.0
    assert float(grad_input[0, 4, expected_start - 1]) == 0.0
    assert float(grad_input[0, 4, TSS_OFFSET - 1]) == 1.0
    assert float(grad_input[0, 4, TSS_OFFSET]) == 0.0


def test_optimized_construct_is_byte_identical_to_the_scored_construct(monkeypatch):
    """The bytes the optimizer sees == the bytes ``predict_activity`` scores.

    Decodes the gradient tensor back to DNA and compares it against the string
    the REAL scoring call assembles, captured from ``predict_activity`` rather
    than rebuilt by the test. This is the property the SI-3 replication needs:
    FastSeqProp's gradient and its hard evaluation must describe one construct.
    """
    import agenticcre.tools.zebrafish_decima_tools as z
    from grelu.sequence.format import strings_to_one_hot

    tools, _ = make_tools()
    rng = np.random.RandomState(19)
    seq = _rand_seq(rng, ELEMENT_LEN)
    minp = _rand_seq(rng, 32)
    cargo = _rand_seq(rng, 64)
    tools.minimal_promoter_seq = minp

    oh = strings_to_one_hot(seq, add_batch_axis=False).float().unsqueeze(0)
    grad_input = tools._build_gradient_input(oh, cargo)

    # Capture what the scoring path actually assembles.
    captured = {}
    real = z.assemble_scaffolded_window

    def spy(full, elem, mp, cargo_seq, off, w):
        inserted, mask = real(full, elem, mp, cargo_seq, off, w)
        captured["inserted"], captured["mask"] = inserted, mask
        return inserted, mask

    monkeypatch.setattr(z, "assemble_scaffolded_window", spy)
    tools.predict_activity(seq, cargo)
    assert captured, "predict_activity did not go through assemble_scaffolded_window"

    decoded = "".join(
        "ACGT"[i] for i in grad_input[0, :4].argmax(dim=0).tolist()
    )
    assert decoded == captured["inserted"], (
        "the optimized construct and the scored construct are different bytes"
    )
    assert np.array_equal(
        grad_input[0, 4].numpy(), captured["mask"].astype(np.float32)
    ), "the optimized mask and the scored mask differ"


def test_legacy_gradient_input_is_unchanged_by_the_scaffold_wiring():
    """An empty minimal promoter must reproduce element-at-TSS exactly.

    ``--scaffold legacy`` reruns must stay comparable to the published numbers,
    so the new promoter-aware branch may not perturb the empty-promoter case.
    """
    tools, _ = make_tools()
    from grelu.sequence.format import strings_to_one_hot
    rng = np.random.RandomState(20)
    seq = _rand_seq(rng, ELEMENT_LEN)
    cargo = _rand_seq(rng, 64)
    tools.minimal_promoter_seq = ""

    oh = strings_to_one_hot(seq, add_batch_axis=False).float().unsqueeze(0)
    grad_input = tools._build_gradient_input(oh, cargo)

    # element at the +1, cargo immediately after, mask over both
    assert torch.equal(grad_input[0, :4, TSS_OFFSET:TSS_OFFSET + ELEMENT_LEN], oh[0])
    cargo_oh = strings_to_one_hot(cargo, add_batch_axis=False).float()
    assert torch.equal(
        grad_input[0, :4, TSS_OFFSET + ELEMENT_LEN:TSS_OFFSET + ELEMENT_LEN + len(cargo)],
        cargo_oh,
    )
    assert float(grad_input[0, 4, TSS_OFFSET - 1]) == 0.0
    assert float(grad_input[0, 4, TSS_OFFSET]) == 1.0
    assert float(grad_input[0, 4].sum()) == float(ELEMENT_LEN + len(cargo))
    assert grad_input.shape == (1, 5, WINDOW)


def test_scaffold_layout_is_read_out_of_assemble_scaffolded_window(monkeypatch):
    """``scaffold_layout`` must DERIVE the placement, not restate it.

    A second copy of the arithmetic is how the two paths drifted apart. If
    ``scaffold_layout`` stops calling ``assemble_scaffolded_window`` this goes red.
    """
    import agenticcre.tools.zebrafish_decima_tools as z

    calls = []
    real = z.assemble_scaffolded_window

    def spy(*a, **kw):
        calls.append(a)
        return real(*a, **kw)

    monkeypatch.setattr(z, "assemble_scaffolded_window", spy)
    start, tail, mask = z.scaffold_layout(48, "C" * 32, "G" * 64, TSS_OFFSET, WINDOW)

    assert calls, "scaffold_layout did not call assemble_scaffolded_window"
    assert start == TSS_OFFSET - 48 - 32
    assert tail == "C" * 32 + "G" * 64
    assert float(mask.sum()) == float(48 + 32 + 64)
