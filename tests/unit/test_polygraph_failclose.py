"""Fail-closed guarantees for polygraph_score (fix/polygraph-fail-closed).

polygraph_score historically caught FileNotFoundError from
load_reference_embeddings and silently substituted a random-GC synthetic
reference, reporting the result as a real "naturalness" score. Because the
promised .pkl embedding assets are not committed, that fabrication path fired
on 100% of real calls.

These tests lock in the fixed behavior:
  * missing reference -> explicit error, empty scores, reference_available=False
    (no fabricated naturalness) when allow_synthetic is False (the default);
  * the allow_synthetic escape hatch is (a) explicitly flagged on the top-level
    result AND on every per-sequence score entry, and (b) reproducible under a
    fixed synthetic_seed;
  * the comp-biologist agent now exposes and mandates quick_ood_score (the
    real-reference, fail-closed OOD check) rather than polygraph_score.

Only stdlib + pytest + numpy are required; the kmer embedding path needs no GPU
and no external model.
"""

import numpy as np
import pytest

from agenticcre.sdk.tools import polygraph_tools


SAMPLE_SEQUENCE = "ATCGATCGATCGGGCCTTAA" * 25  # 500 bp, deterministic


def test_missing_reference_fails_closed(tmp_path):
    """A reference_set that resolves to a nonexistent path must fail closed."""
    missing = str(tmp_path / "definitely_not_here_embeddings.pkl")
    result = polygraph_tools.polygraph_score(
        sequences=[SAMPLE_SEQUENCE],
        reference_set=missing,
    )

    assert result["scores"] == []
    assert result["reference_available"] is False
    assert result["simulated_reference"] is False
    assert result.get("error"), "expected a non-empty error message"
    # The failure must NOT smuggle a fabricated naturalness through.
    assert "mean_naturalness" not in result


def test_allow_synthetic_is_flagged_and_seeded(tmp_path):
    """The opt-in synthetic path must be clearly flagged and reproducible."""
    missing = str(tmp_path / "still_not_here_embeddings.pkl")

    r1 = polygraph_tools.polygraph_score(
        sequences=[SAMPLE_SEQUENCE],
        reference_set=missing,
        allow_synthetic=True,
        synthetic_seed=7,
    )

    # Top-level flag.
    assert r1["simulated_reference"] is True
    assert r1["reference_available"] is False
    assert len(r1["scores"]) == 1
    # Every per-sequence entry is flagged so it cannot be mistaken for a real score.
    for entry in r1["scores"]:
        assert entry.get("simulated_reference") is True

    # Same seed -> identical result (deterministic; global RNG untouched).
    r2 = polygraph_tools.polygraph_score(
        sequences=[SAMPLE_SEQUENCE],
        reference_set=missing,
        allow_synthetic=True,
        synthetic_seed=7,
    )
    assert r1["mean_naturalness"] == pytest.approx(r2["mean_naturalness"])

    # A different seed MAY differ (not required to, but the seed must be wired
    # through to a local RNG). We assert only that it still runs + is flagged.
    r3 = polygraph_tools.polygraph_score(
        sequences=[SAMPLE_SEQUENCE],
        reference_set=missing,
        allow_synthetic=True,
        synthetic_seed=123456,
    )
    assert r3["simulated_reference"] is True
    assert isinstance(r3["mean_naturalness"], float)


def test_generate_synthetic_reference_seed_is_local():
    """_generate_synthetic_reference must use a local seeded RNG (reproducible)."""
    e1, n1 = polygraph_tools._generate_synthetic_reference("kmer", 6, seed=99)
    e2, n2 = polygraph_tools._generate_synthetic_reference("kmer", 6, seed=99)
    assert n1 == n2
    assert np.array_equal(e1, e2)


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
