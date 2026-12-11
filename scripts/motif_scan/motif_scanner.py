#!/usr/bin/env python3
"""
Reusable motif scanning tool for ISM-optimized CRE sequences.

Scans DNA sequences against a TF motif database (FIMO under the hood),
compares against GC-matched background (dinucleotide shuffle), and reports
enriched TF motifs with Fisher's exact test + BH FDR correction.

Default DB preference (see motif_db.py):
    1. jaspar_consensus       — 182 motifs, bundled in grelu, vertebrate consensus
    2. jaspar2026_vertebrates — 1019 motifs, fetched once via pyjaspar, cached
    3. hocomoco_v13           — 1611 motifs, bundled in grelu

Inputs: FASTA, CSV column, ISM trajectory directory, or direct sequences.
Outputs: enrichment table (CSV), per-sequence hits (CSV), stdout summary.

Usage:
    # Default DB (jaspar_consensus)
    python motif_scanner.py --fasta sequences.fa --output-dir results/motifs/

    # Use full JASPAR 2026 vertebrate CORE
    python motif_scanner.py --fasta seqs.fa --motif-db jaspar2026_vertebrates \\
        --output-dir results/motifs/

    # Custom MEME file
    python motif_scanner.py --fasta seqs.fa --motifs /path/to/custom.meme

    # ISM trajectories
    python motif_scanner.py --ism-dir results/seed-exploration-mhb/ \\
        --output-dir results/motifs/
"""

# =============================================================================
# CRITICAL: Set genomepy cache BEFORE any other imports
# =============================================================================
import os
import sys
import tempfile

_temp_dir = tempfile.gettempdir()
_cache_id = f"genomepy_cache_{os.getpid()}"
os.environ["GENOMEPY_CACHE_DIR"] = os.path.join(_temp_dir, _cache_id)
os.environ["GENOMEPY_CONFIG_DIR"] = os.path.join(_temp_dir, f"{_cache_id}_config")
if "XDG_CACHE_HOME" in os.environ:
    del os.environ["XDG_CACHE_HOME"]

# =============================================================================

import argparse
import random
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from scipy.stats import fisher_exact
from statsmodels.stats.multitest import multipletests


# =============================================================================
# Constants
# =============================================================================

# Motif DB resolution lives in motif_db.py. Imported lazily inside scan_all() to
# keep this module importable without grelu/pyjaspar installed.


# =============================================================================
# Sequence loading
# =============================================================================


def load_sequences(
    fasta: Optional[str] = None,
    csv_path: Optional[str] = None,
    seq_column: str = "sequence",
    id_column: Optional[str] = None,
    ism_dir: Optional[str] = None,
    direct: Optional[List[str]] = None,
) -> List[Tuple[str, str]]:
    """
    Load sequences from various input formats.

    Returns list of (id, sequence) tuples.
    """
    sequences = []

    if fasta:
        sequences = _load_fasta(fasta)
    elif csv_path:
        sequences = _load_csv(csv_path, seq_column, id_column)
    elif ism_dir:
        sequences = _load_ism_dir(ism_dir)
    elif direct:
        sequences = [(f"seq_{i}", s.upper().strip()) for i, s in enumerate(direct)]
    else:
        raise ValueError("Must provide one of: --fasta, --csv, --ism-dir, or --sequences")

    # Validate
    valid = []
    for sid, seq in sequences:
        seq = seq.upper().strip()
        if not seq:
            continue
        invalid = set(seq) - {"A", "C", "G", "T", "N"}
        if invalid:
            print(f"Warning: {sid} has invalid chars {invalid}, skipping", file=sys.stderr)
            continue
        valid.append((sid, seq))

    print(f"Loaded {len(valid)} sequences", file=sys.stderr)
    return valid


def _load_fasta(path: str) -> List[Tuple[str, str]]:
    """Parse a FASTA file into (id, sequence) tuples."""
    sequences = []
    current_id = None
    current_seq = []

    with open(path) as f:
        for line in f:
            line = line.strip()
            if line.startswith(">"):
                if current_id is not None:
                    sequences.append((current_id, "".join(current_seq)))
                current_id = line[1:].split()[0]
                current_seq = []
            elif line:
                current_seq.append(line)
        if current_id is not None:
            sequences.append((current_id, "".join(current_seq)))

    return sequences


def _load_csv(
    path: str, seq_column: str, id_column: Optional[str]
) -> List[Tuple[str, str]]:
    """Load sequences from a CSV column."""
    df = pd.read_csv(path)
    if seq_column not in df.columns:
        raise ValueError(
            f"Column '{seq_column}' not in CSV. Available: {list(df.columns)}"
        )

    sequences = []
    for i, row in df.iterrows():
        sid = str(row[id_column]) if id_column and id_column in df.columns else f"row_{i}"
        seq = str(row[seq_column]).strip()
        if seq and seq.lower() != "nan":
            sequences.append((sid, seq))

    return sequences


def _load_ism_dir(path: str) -> List[Tuple[str, str]]:
    """
    Load final sequences from ISM trajectory CSVs.

    Looks for *_optimization.csv files and extracts the sequence from the last row.
    """
    ism_path = Path(path)
    csv_files = sorted(ism_path.glob("*_optimization.csv"))
    if not csv_files:
        # Try one level deeper (e.g., seed_0/, seed_1/ subdirs)
        csv_files = sorted(ism_path.glob("*/*_optimization.csv"))

    sequences = []
    for csv_file in csv_files:
        try:
            df = pd.read_csv(csv_file)
            # Look for sequence column (various naming conventions)
            seq_col = None
            for candidate in ["sequence", "Sequence", "best_sequence", "current_sequence"]:
                if candidate in df.columns:
                    seq_col = candidate
                    break
            if seq_col is None:
                print(f"Warning: no sequence column in {csv_file.name}", file=sys.stderr)
                continue

            last_seq = str(df[seq_col].iloc[-1]).strip()
            if last_seq and last_seq.lower() != "nan":
                sid = csv_file.stem.replace("_optimization", "")
                sequences.append((sid, last_seq))
        except Exception as e:
            print(f"Warning: failed to read {csv_file.name}: {e}", file=sys.stderr)

    return sequences


# =============================================================================
# Background generation
# =============================================================================


def generate_background(
    sequences: List[Tuple[str, str]],
    n_shuffles: int = 5,
    seed: int = 42,
) -> List[Tuple[str, str]]:
    """
    Generate GC-matched background via dinucleotide shuffle.

    Preserves dinucleotide frequencies (and thus GC content) of each input
    sequence. Uses the Altschul-Erickson algorithm for dinucleotide shuffling.

    Returns list of (id, sequence) tuples for background sequences.
    """
    rng = random.Random(seed)
    background = []

    for sid, seq in sequences:
        for j in range(n_shuffles):
            shuffled = _dinucleotide_shuffle(seq, rng)
            background.append((f"{sid}_bg{j}", shuffled))

    return background


def _dinucleotide_shuffle(seq: str, rng: random.Random) -> str:
    """
    Dinucleotide shuffle (Altschul-Erickson algorithm).

    Preserves exact dinucleotide composition by constructing an Eulerian path
    through the dinucleotide graph.
    """
    seq = seq.upper()
    n = len(seq)
    if n <= 2:
        return seq

    # Build adjacency list of dinucleotide transitions
    from collections import defaultdict

    edges = defaultdict(list)
    for i in range(n - 1):
        edges[seq[i]].append(seq[i + 1])

    # Shuffle edge lists
    for nuc in edges:
        rng.shuffle(edges[nuc])

    # Build Eulerian path starting from seq[0]
    result = [seq[0]]
    current = seq[0]
    for _ in range(n - 1):
        if not edges[current]:
            break
        next_nuc = edges[current].pop()
        result.append(next_nuc)
        current = next_nuc

    # If path is incomplete (shouldn't happen for valid DNA), pad with original
    if len(result) < n:
        result.extend(list(seq[len(result) :]))

    return "".join(result)


# =============================================================================
# Motif scanning
# =============================================================================


def scan_all(
    sequences: List[Tuple[str, str]],
    motifs_path: Optional[str] = None,
    pthresh: float = 0.001,
    motif_db: Optional[str] = None,
) -> pd.DataFrame:
    """
    Scan all sequences against the motif database using FIMO.

    Returns DataFrame with columns: motif, sequence, start, end, strand, score, pval

    Resolution priority:
      1. ``motifs_path`` (explicit path, used verbatim)
      2. ``motif_db`` (named DB resolved via motif_db.resolve_motif_db)
      3. Default preference order (jaspar_consensus → jaspar2026_vertebrates → hocomoco_v13)
    """
    from grelu.interpret.motifs import scan_sequences

    from motif_db import resolve_motif_db

    meme_path, db_name, n_motifs = resolve_motif_db(
        name=motif_db,
        explicit_path=motifs_path,
    )

    seq_ids = [sid for sid, _ in sequences]
    seqs = [seq for _, seq in sequences]

    print(
        f"Scanning {len(seqs)} sequences against {db_name} ({n_motifs} motifs) "
        f"at {meme_path}...",
        file=sys.stderr,
    )

    hits_df = scan_sequences(
        seqs=seqs,
        motifs=str(meme_path),
        seq_ids=seq_ids,
        pthresh=pthresh,
        rc=True,
    )

    if hits_df is None or len(hits_df) == 0:
        return pd.DataFrame(
            columns=["motif", "sequence", "start", "end", "strand", "score", "pval"]
        )

    print(f"Found {len(hits_df)} total motif hits", file=sys.stderr)
    return hits_df


# =============================================================================
# Motif name parsing
# =============================================================================


def parse_motif_name(motif_id: str) -> Dict[str, str]:
    """
    Parse a motif identifier into id / tf_name / tf_family.

    Supported formats:
      * Vierstra:  ``AC0258:SOX:Sox``                  -> id=AC0258, tf=SOX,    fam=Sox
      * JASPAR:    ``MA0143.4 SOX2`` or ``MA0143.4 SOX2::POU5F1``
                                                       -> id=MA0143.4, tf=SOX2, fam=Sox
      * HOCOMOCO:  ``SOX2.H13CORE.0.PSM.A``            -> id=full, tf=SOX2, fam=Sox

    Family inference for JASPAR/HOCOMOCO uses ``tf_family_from_name``.

    Returns dict with keys: id, tf_name, tf_family, full_name
    """
    # Vierstra: colon-delimited (id:tf:family)
    if ":" in motif_id and " " not in motif_id.split(":", 1)[0]:
        parts = motif_id.split(":")
        if len(parts) >= 3 and not motif_id.startswith("MA"):
            return {
                "id": parts[0],
                "tf_name": parts[1],
                "tf_family": parts[2],
                "full_name": motif_id,
            }

    # JASPAR: 'MA0143.4 SOX2' or 'MA0143.4 SOX2::POU5F1'
    if motif_id.startswith("MA") and " " in motif_id:
        mid, name = motif_id.split(" ", 1)
        # Heterodimers like 'SOX2::POU5F1' -> use first
        primary = name.split("::")[0]
        return {
            "id": mid,
            "tf_name": primary,
            "tf_family": tf_family_from_name(primary),
            "full_name": motif_id,
        }

    # HOCOMOCO: 'SOX2.H13CORE.0.PSM.A' -> first dot-segment is TF
    if ".H1" in motif_id and motif_id.split(".")[0].isalnum():
        primary = motif_id.split(".")[0]
        return {
            "id": motif_id,
            "tf_name": primary,
            "tf_family": tf_family_from_name(primary),
            "full_name": motif_id,
        }

    # Two-segment fallback
    parts = motif_id.split(":")
    if len(parts) == 2:
        return {
            "id": parts[0],
            "tf_name": parts[1],
            "tf_family": tf_family_from_name(parts[1]),
            "full_name": motif_id,
        }

    return {
        "id": motif_id,
        "tf_name": motif_id,
        "tf_family": tf_family_from_name(motif_id),
        "full_name": motif_id,
    }


# Coarse TF -> family map. Covers the families that show up most often in
# our zebrafish CRE work; everything else falls back to "Other".
_TF_FAMILY_PREFIXES = (
    ("SOX", "Sox"),
    ("HNF4", "Nuclear_receptor"),
    ("HNF1", "Homeodomain"),
    ("FOXA", "Forkhead"),
    ("FOX",  "Forkhead"),
    ("GATA", "GATA"),
    ("TAL",  "bHLH"),
    ("KLF",  "C2H2_ZF"),
    ("ZNF",  "C2H2_ZF"),
    ("ZBTB", "C2H2_ZF"),
    ("CTCF", "C2H2_ZF"),
    ("MEIS", "Homeodomain"),
    ("PBX",  "Homeodomain"),
    ("PAX",  "Paired_box"),
    ("OTX",  "Homeodomain"),
    ("NKX",  "Homeodomain"),
    ("HOXA", "Homeodomain"),
    ("HOXB", "Homeodomain"),
    ("HOXC", "Homeodomain"),
    ("HOXD", "Homeodomain"),
    ("HOX",  "Homeodomain"),
    ("EN",   "Homeodomain"),
    ("LHX",  "Homeodomain"),
    ("DLX",  "Homeodomain"),
    ("CDX",  "Homeodomain"),
    ("LEF",  "TCF/LEF"),
    ("TCF7", "TCF/LEF"),
    ("ETS",  "Ets"),
    ("ETV",  "Ets"),
    ("ELK",  "Ets"),
    ("ELF",  "Ets"),
    ("ERG",  "Ets"),
    ("FLI",  "Ets"),
    ("SPI",  "Ets"),
    ("TBX",  "T-box"),
    ("EOMES","T-box"),
    ("BRACHYURY", "T-box"),
    ("MYOD", "bHLH"),
    ("MYOG", "bHLH"),
    ("MYF",  "bHLH"),
    ("ASCL", "bHLH"),
    ("NEUROG","bHLH"),
    ("NEUROD","bHLH"),
    ("BHLH", "bHLH"),
    ("MAX",  "bHLH"),
    ("MYC",  "bHLH"),
    ("USF",  "bHLH"),
    ("ATOH", "bHLH"),
    ("MEF2", "MADS_box"),
    ("SRF",  "MADS_box"),
    ("AR",   "Nuclear_receptor"),
    ("ESR",  "Nuclear_receptor"),
    ("RARA", "Nuclear_receptor"),
    ("RXR",  "Nuclear_receptor"),
    ("NR",   "Nuclear_receptor"),
    ("PPAR", "Nuclear_receptor"),
    ("CEBP", "bZIP"),
    ("ATF",  "bZIP"),
    ("JUN",  "bZIP"),
    ("FOS",  "bZIP"),
    ("MAF",  "bZIP"),
    ("BATF", "bZIP"),
    ("CREB", "bZIP"),
    ("STAT", "STAT"),
    ("IRF",  "IRF"),
    ("NFK",  "Rel"),
    ("REL",  "Rel"),
    ("RUNX", "Runt"),
    ("TEAD", "TEAD"),
    ("YY",   "C2H2_ZF"),
    ("E2F",  "E2F"),
    ("TP",   "p53"),
    ("TP53", "p53"),
    ("TP63", "p53"),
    ("NFY",  "NFY"),
    ("HSF",  "HSF"),
    ("CTCF", "C2H2_ZF"),
    ("SP",   "C2H2_ZF"),
)


def tf_family_from_name(tf_name: str) -> str:
    """Coarse TF-family lookup by name prefix. Returns 'Other' on miss."""
    if not tf_name:
        return "Other"
    upper = tf_name.upper()
    for prefix, family in _TF_FAMILY_PREFIXES:
        if upper.startswith(prefix):
            return family
    return "Other"


# =============================================================================
# Enrichment analysis
# =============================================================================


def compute_enrichment(
    designed_hits: pd.DataFrame,
    background_hits: pd.DataFrame,
    designed_ids: List[str],
    background_ids: List[str],
    fdr_threshold: float = 0.05,
) -> pd.DataFrame:
    """
    Compute per-motif enrichment (Fisher's exact test) of designed vs background.

    For each motif, builds a 2x2 contingency table:
        - designed sequences with motif / without motif
        - background sequences with motif / without motif

    Returns DataFrame sorted by FDR, with columns:
        motif, tf_name, tf_family, n_designed_with, n_designed_without,
        n_background_with, n_background_without, fold_enrichment, pvalue, fdr
    """
    n_designed = len(designed_ids)
    n_background = len(background_ids)

    if n_designed == 0 or n_background == 0:
        return pd.DataFrame()

    # Count sequences with each motif (presence/absence per sequence)
    designed_motif_seqs = _motif_presence(designed_hits, designed_ids)
    background_motif_seqs = _motif_presence(background_hits, background_ids)

    # Get all motifs seen in either set
    all_motifs = sorted(set(designed_motif_seqs.keys()) | set(background_motif_seqs.keys()))

    rows = []
    for motif in all_motifs:
        d_with = designed_motif_seqs.get(motif, 0)
        d_without = n_designed - d_with
        b_with = background_motif_seqs.get(motif, 0)
        b_without = n_background - b_with

        # Fisher's exact test (two-sided)
        table = [[d_with, d_without], [b_with, b_without]]
        _, pvalue = fisher_exact(table, alternative="two-sided")

        # Fold enrichment
        d_rate = d_with / n_designed if n_designed > 0 else 0
        b_rate = b_with / n_background if n_background > 0 else 0
        fold = d_rate / b_rate if b_rate > 0 else (float("inf") if d_rate > 0 else 1.0)

        parsed = parse_motif_name(motif)
        rows.append(
            {
                "motif": motif,
                "tf_name": parsed["tf_name"],
                "tf_family": parsed["tf_family"],
                "n_designed_with": d_with,
                "n_designed_total": n_designed,
                "n_background_with": b_with,
                "n_background_total": n_background,
                "designed_rate": d_rate,
                "background_rate": b_rate,
                "fold_enrichment": fold,
                "pvalue": pvalue,
            }
        )

    df = pd.DataFrame(rows)
    if len(df) == 0:
        return df

    # BH FDR correction
    reject, fdr_values, _, _ = multipletests(df["pvalue"], method="fdr_bh")
    df["fdr"] = fdr_values
    df["significant"] = reject

    df = df.sort_values("fdr")
    return df


def _motif_presence(
    hits_df: pd.DataFrame, seq_ids: List[str]
) -> Dict[str, int]:
    """
    Count how many sequences contain each motif (presence/absence, not count).

    Returns dict: motif_name -> number of sequences containing that motif.
    """
    if len(hits_df) == 0:
        return {}

    # Group by motif and count unique sequences
    presence = {}
    for motif, group in hits_df.groupby("motif"):
        n_seqs_with = group["sequence"].nunique()
        presence[motif] = n_seqs_with

    return presence


# =============================================================================
# Report generation
# =============================================================================


def generate_report(
    enrichment_df: pd.DataFrame,
    designed_hits: pd.DataFrame,
    output_dir: str,
    top_n: int = 20,
    fdr_threshold: float = 0.05,
) -> None:
    """
    Write output files and print summary to stdout.

    Outputs:
        - motif_enrichment.csv: enrichment table
        - motif_hits_per_sequence.csv: per-sequence hits with parsed motif names
        - stdout: summary of top enriched motifs
    """
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    # 1. Enrichment table
    enrichment_path = out / "motif_enrichment.csv"
    enrichment_df.to_csv(enrichment_path, index=False)
    print(f"\nWrote enrichment table: {enrichment_path}", file=sys.stderr)

    # 2. Per-sequence hits with parsed names
    if len(designed_hits) > 0:
        hits_out = designed_hits.copy()
        parsed = hits_out["motif"].apply(parse_motif_name).apply(pd.Series)
        hits_out = pd.concat(
            [hits_out, parsed[["tf_name", "tf_family"]]], axis=1
        )
        hits_path = out / "motif_hits_per_sequence.csv"
        hits_out.to_csv(hits_path, index=False)
        print(f"Wrote per-sequence hits: {hits_path}", file=sys.stderr)

    # 3. Stdout summary
    _print_summary(enrichment_df, designed_hits, top_n, fdr_threshold)


def _print_summary(
    enrichment_df: pd.DataFrame,
    designed_hits: pd.DataFrame,
    top_n: int,
    fdr_threshold: float,
) -> None:
    """Print a readable summary to stdout."""
    print("\n" + "=" * 70)
    print("MOTIF ENRICHMENT ANALYSIS")
    print("=" * 70)

    if len(enrichment_df) == 0:
        print("No motif hits found.")
        return

    n_sig = (enrichment_df["fdr"] < fdr_threshold).sum()
    n_total = len(enrichment_df)
    print(f"Total motifs tested: {n_total}")
    print(f"Significant (FDR < {fdr_threshold}): {n_sig}")

    # Top enriched
    print(f"\nTop {top_n} enriched motifs:")
    print("-" * 70)
    print(
        f"{'Motif':<35} {'TF Family':<15} {'Fold':>6} {'FDR':>10} {'Des':>5} {'Bg':>5}"
    )
    print("-" * 70)

    for _, row in enrichment_df.head(top_n).iterrows():
        fold_str = f"{row['fold_enrichment']:.1f}" if np.isfinite(row["fold_enrichment"]) else "inf"
        sig = "*" if row["fdr"] < fdr_threshold else " "
        print(
            f"{row['tf_name']:<35} {row['tf_family']:<15} {fold_str:>6} "
            f"{row['fdr']:>10.2e} {row['n_designed_with']:>5} "
            f"{row['n_background_with']:>5} {sig}"
        )

    # TF family summary
    print("\nTF Family Summary (by total hits in designed sequences):")
    print("-" * 70)
    if len(designed_hits) > 0:
        family_counts = Counter()
        for motif in designed_hits["motif"]:
            parsed = parse_motif_name(motif)
            family_counts[parsed["tf_family"]] += 1

        for family, count in family_counts.most_common(15):
            print(f"  {family:<30} {count:>5} hits")

    print("=" * 70)


# =============================================================================
# Markdown report generation
# =============================================================================


def generate_markdown_report(
    enrichment_df: pd.DataFrame,
    designed_hits: pd.DataFrame,
    sequences: List[Tuple[str, str]],
    background: List[Tuple[str, str]],
    output_dir: str,
    target_tissue: Optional[str] = None,
    pthresh: float = 0.001,
    fdr_threshold: float = 0.05,
    top_n: int = 20,
) -> str:
    """
    Generate a standalone markdown report summarizing the motif scan.

    Returns the path to the written file.
    """
    import datetime

    out = Path(output_dir)
    report_path = out / "motif_report.md"

    n_designed = len(sequences)
    n_background = len(background)
    n_hits = len(designed_hits) if designed_hits is not None else 0
    n_sig = (enrichment_df["fdr"] < fdr_threshold).sum() if len(enrichment_df) > 0 else 0
    n_near = (enrichment_df["fdr"] < 0.1).sum() if len(enrichment_df) > 0 else 0

    def _gc(seq):
        s = seq.upper()
        return (s.count("G") + s.count("C")) / len(s) * 100 if len(s) > 0 else 0

    d_gc = np.mean([_gc(s) for _, s in sequences])
    b_gc = np.mean([_gc(s) for _, s in background])

    tissue_str = target_tissue or "unspecified"
    date_str = datetime.date.today().isoformat()

    lines = []
    lines.append(f"# Motif Scan Report — {tissue_str}")
    lines.append("")
    lines.append(f"**Date:** {date_str}")
    lines.append(f"**Tool:** `scripts/motif_scan/motif_scanner.py`")
    lines.append(f"**Results:** `{output_dir}/`")
    lines.append("")
    lines.append("---")
    lines.append("")

    # Summary table
    lines.append("## Summary")
    lines.append("")
    lines.append("| Metric | Value |")
    lines.append("|---|---|")
    lines.append(f"| Sequences scanned | {n_designed} designed + {n_background} background |")
    lines.append(f"| Total hits (designed) | {n_hits:,} |")
    if n_designed > 0 and n_hits > 0:
        mean_hits = n_hits / n_designed
        lines.append(f"| Mean hits per sequence | {mean_hits:.0f} |")
    lines.append(f"| Motifs tested | {len(enrichment_df)} |")
    lines.append(f"| Significant (FDR < {fdr_threshold}) | {n_sig} |")
    if n_near > n_sig:
        lines.append(f"| Near-significant (FDR < 0.1) | {n_near} |")
    lines.append(f"| GC content (designed) | {d_gc:.1f}% |")
    lines.append(f"| GC content (background) | {b_gc:.1f}% |")
    lines.append(f"| GC difference | {abs(d_gc - b_gc):.1f}% |")
    lines.append(f"| FIMO p-value threshold | {pthresh} |")
    lines.append("")

    # Top enriched motifs
    lines.append("## Top Enriched Motifs")
    lines.append("")
    lines.append("| Rank | TF Name | TF Family | Fold | FDR | Designed | Background |")
    lines.append("|---|---|---|---|---|---|---|")

    for i, (_, row) in enumerate(enrichment_df.head(top_n).iterrows()):
        fold = f"{row['fold_enrichment']:.1f}x" if np.isfinite(row["fold_enrichment"]) else "inf"
        fdr_str = f"{row['fdr']:.2e}" if row["fdr"] < 1.0 else "1.000"
        sig = " **" if row["fdr"] < fdr_threshold else ""
        d_str = f"{row['n_designed_with']}/{row['n_designed_total']}"
        b_str = f"{row['n_background_with']}/{row['n_background_total']}"
        lines.append(
            f"| {i+1} | {row['tf_name']}{sig} | {row['tf_family']} | {fold} | {fdr_str} | {d_str} | {b_str} |"
        )

    lines.append("")

    # TF family summary
    if len(designed_hits) > 0:
        lines.append("## TF Family Composition")
        lines.append("")
        lines.append("| TF Family | Total Hits | % of All Hits |")
        lines.append("|---|---|---|")

        family_counts = Counter()
        for motif in designed_hits["motif"]:
            parsed = parse_motif_name(motif)
            family_counts[parsed["tf_family"]] += 1

        for family, count in family_counts.most_common(15):
            pct = count / n_hits * 100 if n_hits > 0 else 0
            lines.append(f"| {family} | {count:,} | {pct:.1f}% |")

        lines.append("")

    # Per-sequence hits
    if len(designed_hits) > 0:
        lines.append("## Per-Sequence Hit Counts")
        lines.append("")
        lines.append("| Sequence | Total Hits |")
        lines.append("|---|---|")

        per_seq = designed_hits.groupby("sequence").size().sort_values(ascending=False)
        for seq_id, count in per_seq.items():
            lines.append(f"| {seq_id} | {count} |")

        lines.append("")

    # Methodology
    lines.append("## Methodology")
    lines.append("")
    lines.append("```")
    lines.append("Scanner:    FIMO (via grelu.interpret.motifs.scan_sequences)")
    lines.append("Database:   as resolved by motif_db.resolve_motif_db; the scan log line names it and the motif count")
    lines.append(f"Threshold:  p < {pthresh}, both strands")
    lines.append(f"Background: {n_background // n_designed}x dinucleotide shuffle per input (GC-matched)")
    lines.append("Statistics: Fisher's exact test (two-sided), Benjamini-Hochberg FDR")
    lines.append("```")
    lines.append("")

    # Output files
    lines.append("## Output Files")
    lines.append("")
    lines.append("| File | Description |")
    lines.append("|---|---|")
    lines.append(f"| `{output_dir}/motif_enrichment.csv` | Enrichment table ({len(enrichment_df)} motifs) |")
    lines.append(f"| `{output_dir}/motif_hits_per_sequence.csv` | Per-hit positions ({n_hits:,} hits) |")
    lines.append(f"| `{output_dir}/motif_report.md` | This report |")
    lines.append("")

    content = "\n".join(lines)
    report_path.write_text(content)
    print(f"Wrote markdown report: {report_path}", file=sys.stderr)
    return str(report_path)


# =============================================================================
# GC content verification
# =============================================================================


def verify_gc_content(
    designed: List[Tuple[str, str]],
    background: List[Tuple[str, str]],
) -> None:
    """Print GC content comparison between designed and background sequences."""
    def gc(seq):
        s = seq.upper()
        return (s.count("G") + s.count("C")) / len(s) if len(s) > 0 else 0

    d_gc = [gc(s) for _, s in designed]
    b_gc = [gc(s) for _, s in background]

    d_mean = np.mean(d_gc) * 100
    b_mean = np.mean(b_gc) * 100
    diff = abs(d_mean - b_mean)

    print(
        f"GC content — designed: {d_mean:.1f}%, background: {b_mean:.1f}%, "
        f"diff: {diff:.1f}%",
        file=sys.stderr,
    )
    if diff > 2.0:
        print(
            f"WARNING: GC difference ({diff:.1f}%) exceeds 2% threshold",
            file=sys.stderr,
        )


# =============================================================================
# Main pipeline
# =============================================================================


def run_motif_scan(
    sequences: List[Tuple[str, str]],
    output_dir: str,
    motifs_path: Optional[str] = None,
    motif_db: Optional[str] = None,
    pthresh: float = 0.001,
    n_shuffles: int = 5,
    bg_seed: int = 42,
    top_n: int = 20,
    fdr_threshold: float = 0.05,
    write_report: bool = False,
    target_tissue: Optional[str] = None,
) -> pd.DataFrame:
    """
    Full motif scanning pipeline.

    1. Generate dinucleotide-shuffled background
    2. Scan designed + background sequences
    3. Compute per-motif enrichment (Fisher's exact + BH FDR)
    4. Write CSV outputs + stdout summary
    5. Optionally write a standalone markdown report (--report)

    Returns the enrichment DataFrame.
    """
    # Step 1: Background
    print(f"Generating background ({n_shuffles} shuffles per sequence)...", file=sys.stderr)
    background = generate_background(sequences, n_shuffles=n_shuffles, seed=bg_seed)
    verify_gc_content(sequences, background)

    # Step 2: Scan designed
    designed_hits = scan_all(
        sequences, motifs_path=motifs_path, pthresh=pthresh, motif_db=motif_db
    )

    # Step 3: Scan background
    background_hits = scan_all(
        background, motifs_path=motifs_path, pthresh=pthresh, motif_db=motif_db
    )

    # Step 4: Enrichment
    print("Computing enrichment...", file=sys.stderr)
    designed_ids = [sid for sid, _ in sequences]
    background_ids = [sid for sid, _ in background]

    enrichment_df = compute_enrichment(
        designed_hits,
        background_hits,
        designed_ids,
        background_ids,
        fdr_threshold=fdr_threshold,
    )

    # Step 5: CSV outputs + stdout summary
    generate_report(
        enrichment_df,
        designed_hits,
        output_dir,
        top_n=top_n,
        fdr_threshold=fdr_threshold,
    )

    # Step 6: Markdown report (optional, off by default)
    if write_report:
        generate_markdown_report(
            enrichment_df,
            designed_hits,
            sequences,
            background,
            output_dir,
            target_tissue=target_tissue,
            pthresh=pthresh,
            fdr_threshold=fdr_threshold,
            top_n=top_n,
        )

    return enrichment_df


# =============================================================================
# CLI
# =============================================================================


def main():
    parser = argparse.ArgumentParser(
        description="Scan DNA sequences for TF binding motifs and compute enrichment vs background",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # From FASTA
  %(prog)s --fasta sequences.fa --output-dir results/motifs/

  # From CSV column
  %(prog)s --csv results.csv --seq-column sequence --output-dir results/motifs/

  # From ISM trajectory directory
  %(prog)s --ism-dir results/seed-exploration-mhb/ --output-dir results/motifs/

  # Use full JASPAR 2026 vertebrate CORE (1019 motifs)
  %(prog)s --fasta seqs.fa --motif-db jaspar2026_vertebrates --output-dir results/motifs/

  # Custom MEME file and stricter p-value
  %(prog)s --fasta seqs.fa --motifs /path/to/jaspar.meme --pthresh 0.0001
""",
    )

    # Input (mutually exclusive)
    input_group = parser.add_mutually_exclusive_group(required=True)
    input_group.add_argument("--fasta", type=str, help="FASTA file with sequences")
    input_group.add_argument("--csv", type=str, help="CSV file with sequence column")
    input_group.add_argument(
        "--ism-dir", type=str, help="Directory with ISM trajectory CSVs"
    )
    input_group.add_argument(
        "--sequences", nargs="+", help="Direct DNA sequences as arguments"
    )

    # CSV options
    parser.add_argument(
        "--seq-column",
        type=str,
        default="sequence",
        help="Column name for sequences in CSV (default: sequence)",
    )
    parser.add_argument(
        "--id-column",
        type=str,
        default=None,
        help="Column name for sequence IDs in CSV (default: row index)",
    )

    # Motif options
    parser.add_argument(
        "--motif-db",
        type=str,
        default=None,
        choices=[
            "jaspar_consensus",
            "jaspar2026_vertebrates",
            "jaspar2024_vertebrates",
            "hocomoco_v13",
            "hocomoco_v12",
        ],
        help=(
            "Named motif database (default preference: jaspar_consensus -> "
            "jaspar2026_vertebrates -> hocomoco_v13). "
            "JASPAR vertebrate sets are fetched on first use via pyjaspar and cached."
        ),
    )
    parser.add_argument(
        "--motifs",
        type=str,
        default=None,
        help="Explicit path to a MEME file (overrides --motif-db).",
    )
    parser.add_argument(
        "--pthresh",
        type=float,
        default=0.001,
        help="FIMO p-value threshold (default: 0.001)",
    )

    # Background options
    parser.add_argument(
        "--n-shuffles",
        type=int,
        default=5,
        help="Number of dinucleotide shuffles per input sequence (default: 5)",
    )
    parser.add_argument(
        "--bg-seed",
        type=int,
        default=42,
        help="Random seed for background generation (default: 42)",
    )

    # Output options
    parser.add_argument(
        "--output-dir",
        type=str,
        required=True,
        help="Directory for output files",
    )
    parser.add_argument(
        "--top-n",
        type=int,
        default=20,
        help="Number of top motifs to show in summary (default: 20)",
    )
    parser.add_argument(
        "--fdr",
        type=float,
        default=0.05,
        help="FDR significance threshold (default: 0.05)",
    )

    # Report options
    parser.add_argument(
        "--report",
        action="store_true",
        help="Generate a markdown report (motif_report.md) in the output directory (off by default)",
    )
    parser.add_argument(
        "--target-tissue",
        type=str,
        default=None,
        help="Target tissue name for the report header (e.g., 'MHB', 'adaxial')",
    )

    args = parser.parse_args()

    # Load sequences
    sequences = load_sequences(
        fasta=args.fasta,
        csv_path=args.csv,
        seq_column=args.seq_column,
        id_column=args.id_column,
        ism_dir=args.ism_dir,
        direct=args.sequences,
    )

    if not sequences:
        print("Error: no valid sequences loaded", file=sys.stderr)
        sys.exit(1)

    # Run pipeline
    run_motif_scan(
        sequences=sequences,
        output_dir=args.output_dir,
        motifs_path=args.motifs,
        motif_db=args.motif_db,
        pthresh=args.pthresh,
        n_shuffles=args.n_shuffles,
        bg_seed=args.bg_seed,
        top_n=args.top_n,
        fdr_threshold=args.fdr,
        write_report=args.report,
        target_tissue=args.target_tissue,
    )


if __name__ == "__main__":
    main()
