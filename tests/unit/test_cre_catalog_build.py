import pandas as pd
from pathlib import Path
from agenticcre.polygraph import reference


def test_catalog_registered():
    assert "zebrafish_cre_catalog" in reference.REFERENCE_SETS
    entry = reference.REFERENCE_SETS["zebrafish_cre_catalog"]
    assert entry["tsv"] == "zebrafish_cre_catalog_reference.tsv"
    assert entry["metadata"] == "zebrafish_cre_catalog_reference_metadata.csv"


def test_build_catalog_class_map_and_window(tmp_path):
    import importlib.util, sys
    spec = importlib.util.spec_from_file_location(
        "bcc", str(Path("scripts/build_cre_catalog_reference.py")))
    bcc = importlib.util.module_from_spec(spec); sys.modules["bcc"] = bcc
    spec.loader.exec_module(bcc)

    # Tiny synthetic peak table: 2 promoter + 3 intergenic + 1 intronic (excluded)
    peaks = pd.DataFrame({
        "peak_id": [f"p{i}" for i in range(6)],
        "chrom": ["1"] * 6,
        "start": [1000, 2000, 3000, 4000, 5000, 6000],
        "end":   [1400, 2400, 3400, 4400, 5400, 6400],
        "peak_type": ["promoter", "promoter", "intergenic", "intergenic", "intergenic", "intronic"],
    })
    peaks_csv = tmp_path / "peaks.csv"; peaks.to_csv(peaks_csv, index=False)
    # Fake single-chrom genome (10 kb of ACGT)
    genome = tmp_path / "genome.fa"
    genome.write_text(">1\n" + ("ACGT" * 2500) + "\n")

    out_tsv = tmp_path / "cat.tsv"; out_meta = tmp_path / "cat_meta.csv"
    bcc.build_catalog(str(peaks_csv), str(genome), str(out_tsv), str(out_meta),
                      n_target=100, window=200, seed=42, heldout_frac=0.0, min_promoter_frac=0.0)

    df = pd.read_csv(out_tsv, sep="\t", header=None, names=["Sequence", "Group"])
    meta = pd.read_csv(out_meta)
    # intronic peak excluded; only promoter + distal_enhancer classes remain
    assert set(meta["class"]) == {"promoter", "distal_enhancer"}
    assert len(df) == len(meta) == 5
    assert (df["Sequence"].str.len() == 200).all()  # 200 bp windows
    assert set(meta.columns) >= {"peak_id", "chrom", "start", "end", "class", "heldout"}
