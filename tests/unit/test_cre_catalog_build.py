import pandas as pd
import pytest
from pathlib import Path
from agenticcre.polygraph import reference


def test_catalog_registered():
    assert "zebrafish_cre_catalog" in reference.REFERENCE_SETS
    entry = reference.REFERENCE_SETS["zebrafish_cre_catalog"]
    assert entry["tsv"] == "zebrafish_cre_catalog_reference.tsv"
    assert entry["metadata"] == "zebrafish_cre_catalog_reference_metadata.csv"


def test_build_catalog_class_map_and_window(tmp_path):
    pytest.importorskip("pyfaidx")  # build script needs pyfaidx; absent in plain-pip CI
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


def test_downsampling_and_heldout_branches(tmp_path):
    """n_target downsampling (with promoter floor) + held-out split branches."""
    pytest.importorskip("pyfaidx")  # build script needs pyfaidx; absent in plain-pip CI
    import importlib.util, sys
    from pathlib import Path
    import pandas as pd
    spec = importlib.util.spec_from_file_location(
        "bcc2", str(Path("scripts/build_cre_catalog_reference.py")))
    bcc = importlib.util.module_from_spec(spec); sys.modules["bcc2"] = bcc
    spec.loader.exec_module(bcc)

    # 20 promoter + 80 intergenic peaks, spaced so 200bp windows fit
    n_prom, n_dist = 20, 80
    rows = []
    for i in range(n_prom + n_dist):
        start = 300 + i * 300
        rows.append({"peak_id": f"p{i}", "chrom": "1", "start": start, "end": start + 200,
                     "peak_type": "promoter" if i < n_prom else "intergenic"})
    peaks_csv = tmp_path / "peaks.csv"; pd.DataFrame(rows).to_csv(peaks_csv, index=False)
    genome = tmp_path / "genome.fa"; genome.write_text(">1\n" + ("ACGT" * 10000) + "\n")

    out_tsv = tmp_path / "cat.tsv"; out_meta = tmp_path / "cat_meta.csv"
    bcc.build_catalog(str(peaks_csv), str(genome), str(out_tsv), str(out_meta),
                      n_target=50, window=200, seed=42, heldout_frac=0.2, min_promoter_frac=0.2)

    df = pd.read_csv(out_tsv, sep="\t", header=None, names=["Sequence", "Group"])
    meta = pd.read_csv(out_meta)
    # downsampling to n_target=50 with a 0.2 promoter floor -> 10 promoter + 40 distal
    assert len(meta) == 50
    assert (meta["class"] == "promoter").sum() == 10
    assert (meta["class"] == "distal_enhancer").sum() == 40
    # held-out split: int(0.2*50)=10 held out; reference TSV excludes them -> 40 rows
    assert int(meta["heldout"].sum()) == 10
    assert len(df) == 40
