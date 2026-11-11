"""
Unit tests for ``fimo_scan`` (PR-E.2, D-7).

Covers:

1. Synthetic-motif integration: scan a sequence containing a planted
   match and assert exactly one match at the expected position.
2. Missing-database error: HOCOMOCO env var unset → helpful FileNotFoundError.
3. Coverage caveat: present in every response (per §3.2 of
   docs/reference/human-curation-review.md).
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


@pytest.fixture(params=["hocomoco_v12", "vierstra_v2"])
def local_meme_database(request, tmp_path, monkeypatch):
    env_var = f"AGENTICCRE_{request.param.upper()}_PWM_DIR"
    monkeypatch.setenv(env_var, str(tmp_path))
    return request.param


class TestFimoScanMemeDatabaseLoading:
    """A failed database load must not masquerade as biological no-hits."""

    def test_missing_directory_raises(self, local_meme_database, tmp_path, monkeypatch):
        from agenticcre.sdk.tools.comp_bio_tools import fimo_scan

        env_var = f"AGENTICCRE_{local_meme_database.upper()}_PWM_DIR"
        monkeypatch.setenv(env_var, str(tmp_path / "missing"))
        with pytest.raises(FileNotFoundError, match=env_var):
            fimo_scan("ACGT" * 10, motif_db=local_meme_database)

    def test_no_meme_files_raises(self, local_meme_database, tmp_path):
        from agenticcre.sdk.tools.comp_bio_tools import fimo_scan

        (tmp_path / "README.txt").write_text("No motif data installed yet.")
        with pytest.raises(FileNotFoundError, match="No .meme files") as excinfo:
            fimo_scan("ACGT" * 10, motif_db=local_meme_database)
        assert str(tmp_path) in str(excinfo.value)

    def test_all_malformed_files_raise(self, local_meme_database, tmp_path):
        from agenticcre.sdk.tools.comp_bio_tools import fimo_scan

        (tmp_path / "broken.meme").write_text("MEME version 4\nMOTIF broken\n")
        (tmp_path / "empty.meme").write_text("")
        with pytest.raises(ValueError, match="No readable MEME motifs") as excinfo:
            fimo_scan("ACGT" * 10, motif_db=local_meme_database)
        message = str(excinfo.value)
        assert str(tmp_path) in message
        assert "all 2 .meme files failed to load" in message
        assert "broken.meme" in message
        assert "No PWM data" in message

    def test_unreadable_file_raises(self, local_meme_database, tmp_path, monkeypatch):
        from agenticcre.sdk.tools.comp_bio_tools import fimo_scan

        meme_path = _write_test_pwm(tmp_path)
        read_text = Path.read_text

        def deny_motif_read(path, *args, **kwargs):
            if path == meme_path:
                raise PermissionError("fixture read denied")
            return read_text(path, *args, **kwargs)

        monkeypatch.setattr(Path, "read_text", deny_motif_read)
        with pytest.raises(ValueError, match="No readable MEME motifs") as excinfo:
            fimo_scan("ACGT" * 10, motif_db=local_meme_database)
        assert "PermissionError" in str(excinfo.value)
        assert meme_path.name in str(excinfo.value)

    def test_unreadable_directory_raises(
        self, local_meme_database, tmp_path, monkeypatch
    ):
        from agenticcre.sdk.tools.comp_bio_tools import fimo_scan

        iterdir = Path.iterdir

        def deny_directory_read(path):
            if path == tmp_path:
                raise PermissionError("fixture directory read denied")
            return iterdir(path)

        monkeypatch.setattr(Path, "iterdir", deny_directory_read)
        with pytest.raises(PermissionError, match="directory read denied"):
            fimo_scan("ACGT" * 10, motif_db=local_meme_database)

    def test_valid_motif_survives_a_malformed_file(self, local_meme_database, tmp_path):
        from agenticcre.sdk.tools.comp_bio_tools import fimo_scan

        _write_test_pwm(tmp_path)
        (tmp_path / "broken.meme").write_text("not a MEME motif")
        result = fimo_scan(
            "AAAAGGTTCAAA", motif_db=local_meme_database, p_threshold=1e-2
        )
        assert result["metadata"]["n_motifs_scanned"] == 1
        assert result["metadata"]["motif_db_is_real"] is True
        assert "error" not in result["metadata"]
        assert any(match["matched_sequence"] == "AGGTTC" for match in result["matches"])

    def test_valid_scan_with_no_matches_succeeds(self, local_meme_database, tmp_path):
        from agenticcre.sdk.tools.comp_bio_tools import fimo_scan

        _write_test_pwm(tmp_path)
        result = fimo_scan("C" * 40, motif_db=local_meme_database, p_threshold=1e-2)
        assert result["matches"] == []
        assert result["metadata"]["n_motifs_scanned"] == 1
        assert result["metadata"]["n_tests"] == 70
        assert result["metadata"]["motif_db_is_real"] is True
        assert "error" not in result["metadata"]

    @pytest.mark.parametrize("filter_kind", ["organism", "tf"])
    def test_filter_selecting_no_motifs_succeeds(
        self, local_meme_database, tmp_path, filter_kind
    ):
        from agenticcre.sdk.tools.comp_bio_tools import fimo_scan

        body = _TEST_PWM_AGGTTC
        if filter_kind == "organism":
            body = "# organism: human\n" + body
        _write_test_pwm(tmp_path, body=body)
        # The readable motif is counted before filtering, even with an
        # unreadable file alongside it.
        (tmp_path / "broken.meme").write_text("not a MEME motif")
        result = fimo_scan(
            "AAAAGGTTCAAA", motif_db=local_meme_database,
            tf_filter=["ABSENT_TF"] if filter_kind == "tf" else None,
        )
        assert result["matches"] == []
        assert result["metadata"]["n_motifs_scanned"] == 0
        assert result["metadata"]["n_tests"] == 0
        assert result["metadata"]["motif_db_is_real"] is True
        assert "error" not in result["metadata"]


class TestFimoScanCoverageCaveat:
    """§3.2 of docs/reference/human-curation-review.md is binding: coverage caveat MUST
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


# ---------------------------------------------------------------------------
# CisBP path + organism-aware default (revised §3.1, 2026-05-08)
# ---------------------------------------------------------------------------

# Minimal CisBP PFM file: two synthetic motifs in CellOracle's two-file
# format. Each motif has a planted "AGGTTC" consensus so the planted-match
# behaviour mirrors _TEST_PWM_AGGTTC above.
_TEST_CISBP_PFM = """>M_TEST_001
0.95 0.0167 0.0167 0.0166
0.0167 0.0167 0.95 0.0166
0.0167 0.0167 0.95 0.0166
0.0167 0.0167 0.0166 0.95
0.0167 0.0167 0.0166 0.95
0.0167 0.95 0.0167 0.0166
>M_TEST_002
0.95 0.0167 0.0167 0.0166
0.0167 0.0167 0.95 0.0166
0.0167 0.0167 0.95 0.0166
0.0167 0.0167 0.0166 0.95
0.0167 0.0167 0.0166 0.95
0.0167 0.95 0.0167 0.0166
"""

# Tab-separated; first motif maps to 2 paralogs, second to 1.
_TEST_CISBP_M2F = (
    "Motif\tFactor\tEvidence\tCurated\n"
    "M_TEST_001\tpax2a\tPBM\tN\n"
    "M_TEST_001\tpax2b\tPBM\tN\n"
    "M_TEST_002\ten2a\tPBM\tN\n"
)


def _write_cisbp_fixture(pwm_dir: Path, *, species: str = "Danio_rerio") -> None:
    """Write a minimal CisBP fixture in CellOracle's two-file format."""
    (pwm_dir / f"CisBP_ver2_{species}.pfm").write_text(_TEST_CISBP_PFM)
    (pwm_dir / f"CisBP_ver2_{species}.motif2factors.txt").write_text(
        _TEST_CISBP_M2F
    )


class TestFimoScanCisBP:
    """CisBP zebrafish path: PFM + motif2factors loader, paralog expansion."""

    def test_cisbp_finds_planted_match_with_paralog_expansion(
        self, tmp_path, monkeypatch
    ):
        """Planted 'AGGTTC' should match both paralog entries (pax2a, pax2b)
        for M_TEST_001 plus en2a for M_TEST_002 — proves motif2factors
        expansion makes each (motif, TF) pair independently filterable.
        """
        from agenticcre.sdk.tools.comp_bio_tools import fimo_scan

        _write_cisbp_fixture(tmp_path)
        monkeypatch.setenv("AGENTICCRE_CISBP_PWM_DIR", str(tmp_path))

        # Sequence with one "AGGTTC" planted at position 10.
        seq = "ACGTACGTAC" + "AGGTTC" + "ACGTACGTACGTACGTACGTACGTAC"
        result = fimo_scan(
            sequence=seq, motif_db="cisbp", organism="zebrafish",
            p_threshold=1e-2,
        )

        # Each of pax2a, pax2b, en2a should produce at least one hit
        # at position 10 (motif M_TEST_001 contributes pax2a + pax2b;
        # M_TEST_002 contributes en2a — same PWM, same hit).
        tf_hits = {m["tf_name"] for m in result["matches"]}
        assert {"pax2a", "pax2b", "en2a"}.issubset(tf_hits), (
            f"Expected pax2a/pax2b/en2a in matches; got {tf_hits}"
        )

        # Motif IDs are prefixed with "CisBP." per the loader contract.
        assert all(
            m["motif_id"].startswith("CisBP.")
            for m in result["matches"]
        )

    def test_cisbp_metadata_reports_default_flag_false_when_explicit(
        self, tmp_path, monkeypatch
    ):
        from agenticcre.sdk.tools.comp_bio_tools import fimo_scan

        _write_cisbp_fixture(tmp_path)
        monkeypatch.setenv("AGENTICCRE_CISBP_PWM_DIR", str(tmp_path))

        result = fimo_scan(
            sequence="ACGT" * 25, motif_db="cisbp", organism="zebrafish",
        )
        assert result["metadata"]["motif_db"] == "cisbp"
        assert result["metadata"]["motif_db_default"] is False

    def test_cisbp_rejected_for_human_organism(self, tmp_path, monkeypatch):
        """CisBP is zebrafish-only initially; explicit human/mouse calls
        raise ValueError with guidance per MOTIF_DB_ORGANISM_SUPPORT."""
        from agenticcre.sdk.tools.comp_bio_tools import fimo_scan

        _write_cisbp_fixture(tmp_path)
        monkeypatch.setenv("AGENTICCRE_CISBP_PWM_DIR", str(tmp_path))

        with pytest.raises(ValueError, match="cisbp"):
            fimo_scan(
                sequence="ACGT" * 25, motif_db="cisbp", organism="human",
            )

    def test_cisbp_missing_pfm_file_raises_helpful(self, tmp_path, monkeypatch):
        """No CisBP_ver2_Danio_rerio.pfm in the dir → FileNotFoundError
        that cites the expected filename and the env var."""
        from agenticcre.sdk.tools.comp_bio_tools import fimo_scan

        # Empty dir — env var set but no .pfm file present
        monkeypatch.setenv("AGENTICCRE_CISBP_PWM_DIR", str(tmp_path))

        with pytest.raises(FileNotFoundError, match="CisBP_ver2_Danio_rerio"):
            fimo_scan(
                sequence="ACGT" * 25, motif_db="cisbp", organism="zebrafish",
            )


class TestFimoScanOrganismAwareDefault:
    """Per revised §3.1 (2026-05-08): zebrafish→cisbp; human/mouse→jaspar_2024."""

    def test_zebrafish_default_resolves_to_cisbp(self, tmp_path, monkeypatch):
        from agenticcre.sdk.tools.comp_bio_tools import fimo_scan

        _write_cisbp_fixture(tmp_path)
        monkeypatch.setenv("AGENTICCRE_CISBP_PWM_DIR", str(tmp_path))

        # No motif_db argument — should pick CisBP for zebrafish.
        result = fimo_scan(sequence="ACGT" * 25, organism="zebrafish")

        assert result["metadata"]["motif_db"] == "cisbp"
        assert result["metadata"]["motif_db_default"] is True

    def test_human_default_resolves_to_jaspar_2024(self, monkeypatch):
        """Without invoking the real JASPAR scanner, we just verify the
        default resolution + the metadata flag. We mock the JASPAR
        delegate to return an empty result so the test stays hermetic."""
        from agenticcre.sdk.tools import comp_bio_tools

        captured: dict = {}

        def _mock_scan_via_jaspar(seq, p_threshold, organism, tf_filter):
            captured["called"] = True
            captured["organism"] = organism
            return {
                "matches": [],
                "metadata": {
                    "motif_db": "jaspar_2024",
                    "p_threshold": p_threshold,
                    "organism": organism,
                    "n_motifs_scanned": 0,
                    "n_matches": 0,
                    "sequence_length": len(seq),
                    "coverage_caveat": comp_bio_tools.COVERAGE_CAVEAT,
                },
            }

        monkeypatch.setattr(
            comp_bio_tools, "_scan_via_jaspar", _mock_scan_via_jaspar
        )

        result = comp_bio_tools.fimo_scan(
            sequence="ACGT" * 25, organism="human"
        )
        assert captured["called"]
        assert captured["organism"] == "human"
        assert result["metadata"]["motif_db"] == "jaspar_2024"
        assert result["metadata"]["motif_db_default"] is True

    def test_mouse_default_resolves_to_jaspar_2024(self, monkeypatch):
        from agenticcre.sdk.tools import comp_bio_tools

        captured: dict = {}

        def _mock_scan_via_jaspar(seq, p_threshold, organism, tf_filter):
            captured["organism"] = organism
            return {
                "matches": [],
                "metadata": {
                    "motif_db": "jaspar_2024",
                    "p_threshold": p_threshold,
                    "organism": organism,
                    "n_motifs_scanned": 0,
                    "n_matches": 0,
                    "sequence_length": len(seq),
                    "coverage_caveat": comp_bio_tools.COVERAGE_CAVEAT,
                },
            }

        monkeypatch.setattr(
            comp_bio_tools, "_scan_via_jaspar", _mock_scan_via_jaspar
        )

        result = comp_bio_tools.fimo_scan(
            sequence="ACGT" * 25, organism="mouse"
        )
        assert captured["organism"] == "mouse"
        assert result["metadata"]["motif_db"] == "jaspar_2024"
        assert result["metadata"]["motif_db_default"] is True

    def test_explicit_motif_db_overrides_default(self, tmp_path, monkeypatch):
        """Explicit motif_db must win over the organism-aware default,
        and motif_db_default flag must report False."""
        from agenticcre.sdk.tools.comp_bio_tools import fimo_scan

        # Set up HOCOMOCO so we can call it explicitly for zebrafish
        # (would normally default to cisbp).
        from tests.unit.test_fimo_scan import _write_test_pwm
        _write_test_pwm(tmp_path)
        monkeypatch.setenv("AGENTICCRE_HOCOMOCO_V12_PWM_DIR", str(tmp_path))

        result = fimo_scan(
            sequence="ACGT" * 25, motif_db="hocomoco_v12",
            organism="zebrafish", p_threshold=1e-2,
        )
        assert result["metadata"]["motif_db"] == "hocomoco_v12"
        assert result["metadata"]["motif_db_default"] is False
