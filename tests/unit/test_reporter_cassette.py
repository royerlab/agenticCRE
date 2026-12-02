"""Imported cassettes bind every model call to the same reporter and mutable interval."""

import hashlib
import json

import numpy as np
import pandas as pd
import pytest

from agenticcre.construct import build_scaffold
from agenticcre.construct.reporter_import import (
    REPORTER_CASSETTE_ENV, load_reporter_cassette, parse_reporter_cassette,
    read_reporter_record, reporter_cassette_from_env, reporter_landmarks,
)
from agenticcre.sdk.tools import decima_tools
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools, assemble_scaffolded_window


@pytest.fixture
def reporter():
    return build_scaffold(fp_name="mCherry", leader="AACCT", include_polya=True)


def write_fasta(path, seq):
    # Header text is deliberately untrusted. Only normalized DNA travels to the worker.
    path.write_text(">ignored header text\n" + seq[:15].lower() + "\n" + seq[15:] + "\n")
    return path


def load(tmp_path, seq, interval="3-6", **kwargs):
    return load_reporter_cassette(write_fasta(tmp_path / "reporter.fa", seq), interval,
                                 kwargs.pop("site", "pIGLET24b"), **kwargs)


def test_clipped_single_record_keeps_coordinates_and_both_flanks(tmp_path, reporter, monkeypatch):
    original = "AG" + "TGGC" + "TCA" + reporter.minimal_promoter_seq + reporter.transcript_body
    dna = "AGTGT" + original + "CTT"
    interval = f"6-{len(dna) - 3}"
    c = load(tmp_path, dna, "8-11", cassette_interval=interval)
    assert c.element == "TGGC"
    assert (c.fixed_prefix, c.fixed_suffix) == ("AG", "TCA")
    assert c.with_element("aaaa") == original[:2] + "AAAA" + original[6:]
    assert c.metadata["editable_interval"] == "8-11"
    assert c.metadata["cassette_interval"] == interval
    assert c.metadata["fluorescent_protein"] == "mCherry"
    assert c.metadata["spacer_bp"] == 5
    assert c.metadata["site_position"] == 26386749
    assert c.metadata["cassette_sha256"] == hashlib.sha256(original.encode()).hexdigest()
    assert "ignored header" not in c.to_env() and "reporter.fa" not in c.to_env()
    monkeypatch.setenv(REPORTER_CASSETTE_ENV, c.to_env())
    assert reporter_cassette_from_env() == c
    assert reporter_cassette_from_env(c.to_env()) == c
    with pytest.raises(ValueError, match="differs"):
        reporter_cassette_from_env(c.to_env().replace("pIGLET24b", "pIGLET14a"))


@pytest.mark.parametrize("kind", [
    "multiple", "duplicate_header", "headerless", "empty", "ambiguous", "bad_utr",
    "backbone_suffix", "unknown_fp", "spacer_too_long", "regulatory_region_too_long",
    "duplicate_promoter", "duplicate_fp", "duplicate_polya", "no_promoter", "nonfish",
    "invalid_interval", "reversed", "promoter_overlap", "beyond_file", "before_cassette",
    "after_cassette", "reverse_promoter", "reverse_fp", "reverse_polya",
])
def test_invalid_reporter_maps_fail_preflight(tmp_path, reporter, kind):
    promoter = reporter.minimal_promoter_seq
    fp, pa = reporter.fp.sequence, reporter.utr.sequence
    reg, spacer = "TAGCTA", reporter.leader
    site, interval, extraction = "pIGLET24b", "3-6", None
    if kind == "duplicate_promoter":
        reg += promoter
    elif kind == "duplicate_fp":
        reg += fp
    elif kind == "duplicate_polya":
        reg += pa
    elif kind.startswith("reverse_"):
        extra = {"reverse_promoter": promoter, "reverse_fp": fp, "reverse_polya": pa}[kind]
        reg += extra.translate(str.maketrans("ACGT", "TGCA"))[::-1]
    elif kind == "no_promoter":
        promoter = ""
    elif kind == "ambiguous":
        reg = "TAGNTC"
    elif kind == "unknown_fp":
        fp = fp[:-1] + ("T" if fp[-1] != "T" else "A")
    elif kind == "bad_utr":
        pa = pa[:-1]
    elif kind == "backbone_suffix":
        pa += "AAAA"
    elif kind == "spacer_too_long":
        spacer = "C" * 101
    elif kind == "regulatory_region_too_long":
        reg = "C" * 2001
    elif kind == "nonfish":
        site = "AAVS1_human"
    elif kind in {"invalid_interval", "reversed", "promoter_overlap"}:
        interval = {"invalid_interval": "0-6", "reversed": "6-3", "promoter_overlap": "3-7"}[kind]
    dna = reg + promoter + spacer + fp + pa
    if kind == "beyond_file":
        extraction = f"1-{len(dna) + 1}"
    elif kind == "before_cassette":
        extraction = f"4-{len(dna)}"
    elif kind == "after_cassette":
        interval = f"3-{len(dna) + 1}"
    path = write_fasta(tmp_path / "reporter.fa", dna)
    if kind in {"multiple", "duplicate_header", "headerless", "empty"}:
        path.write_text({
            "multiple": ">a\n" + dna + "\n>b\nA\n",
            "duplicate_header": ">a\n" + dna + "\n>a\nA\n",
            "headerless": dna, "empty": ">example\n",
        }[kind])
    with pytest.raises(ValueError):
        load_reporter_cassette(path, interval, site, cassette_interval=extraction)


def test_worker_revalidates_payload_without_opening_files(tmp_path, reporter, monkeypatch):
    c = load(tmp_path, "TTGCCG" + reporter.minimal_promoter_seq + reporter.transcript_body)
    monkeypatch.delenv(REPORTER_CASSETTE_ENV, raising=False)
    assert reporter_cassette_from_env() is None
    data = json.loads(c.to_env())
    for fields in [dict(data, sequence="TTGCCG"), dict(data, site="AAVS1_human"),
                   dict(data, path="/local/file"), dict(data, version=True)]:
        with pytest.raises(ValueError):
            reporter_cassette_from_env(json.dumps(fields))
    monkeypatch.setenv(REPORTER_CASSETTE_ENV, "")
    assert reporter_cassette_from_env() is None
    with pytest.raises(ValueError):
        reporter_cassette_from_env("")


class _WindowOracle(ZebrafishDecimaTools):
    def __init__(self):
        self.task_df = pd.DataFrame({"cell_type": ["target", "background"],
                                     "timepoint": ["16hpf"] * 2})
        self.windows = []
        self.genome, self.chrom, self.tss_start = "GRCz11", "24", 26386749
        self.tss_offset = 250
        self.window_size = 2048
        self.minimal_promoter_seq = "WRONG_INSTANCE_PROMOTER"

    def _load_model(self):
        pass

    def predict_activity(self, element_sequence, cargo_seq="", minimal_promoter_seq=None):
        promoter = self.minimal_promoter_seq if minimal_promoter_seq is None else minimal_promoter_seq
        seq, mask = assemble_scaffolded_window("N" * self.window_size, element_sequence,
                                               promoter, cargo_seq, self.tss_offset, self.window_size)
        self.windows.append((seq, mask))
        return np.array([1.0 + element_sequence.count("A"), 1.0])


def test_reporter_prediction_identifies_loaded_weights_across_cached_calls(tmp_path, reporter, monkeypatch):
    import torch
    from agenticcre import model_runtime
    from tests.grelu_stub import ensure_grelu

    ensure_grelu()
    source = tmp_path / "weights.ckpt"
    tasks = {"cell_type": ["target", "background"], "timepoint": ["16hpf", "16hpf"]}
    torch.save({"state_dict": {}, "hyper_parameters": {
        "model_params": {}, "train_params": {}, "data_params": {"tasks": tasks}
    }}, source)
    alias = tmp_path / "epoch=1.ckpt"
    alias.symlink_to(source)

    class Model(torch.nn.Module):
        def __init__(self, *args):
            super().__init__()

        def forward(self, x):
            return torch.ones(2)

    monkeypatch.setattr(model_runtime, "require_daniodecima_class", lambda *_: Model)
    cassette = load(tmp_path, "TTGCCG" + reporter.minimal_promoter_seq + reporter.transcript_body)
    tools = ZebrafishDecimaTools(str(tmp_path), tss_location=(cassette.chromosome, cassette.site_position),
                                 window_size=2048, tss_offset=250, device="cpu")
    tools.full_sequence = "A" * tools.window_size
    monkeypatch.setattr(decima_tools, "get_tools_instance", lambda **kw: tools)
    monkeypatch.setenv("AGENTICCRE_ZEBRAFISH_CHECKPOINT", "zebrahub")
    kwargs = {"timepoint": "16hpf", "_reporter_cassette": cassette.to_env()}
    expected = {"source": "loaded_file", "path": str(source.resolve())}
    assert decima_tools.decima_predict(**kwargs)["checkpoint_provenance"] == expected
    alias.unlink()
    assert decima_tools.decima_predict(**kwargs)["checkpoint_provenance"] == expected


def test_real_ism_reconstructs_every_window_and_rescores_peak(tmp_path, reporter, monkeypatch):
    original = "GG" + "TTCC" + "GGA" + reporter.minimal_promoter_seq + reporter.transcript_body
    c = load(tmp_path, original)
    monkeypatch.setenv("AGENTICCRE_ZEBRAFISH_CHECKPOINT", "zebrahub")
    monkeypatch.setenv(REPORTER_CASSETTE_ENV, c.to_env())
    oracle = _WindowOracle()
    sites = []

    def get_tools(insertion_site):
        sites.append(insertion_site)
        return oracle

    monkeypatch.setattr(decima_tools, "get_tools_instance", get_tools)
    kwargs = dict(timepoint="16hpf", target_celltype="target")
    initial = decima_tools.decima_predict(**kwargs)
    result = decima_tools.decima_optimize(**kwargs, max_iterations=1, verbose=False,
                                          output_csv=str(tmp_path / "history.csv"))
    rescore = decima_tools.decima_predict(sequence=result["best_sequence"], **kwargs)
    assert sites == [c.insertion_site] * 3
    assert initial["log_gap"] == result["start_score"]
    assert rescore["log_gap"] == result["best_score"]
    assert rescore["reporter_cassette"] == result["reporter_cassette"] == c.metadata
    assert initial["checkpoint_provenance"] == result["checkpoint_provenance"] == rescore["checkpoint_provenance"]
    assert result["checkpoint_provenance"] == {"source": "unavailable"}
    assert len(oracle.windows) == 1 + 2 + 3 * len(c.element) + 1
    insert_start = oracle.tss_offset - len(c.promoter_seq) - 9
    assert oracle.windows[0][0][insert_start:insert_start + len(original)] == original
    for window, mask in oracle.windows:
        assert np.flatnonzero(mask).tolist() == list(range(insert_start, insert_start + len(original)))
        modeled = window[insert_start:insert_start + len(original)]
        assert modeled[:2] == original[:2] and modeled[6:] == original[6:]
        assert window[:insert_start] == "N" * insert_start
        assert set(window[insert_start + len(original):]) == {"N"}
    assert result["history"][0]["sequence"] == c.element
    assert result["history"][1]["position"] in range(4)
    best = result["optimized_cassette_sequence"]
    assert best == c.with_element(result["best_sequence"])
    assert best != original
    assert result["optimized_cassette_sha256"] == hashlib.sha256(best.encode()).hexdigest()


@pytest.mark.parametrize("kwargs", [{"cargo_seq": ""}, {"fp_name": "GFP"},
                                    {"legacy_scaffold": True}, {"insertion_site": "pIGLET14a"},
                                    {"include_utr": True}])
def test_imported_scaffold_overrides_refused_before_model_load(tmp_path, reporter, monkeypatch, kwargs):
    c = load(tmp_path, "TTGCCG" + reporter.minimal_promoter_seq + reporter.transcript_body)
    monkeypatch.setenv("AGENTICCRE_ZEBRAFISH_CHECKPOINT", "zebrahub")
    monkeypatch.setattr(decima_tools, "get_tools_instance", lambda **kw: pytest.fail("loaded model"))
    for call, required in [(decima_tools.decima_predict, {}),
                           (decima_tools.decima_optimize, {"target_celltype": "target"})]:
        with pytest.raises(ValueError, match="imported reporter fixes"):
            call(**required, timepoint="16hpf", _reporter_cassette=c.to_env(), **kwargs)
    with pytest.raises(ValueError, match="ISM must start"):
        decima_tools.decima_optimize(target_celltype="target", start_sequence="AAAA",
                                     timepoint="16hpf", _reporter_cassette=c.to_env())
    with pytest.raises(ValueError, match="4 A/C/G/T"):
        decima_tools.decima_predict(sequence=c.sequence, timepoint="16hpf", _reporter_cassette=c.to_env())


def test_mismatched_cached_genome_refused_before_prediction(tmp_path, reporter, monkeypatch):
    c = load(tmp_path, "TTGCCG" + reporter.minimal_promoter_seq + reporter.transcript_body)
    oracle = _WindowOracle()
    oracle.genome = "GRCh38"
    monkeypatch.setenv("AGENTICCRE_ZEBRAFISH_CHECKPOINT", "zebrahub")
    monkeypatch.setattr(decima_tools, "get_tools_instance", lambda **kwargs: oracle)
    with pytest.raises(ValueError, match="genomic context"):
        decima_tools.decima_predict(timepoint="16hpf", _reporter_cassette=c.to_env())
    assert not oracle.windows


def _genbank(tmp_path, seq, *, topology="linear", protected=None):
    from Bio import SeqIO
    from Bio.Seq import Seq
    from Bio.SeqFeature import SeqFeature, SimpleLocation
    from Bio.SeqRecord import SeqRecord

    record = SeqRecord(Seq(seq), id="test_record", description="Untrusted free text")
    record.annotations.update(molecule_type="DNA", topology=topology)
    if protected is not None:
        record.features = [SeqFeature(SimpleLocation(*protected), type="CDS")]
    path = tmp_path / "cassette.gb"
    SeqIO.write(record, path, "genbank")
    return path


def test_genbank_and_fasta_native_reporter_layout(tmp_path):
    reporter = build_scaffold(fp_name="mNeonGreen", leader="GCAAAC", include_polya=True)
    rc_pa = reporter.utr.sequence.translate(str.maketrans("ACGT", "TGCA"))[::-1]
    linker = "ACTG" * 11 + "CTG"
    native = "TGTTAT" + reporter.minimal_promoter_seq + reporter.leader + reporter.fp.sequence + linker + rc_pa
    dna = "AT" + native + "TTAC"
    cassette_interval = f"3-{len(dna) - 4}"
    kwargs = dict(editable_interval="4-6", insertion_site="pIGLET24b", cassette_interval=cassette_interval)
    fasta = load_reporter_cassette(write_fasta(tmp_path / "map.fa", dna), **kwargs)
    path = _genbank(tmp_path, dna, topology="circular")
    record = read_reporter_record(path)
    assert record.circular and record.sequence == dna
    hits = reporter_landmarks(record)
    mp_start = 2 + 6 + 1
    fp_start = mp_start + len(reporter.minimal_promoter_seq) + 6
    pa_start = fp_start + len(reporter.fp.sequence) + len(linker)
    assert hits == [
        ("beta_globin_min", mp_start, mp_start + len(reporter.minimal_promoter_seq) - 1),
        ("mNeonGreen", fp_start, fp_start + len(reporter.fp.sequence) - 1),
        ("SV40_polyA (-)", pa_start, pa_start + len(rc_pa) - 1),
    ]
    c = parse_reporter_cassette(record, **kwargs)
    assert c == fasta == load_reporter_cassette(path, **kwargs)
    assert c.metadata["polya_strand"] == "-" and c.metadata["reporter_to_polya_bp"] == 47
    assert c.prediction_args(c.element)["cargo_seq"] == reporter.leader + reporter.fp.sequence + linker + rc_pa
    assert c.with_element(c.element) == native and "Untrusted" not in c.to_env()
    with pytest.raises(ValueError, match="Circular GenBank"):
        parse_reporter_cassette(record, "4-6", "pIGLET24b")
    with pytest.raises(ValueError, match="interval"):
        parse_reporter_cassette(record, **{**kwargs, "cassette_interval": "100-10"})


def test_multiple_genbank_and_overlapping_annotated_cds_rejected(tmp_path, reporter):
    seq = "TTGCCG" + reporter.minimal_promoter_seq + reporter.transcript_body
    path = _genbank(tmp_path, seq, protected=(0, 3))
    with pytest.raises(ValueError, match="annotated CDS"):
        load_reporter_cassette(path, "4-5", "pIGLET24b")
    path.write_bytes(path.read_bytes() * 2)
    with pytest.raises(ValueError, match="single complete GenBank"):
        read_reporter_record(path)


def test_long_post_reporter_linker_rejected(tmp_path, reporter):
    seq = ("TTGCCG" + reporter.minimal_promoter_seq + reporter.leader + reporter.fp.sequence
           + "G" * 101 + reporter.utr.sequence)
    with pytest.raises(ValueError, match="linker"):
        load(tmp_path, seq)


def test_unlocatable_plasmid_cds_outside_selected_cassette(tmp_path, reporter):
    from Bio import BiopythonParserWarning

    insert = "TTGCCG" + reporter.minimal_promoter_seq + reporter.transcript_body
    dna = "G" * 40 + insert + "C" * 50
    path = _genbank(tmp_path, dna)
    text = path.read_text()
    # Like the archived NOTO map, an accessory AmpR CDS extends across the
    # origin but the LOCUS line has no topology field for the parser.
    text = text.replace("linear", "      ").replace(
        "ORIGIN", f"     CDS             {len(dna) - 25}..25\n                     /gene=\"AmpR\"\nORIGIN",
    )
    path.write_text(text)
    with pytest.warns(BiopythonParserWarning, match="origin"):
        c = load_reporter_cassette(path, "41-46", "pIGLET24b", cassette_interval=f"41-{40 + len(insert)}")
    assert c.sequence == insert
