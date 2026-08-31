"""Probes for the SI-3 specificity figure: derivation, caption claims, and the drawn arms.

Two kinds of check live here and they protect different things.

The derivation probes assert VALUES, against the numbers read out of the run artifacts. If a
value drifts, the derivation changed and one of these goes red.

The caption probes assert TOKENS, and a token is weaker than a claim. A token survives inside
a sentence that retracts it. This bit us before: a probe asserted the string "524 kb" long
after that diagnosis was declared void, and it kept passing against the retraction itself, so
its only remaining effect was to block deleting the retraction. Every token below therefore
carries a comment naming what it protects, so a failure reads as "the prose regressed" rather
than "the prose moved on". When a claim is retracted, DELETE its token here -- do not leave it
to pass against the retraction.
"""
from __future__ import annotations

import importlib.util
import math
from pathlib import Path

import pytest

pytest.importorskip("pandas")
import pandas as pd  # noqa: E402

_ANALYSIS = Path(__file__).resolve().parents[2] / "analysis/mhb-optimizer-benchmark"
_DERIVED = _ANALYSIS / "sequences/si3_rederived.csv"


def _load_panel_module():
    """Import make_si3_specificity without requiring the package to be installed."""
    pytest.importorskip("matplotlib")
    path = _ANALYSIS / "make_si3_specificity.py"
    spec = importlib.util.spec_from_file_location("_si3_specificity", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def derived() -> pd.DataFrame:
    if not _DERIVED.exists():
        pytest.skip(f"{_DERIVED} not generated; run derive_si3_specificity.py")
    return pd.read_csv(_DERIVED)


# --------------------------------------------------------------------------------------
# derivation: values, read from each arm's own run artifact
# --------------------------------------------------------------------------------------

# log_gap / T / B per arm, from the artifact named in each row's source_file column.
_EXPECTED = {
    "SA (1 proposal)":   (1.2316029213869961, 2.028810739517212, 0.5212389826774597),
    "AdaLead 60k":       (1.192563492286565, 2.080904960632324, 0.5617790222167969),
    "ISM":               (0.9893695290027144, 1.2899531, 0.4167999),
    "Ledidi":            (0.9809105833514769, 1.2500032186508179, 0.4062100350856781),
    "FSP-STE":           (0.9768604080339591, 1.1012663841247559, 0.3522663116455078),
    "SA (best-of-32)":   (0.3770839047106953, 0.27017438, 0.15388726),
    "FSP-Gumbel":        (0.06395901135149695, 0.18475909531116486, 0.16711640357971191),
}


@pytest.mark.parametrize("short,expected", _EXPECTED.items())
def test_each_arm_matches_its_run_artifact(derived, short, expected):
    row = derived[derived["short"] == short]
    assert len(row) == 1, f"{short} should appear exactly once"
    row = row.iloc[0]
    log_gap, target, background = expected
    assert row["log_gap"] == pytest.approx(log_gap, abs=1e-12)
    assert row["target_mean"] == pytest.approx(target, abs=1e-6)
    assert row["background_mean"] == pytest.approx(background, abs=1e-6)


def test_both_sa_configurations_are_separate_arms(derived):
    """The two SA configurations are different methods; collapsing them hides the finding."""
    shorts = set(derived["short"])
    assert "SA (1 proposal)" in shorts
    assert "SA (best-of-32)" in shorts
    one = derived[derived["short"] == "SA (1 proposal)"].iloc[0]
    batched = derived[derived["short"] == "SA (best-of-32)"].iloc[0]
    assert one["log_gap"] > batched["log_gap"]
    # The batched arm's number was real; only its name changed.
    assert batched["status"] == "renamed (number unchanged)"
    assert batched["log_gap"] == pytest.approx(batched["prior_log_gap"], abs=1e-15)


def test_only_ism_survived_re_derivation(derived):
    """The tally the figure exists to report."""
    unchanged = derived[derived["status"] == "unchanged"]
    assert list(unchanged["short"]) == ["ISM"]
    assert len(derived[derived["status"] == "corrected"]) == 4
    assert len(derived[derived["status"] == "new arm"]) == 1


def test_ism_ranks_third_at_the_matched_start(derived):
    """Two arms sit above ISM, not three. Both the handoff brief and PR #244's body said
    "fourth"; the re-derived table puts ISM third, and the caption now says third."""
    ordered = derived.sort_values("log_gap", ascending=False).reset_index(drop=True)
    assert ordered.loc[2, "short"] == "ISM"
    ism = ordered.loc[2, "log_gap"]
    assert (ordered["log_gap"] > ism).sum() == 2
    assert list(ordered.loc[:1, "short"]) == ["SA (1 proposal)", "AdaLead 60k"]


def test_gradient_arms_carry_no_oracle_call_budget(derived):
    """A gradient step is not a forward-pass equivalent, so these must stay off the call axis."""
    gradient = derived[derived["budget_kind"] == "gradient_step"]
    assert set(gradient["short"]) == {"Ledidi", "FSP-STE", "FSP-Gumbel"}
    assert gradient["oracle_calls"].isna().all()


def test_adalead_and_ism_are_the_one_iso_budget_pair(derived):
    """Both are discrete and counted in forward passes, within 0.02% of the same budget."""
    ada = derived[derived["short"] == "AdaLead 60k"].iloc[0]
    ism = derived[derived["short"] == "ISM"].iloc[0]
    assert ada["budget_kind"] == ism["budget_kind"] == "forward_pass"
    assert abs(ada["oracle_calls"] - ism["oracle_calls"]) / ism["oracle_calls"] < 2e-4
    assert ada["log_gap"] > ism["log_gap"]


def test_time_to_best_is_recorded_separately_from_total_wall(derived):
    """Quoting a score from one operating point and a clock from the other is the retracted
    '55x slower' confound. ISM is the arm where the two diverge most."""
    ism = derived[derived["short"] == "ISM"].iloc[0]
    assert ism["time_to_best_s"] == pytest.approx(10048.64778661728, abs=1e-6)
    assert ism["wall_total_s"] == pytest.approx(18273.23535680771, abs=1e-6)
    assert ism["time_to_best_s"] < ism["wall_total_s"]


def test_the_two_seed42_numbers_are_distinguishable_in_the_data(derived):
    """The seed-exploration table's random_seed42 scores 1.174; the ISM arm this figure plots
    scores 0.989. Same label, different meaning: a start GENERATED with seed 42 versus the
    fixed start string every arm shares. This probe fails if the two ever coincide, which
    would mean someone reconciled them and the caption's warning became wrong."""
    seeds = pd.read_csv(_ANALYSIS / "sequences/ism_seed_distribution.csv")
    labelled = seeds[seeds["seed"] == "seed=42"]
    assert len(labelled) == 1
    assert labelled.iloc[0]["final_log_gap"] == pytest.approx(1.174019079018341, abs=1e-12)
    plotted = derived[derived["short"] == "ISM"].iloc[0]["log_gap"]
    assert plotted == pytest.approx(0.9893695290027144, abs=1e-12)
    assert labelled.iloc[0]["final_log_gap"] != plotted


def test_ism_start_spread_exceeds_the_gap_between_the_top_two_arms(derived):
    """The resolution argument: the only arm with replicates is coarser than the ordering."""
    seeds = pd.read_csv(_ANALYSIS / "sequences/ism_seed_distribution.csv")
    spread = seeds["final_log_gap"].max() - seeds["final_log_gap"].min()
    ordered = derived.sort_values("log_gap", ascending=False).reset_index(drop=True)
    top_two_gap = ordered.loc[0, "log_gap"] - ordered.loc[1, "log_gap"]
    assert spread == pytest.approx(0.1190086145389464, abs=1e-12)
    assert top_two_gap == pytest.approx(0.03903942910043079, abs=1e-12)
    assert spread > top_two_gap
    # The matched start is below every one of the 8, so ISM's rank is a property of that start.
    ism_matched = derived[derived["short"] == "ISM"].iloc[0]["log_gap"]
    assert ism_matched < seeds["final_log_gap"].min()


# --------------------------------------------------------------------------------------
# caption: tokens, each documenting what it protects
# --------------------------------------------------------------------------------------

def test_caption_carries_the_caveats():
    caption = _load_panel_module().CAPTION

    tokens = {
        # Protects: the n=1 disclosure. Without it a reader takes the ordering as a ranking.
        "SIX ARMS ARE n=1": "the n=1 disclosure for the six single-run arms",
        # Protects: the "single seed" hedge on SA-1prop's lead over ISM.
        "on\nthis single seed": "SA-1prop's lead stated as seed-specific, not general",
        # Protects: the re-derivation tally, which is the figure's thesis.
        "ONE NUMBER SURVIVED RE-DERIVATION": "the 1-of-6 tally",
        # Protects: batched SA never being called annealing again.
        "batched greedy hill climbing": "the honest name for proposals_per_step=32",
        # Protects: the two SA arms staying separate.
        "SA APPEARS TWICE": "the refusal to collapse the two SA configurations",
        # Protects: the budget-mismatch clause that must accompany any timing statement.
        "BUDGETS ARE NOT MATCHED ACROSS ARMS": "the budget caveat on every speed statement",
        # Protects: the ban on a bare speed multiple, which produced the retracted "55x".
        "NO BARE SPEED MULTIPLE APPEARS IN THIS FIGURE": "the no-speed-multiple rule",
        # Protects: the iso-budget claim being confined to the one pair that supports it.
        "ONE GENUINE ISO-BUDGET COMPARISON": "AdaLead-vs-ISM as the only iso-budget pair",
        # Protects: the rollout NOT being credited for AdaLead's gain.
        "NOT ATTRIBUTABLE TO THE MECHANISMS": "the inert-mechanism finding",
        # Protects: the telemetry behind that finding, so it cannot be softened to a guess.
        "mean rollout depth 1.025": "the measured rollout depth",
        # Protects: FastSeqProp replicates staying out of the panel.
        "REPLICATE MARKERS ARE DELIBERATELY WITHHELD": "the train-vs-eval withholding",
        # Protects: the reason they are withheld, so nobody restores them as "variance".
        "train() mode": "the train-mode defect that makes those replicates unplottable",
        # Protects: the scaffold warning against mixing with PR #218 reporter numbers.
        "LEGACY SCAFFOLD": "the scaffold disclosure",
        "must NOT be presented beside any PR #218": "the cross-scaffold ban",
        # Protects: the resolution argument that keeps the ordering from reading as a ranking.
        "COARSER THAN THE ORDERING": "the ISM-spread resolution argument",
        # Protects: the random_seed42 (1.174) vs benchmark seed42 (0.989) disambiguation.
        # Without it a reader quotes 1.174 as the benchmark ISM number, or reads the two as
        # one run contradicting itself.
        'BOTH CALLED "SEED 42"': "the two-meanings-of-seed-42 warning",
        "config_ism.json": "the fixed start string's actual source, naming what 0.989 is",
    }
    missing = {tok: why for tok, why in tokens.items() if tok not in caption}
    assert not missing, f"caption lost these protections: {missing}"


def test_caption_prints_no_bare_speed_multiple():
    """Pins the set of multiples the caption is allowed to contain, so adding a new one fails
    here and has to be justified.

    Note the shape of this check. An earlier draft asserted `"55x" not in caption`, which went
    red against the sentence that RETRACTS the 55x claim -- the same failure mode as the old
    "524 kb" probe, arrived at from the other direction. Absence of a token cannot distinguish
    "the claim is gone" from "the retraction is gone". So 55x is allowed exactly once, and its
    retraction wording is asserted separately below.
    """
    import re
    caption = _load_panel_module().CAPTION
    multiples = set(re.findall(r"\b\d+(?:\.\d+)?x\b", caption))
    allowed = {
        "2.07x",  # one method, one nominal budget, two implementations -- panel (e)
        "1.11x",  # identical array work, GPU node families -- job 35174049
        "10x",    # the legacy-vs-real-reporter scaffold difference in absolute T
        "3.05x",  # ISM's start spread against the top-two gap (0.119009 / 0.039039)
        "55x",    # appears ONLY as a named retraction; the next assert enforces that
    }
    assert multiples <= allowed, f"unvetted speed multiple in caption: {multiples - allowed}"
    # Protects: 55x staying a retraction and never becoming a live claim again. If the
    # retraction is deleted, the count goes to 0 and this fails; if 55x is quoted anywhere
    # else as a real figure, the count goes above 1 and this fails.
    assert caption.count("55x") == 1
    assert 'The retracted "55x slower" claim' in caption


def test_panel_a_draws_points_not_bars():
    """A bar implies a summary over a distribution. Six of seven arms are a single run."""
    module = _load_panel_module()
    source = (_ANALYSIS / "make_si3_specificity.py").read_text()
    assert ".bar(" not in source and ".barh(" not in source
    assert module._MARKER["forward_pass"] == "o"
    assert module._FILL["gradient_step"] is False


def test_figure_renders_and_saves_both_formats(tmp_path):
    module = _load_panel_module()
    if not module.HAVE_FIGURE_HELPERS:
        # Only this test draws. The caption and constant probes above stay live without
        # the plugin, which is the point of the deferred import in the generator.
        pytest.skip("figure-style plugin (figure_helpers) not installed; rendering needs it")
    if not _DERIVED.exists():
        pytest.skip("derived CSV not generated")
    import sys
    out = tmp_path / "si3_specificity.png"
    argv = sys.argv
    sys.argv = ["make_si3_specificity.py", "--out", str(out)]
    try:
        module.main()
    finally:
        sys.argv = argv
    assert out.exists()
    assert out.with_suffix(".pdf").exists()
    assert out.with_name(out.stem + "_caption.txt").exists()


def test_derived_rows_name_their_source_file(derived):
    """Provenance travels with the number, so a reader can re-read the artifact."""
    assert derived["source_file"].notna().all()
    for _, row in derived.iterrows():
        assert row["source_file"].endswith((".json", ".csv"))
        assert not math.isnan(row["log_gap"])


def test_committed_caption_matches_the_generator() -> None:
    """The committed caption must equal ``--print-caption`` byte for byte.

    READ THIS BEFORE DELETING. ``.gitignore`` originally excluded
    ``figures/*_caption.txt`` for a stated reason: the generator is the caption's
    single source, so a committed copy could drift from the figure it describes.
    That reason is sound. This test is what makes committing the caption safe --
    it converts the drift risk into a failing test, so the caption can be quoted
    from the repo without opening a shell.

    A failure means the generator's caption text changed and the committed copy
    was not refreshed. Fix it by re-running::

        python analysis/mhb-optimizer-benchmark/make_si3_specificity.py

    and committing the result. Do NOT relax this to a substring or token check --
    a token assertion over prose cannot tell "the claim changed" from "the claim
    was removed", which is the trap that let ``"524 kb"`` keep passing against a
    sentence retracting it.
    """
    import subprocess
    import sys

    script = _ANALYSIS / "make_si3_specificity.py"
    committed = _ANALYSIS / "figures" / "si3_specificity_caption.txt"
    assert committed.is_file(), f"committed caption missing: {committed}"

    generated = subprocess.run(
        [sys.executable, str(script), "--print-caption"],
        capture_output=True,
        text=True,
        check=True,
        cwd=str(_ANALYSIS.parents[1]),
    ).stdout

    assert generated == committed.read_text(), (
        "the committed caption no longer matches the generator; re-run "
        "make_si3_specificity.py and commit the refreshed caption"
    )


def test_provenance_paths_are_never_machine_absolute() -> None:
    """``source_file`` must be repo-relative, or ``../<worktree>/...`` at worst.

    An absolute ``/hpc/.../github_repos/agenticCRE-<x>/...`` string pins this CSV to
    one machine and to sibling worktrees that get pruned. Two rows once cited
    ``agenticCRE-figsi3``, a scratch worktree that no longer holds the data, so the
    recorded provenance was already dead. ``_rel()`` in the derivation script keeps
    the form portable.

    A failure means a new arm was added with ``str(path)`` instead of ``_rel(path)``.
    """
    frame = pd.read_csv(_DERIVED)
    absolute = [s for s in frame["source_file"] if str(s).startswith("/")]
    assert not absolute, (
        "source_file must not be machine-absolute; use _rel() in "
        f"derive_si3_specificity.py. Offending rows: {absolute}"
    )
