"""
Issue #477 - tfmodisco_discover must name the method it actually ran.

The tool used to import ``grelu.interpret.tfmodisco``, a module gReLU 1.1.0 does
not ship. Every call therefore landed in the ImportError branch and returned
groups of identical 11-mers under the TF-MoDISco name, with no field marking the
result as a fallback.

These tests pin four things:
  1. The real path runs TF-MoDISco through modiscolite and says so.
  2. The fallback declares itself and does not call its output TF-MoDISco.
  3. TF-MoDISco runs at a min_metacluster_size that finds patterns on the input
     this tool is called with, and a caller can change it.
  4. The method label survives into interpret_tfmodisco_results, which is the
     payload that lands in a report.

modiscolite ships with the grelu extra, not with dev, so CI installs it
nowhere. A test that touches the installed package carries
``pytest.importorskip("modiscolite")`` at the point of use. The tests that only
need the call to happen inject a stand-in module into ``sys.modules`` instead,
so the method-label contract stays covered on a plain-pip install.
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


class _FakeModiscoliteModule:
    """Stand-in for ``modiscolite.tfmodisco``, placed in ``sys.modules``.

    ``from modiscolite.tfmodisco import TFMoDISco`` returns a module already in
    ``sys.modules`` without importing the parent package, so this works on an
    install that has no modiscolite at all.
    """

    def __init__(self, tfmodisco):
        self.TFMoDISco = tfmodisco


def _fake_modiscolite(monkeypatch, tfmodisco):
    """Route the tool's TF-MoDISco call to ``tfmodisco``, installed or not."""
    monkeypatch.setitem(
        sys.modules, "modiscolite.tfmodisco", _FakeModiscoliteModule(tfmodisco)
    )


def _recording_tfmodisco(calls):
    """A TFMoDISco stand-in that records its arguments and returns one pattern."""

    def tfmodisco(one_hot, hypothetical_contribs, **kwargs):
        calls["one_hot"] = one_hot
        calls["contribs"] = hypothetical_contribs
        calls["kwargs"] = kwargs
        return [_FakePattern()], None

    return tfmodisco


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

        pytest.importorskip("modiscolite")  # grelu extra only; absent in plain-pip CI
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

        pytest.importorskip("modiscolite")  # grelu extra only; absent in plain-pip CI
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


class TestRealPathRunsWithoutModiscoliteInstalled:
    """The same contract, on an install that has no modiscolite.

    The two tests above monkeypatch the installed package and skip in CI. These
    inject a stand-in module, so the labels and the TF-MoDISco settings stay
    under test on a plain ``pip install -e .[dev]``.
    """

    def test_labels_name_tfmodisco_when_tfmodisco_ran(self, monkeypatch):
        calls = {}
        _fake_modiscolite(monkeypatch, _recording_tfmodisco(calls))

        sequences, scores = _planted_motif_data(n_seqs=4, seq_len=40)
        result = tfmodisco_tools.tfmodisco_discover(
            sequences=sequences,
            ism_scores=scores,
            min_seqlets=2,
            verbose=False,
        )

        assert calls, "TFMoDISco was never called"
        assert calls["one_hot"].shape == (4, 40, 4)
        assert calls["contribs"].shape == (4, 40, 4)
        assert result["fallback_used"] is False
        assert result["method"] == "tfmodisco_lite"
        assert result["n_patterns"] == 1
        assert result["patterns"][0]["method"] == "tfmodisco_lite"

    def test_failure_is_not_silently_replaced_by_kmers(self, monkeypatch):
        def boom(one_hot, hypothetical_contribs, **kwargs):
            raise ValueError("synthetic modiscolite failure")

        _fake_modiscolite(monkeypatch, boom)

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


class TestMinMetaclusterSizeIsUsable:
    """modiscolite's own default of 100 returns nothing on this tool's input.

    Measured on modiscolite 2.4.0 with 40 sequences of 300 bp carrying one
    planted motif: 0 patterns at 100, 1 pattern at 20.
    """

    def test_the_default_is_below_the_modiscolite_default(self):
        assert tfmodisco_tools.DEFAULT_MIN_METACLUSTER_SIZE == 20

    def test_the_default_reaches_tfmodisco(self, monkeypatch):
        calls = {}
        _fake_modiscolite(monkeypatch, _recording_tfmodisco(calls))

        sequences, scores = _planted_motif_data(n_seqs=4, seq_len=40)
        result = tfmodisco_tools.tfmodisco_discover(
            sequences=sequences,
            ism_scores=scores,
            verbose=False,
        )

        expected = tfmodisco_tools.DEFAULT_MIN_METACLUSTER_SIZE
        assert calls["kwargs"]["min_metacluster_size"] == expected
        assert result["modisco_kwargs"]["min_metacluster_size"] == expected

    def test_a_caller_can_change_it(self, monkeypatch):
        calls = {}
        _fake_modiscolite(monkeypatch, _recording_tfmodisco(calls))

        sequences, scores = _planted_motif_data(n_seqs=4, seq_len=40)
        tfmodisco_tools.tfmodisco_discover(
            sequences=sequences,
            ism_scores=scores,
            min_metacluster_size=7,
            verbose=False,
        )

        assert calls["kwargs"]["min_metacluster_size"] == 7

    def test_an_mcp_caller_can_set_it(self):
        """An MCP caller sees only the schema, so the parameter must be in it."""
        schema = next(
            s for s in tfmodisco_tools.TFMODISCO_TOOL_SCHEMAS
            if s["name"] == "tfmodisco_discover"
        )
        assert "min_metacluster_size" in schema["input_schema"]["properties"]

        from agenticcre.mcp.analysis_server import tfmodisco_discover_mcp

        properties = tfmodisco_discover_mcp.input_schema["properties"]
        assert "min_metacluster_size" in properties
        assert properties["min_metacluster_size"]["default"] == 20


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

    def test_the_guard_fires_without_modiscolite_too(self, monkeypatch):
        """Input is checked before a method is chosen.

        Ragged input that reached the 11-mer fallback would come back as
        patterns instead of an error, and the payload would name a method that
        cannot process it.
        """
        _no_modiscolite(monkeypatch)
        result = tfmodisco_tools.tfmodisco_discover(
            sequences=["A" * 40, "A" * 30],
            ism_scores=np.zeros((2, 40, 4), dtype="float32"),
            verbose=False,
        )
        assert "one length" in result["error"], result
        assert result["n_patterns"] == 0
        assert result["method"] is None
        assert result["fallback_used"] is False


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


class TestInterpretationCarriesTheMethod:
    """interpret_tfmodisco_results builds the payload a report quotes.

    If it drops the method field, the only trace of the fallback left is the
    ``kmer_cluster_`` prefix on the pattern id, which no reader checks.
    """

    def test_fallback_label_reaches_the_interpretation(self, monkeypatch):
        _no_modiscolite(monkeypatch)
        sequences, scores = _repeated_kmer_data()
        discovered = tfmodisco_tools.tfmodisco_discover(
            sequences=sequences,
            ism_scores=scores,
            min_seqlets=2,
            verbose=False,
        )
        assert discovered["n_patterns"] > 0

        report = tfmodisco_tools.interpret_tfmodisco_results(discovered["patterns"])

        assert report["fallback_used"] is True
        assert report["methods"] == ["exact_11mer_clusters"]
        for interpretation in report["interpretations"]:
            assert interpretation["method"] == "exact_11mer_clusters"
        assert "not a" in report["summary"].lower(), report["summary"]
        assert "tf-modisco motif" in report["summary"].lower(), report["summary"]

    def test_tfmodisco_label_reaches_the_interpretation(self, monkeypatch):
        calls = {}
        _fake_modiscolite(monkeypatch, _recording_tfmodisco(calls))
        sequences, scores = _planted_motif_data(n_seqs=4, seq_len=40)
        discovered = tfmodisco_tools.tfmodisco_discover(
            sequences=sequences,
            ism_scores=scores,
            min_seqlets=2,
            verbose=False,
        )

        report = tfmodisco_tools.interpret_tfmodisco_results(discovered["patterns"])

        assert report["fallback_used"] is False
        assert report["methods"] == ["tfmodisco_lite"]
        assert all(i["method"] == "tfmodisco_lite" for i in report["interpretations"])

    def test_a_pattern_with_no_method_is_not_reported_as_tfmodisco(self):
        """Unknown provenance must read as unknown, not as a TF-MoDISco run."""
        report = tfmodisco_tools.interpret_tfmodisco_results(
            [{"pattern_id": "pattern_0", "consensus": "TGACGTCA", "n_seqlets": 4}]
        )

        assert report["fallback_used"] is None
        assert report["methods"] == ["unknown"]
        assert report["interpretations"][0]["method"] is None
        assert "not recorded" in report["summary"], report["summary"]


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
        # min_metacluster_size comes from the tool's own default. Only
        # n_leiden_runs is lowered here, to keep the test short.
        modisco_kwargs={"n_leiden_runs": 2},
    )

    assert result.get("error") is None, result.get("error")
    assert result["method"] == "tfmodisco_lite"
    assert result["fallback_used"] is False
    assert result["modisco_kwargs"]["min_metacluster_size"] == (
        tfmodisco_tools.DEFAULT_MIN_METACLUSTER_SIZE
    )
    # The point of the default: patterns, not an empty result.
    assert result["n_patterns"] >= 1
    consensus = " ".join(p["consensus"] for p in result["patterns"])
    assert MOTIF in consensus, f"planted motif not recovered: {consensus}"
