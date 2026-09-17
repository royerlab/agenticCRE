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
            # Schema v2: curated entries carry NO citation. The tool must
            # say what the classification actually rests on instead.
            assert by_tf[tf]["evidence_basis"] == "uncited_curated_assertion"
            assert by_tf[tf]["evidence_caveat"]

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
        assert c["evidence_basis"] == "no_evidence"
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


class TestClassifyTfsNoFabricatedCitations:
    """Blocker B1(a): ``tf_roles.yaml`` schema v1 carried a ``citations``
    PMID list on all 150 entries — 160 citations over 94 unique PMIDs.
    Resolving all 94 against PubMed found 2 PMIDs with no PubMed record, and
    145 of the 160 citations pointing at a record that never names the
    citing gene. The field was removed, not re-curated. These tests assert
    the removal holds at the file, the loader, and the payload.
    ``comp_bio_tools.ROLE_EVIDENCE_CAVEAT`` carries the derivation and
    ``scripts/maintenance/verify_tf_roles_citations.py`` reproduces it.
    """

    #: Any of these appearing as a key or a value substring in the payload
    #: would mean the tool is presenting a literature claim again.
    CITATION_MARKERS = ("pmid:", "doi:", "doi.org")

    def test_shipped_yaml_has_no_citation_field(self):
        import yaml

        from agenticcre.sdk.tools.comp_bio_tools import DEFAULT_TF_ROLES_PATH

        with open(DEFAULT_TF_ROLES_PATH) as fh:
            entries = yaml.safe_load(fh)

        assert len(entries) == 150, "role annotations must be preserved"
        offenders = [
            (e.get("tf"), k)
            for e in entries
            for k in e
            if "cit" in k.lower() or "pmid" in k.lower() or "doi" in k.lower()
        ]
        assert not offenders, f"citation-shaped fields survive: {offenders}"

    def test_payload_carries_no_citation_field_or_pmid(self):
        import json

        from agenticcre.sdk.tools.comp_bio_tools import classify_tfs

        result = classify_tfs(
            tf_list=["otx2", "tbxta", "gata1a", "FAKE_TF_XYZ123"],
            organism="zebrafish",
        )

        bad_keys = [
            k
            for c in result["classifications"]
            for k in c
            if "cit" in k.lower() or "pmid" in k.lower() or "doi" in k.lower()
        ]
        # `evidence_caveat` is prose explaining the removal, not a citation,
        # so allow that one key by name and reject every other match.
        assert bad_keys == [], f"citation-shaped output keys: {bad_keys}"

        for c in result["classifications"]:
            assert c["evidence_basis"] in {
                "uncited_curated_assertion",
                "pubmed_hit_count_only",
                "no_evidence",
            }

        assert result["metadata"]["citations_available"] is False
        assert result["metadata"]["yaml_version"] == "2"

        # No PMID- or DOI-shaped identifier anywhere in the serialized
        # payload except inside the caveat prose that explains their removal.
        stripped = json.dumps(result)
        for c in result["classifications"]:
            stripped = stripped.replace(json.dumps(c["evidence_caveat"]), '""')
        stripped = stripped.replace(
            json.dumps(result["metadata"]["evidence_caveat"]), '""'
        )
        low = stripped.lower()
        for marker in self.CITATION_MARKERS:
            assert marker not in low, f"{marker!r} leaked into the payload"

    def test_loader_strips_a_reintroduced_citation_field(self, tmp_path):
        """A future edit re-adding `citations:` must not reach a caller."""
        from agenticcre.sdk.tools import comp_bio_tools as cbt

        roles = tmp_path / "tf_roles.yaml"
        roles.write_text(
            "- tf: faketf1\n"
            "  organism: zebrafish\n"
            "  class: celltype-specific\n"
            "  celltypes: [midbrain]\n"
            "  citations: [PMID:7867073]\n"
            "  pmid: 8124353\n"
            "  notes: synthetic fixture\n"
        )
        cbt._load_tf_roles_cached.cache_clear()
        try:
            result = cbt.classify_tfs(
                ["faketf1"], organism="zebrafish", roles_path=roles
            )
        finally:
            cbt._load_tf_roles_cached.cache_clear()

        c = result["classifications"][0]
        # The role annotation still resolves ...
        assert c["class"] == "celltype-specific"
        assert c["celltypes"] == ["midbrain"]
        assert c["source"] == "tf_roles_yaml"
        # ... but neither citation field is served.
        assert "citations" not in c
        assert "pmid" not in c
        assert "7867073" not in str(c)
        assert "8124353" not in str(c)
        # And the caller can see the file was dirty.
        assert result["metadata"]["n_citation_fields_dropped"] == 2
        assert result["metadata"]["citations_available"] is False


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


class TestEvidenceCaveatIsStatedOnce:
    """
    The 728-character ROLE_EVIDENCE_CAVEAT used to repeat on every
    classification and again in metadata: 4368 of the 6448 characters of a
    5-TF payload, measured with json.dumps. Stated once, that payload is
    3803 characters. The disclosure stays; it is emitted once and
    referenced from each item.
    """

    def test_metadata_carries_the_full_caveat(self):
        from agenticcre.sdk.tools import comp_bio_tools as cbt

        result = cbt.classify_tfs(tf_list=["gata1a"], organism="zebrafish")
        assert result["metadata"]["evidence_caveat"] == cbt.ROLE_EVIDENCE_CAVEAT

    def test_full_caveat_appears_exactly_once_in_the_payload(self):
        import json

        from agenticcre.sdk.tools import comp_bio_tools as cbt

        result = cbt.classify_tfs(
            tf_list=["gata1a", "pax2a", "myod1", "sox2", "FAKE_TF_XYZ123"],
            organism="zebrafish",
        )
        payload = json.dumps(result)
        assert payload.count(cbt.ROLE_EVIDENCE_CAVEAT) == 1

    def test_each_classification_still_discloses_and_points_home(self):
        """A consumer reading one classification out of the list must
        still see that it carries no citation, and be able to find the
        full text."""
        from agenticcre.sdk.tools import comp_bio_tools as cbt

        result = cbt.classify_tfs(
            tf_list=["gata1a", "sox2", "FAKE_TF_XYZ123"],
            organism="zebrafish",
        )
        for c in result["classifications"]:
            caveat = c["evidence_caveat"]
            assert caveat == cbt.ROLE_EVIDENCE_CAVEAT_SHORT
            assert "UNCITED CURATED ASSERTION" in caveat
            assert "metadata.evidence_caveat" in caveat
            assert len(caveat) < len(cbt.ROLE_EVIDENCE_CAVEAT)

    def test_one_copy_however_long_the_tf_list(self):
        """Adding a TF must not add another copy of the full disclosure."""
        import json

        from agenticcre.sdk.tools import comp_bio_tools as cbt

        for n in (1, 11, 50):
            result = cbt.classify_tfs(
                tf_list=["gata1a"] * n, organism="zebrafish"
            )
            assert len(result["classifications"]) == n
            assert json.dumps(result).count(cbt.ROLE_EVIDENCE_CAVEAT) == 1
