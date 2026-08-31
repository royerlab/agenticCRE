"""
Regression tests for defect D04: ``jaspar_scan`` silently degraded to a
3-motif muscle demo scanner and ``fimo_scan`` relabelled its output as
JASPAR2024.

Root cause: ``jaspar_tools.py`` imported ``get_motif_database`` from
``grelu.interpret.motifs``. gReLU >= 1.1 removed that name, so the import
raised ImportError and every call landed in ``_scan_with_fallback`` --
three hardcoded consensus regexes (MyoD "CANNTG", Mef2, SRF) with
``score = len(match)`` and ``pvalue = 0.0001`` as a literal.

The gReLU branch was dead twice over independently of the import: it passed
``sequences=`` / ``pval_threshold=`` against a real signature of
``(seqs, motifs, names, seq_ids, pthresh, rc, ...)``, and it iterated a
``pandas.DataFrame`` expecting dicts. An import fix alone would not have
worked.

Making the real 879-PWM set reachable also makes three downstream traps
reachable, and this file covers those too:

* ``motif_validate_tools`` credited any PWM name that shared a substring
  with a curated marker. The notochord marker list contains the two-letter
  gene symbol ``ta``, so ``STAT3`` and ``GATA1`` came back as known
  notochord markers with relevance_score 1.0.
* ``motif_window_tools`` discarded ``jaspar_scan``'s error and returned an
  all-zero window profile labelled JASPAR2024_CORE_vertebrates.
* Both adapters requested 10 000 hits, sized for a scanner that held three
  motifs. A 1500 bp scan at p=1e-3 returns thousands of hits.

ANTI-VACUITY FLOOR. Every test that asserts anything about hits first
asserts ``"error" not in result`` and ``n_motifs_scanned > 100``. Without
that floor a degraded environment makes this whole file green by returning
nothing.

These tests need no GPU. The real-PWM tests need the gReLU environment and
skip without it; the structural, monkeypatch and marker-matching tests run
anywhere, so the file must be all-green in a CI install that has neither
``grelu`` nor ``pyjaspar``.
"""

from __future__ import annotations

import json

import pytest


#: The armA_L4 olig2 candidate, verbatim from that run's jaspar_scan call
#: (digest tool_call index 116, args.sequence, 200 bp). Pre-patch this
#: sequence produced MyoD / MA0499.2 at position 119 on both strands with
#: score 6 and pvalue 0.0001, inside a run whose written conclusion was
#: "no myogenic grammar in any design".
REAL_SEQ = (
    "GCCGCGGCAGCCCCCAGTAAGTTACTGGCTGACTGAGGATACTTTGCAGCCGGGTGGTCCTTT"
    "GTCAGCAGGGGCTTCGCCTTACAAGGGGCTTTGTATTTGTAATCTGGGTACTCCTTCATGTGC"
    "AGCGCGCGAAGGCGCTTTGCTTCAACAATAAAGGGTCGCTTCTCCGCATCCCTCAACAGCATC"
    "CCCTCGGGGCC"
)

#: A sequence dense in CANNTG. On the unpatched code this is the only thing
#: the engine can see, and every hit comes back labelled MyoD / MA0499.2.
EBOX_SEQ = "CAGCTG" * 5 + "ACGT" * 30

#: 1500 bp, for the payload-size test. Deterministic, no RNG.
LONG_SEQ = (REAL_SEQ + EBOX_SEQ)[:150] * 10

#: Byte budget for one fimo_scan return. The Run3 corpus lost 12 calls to
#: oversized returns against a 1 MB SDK buffer; the pre-cap measurement for
#: 1500 bp at p=1e-3 was 2653 matches and roughly 488 KB.
MAX_PAYLOAD_BYTES = 200_000

#: The only genuine notochord markers in JASPAR2024 CORE vertebrates.
#: Everything else the pre-patch substring test credited was a collision.
GENUINE_NOTOCHORD_TFS = {"FOXA2", "NOTO", "Tbx6", "TBXT"}


def _require_grelu():
    pytest.importorskip("grelu", reason="real-PWM scan needs the gReLU env")
    pytest.importorskip("pyjaspar", reason="JASPAR PWMs come from pyjaspar")


def _assert_real_scan(result):
    """Anti-vacuity floor. Refuse to grade hits from a scan that did not run."""
    assert "error" not in result, result.get("error")
    assert result.get("n_motifs_scanned", 0) > 100, (
        "A real JASPAR CORE vertebrates scan loads hundreds of PWMs; got "
        f"n_motifs_scanned={result.get('n_motifs_scanned')!r}. Every "
        "assertion about hits below would be vacuous."
    )


# ---------------------------------------------------------------------------
# The demo scanner must not exist as a reachable code path
# ---------------------------------------------------------------------------

class TestNoDemoScannerFallback:

    def test_demo_scanner_is_gone(self):
        """``_scan_with_fallback`` and its 3-motif table must be absent.

        FAILS before the patch: the function is defined in jaspar_tools.py
        and jaspar_scan's ``except ImportError`` branch is its only caller.
        """
        from agenticcre.sdk.tools import jaspar_tools

        assert not hasattr(jaspar_tools, "_scan_with_fallback"), (
            "_scan_with_fallback is the muscle demo scanner (MyoD CANNTG / "
            "Mef2 / SRF, score=len(match), pvalue=0.0001 literal). It must "
            "not remain reachable from jaspar_scan."
        )

    def test_no_stale_grelu_symbol(self):
        """The module must not reference the removed gReLU API name.

        FAILS before the patch: ``get_motif_database`` is imported in both
        jaspar_scan and get_jaspar_motif_info, and gReLU >= 1.1 does not
        export it.
        """
        import inspect

        from agenticcre.sdk.tools import jaspar_tools

        source = inspect.getsource(jaspar_tools)
        code_lines = [
            line for line in source.splitlines()
            if "get_motif_database" in line and not line.lstrip().startswith("#")
        ]
        assert not code_lines, (
            "gReLU >= 1.1 removed get_motif_database; importing it raises "
            f"ImportError and degrades the scan. Offending lines: {code_lines}"
        )

    def test_grelu_no_longer_exports_get_motif_database(self):
        """Environment pin, NOT evidence for the fix.

        This test passes on the unpatched tree and on the patched tree. It
        exists only so that a future gReLU upgrade restoring the removed
        name cannot quietly re-validate the old import. Do not count it
        when tallying red-before / green-after evidence for D04.
        """
        _require_grelu()
        import grelu.interpret.motifs as motifs_mod

        assert hasattr(motifs_mod, "scan_sequences")
        assert not hasattr(motifs_mod, "get_motif_database"), (
            "gReLU re-exports get_motif_database; revisit the loader in "
            "jaspar_tools._load_jaspar_pwms."
        )


# ---------------------------------------------------------------------------
# A successful scan must come from a real PWM database
# ---------------------------------------------------------------------------

class TestJasparScanUsesRealPwms:

    def test_reports_pwm_count_not_hit_count(self):
        """``n_motifs_scanned`` must be the size of the PWM set.

        FAILS before the patch: the key does not exist at all.
        """
        _require_grelu()
        from agenticcre.sdk.tools.jaspar_tools import jaspar_scan

        result = jaspar_scan(REAL_SEQ, pval_threshold=1e-4, top_n=10_000)
        _assert_real_scan(result)

    def test_database_label_is_never_a_fallback(self):
        """FAILS before the patch: database == 'fallback_basic'."""
        _require_grelu()
        from agenticcre.sdk.tools.jaspar_tools import (
            JASPAR_RELEASE_BY_DATABASE,
            jaspar_scan,
        )

        result = jaspar_scan(REAL_SEQ, pval_threshold=1e-4)
        _assert_real_scan(result)
        assert result["database"] in JASPAR_RELEASE_BY_DATABASE, (
            f"database={result['database']!r} is not a JASPAR PWM database."
        )
        assert "note" not in result, (
            "A successful real-PWM scan must not carry a degraded-mode note; "
            f"got {result.get('note')!r}."
        )

    def test_pvalue_is_computed_not_a_literal(self):
        """FAILS before the patch: every pvalue is exactly 0.0001."""
        _require_grelu()
        from agenticcre.sdk.tools.jaspar_tools import jaspar_scan

        result = jaspar_scan(REAL_SEQ, pval_threshold=1e-3, top_n=10_000)
        _assert_real_scan(result)
        pvalues = {m["pvalue"] for m in result["motifs"]}
        assert len(pvalues) > 1, (
            "All hits share one p-value, which is the hardcoded 0.0001 "
            f"placeholder: {pvalues}."
        )
        assert pvalues != {0.0001}

    def test_score_is_not_the_match_length(self):
        """FAILS before the patch: score == len(matched_seq), an integer."""
        _require_grelu()
        from agenticcre.sdk.tools.jaspar_tools import jaspar_scan

        result = jaspar_scan(REAL_SEQ, pval_threshold=1e-3, top_n=10_000)
        _assert_real_scan(result)
        assert result["motifs"], "expected hits on this 200 bp sequence"
        length_scores = [
            m for m in result["motifs"]
            if m["score"] == float(len(m["matched_seq"]))
        ]
        assert len(length_scores) < len(result["motifs"]), (
            "Every score equals its match length, which is the fallback's "
            "score = len(match.group()) and not a PWM log-odds."
        )

    def test_pval_threshold_is_live(self):
        """FAILS before the patch: a 1e-5 -> 1e-3 sweep is byte-identical
        because the literal 0.0001 passes every threshold >= 1e-4."""
        _require_grelu()
        from agenticcre.sdk.tools.jaspar_tools import jaspar_scan

        strict = jaspar_scan(EBOX_SEQ, pval_threshold=1e-5, top_n=10_000)
        loose = jaspar_scan(EBOX_SEQ, pval_threshold=1e-3, top_n=10_000)
        for r in (strict, loose):
            _assert_real_scan(r)
        assert loose["n_hits_total"] > strict["n_hits_total"], (
            "Relaxing the p-value threshold changed nothing "
            f"({strict['n_hits_total']} vs {loose['n_hits_total']} hits); "
            "the threshold is inert."
        )

    def test_can_name_a_tf_outside_the_demo_table(self):
        """The demo table holds only MyoD, Mef2 and SRF, so no other TF was
        ever nameable and no negative claim about one was attainable.

        FAILS before the patch: the only TF this path can return is MyoD.
        """
        _require_grelu()
        from agenticcre.sdk.tools.jaspar_tools import jaspar_scan

        result = jaspar_scan(REAL_SEQ, pval_threshold=1e-3, top_n=10_000)
        _assert_real_scan(result)
        demo_only = {"MyoD", "Mef2", "SRF"}
        named = set(result["tf_summary"])
        assert named - demo_only, (
            f"Every TF named is from the 3-motif demo table: {named}."
        )

    def test_success_return_carries_the_coverage_caveat(self):
        """Amendment 5. ``jaspar_scan`` has no organism parameter and
        hardwires tax_group='vertebrates', so a zebrafish sequence now comes
        back with confident human gene symbols. The negative-evidence caveat
        must travel with the answer.

        FAILS before the patch: no caveat key on the return.
        """
        _require_grelu()
        from agenticcre.sdk.tools.jaspar_tools import jaspar_scan

        result = jaspar_scan(REAL_SEQ, pval_threshold=1e-3, top_n=100)
        _assert_real_scan(result)
        caveat = result.get("coverage_caveat", "")
        assert "does NOT mean" in caveat, (
            f"coverage_caveat missing or unrecognised: {caveat!r}"
        )

    def test_unloadable_database_names_the_optional_extra(self):
        """Amendment 6. ``grelu`` and ``pyjaspar`` are declared as the
        ``[motifs]`` extra, not as core dependencies, so a plain
        ``pip install -e .'[dev]'`` cannot scan. The error must say what to
        install instead of leaving the caller to guess.

        FAILS before the patch: no loader exists to break, and jaspar_scan
        returns demo hits rather than an error.
        """
        from agenticcre.sdk.tools import jaspar_tools

        def _boom(database):
            raise ModuleNotFoundError("No module named 'pyjaspar'")

        jaspar_tools._load_jaspar_pwms.cache_clear()
        original = jaspar_tools._load_jaspar_pwms
        jaspar_tools._load_jaspar_pwms = _boom
        try:
            result = jaspar_tools.jaspar_scan(REAL_SEQ)
        finally:
            jaspar_tools._load_jaspar_pwms = original

        assert "error" in result, result
        assert "motifs" in result["error"], (
            "The error must name the pip extra that installs the PWM "
            f"backend; got {result['error']!r}."
        )
        assert "UNAVAILABLE" in result["error"], (
            "The error must tell the caller that motif evidence is "
            f"unavailable, not absent; got {result['error']!r}."
        )


# ---------------------------------------------------------------------------
# fimo_scan must not attribute hits to a database that did not run
# ---------------------------------------------------------------------------

class TestFimoScanNeverRelabels:

    def test_degraded_engine_is_not_relabelled_jaspar(self, monkeypatch):
        """A non-JASPAR engine result must produce an error, not JASPAR
        accessions.

        FAILS before the patch: ``_scan_via_jaspar`` ignores
        ``raw["database"]`` and ``raw["note"]``, hardcodes
        ``motif_db="jaspar_2024"`` and prefixes each hit "JASPAR2024.".
        """
        from agenticcre.sdk.tools import jaspar_tools
        from agenticcre.sdk.tools.comp_bio_tools import fimo_scan

        def _degraded(**kwargs):
            return {
                "motifs": [
                    {
                        "tf_name": "MyoD",
                        "tf_family": "bHLH",
                        "motif_id": "MA0499.2",
                        "score": 6,
                        "pvalue": 0.0001,
                        "strand": "+",
                        "start": 0,
                        "end": 6,
                        "matched_seq": "CAGCTG",
                    }
                ],
                "n_motifs": 1,
                "unique_tfs": 1,
                "tf_summary": {"MyoD": 1},
                "sequence_length": len(kwargs["sequence"]),
                "pval_threshold": kwargs["pval_threshold"],
                "database": "fallback_basic",
                "note": "Using simplified fallback scanning.",
            }

        monkeypatch.setattr(jaspar_tools, "jaspar_scan", _degraded)

        result = fimo_scan(EBOX_SEQ, motif_db="jaspar_2024", organism="human")
        metadata = result["metadata"]

        assert result["matches"] == [], (
            "Hits from a non-JASPAR engine were passed through: "
            f"{result['matches']}"
        )
        assert "error" in metadata, (
            "A degraded engine must surface an error, not silent zero-ish "
            f"output. metadata={metadata}"
        )
        assert metadata.get("engine_database") == "fallback_basic", (
            "The database that actually answered must be reported; got "
            f"{metadata.get('engine_database')!r}."
        )

    def test_n_motifs_scanned_is_pwm_count_not_hitting_tfs(self):
        """FAILS before the patch: ``n_motifs_scanned`` was set from
        ``raw["unique_tfs"]`` -- the count of TFs that HIT -- so a scan of
        879 PWMs reported 1."""
        _require_grelu()
        from agenticcre.sdk.tools.comp_bio_tools import fimo_scan

        result = fimo_scan(
            REAL_SEQ, motif_db="jaspar_2024", organism="human", p_threshold=1e-4
        )
        metadata = result["metadata"]
        assert "error" not in metadata, metadata.get("error")
        n_hitting_tfs = len({m["tf_name"] for m in result["matches"]})
        assert metadata["n_motifs_scanned"] > 100, (
            "n_motifs_scanned must count PWMs scanned; got "
            f"{metadata['n_motifs_scanned']}."
        )
        assert metadata["n_motifs_scanned"] > n_hitting_tfs, (
            "n_motifs_scanned equals the number of TFs that hit "
            f"({n_hitting_tfs}), which is the defect."
        )

    def test_engine_database_is_reported(self):
        _require_grelu()
        from agenticcre.sdk.tools.comp_bio_tools import fimo_scan

        result = fimo_scan(
            REAL_SEQ, motif_db="jaspar_2024", organism="human", p_threshold=1e-4
        )
        assert (
            result["metadata"]["engine_database"]
            == "JASPAR2024_CORE_vertebrates"
        )

    def test_payload_is_capped_and_declares_truncation(self):
        """Amendment 3. Both adapters asked for 10 000 hits, sized for a
        3-motif scanner. 1500 bp at p=1e-3 measured 2653 hits and roughly
        488 KB of JSON through this schema.

        FAILS before the patch: n_hits_total is absent, so a consumer
        cannot tell that truncation happened.
        """
        _require_grelu()
        from agenticcre.sdk.tools.comp_bio_tools import fimo_scan

        assert len(LONG_SEQ) == 1500
        result = fimo_scan(
            LONG_SEQ, motif_db="jaspar_2024", organism="human", p_threshold=1e-3
        )
        metadata = result["metadata"]
        assert "error" not in metadata, metadata.get("error")
        assert metadata["n_motifs_scanned"] > 100, metadata

        size = len(json.dumps(result))
        assert size < MAX_PAYLOAD_BYTES, (
            f"fimo_scan returned {size} bytes for 1500 bp at p=1e-3, over "
            f"the {MAX_PAYLOAD_BYTES}-byte budget."
        )
        assert metadata["n_hits_total"] > metadata["n_matches"], (
            "This sequence exceeds the cap, so the metadata must declare "
            f"truncation: n_hits_total={metadata.get('n_hits_total')} vs "
            f"n_matches={metadata.get('n_matches')}."
        )
        assert metadata["hits_truncated"] is True
        assert len(result["matches"]) == metadata["n_matches"]

    def test_hits_are_sorted_by_pvalue_before_truncation(self):
        """The pre-existing top_n cut sliced an unsorted list, silently
        dropping the strongest hits. With a cap in place, order matters."""
        _require_grelu()
        from agenticcre.sdk.tools.comp_bio_tools import fimo_scan

        result = fimo_scan(
            LONG_SEQ, motif_db="jaspar_2024", organism="human", p_threshold=1e-3
        )
        assert result["metadata"]["n_motifs_scanned"] > 100
        pvals = [m["p_value"] for m in result["matches"]]
        assert pvals == sorted(pvals), "matches are not p-value ordered"


# ---------------------------------------------------------------------------
# Amendment 1: the marker match must not be a substring test
# ---------------------------------------------------------------------------

class TestMarkerMatchIsNotSubstring:

    def test_stat3_is_not_a_notochord_marker(self):
        """FAILS before the patch: the notochord marker list contains the
        two-letter zebrafish gene symbol 'ta', and
        ``normalized_name in m or m in normalized_name`` credits every PWM
        name containing 'ta' -- STAT1/2/3/4/5, GATA1-6, TAL1, DMRTA1/2 --
        with known_marker=True, relevance_score=1.0 and evidence
        'ZFIN, Stemple lab publications'.
        """
        from agenticcre.sdk.tools.motif_validate_tools import validate_motifs

        result = validate_motifs(
            [{"tf_name": "STAT3"}], "notochord", "zebrafish"
        )
        credited = {m["tf_name"] for m in result["validated_motifs"]}
        assert "STAT3" not in credited, (
            "STAT3 was credited as a known notochord marker; it collides on "
            "the substring 'ta'."
        )

    def test_gata1_is_not_a_notochord_marker(self):
        from agenticcre.sdk.tools.motif_validate_tools import validate_motifs

        result = validate_motifs(
            [{"tf_name": "GATA1"}, {"tf_name": "GATA1::TAL1"}],
            "notochord",
            "zebrafish",
        )
        credited = {m["tf_name"] for m in result["validated_motifs"]}
        assert credited == set(), f"fabricated notochord markers: {credited}"

    def test_compare_to_literature_uses_the_same_guard(self):
        """The second copy of the bidirectional substring test lives in
        ``compare_to_literature``. Fixing only ``validate_motifs`` moves the
        bug instead of removing it.

        FAILS before the patch: is_known_marker is True for STAT3.
        """
        from agenticcre.sdk.tools.motif_validate_tools import compare_to_literature

        result = compare_to_literature("STAT3", "notochord", "zebrafish")
        assert result["is_known_marker"] is False, result
        assert result["evidence_source"] == "No direct evidence"

    def test_declared_aliases_still_match(self):
        """Equality alone loses genuine cross-species matches, because
        ``_normalize_tf_name`` only lowercases. The orthologue map is what
        keeps them, and it is the only place partial matching is allowed.

        FAILS before the patch: TF_ALIAS_GROUPS does not exist.
        """
        from agenticcre.sdk.tools import motif_validate_tools as mv

        assert hasattr(mv, "TF_ALIAS_GROUPS"), (
            "the declared orthologue/alias map is missing; without it "
            "equality-only matching drops TBXT <-> tbxta"
        )

        # Human/JASPAR symbol against a zebrafish marker list.
        credited = {
            m["tf_name"]
            for m in mv.validate_motifs(
                [{"tf_name": "TBXT"}], "notochord", "zebrafish"
            )["validated_motifs"]
        }
        assert credited == {"TBXT"}, (
            f"TBXT is brachyury and a genuine notochord marker; got {credited}"
        )

        # The two-letter marker entry stays usable as a gene symbol.
        for name in ("ta", "tbxta", "ntla", "noto", "foxa2", "tbx6"):
            credited = {
                m["tf_name"]
                for m in mv.validate_motifs(
                    [{"tf_name": name}], "notochord", "zebrafish"
                )["validated_motifs"]
            }
            assert credited == {name}, (
                f"{name!r} is a real notochord marker and must stay "
                f"matchable; got {credited}"
            )

    def test_real_pwm_names_do_not_fabricate_notochord_markers(self):
        """End to end, on the path the committed artifact uses:
        examples/tbxta/03_motif_analysis.py sets TARGET_CELLTYPE='notochord'
        and pipes jaspar_scan()['motifs'] straight into validate_motifs.

        FAILS before the patch on both halves: the scan returns fewer than
        20 motifs (the demo table), and once real PWM names reach the
        substring test 23 of the 879 names are credited.
        """
        _require_grelu()
        from agenticcre.sdk.tools.jaspar_tools import jaspar_scan
        from agenticcre.sdk.tools.motif_validate_tools import validate_motifs

        scan = jaspar_scan(REAL_SEQ, pval_threshold=1e-3, top_n=10_000)
        _assert_real_scan(scan)
        motifs = scan["motifs"]
        assert len(motifs) > 20, (
            "the scan returned too few motifs for this test to mean "
            f"anything ({len(motifs)}); it would pass by scanning nothing"
        )

        result = validate_motifs(
            motifs, target_celltype="notochord", species="zebrafish"
        )
        credited = {m["tf_name"] for m in result["validated_motifs"]}
        assert credited <= GENUINE_NOTOCHORD_TFS, (
            "fabricated notochord markers: "
            f"{sorted(credited - GENUINE_NOTOCHORD_TFS)}"
        )

        # The subset assertion above passes vacuously if the guard credits
        # nobody. Anything genuine that WAS scanned must still be credited.
        scanned = set(scan["tf_summary"])
        for tf in GENUINE_NOTOCHORD_TFS & scanned:
            assert tf in credited, (
                f"{tf} was scanned and is a genuine notochord marker, but "
                "the guard dropped it"
            )


# ---------------------------------------------------------------------------
# Amendment 2: score_motif_windows must not launder the error path
# ---------------------------------------------------------------------------

class TestScoreMotifWindowsPropagatesError:

    def test_unavailable_scan_is_not_a_zero_profile(self, monkeypatch):
        """FAILS before the patch: ``_scan_jaspar`` does
        ``if "error" in res: return []``, and score_motif_windows then
        returns motif_db='JASPAR2024_CORE_vertebrates', n_motifs_in_db=-1
        and a zero-hit window with no error, note or caveat key anywhere.
        """
        from agenticcre.sdk.tools import jaspar_tools, motif_window_tools

        def _boom(database):
            raise ModuleNotFoundError("No module named 'pyjaspar'")

        jaspar_tools._load_jaspar_pwms.cache_clear()
        monkeypatch.setattr(
            jaspar_tools, "_load_jaspar_pwms", _boom, raising=False
        )

        result = motif_window_tools.score_motif_windows(
            REAL_SEQ, organism="human", window=100, stride=50
        )

        assert "error" in result, (
            f"an unavailable scan was reported as a result: {result}"
        )
        assert result.get("motif_scan_available") is False
        assert result.get("n_motifs_in_db") != -1, (
            "the -1 sentinel is still being reported as a database size"
        )
        assert result.get("windows") == [], (
            "a zero-hit window profile was presented as measured: "
            f"{result.get('windows')}"
        )

    def test_n_motifs_in_db_is_the_real_count(self):
        """FAILS before the patch: n_motifs_in_db is hardcoded to -1 on the
        human/mouse JASPAR path."""
        _require_grelu()
        from agenticcre.sdk.tools.motif_window_tools import score_motif_windows

        result = score_motif_windows(
            REAL_SEQ, organism="human", window=100, stride=50,
            pval_threshold=1e-3,
        )
        assert "error" not in result, result.get("error")
        assert result["n_motifs_in_db"] > 100, (
            "n_motifs_in_db must be the real PWM count; got "
            f"{result['n_motifs_in_db']}"
        )
        assert result["windows"], "expected scored windows on 200 bp"


# ---------------------------------------------------------------------------
# Amendment 4: get_jaspar_motif_info keeps its documented contract
# ---------------------------------------------------------------------------

class TestMotifInfoContract:

    def test_returns_the_position_frequency_matrix(self):
        """The MCP description promises "the position frequency matrix", so
        the ``pwm`` key stays. ``length`` is added beside it.

        FAILS before the patch: the removed get_motif_database import makes
        this return {"error": "gReLU not available for motif database
        access"} with no pwm key.
        """
        _require_grelu()
        from agenticcre.sdk.tools.jaspar_tools import get_jaspar_motif_info

        info = get_jaspar_motif_info("MA0499.3")
        assert "error" not in info, info
        assert info["tf_name"] == "MYOD1"
        pwm = info["pwm"]
        assert pwm.shape[0] == 4, f"expected a (4, L) matrix, got {pwm.shape}"
        assert pwm.shape[1] == info["length"]

    def test_stale_accession_is_reported_missing(self):
        """MA0499.2 is the only accession the demo table could ever print
        and it is not in the release; JASPAR2024 carries MA0499.3_MYOD1."""
        _require_grelu()
        from agenticcre.sdk.tools.jaspar_tools import get_jaspar_motif_info

        info = get_jaspar_motif_info("MA0499.2")
        assert "error" in info and "not found" in info["error"]


# ---------------------------------------------------------------------------
# Regression guard on the sequence D04 was found on
# ---------------------------------------------------------------------------

class TestArmAL4Regression:

    def test_olig2_candidate_no_longer_names_myod(self):
        """armA_L4 concluded "no myogenic grammar in any design" from a
        trace containing 16 MyoD hits. Pre-patch this exact 200 bp produced
        MyoD / MA0499.2 at position 119 on both strands, score 6,
        pvalue 0.0001."""
        _require_grelu()
        from agenticcre.sdk.tools.jaspar_tools import jaspar_scan

        result = jaspar_scan(REAL_SEQ, pval_threshold=1e-3, top_n=10_000)
        _assert_real_scan(result)
        assert "MyoD" not in result["tf_summary"], (
            "the demo table's MyoD label is still being emitted: "
            f"{result['tf_summary']}"
        )
        assert not any(
            m["motif_id"] == "MA0499.2" for m in result["motifs"]
        ), "MA0499.2 is not in JASPAR2024 CORE vertebrates"
