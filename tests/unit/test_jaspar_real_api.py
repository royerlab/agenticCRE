"""
Blocker B1(b): ``jaspar_scan`` must not fabricate a p-value, and no code
path may relabel its fallback as a real database.

The original defect, in three parts:

1. ``jaspar_tools`` imported ``get_motif_database`` from
   ``grelu.interpret.motifs``. That function exists in no published gReLU
   release, so the import raised ``ImportError`` on every call and every
   call fell through to the fallback.
2. That fallback set ``pvalue = 0.0001`` as a stand-in over three
   hardcoded consensus strings, so 100% of users received a fabricated
   p-value, and it claimed JASPAR accessions (MA0499.2, MA0052.4,
   MA0083.3) that the consensus strings were never derived from — two of
   which do not exist in JASPAR 2024 at all.
3. ``comp_bio_tools._scan_via_jaspar`` then stamped ``motif_db``
   ``"jaspar_2024"`` on the result, presenting it as a 2024-database scan.
"""

from __future__ import annotations

import ast
import inspect

import numpy as np

import pytest

from tests.grelu_stub import ensure_grelu

# Install the stand-in before any test body runs, as the other eight
# grelu-dependent test modules do. Without this the file passed ONLY when some
# earlier-sorting module happened to install it first: run alone, all nine tests
# below died in monkeypatch.setattr("grelu.interpret.motifs...", ...), which
# resolves its dotted target by importing the module. CI runs the whole suite,
# so the order held by luck -- `pytest tests/unit/test_jaspar_real_api.py` did
# not, and neither would any -k filter or shuffled ordering.
ensure_grelu()

from agenticcre.sdk.tools import comp_bio_tools as cbt  # noqa: E402
from agenticcre.sdk.tools import jaspar_tools as jt  # noqa: E402


def _grelu_jaspar_available() -> bool:
    try:
        from grelu.interpret.motifs import scan_sequences  # noqa: F401
        from grelu.io.motifs import get_jaspar  # noqa: F401
    except Exception:
        return False
    return True


requires_grelu = pytest.mark.skipif(
    not _grelu_jaspar_available(),
    reason="gReLU + pyjaspar not importable in this environment",
)


def _empty_hits():
    """An empty gReLU scan_sequences frame, for tests about metadata only."""
    pd = pytest.importorskip("pandas")
    return pd.DataFrame(
        {
            "motif": [], "sequence": [], "seq_idx": [], "start": [],
            "end": [], "strand": [], "fimo_score": [], "fimo_p-value": [],
            "matched_seq": [],
        }
    )


#: 223 bp with a strong KLF/SP1 GC-box and an E-box planted in the middle.
_SEQ = "ACGT" * 25 + "GGGGCGGGGC" + "CAGCTG" + "ACGT" * 25


class TestBrokenImportIsGone:
    """The non-existent gReLU symbol must not be imported anywhere."""

    def test_no_get_motif_database_import(self):
        """Parse the module: the name may appear in prose explaining the
        fix, but must not be imported or referenced as code."""
        tree = ast.parse(inspect.getsource(jt))

        imported = [
            f"line {node.lineno}: from {node.module} import "
            f"{alias.name}"
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom)
            for alias in node.names
            if alias.name == "get_motif_database"
        ]
        assert not imported, f"non-existent gReLU symbol imported: {imported}"

        referenced = [
            f"line {node.lineno}"
            for node in ast.walk(tree)
            if isinstance(node, ast.Name) and node.id == "get_motif_database"
        ] + [
            f"line {node.lineno}"
            for node in ast.walk(tree)
            if isinstance(node, ast.Attribute)
            and node.attr == "get_motif_database"
        ]
        assert not referenced, (
            f"non-existent gReLU symbol referenced at: {referenced}"
        )

        # The real API must be imported instead.
        real = {
            alias.name
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom)
            for alias in node.names
        }
        assert {"get_jaspar", "scan_sequences"} <= real, (
            f"expected the real gReLU API to be imported; got {sorted(real)}"
        )

    @requires_grelu
    def test_the_symbol_really_does_not_exist(self):
        """Guard the premise: if a future gReLU adds it, revisit this."""
        import grelu.interpret.motifs as m

        assert not hasattr(m, "get_motif_database"), (
            "gReLU now exports get_motif_database; the workaround in "
            "jaspar_tools can be reconsidered."
        )

    def test_every_declared_database_maps_to_a_real_query(self):
        schema = next(
            s for s in jt.JASPAR_TOOL_SCHEMAS if s["name"] == "jaspar_scan"
        )
        declared = set(schema["input_schema"]["properties"]["database"]["enum"])
        assert declared == set(jt.JASPAR_DATABASE_QUERIES), (
            "the tool schema advertises databases the code cannot resolve"
        )


@requires_grelu
class TestRealJasparPathProducesRealPValues:
    """The repaired path returns derived FIMO p-values, not a constant."""

    def test_scan_reports_a_real_database(self):
        result = jt.jaspar_scan(_SEQ, pval_threshold=1e-4, top_n=50)

        assert "error" not in result, result.get("error")
        assert result["database"] == "JASPAR2024_CORE_vertebrates"
        assert result["database_is_real"] is True
        assert result["p_values_available"] is True
        # A real CORE vertebrates release is ~879 matrices, not 3.
        assert result["n_motifs_in_db"] > 500
        assert result["motifs"], "expected hits on a GC-box + E-box sequence"

    def test_p_values_are_not_a_hardcoded_constant(self):
        result = jt.jaspar_scan(_SEQ, pval_threshold=1e-3, top_n=200)
        pvals = [m["pvalue"] for m in result["motifs"]]

        assert len(pvals) >= 5, "need several hits to test for a constant"
        # The fabricated value was exactly 0.0001 on every hit.
        assert 0.0001 not in pvals
        assert len(set(pvals)) > 1, (
            f"every hit shares one p-value ({pvals[0]}) — that is the "
            f"fabrication signature"
        )
        for m in result["motifs"]:
            assert m["pvalue_basis"] == "grelu_fimo_uniform_background"
            assert 0.0 < m["pvalue"] <= 1e-3
        # Threshold is honoured, not ignored.
        assert max(pvals) <= 1e-3

    def test_statistical_limitations_are_in_the_payload(self):
        result = jt.jaspar_scan(_SEQ, pval_threshold=1e-4, top_n=10)
        assert result["multiple_testing_correction"] == "none"
        assert "uniform" in result["background_model"].lower()
        assert "gc" in result["background_model"].lower()

    def test_unknown_database_is_refused_not_silently_substituted(self):
        result = jt.jaspar_scan(_SEQ, database="JASPAR1066_CORE_dragons")
        assert "error" in result
        assert "JASPAR1066_CORE_dragons" in result["error"]
        # `result.get("database_is_real") is not True` passed when the key
        # was absent, and this return omitted it, so the assertion could
        # not detect the schema break it exists to catch. The module
        # promises every result declares its provenance, so assert the key
        # is there and False.
        assert "database_is_real" in result
        assert result["database_is_real"] is False
        assert "p_values_available" in result
        assert result["p_values_available"] is False

    def test_invalid_sequence_also_declares_its_provenance(self):
        result = jt.jaspar_scan("ACGTX")
        assert "error" in result
        assert result["database_is_real"] is False
        assert result["p_values_available"] is False

    def test_every_jaspar_scan_return_declares_provenance(self):
        """
        Static check over ``jaspar_scan``: every dict it returns carries
        ``database_is_real`` and ``p_values_available``. One return that
        omits them puts the burden on callers to distinguish absent from
        False, which is how the assertion above stopped working.
        """
        source = inspect.getsource(jt.jaspar_scan)
        body = ast.parse(source.lstrip()).body[0]

        offenders = []
        for node in ast.walk(body):
            if not (isinstance(node, ast.Return) and isinstance(node.value, ast.Dict)):
                continue
            keys = {
                key.value
                for key in node.value.keys
                if isinstance(key, ast.Constant)
            }
            missing = {"database_is_real", "p_values_available"} - keys
            if missing:
                offenders.append((node.lineno, sorted(missing)))

        assert offenders == [], (
            f"jaspar_scan returns a dict without provenance flags: {offenders}"
        )

    def test_motif_info_resolves_a_real_matrix(self):
        # MA0499.3 is the MyoD1 matrix actually present in JASPAR 2024
        # CORE vertebrates. MA0499.2 (which the old fallback claimed) is
        # not in that release.
        info = jt.get_jaspar_motif_info("MA0499.3")
        assert "error" not in info, info.get("error")
        assert info["tf_name"] == "MYOD1"
        assert info["length"] == len(info["consensus"])
        assert set(info["consensus"]) <= set("ACGT")
        assert len(info["pwm"]) == info["length"]
        # Fields gReLU cannot supply must be absent, not invented.
        assert "tf_class" not in info
        assert "species" not in info

    def test_motif_info_reports_a_miss_rather_than_guessing(self):
        info = jt.get_jaspar_motif_info("MA0499.2")
        assert "error" in info
        assert "not found" in info["error"]

    def test_matrix_load_is_cached_across_calls(self):
        """pyjaspar re-reads its SQLite file on every get_jaspar call
        (~4 s for 879 matrices). score_motif_windows scans sequences in a
        loop, so the load must not repeat."""
        jt._load_jaspar_motifs.cache_clear()
        try:
            for _ in range(3):
                jt.jaspar_scan("ACGT" * 25, pval_threshold=1e-4, top_n=5)
            info = jt._load_jaspar_motifs.cache_info()
        finally:
            jt._load_jaspar_motifs.cache_clear()

        assert info.misses == 1, f"database re-loaded {info.misses} times"
        assert info.hits == 2


class TestFimoUnderflowToZeroIsClamped:
    """memelite's FIMO returns p = 0.0 for some hits, which `jaspar_scan`
    would otherwise pass straight through to a caller.

    Measured on gReLU 1.1.0 with JASPAR2024 CORE vertebrates: a random
    2 kb sequence at pthresh=1e-3 produced 12 hits with p == 0.0 out of
    3229, and a 2 kb 80%-GC sequence produced 8 out of 4364. Zero is not a
    p-value any finite null can produce, so it is clamped to 4**-L and the
    clamp is flagged.
    """

    def _fake_hits(self, pvalues):
        pd = pytest.importorskip("pandas")
        return pd.DataFrame(
            {
                "motif": [f"MA000{i}.1_TF{i}" for i in range(len(pvalues))],
                "sequence": [0] * len(pvalues),
                "seq_idx": [0] * len(pvalues),
                "start": [i for i in range(len(pvalues))],
                "end": [i + 6 for i in range(len(pvalues))],
                "strand": ["+"] * len(pvalues),
                "fimo_score": [20.0] * len(pvalues),
                "fimo_p-value": list(pvalues),
                "matched_seq": ["ACGTAC"] * len(pvalues),
            }
        )

    def test_zero_p_value_is_clamped_and_flagged(self, monkeypatch):
        import agenticcre.sdk.tools.jaspar_tools as jt_mod

        monkeypatch.setattr(
            jt_mod, "_load_jaspar_motifs", lambda db: {"MA0000.1_TF0": None}
        )
        # matched_seq is 6 bp in the fixture, so the floor is 4**-6 =
        # 2.44e-4. 5e-4 is above it and must pass through untouched.
        monkeypatch.setattr(
            "grelu.interpret.motifs.scan_sequences",
            lambda **kw: self._fake_hits([0.0, 5e-4, 0.0]),
        )

        result = jt.jaspar_scan("ACGTAC" * 20, pval_threshold=1e-3)

        pvals = [m["pvalue"] for m in result["motifs"]]
        assert 0.0 not in pvals
        assert result["n_p_values_floored"] == 2

        floored = [
            m for m in result["motifs"]
            if m["pvalue_basis"] == "grelu_fimo_clamped_to_4**-L_floor"
        ]
        assert len(floored) == 2
        for m in floored:
            assert m["pvalue"] == pytest.approx(4.0 ** -6)

        untouched = [
            m for m in result["motifs"]
            if m["pvalue_basis"] == "grelu_fimo_uniform_background"
        ]
        assert len(untouched) == 1
        assert untouched[0]["pvalue"] == pytest.approx(5e-4)

    def test_nonzero_p_below_the_combinatorial_floor_is_also_clamped(
        self, monkeypatch
    ):
        """Only 4**6 = 4096 distinct 6-mers exist, so p = 1e-9 for a 6-bp
        match is as unjustifiable as zero."""
        import agenticcre.sdk.tools.jaspar_tools as jt_mod

        monkeypatch.setattr(
            jt_mod, "_load_jaspar_motifs", lambda db: {"MA0000.1_TF0": None}
        )
        monkeypatch.setattr(
            "grelu.interpret.motifs.scan_sequences",
            lambda **kw: self._fake_hits([1e-9]),
        )

        result = jt.jaspar_scan("ACGTAC" * 20, pval_threshold=1e-3)
        m = result["motifs"][0]

        assert m["pvalue"] == pytest.approx(4.0 ** -6)
        assert m["pvalue_basis"] == "grelu_fimo_clamped_to_4**-L_floor"
        assert result["n_p_values_floored"] == 1

    def test_clamp_count_reaches_fimo_scan_metadata(self, monkeypatch):
        import agenticcre.sdk.tools.jaspar_tools as jt_mod

        monkeypatch.setattr(
            jt_mod, "_load_jaspar_motifs", lambda db: {"MA0000.1_TF0": None}
        )
        # 5e-4 is above the 4**-6 floor for the fixture's 6-bp match, so
        # only the zero is clamped.
        monkeypatch.setattr(
            "grelu.interpret.motifs.scan_sequences",
            lambda **kw: self._fake_hits([0.0, 5e-4]),
        )

        result = cbt.fimo_scan(sequence="ACGTAC" * 20, organism="human",
                               p_threshold=1e-3)
        assert result["metadata"]["n_p_values_floored"] == 1
        assert all(m["p_value"] > 0.0 for m in result["matches"])

    @requires_grelu
    def test_end_to_end_no_zero_on_the_input_that_used_to_produce_them(self):
        """The concrete 2 kb random sequence that yielded 12 zeros."""
        rng = np.random.default_rng(0)
        seq = "".join(rng.choice(list("ACGT"), 2000))

        result = jt.jaspar_scan(seq, pval_threshold=1e-3, top_n=100000)

        assert result["motifs"]
        assert all(m["pvalue"] > 0.0 for m in result["motifs"])
        assert result["n_p_values_floored"] > 0, (
            "this fixture is meant to exercise the clamp; if gReLU stopped "
            "underflowing, the clamp is now untested here"
        )
        for m in result["motifs"]:
            assert m["pvalue"] >= jt._pvalue_floor(len(m["matched_seq"]))


class TestFallbackCarriesNoFabricatedStatistics:
    """The fallback may exist, but it must invent nothing."""

    def _fallback(self):
        return jt._scan_with_fallback(
            _SEQ + "CAGCTG" + "CCAAATTTGG",
            1e-4,
            50,
            True,
            reason="simulated: gReLU absent.",
        )

    def test_no_p_value_is_reported(self):
        result = self._fallback()
        assert result["motifs"], "fixture should produce consensus hits"
        for m in result["motifs"]:
            assert m["pvalue"] is None
            assert m["pvalue_basis"] == "not_computed"
        assert result["p_values_available"] is False

    def test_database_label_is_not_a_jaspar_name(self):
        result = self._fallback()
        assert result["database"] == jt.FALLBACK_DATABASE_LABEL
        assert "jaspar" not in result["database"].lower()
        assert result["database_is_real"] is False
        assert result["database"] not in jt.REAL_MOTIF_DATABASES

    def test_no_jaspar_accession_is_claimed(self):
        """The consensus strings were never derived from a JASPAR matrix."""
        result = self._fallback()
        for m in result["motifs"]:
            assert m["motif_id"].startswith("consensus:")
            # MA#### is the JASPAR accession format.
            assert not m["motif_id"].startswith("MA")

    def test_score_is_labelled_as_match_length(self):
        result = self._fallback()
        for m in result["motifs"]:
            assert m["score_basis"] == "match_length"
            assert m["score"] == float(len(m["matched_seq"]))

    def test_warning_says_it_is_not_a_database_scan(self):
        result = self._fallback()
        warning = result["warning"].lower()
        assert "not a motif database scan" in warning
        assert "no p-value" in warning
        assert "simulated: grelu absent." in warning

    def test_top_n_is_honoured(self):
        result = jt._scan_with_fallback("CAGCTG" * 40, 1e-4, 3, True)
        assert result["n_motifs"] == 3


class TestNoDownstreamRelabel:
    """``fimo_scan`` must refuse a fallback, never rename it jaspar_2024."""

    def _force_fallback(self, monkeypatch):
        import agenticcre.sdk.tools.jaspar_tools as jt_mod

        monkeypatch.setattr(
            jt_mod,
            "jaspar_scan",
            lambda **kw: jt._scan_with_fallback(
                kw["sequence"],
                kw["pval_threshold"],
                kw["top_n"],
                True,
                reason="simulated: gReLU absent.",
            ),
        )

    def test_fallback_is_refused_not_relabelled(self, monkeypatch):
        self._force_fallback(monkeypatch)

        result = cbt.fimo_scan(sequence=_SEQ, organism="human")
        md = result["metadata"]

        assert md["motif_db"] != cbt.JASPAR_2024_DB_LABEL
        assert md["motif_db"] == jt.FALLBACK_DATABASE_LABEL
        assert md["motif_db_is_real"] is False
        assert result["matches"] == []
        assert "error" in md
        assert "refuses to relabel" in md["error"]
        # The caveats still reach the caller on the refusal path.
        assert md["coverage_caveat"]
        assert md["statistics_caveat"]

    def test_missing_provenance_flag_is_treated_as_not_real(self, monkeypatch):
        """An old or patched jaspar_scan that declares nothing gets no
        benefit of the doubt."""
        import agenticcre.sdk.tools.jaspar_tools as jt_mod

        monkeypatch.setattr(
            jt_mod,
            "jaspar_scan",
            lambda **kw: {
                "motifs": [
                    {
                        "tf_name": "MYOD1",
                        "motif_id": "MA0499.3",
                        "score": 9.0,
                        "pvalue": 0.0001,
                        "start": 5,
                        "end": 11,
                        "strand": "+",
                        "matched_seq": "CAGCTG",
                    }
                ],
                "n_motifs": 1,
                "unique_tfs": 1,
                "database": "JASPAR2024_CORE_vertebrates",
                # No database_is_real / p_values_available keys at all.
            },
        )

        md = cbt.fimo_scan(sequence=_SEQ, organism="human")["metadata"]
        assert md["motif_db_is_real"] is False
        assert md["motif_db"] != cbt.JASPAR_2024_DB_LABEL
        assert "error" in md

    def test_result_without_p_values_is_refused(self, monkeypatch):
        import agenticcre.sdk.tools.jaspar_tools as jt_mod

        monkeypatch.setattr(
            jt_mod,
            "jaspar_scan",
            lambda **kw: {
                "motifs": [],
                "database": "JASPAR2024_CORE_vertebrates",
                "database_is_real": True,
                "p_values_available": False,
            },
        )

        md = cbt.fimo_scan(sequence=_SEQ, organism="human")["metadata"]
        assert "error" in md
        assert "no p-values" in md["error"]

    @requires_grelu
    def test_real_scan_may_claim_jaspar_2024(self, monkeypatch):
        """The gate must not be so strict that the real path is unreachable."""
        result = cbt.fimo_scan(sequence=_SEQ, organism="human", p_threshold=1e-4)
        md = result["metadata"]

        assert md["motif_db"] == cbt.JASPAR_2024_DB_LABEL
        assert md["motif_db_is_real"] is True
        assert md["jaspar_release"] == "JASPAR2024_CORE_vertebrates"
        assert "error" not in md
        assert result["matches"], "the repaired path must actually return hits"
        for m in result["matches"]:
            assert 0.0 < m["p_value"] <= 1e-4


class TestAmbiguousBasesAreNotScored:
    """
    Repairing the gReLU import (blocker B1b) made gReLU's own handling of
    ``N`` reachable. gReLU's FIMO one-hot-encodes ``N`` as all-zero, so
    every position of an N-only window adds 0 to the log-odds sum and the
    window scores 0.0 — an average score, which clears a loose threshold.
    Measured on gReLU 1.1.0 with JASPAR2024 CORE vertebrates, 500 bp of N
    at pthresh=1e-3: 139,020 hits, each with score 0.0 and p = 9.77e-04,
    over a sequence carrying no base information.

    ``comp_bio_tools._scan_with_pwms`` has always skipped such a window
    (``if (window == 4).any(): continue``). These tests hold the two paths
    to the same rule. GRCz11 has assembly gaps, so real safe-harbor flanks
    reach this code with N in them.

    These fixtures force every hit to the ``+`` strand and the real gapped
    test uses symmetric N flanks, so none of them can detect a
    reverse-strand frame error. That case lives in
    ``TestReverseStrandAmbiguousBaseMapping``.
    """

    def _hits_with(self, matched, start, end):
        pd = pytest.importorskip("pandas")
        n = len(matched)
        return pd.DataFrame(
            {
                "motif": [f"MA000{i}.1_TF{i}" for i in range(n)],
                "sequence": [0] * n,
                "seq_idx": [0] * n,
                "start": list(start),
                "end": list(end),
                "strand": ["+"] * n,
                "fimo_score": [0.0] * n,
                "fimo_p-value": [5e-4] * n,
                "matched_seq": list(matched),
            }
        )

    def test_jaspar_scan_drops_a_hit_over_an_n(self, monkeypatch):
        import agenticcre.sdk.tools.jaspar_tools as jt_mod

        seq = "ACGTAC" + "NNNNNN" + "ACGTAC"
        monkeypatch.setattr(
            jt_mod, "_load_jaspar_motifs", lambda db: {"MA0000.1_TF0": None}
        )
        monkeypatch.setattr(
            "grelu.interpret.motifs.scan_sequences",
            lambda **kw: self._hits_with(
                ["ACGTAC", "NNNNNN", "ACGTAC"], [0, 6, 12], [6, 12, 18]
            ),
        )

        result = jt.jaspar_scan(seq, pval_threshold=1e-3)

        assert result["n_hits_dropped_ambiguous_base"] == 1
        assert len(result["motifs"]) == 2
        for m in result["motifs"]:
            assert "N" not in m["matched_seq"]
        assert result["ambiguous_base_policy"] == jt.AMBIGUOUS_BASE_POLICY

    def test_policy_and_count_reach_fimo_scan_metadata(self, monkeypatch):
        import agenticcre.sdk.tools.jaspar_tools as jt_mod

        seq = "ACGTAC" + "NNNNNN" + "ACGTAC"
        monkeypatch.setattr(
            jt_mod, "_load_jaspar_motifs", lambda db: {"MA0000.1_TF0": None}
        )
        monkeypatch.setattr(
            "grelu.interpret.motifs.scan_sequences",
            lambda **kw: self._hits_with(
                ["ACGTAC", "NNNNNN", "ACGTAC"], [0, 6, 12], [6, 12, 18]
            ),
        )

        md = cbt.fimo_scan(
            sequence=seq, motif_db="jaspar_2024", organism="human",
            p_threshold=1e-3,
        )["metadata"]

        assert md["n_hits_dropped_ambiguous_base"] == 1
        assert md["n_ambiguous_bases"] == 6
        assert md["ambiguous_base_policy"] == jt.AMBIGUOUS_BASE_POLICY

    def test_pwm_path_declares_the_same_policy(self, tmp_path, monkeypatch):
        """Both paths must state one rule, from one constant."""
        from tests.unit.test_fimo_scan import _write_test_pwm

        _write_test_pwm(tmp_path)
        monkeypatch.setenv("AGENTICCRE_HOCOMOCO_V12_PWM_DIR", str(tmp_path))

        md = cbt.fimo_scan(
            sequence="AAA" + "NNNNNN" + "AGGTTC" + "GGG",
            motif_db="hocomoco_v12",
            p_threshold=1e-2,
        )["metadata"]

        assert md["ambiguous_base_policy"] == jt.AMBIGUOUS_BASE_POLICY
        assert md["n_ambiguous_bases"] == 6
        assert md["n_hits_dropped_ambiguous_base"] == 0

    def test_pwm_path_n_tests_excludes_untested_windows(
        self, tmp_path, monkeypatch
    ):
        """An N-containing window is never scored, so counting it as a
        hypothesis would inflate the Bonferroni divisor a caller reads."""
        from tests.unit.test_fimo_scan import _write_test_pwm

        _write_test_pwm(tmp_path)
        monkeypatch.setenv("AGENTICCRE_HOCOMOCO_V12_PWM_DIR", str(tmp_path))

        # 18 bp, fixture PWM is 6 bp -> 13 windows per strand. The six N
        # at offset 3 sit inside the windows starting at 0..8, so 9 of the
        # 13 are skipped and 4 remain.
        sequence = "AAA" + "NNNNNN" + "AGGTTCAGG"
        assert len(sequence) == 18
        md = cbt.fimo_scan(
            sequence=sequence, motif_db="hocomoco_v12", p_threshold=1e-2
        )["metadata"]

        assert md["n_tests"] == md["n_motifs_scanned"] * 4 * 2

    @requires_grelu
    def test_real_scan_over_a_run_of_n_returns_nothing(self):
        """The measurement in this class's docstring, as a regression."""
        result = jt.jaspar_scan(
            "N" * 500, pval_threshold=1e-3, top_n=10 ** 7,
            return_positions=True,
        )

        assert result["motifs"] == []
        assert result["n_hits_dropped_ambiguous_base"] > 0, (
            "this fixture is meant to exercise the drop; if gReLU stopped "
            "scoring N windows, the drop is now untested here"
        )

    @requires_grelu
    def test_real_scan_keeps_hits_outside_the_gap(self):
        """Dropping N hits must not drop the real ones beside them."""
        rng = np.random.default_rng(11)
        core = "".join(rng.choice(list("ACGT"), 200))

        gapped = jt.jaspar_scan(
            "N" * 100 + core + "N" * 100, pval_threshold=1e-3,
            top_n=10 ** 7, return_positions=True,
        )
        clean = jt.jaspar_scan(
            core, pval_threshold=1e-3, top_n=10 ** 7, return_positions=True,
        )

        def key(m, offset):
            return (
                m["motif_id"], m["start"] - offset, m["end"] - offset,
                m["strand"], m["matched_seq"],
            )

        gapped_keys = {key(m, 100) for m in gapped["motifs"]}
        clean_keys = {key(m, 0) for m in clean["motifs"]}

        assert clean_keys, "the fixture must produce real hits to compare"
        # Every hit found in the core alone is still found with the core
        # embedded in a gap. Containment, not equality: the embedded scan
        # also returns 2 hits ending at the core's last base, which the
        # isolated 200 bp scan does not emit. That is a memelite edge
        # effect at the end of a sequence, not an effect of this drop.
        assert clean_keys <= gapped_keys
        for m in gapped["motifs"]:
            assert "N" not in m["matched_seq"]


class TestRefusalNamesNoDatabase:
    """
    A refusal reports no matches, so it read no database to completion and
    must not carry one's name. ``_scan_via_jaspar`` used to call
    ``_refuse(raw["error"], JASPAR_2024_DB_LABEL)`` on the error branch,
    which set ``motif_db="jaspar_2024"`` and ``motif_db_is_real=True`` on a
    result produced by a failed scan.
    """

    def _force_error(self, monkeypatch, error="boom"):
        import agenticcre.sdk.tools.jaspar_tools as jt_mod

        monkeypatch.setattr(
            jt_mod,
            "jaspar_scan",
            lambda **kw: {
                "error": error,
                "database": "JASPAR2024_CORE_vertebrates",
                "database_is_real": True,
                "p_values_available": False,
                "sequence_length": len(kw["sequence"]),
            },
        )

    def test_error_branch_claims_no_database(self, monkeypatch):
        self._force_error(
            monkeypatch,
            error=(
                "JASPAR scan against 'JASPAR2024_CORE_vertebrates' failed: "
                "OSError: Could not find/load shared object file"
            ),
        )

        result = cbt.fimo_scan(sequence=_SEQ, organism="human")
        md = result["metadata"]

        assert result["matches"] == []
        assert md["motif_db"] == cbt.NO_DATABASE_READ_LABEL
        assert md["motif_db"] != cbt.JASPAR_2024_DB_LABEL
        assert md["motif_db_is_real"] is False
        # The requested release still reaches the caller, in the error
        # text, where it reads as a request rather than a result.
        assert "JASPAR2024_CORE_vertebrates" in md["error"]

    def test_every_refusal_call_site_avoids_the_real_label(self):
        """Static check: no call to `_refuse` may pass the label that
        claims a real JASPAR scan."""
        tree = ast.parse(inspect.getsource(cbt))

        offenders = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            if not (isinstance(func, ast.Name) and func.id == "_refuse"):
                continue
            for arg in node.args:
                if isinstance(arg, ast.Name) and arg.id == "JASPAR_2024_DB_LABEL":
                    offenders.append(node.lineno)

        assert offenders == [], (
            f"_refuse called with JASPAR_2024_DB_LABEL at lines {offenders}"
        )

    def test_refusal_never_declares_a_real_database(self, monkeypatch):
        """The flag is a constant in `_refuse`, not an expression over its
        argument. The old `db_label == JASPAR_2024_DB_LABEL` let the
        argument decide whether the result claimed a real database."""
        self._force_error(monkeypatch)
        md = cbt.fimo_scan(sequence=_SEQ, organism="human")["metadata"]
        assert md["motif_db_is_real"] is False

        refuse = next(
            node
            for node in ast.walk(
                ast.parse(inspect.getsource(cbt._scan_via_jaspar).lstrip())
            )
            if isinstance(node, ast.FunctionDef) and node.name == "_refuse"
        )
        values = [
            value
            for node in ast.walk(refuse)
            if isinstance(node, ast.Dict)
            for key, value in zip(node.keys, node.values)
            if isinstance(key, ast.Constant) and key.value == "motif_db_is_real"
        ]
        assert len(values) == 1
        assert isinstance(values[0], ast.Constant)
        assert values[0].value is False


class TestDeclaredAmbiguousBaseMetadataIsOnEveryPath:
    """
    ``fimo_scan`` documents ``ambiguous_base_policy``,
    ``n_ambiguous_bases`` and ``n_hits_dropped_ambiguous_base`` as part of
    ``metadata`` without qualifying the path. ``_refuse`` used to omit all
    three, so a caller that hit the fallback or the error branch never
    received the limitation the docstring promises is always there — the
    one path where a caller is most likely to mis-read an empty match list
    as negative evidence.
    """

    #: 6 N in a 18 bp sequence, so a wrong count is visible.
    SEQ = "ACGTAC" + "NNNNNN" + "ACGTAC"

    AMBIGUOUS_KEYS = (
        "ambiguous_base_policy",
        "n_ambiguous_bases",
        "n_hits_dropped_ambiguous_base",
    )

    def _patch_jaspar_scan(self, monkeypatch, result):
        import agenticcre.sdk.tools.jaspar_tools as jt_mod

        monkeypatch.setattr(jt_mod, "jaspar_scan", lambda **kw: result)

    def _metadata(self, monkeypatch, result):
        self._patch_jaspar_scan(monkeypatch, result)
        return cbt.fimo_scan(
            sequence=self.SEQ, motif_db="jaspar_2024", organism="human",
        )["metadata"]

    def test_error_branch_carries_the_policy_and_the_n_count(self, monkeypatch):
        md = self._metadata(
            monkeypatch,
            {
                "error": "JASPAR scan failed: OSError: no shared object",
                "database": "JASPAR2024_CORE_vertebrates",
                "database_is_real": True,
                "p_values_available": False,
            },
        )

        for key in self.AMBIGUOUS_KEYS:
            assert key in md, f"refusal omits the documented key {key!r}"
        assert md["ambiguous_base_policy"] == jt.AMBIGUOUS_BASE_POLICY
        assert md["n_ambiguous_bases"] == 6
        # No scan completed, so no drop was measured. 0 would assert that
        # no N-window hit existed, which this path cannot know.
        assert md["n_hits_dropped_ambiguous_base"] is None

    def test_fallback_refusal_passes_the_measured_drop_count_through(
        self, monkeypatch
    ):
        md = self._metadata(
            monkeypatch,
            {
                "motifs": [],
                "database": jt.FALLBACK_DATABASE_LABEL,
                "database_is_real": False,
                "p_values_available": False,
                "n_hits_dropped_ambiguous_base": 3,
                "warning": "NOT A MOTIF DATABASE SCAN.",
            },
        )

        assert md["motif_db_is_real"] is False
        assert md["ambiguous_base_policy"] == jt.AMBIGUOUS_BASE_POLICY
        assert md["n_ambiguous_bases"] == 6
        assert md["n_hits_dropped_ambiguous_base"] == 3

    def test_no_p_values_refusal_carries_them_too(self, monkeypatch):
        md = self._metadata(
            monkeypatch,
            {
                "motifs": [],
                "database": "JASPAR2024_CORE_vertebrates",
                "database_is_real": True,
                "p_values_available": False,
                "n_hits_dropped_ambiguous_base": 0,
            },
        )

        assert md["motif_db_is_real"] is False
        assert "p_values_available" in md["error"]
        assert md["ambiguous_base_policy"] == jt.AMBIGUOUS_BASE_POLICY
        assert md["n_ambiguous_bases"] == 6
        assert md["n_hits_dropped_ambiguous_base"] == 0

    def test_pwm_path_carries_them(self, tmp_path, monkeypatch):
        from tests.unit.test_fimo_scan import _write_test_pwm

        _write_test_pwm(tmp_path)
        monkeypatch.setenv("AGENTICCRE_HOCOMOCO_V12_PWM_DIR", str(tmp_path))

        md = cbt.fimo_scan(
            sequence=self.SEQ, motif_db="hocomoco_v12", p_threshold=1e-2
        )["metadata"]

        for key in self.AMBIGUOUS_KEYS:
            assert key in md
        assert md["n_ambiguous_bases"] == 6


class TestJasparNTestsUsesRealMotifLengths:
    """
    ``metadata.n_tests`` on the JASPAR path was
    ``n_motifs_scanned * len(sequence) * 2``. A motif scan tests start
    windows, not bases, and JASPAR matrix lengths vary, so that formula
    charged every matrix the full sequence length. The caveat tells a
    caller to divide p_threshold by this count for a family-wise bound, so
    a wrong count yields a wrong correction.
    """

    def _ppm(self, width):
        """A uniform PPM of the given width, in gReLU's (4, L) layout."""
        return np.full((4, width), 0.25)

    def test_motif_width_reads_both_layouts_and_refuses_neither(self):
        assert jt._motif_width(np.zeros((4, 11))) == 11
        assert jt._motif_width(np.zeros((11, 4))) == 11
        # Not an array, wrong rank, or no axis of size 4: unknown, not zero.
        assert jt._motif_width(None) is None
        assert jt._motif_width(np.zeros(7)) is None
        assert jt._motif_width(np.zeros((3, 9))) is None

    def test_count_is_per_motif_not_one_length_for_all(self):
        sequence = "ACGT" * 25  # 100 bp, no N
        motifs = {"short": self._ppm(6), "long": self._ppm(20)}

        n_tests = jt._count_tested_windows(sequence, motifs)

        # (100-6+1) + (100-20+1) = 95 + 81 windows per strand, both strands.
        assert n_tests == 352
        # The old formula would have charged both matrices 100 positions.
        assert n_tests != len(motifs) * len(sequence) * 2

    def test_n_windows_excludes_windows_over_an_n(self):
        # 18 bp with 6 N at offset 3. A 6 bp motif is scored at starts
        # 0..12 (len-L+1 = 13 windows); starts 0..8 overlap the N run, so 4
        # windows survive per strand (starts 9..12).
        sequence = "AAA" + "NNNNNN" + "AGGTTCAGG"
        assert len(sequence) == 18

        n_tests = jt._count_tested_windows(sequence, {"m": self._ppm(6)})

        assert n_tests == 4 * 2

    def test_motif_longer_than_the_sequence_contributes_nothing(self):
        assert jt._count_tested_windows("ACGTAC", {"m": self._ppm(20)}) == 0

    def test_unknown_width_yields_no_count_rather_than_a_partial_one(self):
        motifs = {"good": self._ppm(6), "opaque": None}
        assert jt._count_tested_windows("ACGT" * 25, motifs) is None

    def test_scan_reports_the_count_and_its_basis(self, monkeypatch):
        import agenticcre.sdk.tools.jaspar_tools as jt_mod

        sequence = "ACGT" * 25
        monkeypatch.setattr(
            jt_mod,
            "_load_jaspar_motifs",
            lambda db: {"MA0001.1_A": self._ppm(6), "MA0002.1_B": self._ppm(20)},
        )
        monkeypatch.setattr(
            "grelu.interpret.motifs.scan_sequences",
            lambda **kw: _empty_hits(),
        )

        result = jt.jaspar_scan(sequence, pval_threshold=1e-3)

        assert result["n_tests"] == 352
        assert result["n_tests_basis"] == jt.N_TESTS_BASIS

    def test_unavailable_width_says_so_instead_of_emitting_a_number(
        self, monkeypatch
    ):
        import agenticcre.sdk.tools.jaspar_tools as jt_mod

        monkeypatch.setattr(
            jt_mod, "_load_jaspar_motifs", lambda db: {"MA0000.1_TF0": None}
        )
        monkeypatch.setattr(
            "grelu.interpret.motifs.scan_sequences",
            lambda **kw: _empty_hits(),
        )

        result = jt.jaspar_scan("ACGT" * 25, pval_threshold=1e-3)

        assert result["n_tests"] is None
        assert result["n_tests_basis"] == jt.N_TESTS_UNAVAILABLE_BASIS

    def test_fimo_scan_passes_the_count_through(self, monkeypatch):
        import agenticcre.sdk.tools.jaspar_tools as jt_mod

        monkeypatch.setattr(
            jt_mod,
            "jaspar_scan",
            lambda **kw: {
                "motifs": [],
                "n_motifs_in_db": 2,
                "database": "JASPAR2024_CORE_vertebrates",
                "database_is_real": True,
                "p_values_available": True,
                "n_tests": 348,
                "n_tests_basis": jt.N_TESTS_BASIS,
                "n_hits_dropped_ambiguous_base": 0,
            },
        )

        md = cbt.fimo_scan(
            sequence="ACGT" * 25, motif_db="jaspar_2024", organism="human"
        )["metadata"]

        assert md["n_tests"] == 348
        assert md["n_tests_basis"] == jt.N_TESTS_BASIS
        # The old formula would have produced 2 * 100 * 2 = 400.
        assert md["n_tests"] != md["n_motifs_scanned"] * 100 * 2

    def test_fimo_scan_reports_null_when_the_count_is_unavailable(
        self, monkeypatch
    ):
        import agenticcre.sdk.tools.jaspar_tools as jt_mod

        monkeypatch.setattr(
            jt_mod,
            "jaspar_scan",
            lambda **kw: {
                "motifs": [],
                "n_motifs_in_db": 2,
                "database": "JASPAR2024_CORE_vertebrates",
                "database_is_real": True,
                "p_values_available": True,
                "n_tests": None,
                "n_tests_basis": jt.N_TESTS_UNAVAILABLE_BASIS,
            },
        )

        md = cbt.fimo_scan(
            sequence="ACGT" * 25, motif_db="jaspar_2024", organism="human"
        )["metadata"]

        assert md["n_tests"] is None
        assert "not computed" in md["n_tests_basis"]

    @requires_grelu
    def test_scanner_reports_a_match_in_the_final_start_window(self):
        """
        Offline pin of the same rule, with a literal expected start. A 6 bp
        motif that matches only ``AAAAAA`` is planted at the end of a 50 bp
        sequence, so its one window starts at 44 and ends at 50. The test
        needs no JASPAR API and no network.
        """
        from grelu.interpret.motifs import scan_sequences

        ppm = np.full((4, 6), 0.01)
        ppm[0, :] = 0.97
        sequence = "C" * 44 + "A" * 6

        hits = scan_sequences(seqs=[sequence], motifs={"m": ppm}, pthresh=1e-3)

        assert [(int(r.start), int(r.end)) for r in hits.itertuples()] == [(44, 50)]
        assert jt._count_tested_windows(sequence, {"m": ppm}) == 45 * 2

    @requires_grelu
    def test_start_window_count_matches_the_n_tests_formula(self):
        """
        Pin the window rule ``_count_tested_windows`` assumes against the
        installed gReLU: at pthresh=1.0 memelite scores exactly
        ``len(sequence) - L + 1`` distinct start positions per strand, one
        for every window the motif fits in. memelite 0.2.0 dropped the
        final start and scored ``len(sequence) - L``; memelite 0.5.0, which
        the validated install locks pin, does not.

        If a gReLU or memelite change stops scoring the final window, this
        fails and the formula in ``_count_tested_windows`` needs the
        ``+ 1`` removed.
        """
        from grelu.interpret.motifs import scan_sequences

        loaded = jt._load_jaspar_motifs("JASPAR2024_CORE_vertebrates")
        rng = np.random.default_rng(7)

        for length in (50, 200):
            sequence = "".join(rng.choice(list("ACGT"), length))
            for name in ("MA0004.1_Arnt", "MA0159.1_RARA::RXRA"):
                width = jt._motif_width(loaded[name])
                hits = scan_sequences(
                    seqs=[sequence], motifs={name: loaded[name]}, pthresh=1.0
                )
                starts_per_strand = len({int(s) for s in hits["start"]})

                assert starts_per_strand == length - width + 1, (
                    f"{name} (L={width}) over {length} bp scored "
                    f"{starts_per_strand} start positions per strand, not "
                    f"{length - width + 1}"
                )
                assert jt._count_tested_windows(
                    sequence, {name: loaded[name]}
                ) == (length - width + 1) * 2


class TestReverseStrandAmbiguousBaseMapping:
    """
    The N-drop reads the scanned window back off the input as
    ``sequence[start:end]``, which assumes gReLU reports forward-frame
    coordinates for a hit on either strand. The earlier fixtures could not
    test that assumption: ``_hits_with`` forces every hit to the ``+``
    strand, and the real gapped test uses symmetric N flanks, so a hit
    mirrored to ``len(sequence) - end : len(sequence) - start`` lands on an
    N run of the same length either way and the drop count comes out right
    for the wrong reason.

    The convention holds. Measured on gReLU 1.1.0 / memelite 0.2.0,
    JASPAR2024 CORE vertebrates, a 200 bp random sequence (seed 11) at
    pthresh=1e-3: 249 hits, 142 of them on the ``-`` strand, and for all
    142 ``matched_seq == sequence[start:end]`` while 0 of 142 matched
    ``revcomp(sequence[start:end])``. ``end - start`` equalled the matrix
    width for every hit on both strands. The mapping is therefore correct,
    but "correct today" is not a test, so the fixture below fails if the
    frames are ever swapped and the real scan below re-measures the
    convention against the installed gReLU.
    """

    #: 2 N, then 20 unambiguous bases, then 8 N. Asymmetric on purpose: a
    #: window mirrored about the sequence midpoint lands somewhere with a
    #: different N content, so the mirrored mapping gives a different
    #: answer instead of the same one.
    SEQ = "NN" + "ACGTACGTACGTACGTACGT" + "NNNNNNNN"

    def _hits(self):
        pd = pytest.importorskip("pandas")
        # Window [2, 8) is clean and window [22, 28) is all N, in the
        # forward frame. Mirrored, [2, 8) becomes [22, 28) and the other
        # way round, so a frame error swaps which hit is dropped.
        return pd.DataFrame(
            {
                "motif": ["MA0001.1_KEEP_MINUS", "MA0002.1_DROP_MINUS",
                          "MA0003.1_KEEP_PLUS"],
                "sequence": [0, 0, 0],
                "seq_idx": [0, 0, 0],
                "start": [2, 22, 4],
                "end": [8, 28, 10],
                "strand": ["-", "-", "+"],
                "fimo_score": [7.0, 0.0, 6.0],
                "fimo_p-value": [5e-4, 5e-4, 5e-4],
                "matched_seq": ["", "", ""],
            }
        )

    def _scan(self, monkeypatch):
        import agenticcre.sdk.tools.jaspar_tools as jt_mod

        assert len(self.SEQ) == 30
        assert "N" not in self.SEQ[2:8]
        assert set(self.SEQ[22:28]) == {"N"}
        monkeypatch.setattr(
            jt_mod, "_load_jaspar_motifs",
            lambda db: {f"MA000{i}.1_TF{i}": np.full((4, 6), 0.25) for i in range(3)},
        )
        monkeypatch.setattr(
            "grelu.interpret.motifs.scan_sequences", lambda **kw: self._hits()
        )
        return jt.jaspar_scan(
            self.SEQ, pval_threshold=1e-3, return_positions=True
        )

    def test_minus_strand_window_is_read_in_the_forward_frame(self, monkeypatch):
        result = self._scan(monkeypatch)

        kept = {m["motif_id"] for m in result["motifs"]}
        # The clean minus-strand hit survives and the N-covered one does
        # not. A mirrored mapping inverts exactly this pair.
        assert "MA0001.1" in kept, (
            "the clean minus-strand hit at [2, 8) was dropped, so the "
            "window was not read in the forward frame"
        )
        assert "MA0002.1" not in kept, (
            "the minus-strand hit over the N run at [22, 28) survived, so "
            "the window was not read in the forward frame"
        )
        assert "MA0003.1" in kept
        assert result["n_hits_dropped_ambiguous_base"] == 1

    def test_both_strands_are_present_in_the_fixture(self, monkeypatch):
        """Guard the fixture itself: if a later edit forces one strand,
        this class stops testing what it claims to."""
        strands = set(self._hits()["strand"])
        assert strands == {"+", "-"}

        result = self._scan(monkeypatch)
        assert {m["strand"] for m in result["motifs"]} == {"+", "-"}
        for m in result["motifs"]:
            assert "N" not in m["matched_seq"]

    @requires_grelu
    def test_real_scan_reports_both_strands_in_the_forward_frame(self):
        """
        Re-measure the convention the N-drop depends on. If a gReLU or
        memelite upgrade starts reporting reverse-strand coordinates in the
        reverse frame, this fails and ``jaspar_scan`` needs the mapping.
        """
        from grelu.interpret.motifs import scan_sequences

        rng = np.random.default_rng(11)
        sequence = "".join(rng.choice(list("ACGT"), 200))
        loaded = jt._load_jaspar_motifs("JASPAR2024_CORE_vertebrates")
        hits = scan_sequences(seqs=[sequence], motifs=loaded, pthresh=1e-3)

        minus = [h for _, h in hits.iterrows() if str(h["strand"]) == "-"]
        assert minus, "the fixture must produce minus-strand hits"

        for hit in minus:
            start, end = int(hit["start"]), int(hit["end"])
            window = sequence[start:end]
            matched = str(hit["matched_seq"])
            assert matched == window, (
                f"minus-strand hit at [{start}, {end}) reports "
                f"matched_seq={matched!r}, not the forward-frame window "
                f"{window!r}"
            )
            assert matched != jt._reverse_complement(window) or len(window) == 0
            assert end - start == jt._motif_width(loaded[str(hit["motif"])])

    @requires_grelu
    def test_real_scan_with_asymmetric_gaps_drops_only_covered_hits(self):
        """
        Asymmetric flanks, so a frame error changes the answer. With 100 N
        before the core and 10 after, the forward-frame window of a hit
        near the start of the core maps, under a mirrored frame, into the
        short tail instead of the long head.
        """
        rng = np.random.default_rng(11)
        core = "".join(rng.choice(list("ACGT"), 200))
        sequence = "N" * 100 + core + "N" * 10

        result = jt.jaspar_scan(
            sequence, pval_threshold=1e-3, top_n=10 ** 7, return_positions=True
        )

        assert result["motifs"], "the fixture must produce surviving hits"
        assert result["n_hits_dropped_ambiguous_base"] > 0, (
            "the fixture is meant to exercise the drop"
        )
        assert {m["strand"] for m in result["motifs"]} == {"+", "-"}, (
            "both strands must survive, or this fixture does not test the "
            "reverse-strand mapping"
        )
        for m in result["motifs"]:
            assert "N" not in m["matched_seq"]
            # Every surviving hit sits inside the core, in the forward
            # frame. Under a mirrored frame a hit in the first 10 bp of
            # the core would survive with a window read from the tail.
            assert 100 <= m["start"] < m["end"] <= 300, (
                f"surviving hit at [{m['start']}, {m['end']}) is outside "
                f"the unambiguous core [100, 300)"
            )
            assert m["matched_seq"] == sequence[m["start"]:m["end"]]


class TestTopNKeepsTheMostSignificantHits:
    """``top_n`` must keep the most significant hits, not the first ones.

    ``scan_sequences`` concatenates its output per matrix, so the frame
    arrives in the JASPAR database's own matrix order. Truncating that
    order to ``top_n`` kept an arbitrary subset, and ``n_motifs``,
    ``unique_tfs`` and ``tf_summary`` all described that subset. The
    parameter is documented as a maximum, the result key is named
    ``n_hits_before_top_n``, and two of the three in-repo callers pass
    ``top_n=10000`` to avoid the truncation entirely.
    """

    #: Hits in database order. The p-value order is row 1 (1e-7), row 3
    #: (2e-6), rows 0 and 4 (5e-5, tied), row 5 (8e-5), row 2 (9e-5), so
    #: taking rows off the top of the frame keeps a different set.
    _P_IN_DB_ORDER = (5e-5, 1e-7, 9e-5, 2e-6, 5e-5, 8e-5)

    #: 12 bp, so the 4**-L clamp floor is 4**-12 = 5.96e-8. Every p-value
    #: above sits over that floor and reaches the ranking unclamped.
    _MATCHED = "ACGTACGTACGT"

    #: 200 bp. Row i covers [20 i, 20 i + 12). The N at index 24 sits under
    #: row 1, the strongest hit, so the scan drops that hit as soon as it
    #: reads it. No other row covers index 24.
    _SEQ_WITH_N = "ACGT" * 6 + "NCGT" + "ACGT" * 43

    def _hits(self, order):
        """The six fixture hits, as a scan frame in row order `order`."""
        pd = pytest.importorskip("pandas")
        return pd.DataFrame([
            {
                "motif": f"MA000{i}.1_TF{i}",
                "sequence": 0,
                "seq_idx": 0,
                "start": i * 20,
                "end": i * 20 + len(self._MATCHED),
                "strand": "+",
                "fimo_score": 20.0,
                "fimo_p-value": self._P_IN_DB_ORDER[i],
                "matched_seq": self._MATCHED,
            }
            for i in order
        ])

    def _scan(self, monkeypatch, order, top_n, hits=None, sequence=None):
        import agenticcre.sdk.tools.jaspar_tools as jt_mod

        frame = self._hits(order) if hits is None else hits
        monkeypatch.setattr(
            jt_mod, "_load_jaspar_motifs", lambda db: {"MA0000.1_TF0": None}
        )
        monkeypatch.setattr(
            "grelu.interpret.motifs.scan_sequences", lambda **kw: frame
        )
        return jt.jaspar_scan(sequence or "ACGT" * 50, top_n=top_n)

    def test_truncation_keeps_the_lowest_p_values(self, monkeypatch):
        result = self._scan(monkeypatch, list(range(6)), top_n=3)

        assert [m["motif_id"] for m in result["motifs"]] == [
            "MA0001.1", "MA0003.1", "MA0000.1"
        ]
        assert [m["pvalue"] for m in result["motifs"]] == [
            pytest.approx(1e-7), pytest.approx(2e-6), pytest.approx(5e-5)
        ]

        returned = {m["motif_id"] for m in result["motifs"]}
        # MA0002.1 is the weakest hit in the frame (p = 9e-5) and sits
        # third in database order; MA0003.1 is the second strongest
        # (p = 2e-6) and sits fourth.
        assert "MA0002.1" not in returned
        assert "MA0003.1" in returned

    def test_result_is_stable_under_reordering_of_the_input_rows(
        self, monkeypatch
    ):
        """The same hits in a different row order must give the same
        answer, including which of the two hits tied at 5e-5 fills the
        last slot."""
        orders = [
            list(range(6)),
            list(reversed(range(6))),
            [4, 0, 5, 2, 1, 3],
        ]
        results = [
            [
                (m["motif_id"], m["pvalue"], m["start"])
                for m in self._scan(monkeypatch, order, top_n=3)["motifs"]
            ]
            for order in orders
        ]

        assert results[0] == results[1] == results[2]
        assert [r[0] for r in results[0]] == [
            "MA0001.1", "MA0003.1", "MA0000.1"
        ]

    def test_n_hits_before_top_n_still_reports_every_hit(self, monkeypatch):
        result = self._scan(monkeypatch, list(range(6)), top_n=3)
        assert result["n_motifs"] == 3
        assert result["n_hits_before_top_n"] == 6

    def test_no_hit_is_lost_when_top_n_exceeds_the_hit_count(
        self, monkeypatch
    ):
        result = self._scan(monkeypatch, list(range(6)), top_n=100)

        ids = [m["motif_id"] for m in result["motifs"]]
        assert ids == [
            "MA0001.1", "MA0003.1", "MA0000.1",
            "MA0004.1", "MA0005.1", "MA0002.1",
        ]
        assert result["unique_tfs"] == 6

        pvals = [m["pvalue"] for m in result["motifs"]]
        assert pvals == sorted(pvals)

    def test_rank_uses_the_reported_p_value_not_the_raw_one(
        self, monkeypatch
    ):
        """A FIMO zero is clamped to 4**-L before it is reported. For a
        5 bp match that is 4**-5 = 9.77e-4, which is weaker than the
        12 bp hit at 1e-6, so the clamped hit must not rank first."""
        pd = pytest.importorskip("pandas")
        frame = pd.DataFrame([
            {
                "motif": "MA0100.1_SHORT", "sequence": 0, "seq_idx": 0,
                "start": 0, "end": 5, "strand": "+", "fimo_score": 20.0,
                "fimo_p-value": 0.0, "matched_seq": "ACGTA",
            },
            {
                "motif": "MA0200.1_LONG", "sequence": 0, "seq_idx": 0,
                "start": 20, "end": 32, "strand": "+", "fimo_score": 18.0,
                "fimo_p-value": 1e-6, "matched_seq": self._MATCHED,
            },
        ])

        result = self._scan(monkeypatch, None, top_n=1, hits=frame)

        assert [m["motif_id"] for m in result["motifs"]] == ["MA0200.1"]
        assert result["motifs"][0]["pvalue"] == pytest.approx(1e-6)

    def test_a_count_above_n_motifs_does_not_show_that_top_n_cut(
        self, monkeypatch
    ):
        """``n_hits_before_top_n`` is the length of the hit frame. A hit over
        an N stays in that count and never reaches ``motifs``, so the count
        exceeds ``n_motifs`` here although ``top_n`` is above the hit count
        and every reportable hit came back."""
        result = self._scan(
            monkeypatch, list(range(6)), top_n=100, sequence=self._SEQ_WITH_N
        )

        assert {m["motif_id"] for m in result["motifs"]} == {
            "MA0000.1", "MA0002.1", "MA0003.1", "MA0004.1", "MA0005.1"
        }
        assert result["n_hits_before_top_n"] == 6
        assert result["n_motifs"] == 5
        assert result["n_hits_dropped_ambiguous_base"] == 1
        assert result["n_hits_before_top_n"] > result["n_motifs"]

    @pytest.mark.parametrize(
        "top_n, returned, n_unread",
        [
            pytest.param(
                100,
                ["MA0003.1", "MA0000.1", "MA0004.1", "MA0005.1", "MA0002.1"],
                0,
                id="cap_above_the_hit_count",
            ),
            pytest.param(
                5,
                ["MA0003.1", "MA0000.1", "MA0004.1", "MA0005.1", "MA0002.1"],
                0,
                id="cap_equal_to_the_reportable_hits",
            ),
            pytest.param(
                3,
                ["MA0003.1", "MA0000.1", "MA0004.1"],
                2,
                id="cap_stops_the_scan_early",
            ),
        ],
    )
    def test_n_hits_before_top_n_splits_into_returned_dropped_and_unread(
        self, monkeypatch, top_n, returned, n_unread
    ):
        """The docstring gives this identity, and a reader needs it to tell
        whether the cap stopped the scan:

            n_hits_before_top_n = n_motifs
                                  + n_hits_dropped_ambiguous_base
                                  + hits the cap left unread

        Row 1 is the strongest hit and sits over an N, so it is dropped
        first. The two weakest hits, rows 5 and 2, stay unread when the
        cap is 3."""
        result = self._scan(
            monkeypatch, list(range(6)), top_n=top_n, sequence=self._SEQ_WITH_N
        )

        assert [m["motif_id"] for m in result["motifs"]] == returned
        assert result["n_hits_before_top_n"] == 6
        assert result["n_hits_dropped_ambiguous_base"] == 1
        unread = (
            result["n_hits_before_top_n"]
            - result["n_motifs"]
            - result["n_hits_dropped_ambiguous_base"]
        )
        assert unread == n_unread
