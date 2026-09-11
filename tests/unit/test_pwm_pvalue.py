"""
Blocker B1(c): the ``fimo_scan`` PWM null model must not return p = 0, and
it must declare that no FDR is applied and that the background is uniform.

The original defect: ``_pwm_pvalue_approx`` sized its score-distribution
array from the summed float extrema of the PWM, then shifted rows with
``np.roll`` and zeroed whatever rolled past the end. Per-row rounding
accumulated upward, so for a length-10 PWM the top bins rolled off the end
of the array and lost their mass. The best possible 10-mer therefore
scored ``p = 0.0`` exactly, against a true floor of ``4 ** -10``.

These tests validate the replacement against brute-force enumeration of
every L-mer, which is the only check that separates a corrected
distribution from a clamp bolted onto a still-broken one.
"""

from __future__ import annotations

import itertools

import numpy as np
import pytest

from agenticcre.sdk.tools import comp_bio_tools as cbt

_BASES = "ACGT"
_IDX = {b: i for i, b in enumerate(_BASES)}


def _make_pwm(consensus: str, peak: float = 0.99) -> np.ndarray:
    """A PWM with probability ``peak`` on each consensus base."""
    pwm = np.full((len(consensus), 4), (1.0 - peak) / 3.0)
    for i, b in enumerate(consensus):
        pwm[i, _IDX[b]] = peak
    return pwm


def _brute_force_pvalue(log_odds: np.ndarray, window: np.ndarray) -> float:
    """
    Exact p-value by enumerating all 4**L L-mers: the fraction scoring at
    least the observed. O(4**L), so only for short L.
    """
    L = log_odds.shape[0]
    pos = np.arange(L)
    observed = log_odds[pos, window].sum()
    n_ge = 0
    for combo in itertools.product(range(4), repeat=L):
        if log_odds[pos, np.array(combo)].sum() >= observed - 1e-12:
            n_ge += 1
    return n_ge / (4.0 ** L)


class TestNullDistributionIsExact:
    """The discrete null must be a probability distribution, and its tail
    must match brute-force enumeration."""

    @pytest.mark.parametrize("consensus", ["ACGT", "AAGG", "ACGTAC"])
    def test_survival_function_is_well_formed(self, consensus):
        log_odds = cbt._pwm_log_odds(_make_pwm(consensus))
        row_bins, sf = cbt._pwm_score_null(log_odds)

        # sf[0] must be 1: every L-mer scores at least the minimum.
        assert sf[0] == pytest.approx(1.0, abs=1e-9)
        # Monotone non-increasing.
        assert np.all(np.diff(sf) <= 1e-12)
        # Strictly positive everywhere: no mass was discarded off the end,
        # which is exactly what the old np.roll implementation did.
        assert sf.min() > 0.0
        # The top bin holds at least one L-mer's worth of probability.
        assert sf[-1] >= cbt._pvalue_floor(len(consensus)) - 1e-18
        # Every window's index lands inside the support.
        max_idx = int(row_bins.max(axis=1).sum())
        assert max_idx == sf.size - 1

    @pytest.mark.parametrize("consensus", ["ACGT", "ACGTA", "AAGGCC"])
    def test_tail_matches_brute_force_enumeration(self, consensus):
        """Enumerate all 4**L L-mers and compare, for every L-mer of a
        representative sample, the DP tail against the true fraction."""
        L = len(consensus)
        log_odds = cbt._pwm_log_odds(_make_pwm(consensus))
        row_bins, sf = cbt._pwm_score_null(log_odds)

        # Sample windows across the score range: the consensus, the
        # anti-consensus, and every single-base mismatch.
        windows = [np.array([_IDX[b] for b in consensus])]
        windows.append(np.array([(_IDX[b] + 2) % 4 for b in consensus]))
        for i in range(L):
            w = windows[0].copy()
            w[i] = (w[i] + 1) % 4
            windows.append(w)

        for w in windows:
            dp = cbt._pwm_pvalue_from_null(row_bins, sf, w)
            truth = _brute_force_pvalue(log_odds, w)
            # The DP floors each row, so its p-value is an upper bound on
            # the truth. It must not be anti-conservative, and it must not
            # be loose: within a factor of 2 of the exact answer.
            assert dp >= truth - 1e-15, (
                f"{consensus}: DP p={dp:.3e} is below the true "
                f"p={truth:.3e} — anti-conservative"
            )
            assert dp <= max(truth * 2.0, cbt._pvalue_floor(L) * 2.0), (
                f"{consensus}: DP p={dp:.3e} far above true p={truth:.3e}"
            )

    def test_consensus_of_a_sharp_pwm_is_the_unique_maximum(self):
        """4**-L is the right answer here, not merely the clamp: the
        consensus is the only 6-mer attaining the top score, so brute
        force must agree."""
        consensus = "ACGTAC"
        log_odds = cbt._pwm_log_odds(_make_pwm(consensus))
        row_bins, sf = cbt._pwm_score_null(log_odds)
        w = np.array([_IDX[b] for b in consensus])

        assert _brute_force_pvalue(log_odds, w) == pytest.approx(4.0 ** -6)
        assert cbt._pwm_pvalue_from_null(row_bins, sf, w) == pytest.approx(
            4.0 ** -6
        )

    def test_intermediate_scores_are_not_pinned_to_the_floor(self):
        """A clamp-only 'fix' would push many windows to 4**-L. Real
        intermediate p-values must sit strictly between the floor and 1."""
        consensus = "ACGTACGTAC"
        log_odds = cbt._pwm_log_odds(_make_pwm(consensus))
        row_bins, sf = cbt._pwm_score_null(log_odds)
        floor = cbt._pvalue_floor(10)

        base = np.array([_IDX[b] for b in consensus])
        ps = []
        for n_mismatch in range(0, 6):
            w = base.copy()
            for i in range(n_mismatch):
                w[i] = (w[i] + 1) % 4
            ps.append(cbt._pwm_pvalue_from_null(row_bins, sf, w))

        assert ps[0] == pytest.approx(floor)
        for p in ps[1:]:
            assert floor < p < 1.0, f"p={p!r} pinned to the floor or to 1"
        # More mismatches must not be more significant.
        assert ps == sorted(ps), f"p-values are not monotone in score: {ps}"
        # And they must span orders of magnitude, not cluster at the floor.
        assert ps[-1] / ps[0] > 1e3


class TestPValueCannotBeZero:
    """The load-bearing guarantee of blocker B1(c)."""

    @pytest.mark.parametrize("length", [1, 2, 5, 10, 15, 25, 30])
    def test_best_kmer_of_any_length_is_at_least_the_floor(self, length):
        consensus = ("ACGT" * 10)[:length]
        log_odds = cbt._pwm_log_odds(_make_pwm(consensus))
        row_bins, sf = cbt._pwm_score_null(log_odds)
        w = np.array([_IDX[b] for b in consensus])

        p = cbt._pwm_pvalue_from_null(row_bins, sf, w)
        assert p > 0.0
        assert p >= cbt._pvalue_floor(length)
        assert p <= 1.0

    def test_float_entry_point_is_also_never_zero(self):
        """``_pwm_pvalue_approx(log_odds, score)`` is the call that used to
        return 0.0 for the best 10-mer of a length-10 PWM."""
        log_odds = cbt._pwm_log_odds(_make_pwm("ACGTACGTAC"))
        best = float(log_odds.max(axis=1).sum())

        p = cbt._pwm_pvalue_approx(log_odds, best)
        assert p > 0.0
        assert p >= cbt._pvalue_floor(10)
        # Even a score above the attainable maximum stays >= the floor.
        assert cbt._pwm_pvalue_approx(log_odds, best + 100.0) >= cbt._pvalue_floor(10)
        # And the minimum score gives p = 1.
        worst = float(log_odds.min(axis=1).sum())
        assert cbt._pwm_pvalue_approx(log_odds, worst) == pytest.approx(1.0)

    def test_degenerate_pwm_does_not_crash_or_return_zero(self):
        """A flat PWM has a single-point score distribution."""
        flat = np.full((6, 4), 0.25)
        log_odds = cbt._pwm_log_odds(flat)
        row_bins, sf = cbt._pwm_score_null(log_odds)
        w = np.zeros(6, dtype=int)

        p = cbt._pwm_pvalue_from_null(row_bins, sf, w)
        assert p == pytest.approx(1.0)
        assert cbt._pwm_pvalue_approx(log_odds, 0.0) == pytest.approx(1.0)

    def test_scan_never_emits_a_zero_p_value(self):
        """End-to-end through the scanner on a planted perfect match."""
        consensus = "ACGTACGTAC"
        motifs = [
            {
                "motif_id": "TEST.M1",
                "tf_name": "TESTTF",
                "organism": "zebrafish",
                "pwm": _make_pwm(consensus),
            }
        ]
        seq = "TTTTT" + consensus + "TTTTT" + consensus + "GGGGG"
        matches = cbt._scan_with_pwms(seq, motifs, p_threshold=1e-2)

        assert matches, "planted consensus should be recovered"
        for m in matches:
            assert m["p_value"] > 0.0
            assert m["p_value"] >= cbt._pvalue_floor(len(consensus))
            assert m["p_value"] <= 1e-2
        # Both planted copies found on the forward strand.
        forward = [
            m for m in matches
            if m["strand"] == "+" and m["matched_sequence"] == consensus
        ]
        assert len(forward) == 2


class TestFimoScanDeclaresItsStatisticalLimits:
    """Docstring alone is not enough — the payload a caller reads must say
    it too."""

    def _scan(self, tmp_path, monkeypatch, **kw):
        from tests.unit.test_fimo_scan import _write_test_pwm

        _write_test_pwm(tmp_path)
        monkeypatch.setenv("AGENTICCRE_HOCOMOCO_V12_PWM_DIR", str(tmp_path))
        return cbt.fimo_scan(
            sequence=kw.pop("sequence", "AAA" + "AGGTTC" + "GGG"),
            motif_db="hocomoco_v12",
            p_threshold=kw.pop("p_threshold", 1e-2),
            **kw,
        )

    def test_no_fdr_is_declared_in_the_payload(self, tmp_path, monkeypatch):
        md = self._scan(tmp_path, monkeypatch)["metadata"]

        assert md["multiple_testing_correction"] == "none"
        assert md["n_tests"] > 0
        caveat = md["statistics_caveat"].lower()
        assert "uncorrected" in caveat
        assert "benjamini" in caveat or "fdr" in caveat

    def test_uniform_background_is_declared_in_the_payload(
        self, tmp_path, monkeypatch
    ):
        md = self._scan(tmp_path, monkeypatch)["metadata"]

        background = md["background_model"].lower()
        assert "uniform" in background
        assert "0.25" in md["background_model"]
        assert "gc" in md["statistics_caveat"].lower()
        assert md["p_value_basis"]

    def test_no_fdr_is_declared_in_the_docstring(self):
        doc = cbt.fimo_scan.__doc__ or ""
        low = doc.lower()
        assert "multiple_testing_correction" in doc
        assert "uniform" in low
        assert "fdr" in low or "multiple-testing" in low

    def test_n_tests_counts_motifs_positions_and_strands(
        self, tmp_path, monkeypatch
    ):
        """A caller must be able to Bonferroni-correct without guessing."""
        sequence = "AAA" + "AGGTTC" + "GGGGGGGGGG"
        result = self._scan(tmp_path, monkeypatch, sequence=sequence)
        md = result["metadata"]

        # The fixture PWM is 6 bp; windows = len(seq) - 6 + 1, two strands.
        expected = md["n_motifs_scanned"] * (len(sequence) - 6 + 1) * 2
        assert md["n_tests"] == expected

    def test_p_value_floor_is_reported(self, tmp_path, monkeypatch):
        md = self._scan(tmp_path, monkeypatch)["metadata"]
        # 6 bp fixture PWM -> 4**-6.
        assert md["p_value_floor"] == pytest.approx(4.0 ** -6)

    def test_caveat_survives_the_jaspar_delegation(self, monkeypatch):
        """The JASPAR path must carry the same declarations."""
        import agenticcre.sdk.tools.jaspar_tools as jt_mod

        monkeypatch.setattr(
            jt_mod,
            "jaspar_scan",
            lambda **kw: {
                "motifs": [],
                "n_motifs": 0,
                "n_motifs_in_db": 879,
                "unique_tfs": 0,
                "database": "JASPAR2024_CORE_vertebrates",
                "database_is_real": True,
                "p_values_available": True,
            },
        )
        md = cbt.fimo_scan(sequence="ACGT" * 25, organism="human")["metadata"]

        assert md["multiple_testing_correction"] == "none"
        assert md["statistics_caveat"] == cbt.STATISTICS_CAVEAT
        assert "uniform" in md["background_model"].lower()
        assert md["n_tests"] == 879 * 100 * 2
