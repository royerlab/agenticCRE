#!/usr/bin/env python3
"""MHB-grammar motif scoring for the master candidate set.

Step 1: rank the top-5 by an MHB-grammar score using the existing FIMO
        scan output.
Step 2: build a FASTA of all 146 unique sequences in manifest.csv, run the
        motif scanner on the full set, then rank by the same MHB score.

The MHB score is intentionally simple and transparent:

    mhb_score = mhb_positive_count - mhb_anti_count

where positive = motifs whose JASPAR2024 name matches an MHB-relevant
TF (PAX, MEIS, PKNOX, BARHL, HES, BHLHE_OLIG, LEF_TCF, SOX, POU, IRX,
LHX), and anti = posterior identity / non-neural motifs (HOX, GATA,
RHOX, GFI, IRF, NFKB).

Outputs:
  analysis/pareto_master_mhb/motif_family/top5_mhb_score.csv
  analysis/pareto_master_mhb/all_seqs.fasta
  analysis/pareto_master_mhb/motif_scan_all/
      motif_hits_per_sequence.csv  (full FIMO scan)
      motif_enrichment.csv
  analysis/pareto_master_mhb/motif_family/all_seqs_mhb_score.csv
  analysis/pareto_master_mhb/motif_family/all_seqs_mhb_ranking.png
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(".").resolve()
OUT_DIR = Path("analysis/pareto_master_mhb")
TOP5_HITS = OUT_DIR / "motif_scan/motif_hits_per_sequence.csv"
MANIFEST = OUT_DIR / "manifest.csv"
METRICS_CSV = OUT_DIR / "metrics.csv"

ALL_FASTA = OUT_DIR / "all_seqs.fasta"
ALL_SCAN_DIR = OUT_DIR / "motif_scan_all"
ALL_HITS = ALL_SCAN_DIR / "motif_hits_per_sequence.csv"

FAMILY_OUT = OUT_DIR / "motif_family"

_REPO_ROOT = Path(os.environ.get("AGENTICCRE_REPO_ROOT", Path(__file__).resolve().parents[2]))

# This repo ships the same motif scanner under scripts/motif_scan/.
MOTIF_SCANNER = os.environ.get(
    "AGENTICCRE_MOTIF_SCANNER",
    str(_REPO_ROOT / "scripts" / "motif_scan" / "motif_scanner.py"),
)


def _default_jaspar_meme() -> str:
    """JASPAR 2024 consensus MEME shipped inside the gReLu package resources."""
    try:
        import grelu  # noqa: WPS433 (local import; only needed for the default)

        return str(
            Path(grelu.__file__).resolve().parent
            / "resources" / "meme" / "jaspar_2024_consensus.meme"
        )
    except Exception:
        return ""


JASPAR_MEME = os.environ.get("AGENTICCRE_JASPAR_MEME") or _default_jaspar_meme()
PYTHON = os.environ.get("AGENTICCRE_PYTHON", sys.executable)


# -- MHB-grammar pattern dictionary -----------------------------------------
#
# Patterns match against `tf_name` in motif_hits_per_sequence.csv.  Each
# pattern carries a weight; the score is sum(weight * count).

MHB_POSITIVE = [
    # canonical MHB drivers (PAX2/5 act here) — strongest weight
    ("PAX",       re.compile(r"^PAX|^NPAS_PAX|^PAX_PHOX2", re.I), 3.0),
    # anterior CNS / MHB cofactors
    ("MEIS_PKNOX", re.compile(r"^MEIS|^PKNOX",             re.I), 2.0),
    # Wnt / Hes signalling (Wnt1 + Her5 are MHB-essential)
    ("HES_BHLH",  re.compile(r"^HES|^BHLHE|^HEY|^NEUROD",  re.I), 2.0),
    ("LEF_TCF",   re.compile(r"^LEF|^TCF",                 re.I), 1.5),
    # neural-progenitor & MHB-permitting factors
    ("BARHL",     re.compile(r"^BARH",                     re.I), 1.5),
    ("LHX_ISL",   re.compile(r"^LHX|^ISL",                 re.I), 1.0),
    ("POU",       re.compile(r"^POU",                      re.I), 1.0),
    ("SOX",       re.compile(r"^SOX|^DMRT_SOX",            re.I), 1.0),
    ("IRX",       re.compile(r"^IRX",                      re.I), 1.0),
]

MHB_ANTI = [
    # posterior identity (rhombomeres / spinal cord)
    ("HOX",       re.compile(r"^HOX|^CDX|HOX[A-D]",        re.I), 2.0),
    # non-neural lineages
    ("GATA",      re.compile(r"^GATA",                     re.I), 1.5),
    ("RHOX_GFI",  re.compile(r"^RHOX|^GFI",                re.I), 1.0),
    ("IRF_NFKB",  re.compile(r"^IRF|^NFK|^REL",            re.I), 1.0),
]


def classify_hit(tf_name: str) -> tuple[str, float]:
    """Return (label, signed_weight) for a motif name. Unmatched -> (other, 0)."""
    if not isinstance(tf_name, str):
        return ("other", 0.0)
    for label, pat, w in MHB_POSITIVE:
        if pat.search(tf_name):
            return (label, +w)
    for label, pat, w in MHB_ANTI:
        if pat.search(tf_name):
            return (label, -w)
    return ("other", 0.0)


def score_hits_table(hits: pd.DataFrame) -> pd.DataFrame:
    """Per-sequence MHB grammar score + per-bucket counts."""
    classified = hits["tf_name"].apply(classify_hit)
    hits = hits.assign(
        bucket=[c[0] for c in classified],
        weight=[c[1] for c in classified],
    )
    by_seq = hits.groupby("sequence").agg(
        n_total=("tf_name", "count"),
        mhb_score=("weight", "sum"),
        n_positive=("weight", lambda v: int((v > 0).sum())),
        n_anti=("weight", lambda v: int((v < 0).sum())),
    )
    # Per-bucket count breakdown (wide table).
    bucket_counts = (
        hits.pivot_table(index="sequence", columns="bucket",
                         values="weight", aggfunc="count", fill_value=0)
    )
    return by_seq.join(bucket_counts, how="left")


def write_all_fasta() -> int:
    """Write a FASTA with one entry per unique sequence in manifest.csv."""
    df = pd.read_csv(MANIFEST)
    df = df.sort_values("target_mean", ascending=False).drop_duplicates("sequence")
    ALL_FASTA.parent.mkdir(parents=True, exist_ok=True)
    with ALL_FASTA.open("w") as f:
        for _, r in df.iterrows():
            f.write(f">{r['seq_id']} scheme={r['scheme']} "
                    f"locus={r['native_locus']} "
                    f"target_mean={r['target_mean']:.4f} "
                    f"background_mean={r['background_mean']:.4f}\n")
            f.write(r["sequence"] + "\n")
    return len(df)


def run_full_scan() -> None:
    if ALL_HITS.is_file():
        print(f"[skip] {ALL_HITS} already exists (delete to rescan)")
        return
    ALL_SCAN_DIR.mkdir(parents=True, exist_ok=True)
    cmd = [
        PYTHON, MOTIF_SCANNER,
        "--fasta", str(ALL_FASTA),
        "--output-dir", str(ALL_SCAN_DIR),
        "--motifs", JASPAR_MEME,
        "--pthresh", "0.001",
        "--n-shuffles", "5",
        "--fdr", "0.05",
    ]
    env = os.environ.copy()
    # Pin the active conda env's libstdc++ ahead of anything else (GLIBCXX).
    conda_prefix = env.get("CONDA_PREFIX", "")
    conda_lib = f"{conda_prefix}/lib:" if conda_prefix else ""
    env["LD_LIBRARY_PATH"] = conda_lib + env.get("LD_LIBRARY_PATH", "")
    print(f"Running motif scan on full manifest -> {ALL_SCAN_DIR}")
    subprocess.run(cmd, env=env, check=True)


def plot_ranking(scored: pd.DataFrame, _metrics: pd.DataFrame,
                 out_path: Path, top_n: int = 30) -> None:
    df = scored.sort_values("mhb_score", ascending=False).head(top_n)
    fig, ax = plt.subplots(figsize=(10, max(4, 0.3 * len(df))))
    palette = {
        "AutoDesign":        "#1f77b4",
        "ISM":               "#ff7f0e",
        "ISM-pareto-sweep":  "#d62728",
        "ISM-locus":         "#2ca02c",
    }
    colours = [palette.get(s, "grey") for s in df["scheme"]]
    y = np.arange(len(df))
    ax.barh(y, df["mhb_score"].values, color=colours, edgecolor="white",
            height=0.8)
    ax.set_yticks(y)
    ax.set_yticklabels(df.index, fontsize=8)
    ax.invert_yaxis()
    ax.set_xlabel("MHB-grammar score (positive - anti, weighted)")
    ax.axvline(0, color="black", linewidth=0.8)
    ax.set_title(f"Top {len(df)} candidates by MHB-grammar score "
                 f"(of {len(scored)} scanned)", fontsize=11, loc="left")

    from matplotlib.patches import Patch
    handles = [Patch(color=c, label=s) for s, c in palette.items()
               if s in df["scheme"].values]
    ax.legend(handles=handles, loc="lower right", fontsize=8, frameon=False)

    # Annotate each bar with target_mean + log_gap.
    for yi, (_, r) in zip(y, df.iterrows()):
        ax.text(r["mhb_score"] + 0.15, yi,
                f"T={r['target_mean']:.2f}  lg={r['log_gap']:.2f}",
                fontsize=7, va="center")
    plt.tight_layout()
    fig.savefig(out_path, dpi=200, bbox_inches="tight")
    fig.savefig(out_path.with_suffix(".pdf"), bbox_inches="tight")
    plt.close(fig)


def main() -> int:
    FAMILY_OUT.mkdir(parents=True, exist_ok=True)

    # ── Step 1: rank top-5 from existing scan ────────────────────────────
    print("=== Step 1: scoring top-5 (existing FIMO scan) ===")
    top5_hits = pd.read_csv(TOP5_HITS)
    top5_scored = score_hits_table(top5_hits)
    metrics = pd.read_csv(METRICS_CSV)
    top5_scored = top5_scored.join(
        metrics.set_index("seq_id")[["scheme", "native_locus",
                                      "target_mean", "background_mean",
                                      "simple_gap", "log_gap"]],
        how="left",
    )
    top5_scored = top5_scored.sort_values("mhb_score", ascending=False)
    top5_out = FAMILY_OUT / "top5_mhb_score.csv"
    top5_scored.to_csv(top5_out)
    print(top5_scored[[
        "scheme", "target_mean", "log_gap", "mhb_score",
        "n_positive", "n_anti", "n_total"
    ]].to_string())
    print(f"  wrote {top5_out}")

    # ── Step 2: scan all manifest sequences ──────────────────────────────
    print("\n=== Step 2: full motif scan over manifest ===")
    n_seqs = write_all_fasta()
    print(f"Built FASTA with {n_seqs} unique sequences -> {ALL_FASTA}")
    run_full_scan()

    all_hits = pd.read_csv(ALL_HITS)
    all_scored = score_hits_table(all_hits)
    all_scored = all_scored.join(
        metrics.set_index("seq_id")[["scheme", "native_locus",
                                      "target_mean", "background_mean",
                                      "simple_gap", "log_gap"]],
        how="left",
    )
    all_scored = all_scored.sort_values("mhb_score", ascending=False)
    all_out = FAMILY_OUT / "all_seqs_mhb_score.csv"
    all_scored.to_csv(all_out)
    print(f"  wrote {all_out}  ({len(all_scored)} sequences)")

    print("\nTop 15 by MHB-grammar score:")
    print(all_scored.head(15)[[
        "scheme", "native_locus", "target_mean", "log_gap",
        "mhb_score", "n_positive", "n_anti"
    ]].to_string())

    plot_ranking(all_scored, metrics,
                 FAMILY_OUT / "all_seqs_mhb_ranking.png", top_n=30)
    print(f"  wrote {FAMILY_OUT}/all_seqs_mhb_ranking.{{png,pdf}}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
