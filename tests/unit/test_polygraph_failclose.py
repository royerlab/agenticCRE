"""Fail-closed guarantees for polygraph_score (fix/polygraph-fail-closed).

polygraph_score historically caught FileNotFoundError from
load_reference_embeddings and silently substituted a random-GC synthetic
reference, reporting the result as a real "naturalness" score. Because the
promised .pkl embedding assets were never committed, that fabrication path
fired on 100% of real calls.

polygraph_score is now a thin adapter over
agenticcre.polygraph.scoring.quick_ood_score, scored against a real reference
CRE catalog (default: zebrafish_cre_catalog). The synthetic (random-GC)
fallback has been removed entirely — there is no more escape hatch.

These tests lock in the fixed behavior:
  * an unknown/missing reference_set -> explicit error, empty scores,
    reference_available=False (no fabricated naturalness), regardless of the
    (now no-op) allow_synthetic flag;
  * the comp-biologist agent still exposes and mandates quick_ood_score (the
    real-reference, fail-closed OOD check) alongside polygraph_score.

Only stdlib + pytest + numpy are required; the kmer embedding path needs no GPU
and no external model.
"""

from agenticcre.sdk.tools import polygraph_tools


SAMPLE_SEQUENCE = "ATCGATCGATCGGGCCTTAA" * 25  # 500 bp, deterministic


def test_missing_reference_fails_closed():
    """An unknown reference_set key (no matching real catalog) must fail closed."""
    result = polygraph_tools.polygraph_score(
        sequences=[SAMPLE_SEQUENCE],
        reference_set="definitely_not_a_real_reference_set",
    )

    assert result["scores"] == []
    assert result["reference_available"] is False
    assert result["simulated_reference"] is False
    assert result.get("error"), "expected a non-empty error message"
    # The failure must NOT smuggle a fabricated naturalness through.
    assert "mean_naturalness" not in result


def test_missing_reference_path_fails_closed(tmp_path):
    """A reference_set that resolves to a nonexistent path must also fail closed."""
    missing = str(tmp_path / "definitely_not_here_reference.tsv")
    result = polygraph_tools.polygraph_score(
        sequences=[SAMPLE_SEQUENCE],
        reference_set=missing,
    )

    assert result["scores"] == []
    assert result["reference_available"] is False
    assert result["simulated_reference"] is False
    assert result.get("error"), "expected a non-empty error message"
    assert "mean_naturalness" not in result


def test_allow_synthetic_is_a_no_op_and_never_fabricates():
    """The removed synthetic path must not resurrect via allow_synthetic=True.

    allow_synthetic/synthetic_seed are retained only for call-signature
    stability; passing allow_synthetic=True on a missing reference must still
    fail closed exactly like the default.
    """
    result = polygraph_tools.polygraph_score(
        sequences=[SAMPLE_SEQUENCE],
        reference_set="definitely_not_a_real_reference_set",
        allow_synthetic=True,
        synthetic_seed=7,
    )

    assert result["scores"] == []
    assert result["reference_available"] is False
    assert result["simulated_reference"] is False
    assert result.get("error")
    assert "mean_naturalness" not in result

    # The private synthetic-reference generator no longer exists at all.
    assert not hasattr(polygraph_tools, "_generate_synthetic_reference")


def test_comp_biologist_allowlist_has_quick_ood_score():
    """The live comp-biologist tool allowlist must expose quick_ood_score."""
    from agenticcre.sdk_agents import COMP_BIOLOGIST_AGENT_TOOLS

    assert any(
        t == "quick_ood_score" or t.endswith("__quick_ood_score")
        for t in COMP_BIOLOGIST_AGENT_TOOLS
    ), f"quick_ood_score missing from allowlist: {COMP_BIOLOGIST_AGENT_TOOLS}"


def test_comp_biologist_step4_uses_quick_ood_score():
    """Comp-biologist Step 4 (naturalness) must mandate quick_ood_score."""
    from agenticcre.sdk_agents import COMP_BIOLOGIST_AGENT_PROMPT

    assert "quick_ood_score" in COMP_BIOLOGIST_AGENT_PROMPT
    # Anchor to the naturalness / OOD section.
    step4_idx = COMP_BIOLOGIST_AGENT_PROMPT.find("Naturalness (OOD detection)")
    assert step4_idx != -1, "Step 4 naturalness header not found"
    step4_region = COMP_BIOLOGIST_AGENT_PROMPT[step4_idx:step4_idx + 800]
    assert "quick_ood_score" in step4_region


def test_step4_runs_both_ood_tools():
    """Step 4 must be re-promoted to run BOTH real-reference OOD checks

    (PR #228 demoted polygraph_score to opt-in-only while it was broken;
    it now scores against the real zebrafish CRE catalog, so Step 4
    should run it alongside quick_ood_score, not treat it as legacy).
    """
    from agenticcre.sdk_agents import COMP_BIOLOGIST_AGENT_PROMPT as P

    i = P.find("Naturalness (OOD detection)")
    assert i != -1
    region = P[i:i + 900]
    assert "quick_ood_score" in region and "polygraph_score" in region
    # Distinguish re-promoted from the PR #228 demoted state (bare token
    # presence passed even under the old "legacy/opt-in-only" wording): the new
    # prose mandates running BOTH and drops the "not your primary" demotion.
    assert "run both" in region.lower()
    assert "must not be your primary" not in region.lower()
