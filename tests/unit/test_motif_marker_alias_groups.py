"""Marker matching in ``motif_validate_tools`` must not be a substring test.

``validate_motifs`` and ``compare_to_literature`` each held the same guard:

    normalized_name in m or m in normalized_name

The zebrafish notochord panel starts with the two-letter gene symbol ``ta``,
the old name for ``tbxta``. On the real 879-PWM JASPAR2024 CORE vertebrates
set that guard credited 23 PWM names as known notochord markers, each with
``relevance_score`` 1.0 and evidence "ZFIN, Stemple lab publications". Only
FOXA2, NOTO, Tbx6 and TBXT were genuine. GATA1-6, STAT1-6, TAL1 and DMRTA1/2
all collided on "ta".

The fix is normalized equality, widened only by a declared orthologue map,
``TF_ALIAS_GROUPS``. Equality alone would drop the cross-species matches that
``_normalize_tf_name`` cannot bridge, so the map carries them.

This file is ported from ``eabc7380`` on ``origin/cre-designbench``. Only the
``motif_validate_tools`` part of that commit is ported: ``main`` rewrote
``jaspar_tools``, ``comp_bio_tools`` and ``motif_window_tools`` on its own.

ANTI-VACUITY FLOOR. The end-to-end test asserts the scan ran and returned
more than 20 motifs before it grades any name, and asserts that genuine
markers that WERE scanned are still credited. Without both halves it passes
by crediting nobody.
"""

from __future__ import annotations

import pytest

#: The armA_L4 olig2 candidate, verbatim from that run's jaspar_scan call
#: (digest tool_call index 116, args.sequence, 200 bp).
REAL_SEQ = (
    "GCCGCGGCAGCCCCCAGTAAGTTACTGGCTGACTGAGGATACTTTGCAGCCGGGTGGTCCTTT"
    "GTCAGCAGGGGCTTCGCCTTACAAGGGGCTTTGTATTTGTAATCTGGGTACTCCTTCATGTGC"
    "AGCGCGCGAAGGCGCTTTGCTTCAACAATAAAGGGTCGCTTCTCCGCATCCCTCAACAGCATC"
    "CCCTCGGGGCC"
)

#: The only genuine notochord markers in JASPAR2024 CORE vertebrates.
#: Everything else the pre-patch substring test credited was a collision.
GENUINE_NOTOCHORD_TFS = {"FOXA2", "NOTO", "Tbx6", "TBXT"}


class TestMarkerMatchIsNotSubstring:

    def test_stat3_is_not_a_notochord_marker(self):
        """STAT3 contains "ta" and is not a notochord marker."""
        from agenticcre.sdk.tools.motif_validate_tools import validate_motifs

        result = validate_motifs(
            [{"tf_name": "STAT3"}], "notochord", "zebrafish", query_zfin=False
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
            query_zfin=False,
        )
        credited = {m["tf_name"] for m in result["validated_motifs"]}
        assert credited == set(), f"fabricated notochord markers: {credited}"

    def test_compare_to_literature_uses_the_same_guard(self):
        """The second copy of the guard lives in ``compare_to_literature``.

        Fixing only ``validate_motifs`` moves the defect instead of removing
        it.
        """
        from agenticcre.sdk.tools.motif_validate_tools import compare_to_literature

        result = compare_to_literature("STAT3", "notochord", "zebrafish")
        assert result["is_known_marker"] is False, result
        assert result["evidence_source"] == "No direct evidence"

    def test_declared_aliases_still_match(self):
        """``_normalize_tf_name`` only lowercases, so equality alone drops
        TBXT against the zebrafish marker ``tbxta``. The orthologue map is
        what keeps that match, and it is the only partial matching allowed.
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
                [{"tf_name": "TBXT"}], "notochord", "zebrafish", query_zfin=False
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
                    [{"tf_name": name}], "notochord", "zebrafish", query_zfin=False
                )["validated_motifs"]
            }
            assert credited == {name}, (
                f"{name!r} is a real notochord marker and must stay "
                f"matchable; got {credited}"
            )

    def test_real_pwm_names_do_not_fabricate_notochord_markers(self):
        """End to end, on the path the committed artifact uses:
        ``examples/tbxta/03_motif_analysis.py`` sets
        ``TARGET_CELLTYPE='notochord'`` and pipes ``jaspar_scan()['motifs']``
        straight into ``validate_motifs``.
        """
        pytest.importorskip("grelu", reason="real-PWM scan needs the gReLU env")
        pytest.importorskip("pyjaspar", reason="JASPAR PWMs come from pyjaspar")

        from agenticcre.sdk.tools.jaspar_tools import jaspar_scan
        from agenticcre.sdk.tools.motif_validate_tools import validate_motifs

        scan = jaspar_scan(REAL_SEQ, pval_threshold=1e-3, top_n=10_000)

        # Anti-vacuity floor. Refuse to grade hits from a scan that did not run.
        assert "error" not in scan, scan.get("error")
        assert scan.get("n_motifs_in_db", 0) > 100, (
            "A real JASPAR CORE vertebrates scan loads hundreds of PWMs; got "
            f"n_motifs_in_db={scan.get('n_motifs_in_db')!r}. Every assertion "
            "about hits below would be vacuous."
        )

        motifs = scan["motifs"]
        assert len(motifs) > 20, (
            "the scan returned too few motifs for this test to mean "
            f"anything ({len(motifs)}); it would pass by scanning nothing"
        )

        result = validate_motifs(
            motifs,
            target_celltype="notochord",
            species="zebrafish",
            query_zfin=False,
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
