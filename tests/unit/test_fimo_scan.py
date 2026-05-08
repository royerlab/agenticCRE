"""
Unit tests for ``fimo_scan`` (PR-E.2, D-7).

Covers:

1. Synthetic-motif integration: scan a sequence containing a planted
   match and assert exactly one match at the expected position.
2. Missing-database error: HOCOMOCO env var unset → helpful FileNotFoundError.
3. Coverage caveat: present in every response (per §3.2 of
   docs/status/human-curation-review.md).
4. TF filter: subset to a list of TFs.
5. Return-schema validity: every match has the documented keys.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

import pytest


# ---------------------------------------------------------------------------
# Helpers / fixtures
# ---------------------------------------------------------------------------

#: Single-TF test PWM with strong AGGTTC consensus (probability ~0.95
#: at the consensus base, ~0.017 elsewhere). Sufficient for an exact
#: planted match to score well above threshold.
_TEST_PWM_AGGTTC = """MEME version 4

ALPHABET= ACGT

MOTIF MA9999.1 PAX2

letter-probability matrix: alength= 4 w= 6 nsites= 100 E= 0
0.95 0.0167 0.0167 0.0166
0.0167 0.0167 0.95 0.0166
0.0167 0.0167 0.95 0.0166
0.0167 0.0167 0.0166 0.95
0.0167 0.0167 0.0166 0.95
0.0167 0.95 0.0167 0.0166
"""


def _write_test_pwm(
    pwm_dir: Path,
    *,
    tf_name: str = "PAX2",
    motif_id: str = "MA9999.1",
    body: Optional[str] = None,
) -> Path:
    """Write a synthetic .meme file in ``pwm_dir`` and return its path."""
    text = body if body is not None else _TEST_PWM_AGGTTC
    text = text.replace("MOTIF MA9999.1 PAX2", f"MOTIF {motif_id} {tf_name}")
    p = pwm_dir / f"{motif_id}.meme"
    p.write_text(text)
    return p


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestFimoScanSyntheticMotif:
    """Plant a known motif in a sequence and assert it is recovered."""

    def test_planted_motif_is_recovered(self, tmp_path, monkeypatch):
        """A sequence containing the AGGTTC consensus produces ≥1 match."""
        from agenticcre.sdk.tools.comp_bio_tools import fimo_scan

        _write_test_pwm(tmp_path)
        monkeypatch.setenv("AGENTICCRE_HOCOMOCO_V12_PWM_DIR", str(tmp_path))

        # Plant AGGTTC at position 10; 30bp sequence with N flanks
        sequence = "AAAAAAAAAA" + "AGGTTC" + "AAAAAAAAAAAAAA"
        result = fimo_scan(
            sequence=sequence,
            motif_db="hocomoco_v12",
            p_threshold=1e-2,
        )

        # At least one match should be at position 10 with score > 0.
        positions = [m["position"] for m in result["matches"]]
        assert 10 in positions, (
            f"Expected planted match at position 10; got {positions}"
        )
        m = next(m for m in result["matches"] if m["position"] == 10)
        assert m["matched_sequence"] == "AGGTTC"
        assert m["strand"] == "+"
        assert m["score"] > 0
        assert m["p_value"] <= 1e-2

    def test_match_count_when_two_planted(self, tmp_path, monkeypatch):
        """Two planted AGGTTC instances yield ≥2 forward-strand matches."""
        from agenticcre.sdk.tools.comp_bio_tools import fimo_scan

        _write_test_pwm(tmp_path)
        monkeypatch.setenv("AGENTICCRE_HOCOMOCO_V12_PWM_DIR", str(tmp_path))

        sequence = "TTT" + "AGGTTC" + "AAAA" + "AGGTTC" + "GGG"
        result = fimo_scan(
            sequence=sequence,
            motif_db="hocomoco_v12",
            p_threshold=1e-2,
        )
        forward = [
            m for m in result["matches"]
            if m["strand"] == "+" and m["matched_sequence"] == "AGGTTC"
        ]
        assert len(forward) == 2


class TestFimoScanMissingData:
    """When the HOCOMOCO PWM dir is unset, error should be helpful."""

    def test_missing_env_var_raises(self, monkeypatch):
        from agenticcre.sdk.tools.comp_bio_tools import fimo_scan

        monkeypatch.delenv(
            "AGENTICCRE_HOCOMOCO_V12_PWM_DIR", raising=False,
        )

        with pytest.raises(FileNotFoundError) as excinfo:
            fimo_scan("ACGT" * 25, motif_db="hocomoco_v12")

        msg = str(excinfo.value)
        assert "AGENTICCRE_HOCOMOCO_V12_PWM_DIR" in msg
        assert "hocomoco" in msg.lower()
        # Should hint at JASPAR alternative.
        assert "jaspar" in msg.lower()

    def test_missing_vierstra_env_var_raises(self, monkeypatch):
        from agenticcre.sdk.tools.comp_bio_tools import fimo_scan

        monkeypatch.delenv(
            "AGENTICCRE_VIERSTRA_V2_PWM_DIR", raising=False,
        )

        with pytest.raises(FileNotFoundError) as excinfo:
            fimo_scan("ACGT" * 25, motif_db="vierstra_v2")

        assert "AGENTICCRE_VIERSTRA_V2_PWM_DIR" in str(excinfo.value)


class TestFimoScanCoverageCaveat:
    """§3.2 of human-curation-review.md is binding: coverage caveat MUST
    be present in every response, regardless of motif_db."""

    def test_caveat_present_hocomoco(self, tmp_path, monkeypatch):
        from agenticcre.sdk.tools.comp_bio_tools import fimo_scan

        _write_test_pwm(tmp_path)
        monkeypatch.setenv("AGENTICCRE_HOCOMOCO_V12_PWM_DIR", str(tmp_path))

        result = fimo_scan(
            sequence="ACGT" * 50, motif_db="hocomoco_v12",
        )
        caveat = result["metadata"]["coverage_caveat"]
        assert caveat
        assert "absence" in caveat.lower()
        assert "binding" in caveat.lower() or "bind" in caveat.lower()

    def test_caveat_mentions_jaspar_gaps(self, tmp_path, monkeypatch):
        """Caveat should tell the agent that JASPAR2024 lacks OTX/EN/GBX/etc."""
        from agenticcre.sdk.tools.comp_bio_tools import COVERAGE_CAVEAT

        text = COVERAGE_CAVEAT.lower()
        for marker in ("otx", "jaspar2024", "hocomoco"):
            assert marker in text, f"Expected {marker!r} in coverage_caveat"


class TestFimoScanTfFilter:
    """tf_filter restricts the returned matches to a TF subset."""

    def test_tf_filter_keeps_only_named_tfs(self, tmp_path, monkeypatch):
        from agenticcre.sdk.tools.comp_bio_tools import fimo_scan

        # Two PWMs with different TF names
        _write_test_pwm(tmp_path, tf_name="PAX2", motif_id="MA0001.1")
        _write_test_pwm(tmp_path, tf_name="GATA1", motif_id="MA0002.1")
        monkeypatch.setenv("AGENTICCRE_HOCOMOCO_V12_PWM_DIR", str(tmp_path))

        sequence = "AAA" + "AGGTTC" + "GGG" + "AGGTTC" + "TTT"
        result = fimo_scan(
            sequence=sequence,
            motif_db="hocomoco_v12",
            p_threshold=1e-2,
            tf_filter=["PAX2"],
        )
        tf_names = {m["tf_name"] for m in result["matches"]}
        assert tf_names <= {"PAX2"}, (
            f"tf_filter=['PAX2'] should drop GATA1 hits; got {tf_names}"
        )
        # And the post-filter motif count reflects only the surviving TF.
        assert result["metadata"]["n_motifs_scanned"] == 1


class TestFimoScanReturnSchema:
    """Every match has the documented keys (per the binding return schema)."""

    REQUIRED_MATCH_KEYS = {
        "motif_id",
        "tf_name",
        "position",
        "strand",
        "score",
        "p_value",
        "matched_sequence",
    }
    REQUIRED_METADATA_KEYS = {
        "motif_db",
        "p_threshold",
        "organism",
        "n_motifs_scanned",
        "n_matches",
        "sequence_length",
        "coverage_caveat",
    }

    def test_match_keys_present(self, tmp_path, monkeypatch):
        from agenticcre.sdk.tools.comp_bio_tools import fimo_scan

        _write_test_pwm(tmp_path)
        monkeypatch.setenv("AGENTICCRE_HOCOMOCO_V12_PWM_DIR", str(tmp_path))

        sequence = "AAA" + "AGGTTC" + "GGG"
        result = fimo_scan(
            sequence=sequence, motif_db="hocomoco_v12", p_threshold=1e-2,
        )
        assert result["matches"], "Expected ≥1 planted match"
        for m in result["matches"]:
            missing = self.REQUIRED_MATCH_KEYS - set(m.keys())
            assert not missing, f"Match missing keys: {missing}"
            assert isinstance(m["position"], int)
            assert m["strand"] in ("+", "-")

    def test_metadata_keys_present(self, tmp_path, monkeypatch):
        from agenticcre.sdk.tools.comp_bio_tools import fimo_scan

        _write_test_pwm(tmp_path)
        monkeypatch.setenv("AGENTICCRE_HOCOMOCO_V12_PWM_DIR", str(tmp_path))

        result = fimo_scan(
            sequence="ACGT" * 25, motif_db="hocomoco_v12", p_threshold=1e-2,
        )
        missing = self.REQUIRED_METADATA_KEYS - set(result["metadata"].keys())
        assert not missing, f"Metadata missing keys: {missing}"


class TestFimoScanInvalidInput:
    """Invalid sequences / motif_dbs raise ValueError (not silent failure)."""

    def test_invalid_motif_db_raises(self):
        from agenticcre.sdk.tools.comp_bio_tools import fimo_scan

        with pytest.raises(ValueError):
            fimo_scan("ACGT" * 50, motif_db="not_a_real_db")

    def test_invalid_sequence_raises(self, tmp_path, monkeypatch):
        from agenticcre.sdk.tools.comp_bio_tools import fimo_scan

        _write_test_pwm(tmp_path)
        monkeypatch.setenv("AGENTICCRE_HOCOMOCO_V12_PWM_DIR", str(tmp_path))

        with pytest.raises(ValueError):
            fimo_scan("ACGTXYZ", motif_db="hocomoco_v12")
