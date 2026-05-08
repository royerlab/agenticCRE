"""
Unit tests for ``classify_tfs`` (PR-E.2, D-7).

Covers:

1. Deterministic for known TFs (gata1a, pax2a, myod1) — assert the YAML's
   curated class + celltype list are returned.
2. Cell-type matching: matched_celltype is True when ``celltype`` matches
   one of the entry's celltypes; False otherwise.
3. Unknown TFs: return class='unknown' with source='unknown' when no
   curated entry exists and no webfetch hook is provided.
4. PubMed fallback: when a webfetch mock returns ≥ threshold hits, the
   TF is classified as celltype-specific with source='pubmed_webfetch'.
5. YAML caching: many calls only load the YAML once.
"""

from __future__ import annotations

from typing import Any, Dict
from unittest.mock import MagicMock

import pytest


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestClassifyTfsDeterministicKnownTfs:
    """Known TFs in the curated YAML produce stable, expected output."""

    def test_zebrafish_known_tfs(self):
        from agenticcre.sdk.tools.comp_bio_tools import classify_tfs

        result = classify_tfs(
            tf_list=["gata1a", "pax2a", "myod1"],
            organism="zebrafish",
        )

        assert len(result["classifications"]) == 3
        by_tf = {c["tf"]: c for c in result["classifications"]}

        for tf in ("gata1a", "pax2a", "myod1"):
            assert by_tf[tf]["class"] == "celltype-specific"
            assert by_tf[tf]["source"] == "tf_roles_yaml"
            assert by_tf[tf]["organism"] == "zebrafish"
            assert len(by_tf[tf]["celltypes"]) >= 1
            # Curated entries always cite a PMID.
            assert any(
                c.startswith("PMID:") for c in by_tf[tf]["citations"]
            ), f"{tf} curated entry should cite ≥1 PMID"

    def test_metadata_counts_match(self):
        from agenticcre.sdk.tools.comp_bio_tools import classify_tfs

        result = classify_tfs(
            tf_list=["gata1a", "pax2a", "myod1"],
            organism="zebrafish",
        )
        meta = result["metadata"]
        assert meta["n_in_yaml"] == 3
        assert meta["n_pubmed_fallback"] == 0
        assert meta["n_unknown"] == 0
        assert meta["organism"] == "zebrafish"
        assert meta["yaml_version"]  # present + truthy

    def test_case_insensitive_lookup(self):
        from agenticcre.sdk.tools.comp_bio_tools import classify_tfs

        result = classify_tfs(
            tf_list=["GATA1A", "Pax2a", "MyOd1"],
            organism="zebrafish",
        )
        for c in result["classifications"]:
            assert c["class"] == "celltype-specific"
            assert c["source"] == "tf_roles_yaml"


class TestClassifyTfsCellTypeMatching:
    """matched_celltype reflects whether the celltype arg is in the entry's
    celltypes list."""

    def test_match_when_celltype_in_entry(self):
        from agenticcre.sdk.tools.comp_bio_tools import classify_tfs

        result = classify_tfs(
            tf_list=["gata1a"],
            organism="zebrafish",
            celltype="erythroid",
        )
        c = result["classifications"][0]
        assert c["matched_celltype"] is True

    def test_no_match_when_celltype_unrelated(self):
        from agenticcre.sdk.tools.comp_bio_tools import classify_tfs

        result = classify_tfs(
            tf_list=["gata1a"],
            organism="zebrafish",
            celltype="adaxial cell",
        )
        c = result["classifications"][0]
        assert c["matched_celltype"] is False

    def test_no_match_when_celltype_omitted(self):
        from agenticcre.sdk.tools.comp_bio_tools import classify_tfs

        result = classify_tfs(
            tf_list=["gata1a"],
            organism="zebrafish",
        )
        c = result["classifications"][0]
        assert c["matched_celltype"] is False


class TestClassifyTfsUnknown:
    """Missing TFs return class='unknown' / source='unknown' when no
    webfetch hook is available — never fabricate a classification."""

    def test_unknown_tf_no_webfetch(self):
        from agenticcre.sdk.tools.comp_bio_tools import classify_tfs

        result = classify_tfs(
            tf_list=["FAKE_TF_XYZ123"],
            organism="zebrafish",
        )
        c = result["classifications"][0]
        assert c["class"] == "unknown"
        assert c["source"] == "unknown"
        assert c["matched_celltype"] is False
        assert c["celltypes"] == []
        assert c["citations"] == []
        assert "no entry" in c["notes"].lower()
        assert result["metadata"]["n_unknown"] == 1
        assert result["metadata"]["n_pubmed_fallback"] == 0

    def test_unknown_tf_with_failing_webfetch(self):
        """A webfetch that raises is treated as 'no PubMed evidence' →
        class='unknown'. We must NOT crash."""
        from agenticcre.sdk.tools.comp_bio_tools import classify_tfs

        def failing_webfetch(url: str) -> Dict[str, Any]:
            raise RuntimeError("simulated network failure")

        result = classify_tfs(
            tf_list=["FAKE_TF_XYZ123"],
            organism="zebrafish",
            webfetch=failing_webfetch,
        )
        c = result["classifications"][0]
        assert c["class"] == "unknown"
        assert c["source"] == "unknown"


class TestClassifyTfsPubMedFallback:
    """When a TF is missing from the YAML but PubMed returns enough hits,
    the fallback classifies it as celltype-specific."""

    def test_pubmed_hits_above_threshold(self):
        from agenticcre.sdk.tools.comp_bio_tools import classify_tfs

        def webfetch(url: str) -> Dict[str, Any]:
            # ESearch returns esearchresult.count as a string.
            return {"esearchresult": {"count": "42"}}

        result = classify_tfs(
            tf_list=["NOVELTF_NOT_IN_YAML"],
            organism="zebrafish",
            celltype="erythroid",
            webfetch=webfetch,
        )
        c = result["classifications"][0]
        assert c["class"] == "celltype-specific"
        assert c["source"] == "pubmed_webfetch"
        assert c["matched_celltype"] is True
        assert "erythroid" in c["celltypes"]
        assert result["metadata"]["n_pubmed_fallback"] == 1
        assert result["metadata"]["n_unknown"] == 0

    def test_pubmed_hits_below_threshold(self):
        from agenticcre.sdk.tools.comp_bio_tools import classify_tfs

        def webfetch(url: str) -> Dict[str, Any]:
            return {"esearchresult": {"count": "2"}}  # below threshold

        result = classify_tfs(
            tf_list=["NOVELTF_NOT_IN_YAML"],
            organism="zebrafish",
            celltype="erythroid",
            webfetch=webfetch,
        )
        c = result["classifications"][0]
        assert c["class"] == "unknown"
        assert c["source"] == "unknown"

    def test_pubmed_dedup_across_repeats(self):
        """Repeated TFs in tf_list should hit the PubMed cache once."""
        from agenticcre.sdk.tools.comp_bio_tools import classify_tfs

        webfetch = MagicMock(
            return_value={"esearchresult": {"count": "10"}}
        )
        result = classify_tfs(
            tf_list=["NOVELTF"] * 5,
            organism="human",
            celltype="K562",
            webfetch=webfetch,
        )
        assert webfetch.call_count == 1, (
            f"Expected webfetch to be called once via the cache; "
            f"got {webfetch.call_count}"
        )
        # All 5 entries reflect the same PubMed result.
        assert all(
            c["source"] == "pubmed_webfetch"
            for c in result["classifications"]
        )
        assert result["metadata"]["n_pubmed_fallback"] == 5


class TestClassifyTfsYamlCaching:
    """The YAML loader is cached so repeated calls do not re-read the
    file."""

    def test_yaml_loaded_once_across_many_calls(self, monkeypatch):
        from agenticcre.sdk.tools import comp_bio_tools as cbt

        # Bust the cache so we count the next loads cleanly.
        cbt._load_tf_roles_cached.cache_clear()

        load_calls = {"n": 0}
        original_safe_load = None
        try:
            import yaml as _yaml
            original_safe_load = _yaml.safe_load

            def counting_safe_load(stream):
                load_calls["n"] += 1
                return original_safe_load(stream)

            monkeypatch.setattr(_yaml, "safe_load", counting_safe_load)

            for _ in range(100):
                cbt.classify_tfs(["gata1a"], organism="zebrafish")
        finally:
            cbt._load_tf_roles_cached.cache_clear()

        assert load_calls["n"] == 1, (
            f"Expected yaml.safe_load to be called once across 100 "
            f"classify_tfs calls; got {load_calls['n']}"
        )
