"""
Issue #477 - tfmodisco_discover must name the method it actually ran.

The tool used to import ``grelu.interpret.tfmodisco``, a module gReLU 1.1.0 does
not ship. Every call therefore landed in the ImportError branch and returned
groups of identical 11-mers under the TF-MoDISco name, with no field marking the
result as a fallback.

These tests pin two things:
  1. The real path runs TF-MoDISco through modiscolite and says so.
  2. The fallback declares itself and does not call its output TF-MoDISco.
"""

import sys

import numpy as np
import pytest

from agenticcre.sdk.tools import tfmodisco_tools


BASES = "ACGT"
BASE_INDEX = {b: i for i, b in enumerate(BASES)}
MOTIF = "TGACGTCA"


def _planted_motif_data(n_seqs=40, seq_len=300, seed=0):
    """Sequences with one planted motif each, plus signed importance scores."""
    rng = np.random.default_rng(seed)
    scores = rng.normal(0.0, 0.05, size=(n_seqs, seq_len, 4)).astype("float32")
    sequences = []
    margin = max(1, min(40, (seq_len - len(MOTIF)) // 4))
    for i in range(n_seqs):
        seq = list(rng.choice(list(BASES), size=seq_len))
        pos = int(rng.integers(margin, seq_len - len(MOTIF) - margin))
        for j, base in enumerate(MOTIF):
            seq[pos + j] = base
            scores[i, pos + j, :] = -0.3
            scores[i, pos + j, BASE_INDEX[base]] = 1.0
        sequences.append("".join(seq))
    return sequences, scores


def _repeated_kmer_data(n_seqs=12, seq_len=200, hot_start=100):
    """Sequences built so the 11-mer fallback finds a cluster.

    The high-importance stretch stays under 10 percent of the sequence, because
    the fallback keeps only windows above the 90th importance percentile.
    """
    hot = "TGACGTCACGT"
    filler = "ACGT" * seq_len
    seq = filler[:hot_start] + hot + filler
    seq = seq[:seq_len]
    sequences = [seq for _ in range(n_seqs)]
    scores = np.zeros((n_seqs, seq_len, 4), dtype="float32")
    scores[:, hot_start:hot_start + len(hot), :] = 1.0
    return sequences, scores


def _no_modiscolite(monkeypatch):
    """Make ``import modiscolite`` fail, as on an install without it."""
    for name in list(sys.modules):
        if name == "modiscolite" or name.startswith("modiscolite."):
            monkeypatch.delitem(sys.modules, name, raising=False)
    monkeypatch.setitem(sys.modules, "modiscolite", None)
    monkeypatch.setitem(sys.modules, "modiscolite.tfmodisco", None)


class TestFallbackIsLabelled:
    """When TF-MoDISco cannot run, the payload must say so."""

    def test_fallback_names_itself_and_is_not_called_tfmodisco(self, monkeypatch):
        _no_modiscolite(monkeypatch)
        sequences, scores = _repeated_kmer_data()

        result = tfmodisco_tools.tfmodisco_discover(
            sequences=sequences,
            ism_scores=scores,
            min_seqlets=2,
            verbose=False,
        )

        assert result["fallback_used"] is True
        assert result["method"] == "exact_11mer_clusters"

        # The summary an agent copies into a report must name the 11-mers and
        # deny the TF-MoDISco run, not claim patterns were discovered.
        summary = result["summary"].lower()
        assert "11-mer" in summary, summary
        assert "tf-modisco did not run" in summary, summary

        # The note must deny it too, and must not tell the user to install
        # gReLU, which is installed and is not what is missing.
        note = result["note"].lower()
        assert "not tf-modisco motifs" in note, note
        assert "install grelu" not in note, note

    def test_fallback_patterns_are_not_named_like_tfmodisco_patterns(self, monkeypatch):
        _no_modiscolite(monkeypatch)
        sequences, scores = _repeated_kmer_data()

        result = tfmodisco_tools.tfmodisco_discover(
            sequences=sequences,
            ism_scores=scores,
            min_seqlets=2,
            verbose=False,
        )

        assert result["n_patterns"] > 0, "fixture should produce at least one 11-mer cluster"
        for pattern in result["patterns"]:
            assert pattern["method"] == "exact_11mer_clusters"
            assert pattern["pattern_id"].startswith("kmer_cluster_")


class TestRealPathIsReached:
    """With modiscolite present, TFMoDISco must actually be called."""

    def test_tfmodisco_is_called_and_reported(self, monkeypatch):
        calls = {}

        def fake_tfmodisco(one_hot, hypothetical_contribs, **kwargs):
            calls["one_hot"] = one_hot
            calls["contribs"] = hypothetical_contribs
            calls["kwargs"] = kwargs
            pattern = _FakePattern()
            return [pattern], None

        import modiscolite.tfmodisco as mtf

        monkeypatch.setattr(mtf, "TFMoDISco", fake_tfmodisco)

        sequences, scores = _planted_motif_data(n_seqs=4, seq_len=40)
        result = tfmodisco_tools.tfmodisco_discover(
            sequences=sequences,
            ism_scores=scores,
            min_seqlets=2,
            verbose=False,
        )

        assert calls, "TFMoDISco was never called"
        # modiscolite 2.4.0 sums contributions over axis 2, so it wants (N, L, 4).
        assert calls["one_hot"].shape == (4, 40, 4)
        assert calls["contribs"].shape == (4, 40, 4)

        assert result["fallback_used"] is False
        assert result["method"] == "tfmodisco_lite"
        assert result["n_patterns"] == 1
        assert result["patterns"][0]["method"] == "tfmodisco_lite"

    def test_tfmodisco_failure_is_not_silently_replaced_by_kmers(self, monkeypatch):
        def boom(one_hot, hypothetical_contribs, **kwargs):
            raise ValueError("synthetic modiscolite failure")

        import modiscolite.tfmodisco as mtf

        monkeypatch.setattr(mtf, "TFMoDISco", boom)

        sequences, scores = _planted_motif_data(n_seqs=4, seq_len=40)
        result = tfmodisco_tools.tfmodisco_discover(
            sequences=sequences,
            ism_scores=scores,
            min_seqlets=2,
            verbose=False,
        )

        assert "error" in result
        assert result["n_patterns"] == 0
        assert result["fallback_used"] is False
        assert result["method"] == "tfmodisco_lite"


class TestRealPathInputGuards:
    """TF-MoDISco needs one sequence length and a matching score array."""

    def test_ragged_sequences_report_an_error_not_a_pattern(self):
        scores = np.zeros((2, 40, 4), dtype="float32")
        result = tfmodisco_tools.tfmodisco_discover(
            sequences=["A" * 40, "A" * 30],
            ism_scores=scores,
            verbose=False,
        )
        assert "one length" in result["error"], result["error"]
        assert result["n_patterns"] == 0
        assert result["method"] is None

    def test_score_shape_mismatch_reports_an_error(self):
        result = tfmodisco_tools.tfmodisco_discover(
            sequences=["A" * 40, "C" * 40],
            ism_scores=np.zeros((2, 30, 4), dtype="float32"),
            verbose=False,
        )
        assert "shape" in result["error"], result["error"]
        assert result["n_patterns"] == 0
        assert result["method"] is None


class TestToolDescriptionsWarnAboutTheFallback:
    """An agent reads the description before it reads the payload."""

    def test_api_schema_description_names_the_fallback(self):
        schema = next(
            s for s in tfmodisco_tools.TFMODISCO_TOOL_SCHEMAS
            if s["name"] == "tfmodisco_discover"
        )
        description = schema["description"]
        assert "fallback_used" in description, description
        assert "exact_11mer_clusters" in description, description

    def test_mcp_description_names_the_fallback(self):
        from agenticcre.mcp.analysis_server import tfmodisco_discover_mcp

        description = tfmodisco_discover_mcp.description
        assert "fallback_used" in description, description
        assert "exact_11mer_clusters" in description, description


class _FakePattern:
    """Minimal stand-in for a modiscolite SeqletSet."""

    def __init__(self):
        length = 8
        self.sequence = np.zeros((length, 4), dtype="float32")
        for i, base in enumerate(MOTIF):
            self.sequence[i, BASE_INDEX[base]] = 1.0
        self.contrib_scores = self.sequence * 0.5
        self.hypothetical_contribs = self.sequence * 0.5
        self.seqlets = [_FakeSeqlet(0, 0, length), _FakeSeqlet(1, 5, 13)]


class _FakeSeqlet:
    def __init__(self, example_idx, start, end):
        self.example_idx = example_idx
        self.start = start
        self.end = end
        self.is_revcomp = False


@pytest.mark.slow
def test_real_modiscolite_run_recovers_planted_motif():
    """End-to-end: the real TF-MoDISco finds the motif that was planted."""
    pytest.importorskip("modiscolite")

    sequences, scores = _planted_motif_data(n_seqs=40, seq_len=300)
    result = tfmodisco_tools.tfmodisco_discover(
        sequences=sequences,
        ism_scores=scores,
        min_seqlets=10,
        verbose=False,
        modisco_kwargs={"min_metacluster_size": 20, "n_leiden_runs": 2},
    )

    assert result.get("error") is None, result.get("error")
    assert result["method"] == "tfmodisco_lite"
    assert result["fallback_used"] is False
    assert result["n_patterns"] >= 1
    consensus = " ".join(p["consensus"] for p in result["patterns"])
    assert MOTIF in consensus, f"planted motif not recovered: {consensus}"
