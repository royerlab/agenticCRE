#!/usr/bin/env python3
"""
Run Polygraph OOD analysis on designed CRE sequences.

Accepts designed sequences from multiple input formats (FASTA, CSV, ISM trajectory
directory) and produces a comprehensive OOD report with visualizations.

Usage:
    # From FASTA file
    python run_ood_analysis.py --fasta designed_sequences.fa --output-dir results/polygraph/

    # From CSV (column containing sequences)
    python run_ood_analysis.py --csv results.csv --seq-column sequence \
        --label-column seed --output-dir results/polygraph/

    # From ISM trajectory directory (extracts final sequences from each CSV)
    python run_ood_analysis.py --ism-dir results/seed-exploration-mhb/ \
        --output-dir results/polygraph/

    # Quick mode (per-sequence scores only, no batch analysis)
    python run_ood_analysis.py --fasta seqs.fa --quick

    # Custom reference set
    python run_ood_analysis.py --fasta seqs.fa --reference /path/to/reference.tsv

    # With report generation
    python run_ood_analysis.py --fasta seqs.fa --output-dir results/ --report
"""

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional, Tuple


def load_sequences_from_fasta(fasta_path: str) -> Tuple[List[str], List[str]]:
    """Load sequences and labels from FASTA file."""
    sequences = []
    labels = []
    current_label = None
    current_seq = []

    with open(fasta_path) as f:
        for line in f:
            line = line.strip()
            if line.startswith(">"):
                if current_label is not None:
                    sequences.append("".join(current_seq))
                    labels.append(current_label)
                current_label = line[1:].split()[0]  # First word after >
                current_seq = []
            else:
                current_seq.append(line.upper())

    if current_label is not None:
        sequences.append("".join(current_seq))
        labels.append(current_label)

    return sequences, labels


def load_sequences_from_csv(
    csv_path: str,
    seq_column: str = "sequence",
    label_column: Optional[str] = None,
) -> Tuple[List[str], List[str]]:
    """Load sequences from CSV file."""
    import pandas as pd

    df = pd.read_csv(csv_path)
    if seq_column not in df.columns:
        raise ValueError(
            f"Column '{seq_column}' not found in {csv_path}. "
            f"Available: {list(df.columns)}"
        )

    sequences = df[seq_column].tolist()
    if label_column and label_column in df.columns:
        labels = df[label_column].astype(str).tolist()
    else:
        labels = [f"seq_{i}" for i in range(len(sequences))]

    return sequences, labels


def load_sequences_from_ism_dir(ism_dir: str) -> Tuple[List[str], List[str]]:
    """Extract final sequences from ISM trajectory CSVs."""
    import pandas as pd

    ism_path = Path(ism_dir)
    csv_files = sorted(ism_path.glob("*.csv"))
    if not csv_files:
        csv_files = sorted(ism_path.glob("**/*optimization*.csv"))

    sequences = []
    labels = []

    for csv_file in csv_files:
        try:
            df = pd.read_csv(csv_file)
            # Find the sequence column
            seq_col = None
            for col in ["sequence", "Sequence", "best_sequence", "optimized_sequence"]:
                if col in df.columns:
                    seq_col = col
                    break
            if seq_col is None:
                continue

            # Get the last row (final optimized sequence)
            final_seq = df[seq_col].iloc[-1]
            if isinstance(final_seq, str) and len(final_seq) >= 100:
                sequences.append(final_seq.upper())
                labels.append(csv_file.stem)
        except Exception as e:
            print(f"Warning: skipping {csv_file.name}: {e}")

    return sequences, labels


def generate_report(results: dict, output_dir: Path, sequences: List[str], labels: List[str]):
    """Generate a markdown report summarizing the OOD analysis."""
    summary = results["summary"]
    interpretation = results.get("interpretation", "")

    report_lines = [
        "# Polygraph OOD Analysis Report",
        "",
        "## Summary",
        "",
        f"- **Designed sequences**: {summary.get('n_designed', len(sequences))}",
        f"- **Reference sequences**: {summary.get('n_reference', 'N/A')}",
        f"- **K-mer size**: {summary.get('kmer_k', 6)}",
        "",
        "## OOD Metrics",
        "",
        f"| Metric | Value | Interpretation |",
        f"|--------|-------|----------------|",
    ]

    auroc = summary.get("svm_auroc")
    if auroc is not None:
        ood_level = "in-dist" if auroc < 0.6 else "mild OOD" if auroc < 0.75 else "moderate OOD" if auroc < 0.9 else "strong OOD"
        report_lines.append(f"| SVM AUROC | {auroc:.3f} | {ood_level} |")

    ref_frac = summary.get("one_nn_ref_fraction")
    if ref_frac is not None:
        report_lines.append(f"| 1-NN ref fraction | {ref_frac:.3f} | {'good' if ref_frac > 0.5 else 'low'} |")

    t2_pval = summary.get("hotelling_t2_pval")
    if t2_pval is not None:
        report_lines.append(f"| Hotelling T2 p-value | {t2_pval:.4f} | {'no shift' if t2_pval > 0.05 else 'significant shift'} |")

    dist_mean = summary.get("mean_dist_to_reference")
    if dist_mean is not None:
        report_lines.append(f"| Mean dist to reference | {dist_mean:.4f} | — |")

    report_lines.extend([
        "",
        "## Interpretation",
        "",
        interpretation,
        "",
        "## Per-Sequence Scores",
        "",
    ])

    per_seq = results.get("per_sequence")
    if per_seq is not None and hasattr(per_seq, "to_markdown"):
        cols_to_show = [c for c in ["Distance to closest reference", "KNN Distance", "gc_content", "label"]
                        if c in per_seq.columns]
        if cols_to_show:
            report_lines.append(per_seq[cols_to_show].to_markdown())

    report_lines.extend([
        "",
        "## Plots",
        "",
        "![UMAP](umap_designed_vs_reference.png)",
        "",
        "![PCA](pca_designed_vs_reference.png)",
        "",
        "![Distance Boxplot](distance_to_reference_boxplot.png)",
    ])

    report_path = output_dir / "ood_report.md"
    with open(report_path, "w") as f:
        f.write("\n".join(report_lines))
    print(f"Saved report: {report_path}")


def main():
    parser = argparse.ArgumentParser(
        description="Run Polygraph OOD analysis on designed CRE sequences"
    )

    # Input options (mutually exclusive)
    input_group = parser.add_mutually_exclusive_group(required=True)
    input_group.add_argument("--fasta", type=str, help="FASTA file with designed sequences")
    input_group.add_argument("--csv", type=str, help="CSV file with designed sequences")
    input_group.add_argument("--ism-dir", type=str, help="Directory with ISM trajectory CSVs")

    # CSV-specific options
    parser.add_argument("--seq-column", type=str, default="sequence", help="Column name for sequences (CSV)")
    parser.add_argument("--label-column", type=str, default=None, help="Column name for labels (CSV)")

    # Analysis options
    parser.add_argument("--reference", type=str, default="zebrafish_atac", help="Reference set name or path")
    parser.add_argument("--k", type=int, default=6, help="K-mer size")
    parser.add_argument("--n-neighbors", type=int, default=5, help="KNN neighbors")
    parser.add_argument("--max-reference", type=int, default=5000, help="Max reference sequences")
    parser.add_argument("--output-dir", type=str, required=True, help="Output directory")
    parser.add_argument("--quick", action="store_true", help="Quick mode (per-sequence scores only)")
    parser.add_argument("--report", action="store_true", help="Generate markdown report")

    args = parser.parse_args()

    # Load sequences
    if args.fasta:
        sequences, labels = load_sequences_from_fasta(args.fasta)
    elif args.csv:
        sequences, labels = load_sequences_from_csv(args.csv, args.seq_column, args.label_column)
    elif args.ism_dir:
        sequences, labels = load_sequences_from_ism_dir(args.ism_dir)

    if not sequences:
        print("Error: no sequences loaded")
        sys.exit(1)

    print(f"Loaded {len(sequences)} designed sequences")

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    if args.quick:
        # Quick mode: per-sequence scores only
        from agenticcre.polygraph import quick_ood_score

        results = quick_ood_score(
            sequences=sequences,
            reference_set=args.reference,
            k=args.k,
        )

        # Save results
        import pandas as pd
        scores_df = pd.DataFrame(results["per_sequence"])
        scores_df["label"] = labels
        scores_path = output_dir / "ood_quick_scores.csv"
        scores_df.to_csv(scores_path, index=False)
        print(f"\nSaved quick scores: {scores_path}")

        summary_path = output_dir / "ood_quick_summary.json"
        with open(summary_path, "w") as f:
            json.dump(results["summary"], f, indent=2)
        print(f"Saved summary: {summary_path}")

        # Print summary
        print(f"\n=== Quick OOD Summary ===")
        for k, v in results["summary"].items():
            print(f"  {k}: {v}")

    else:
        # Full batch analysis
        from agenticcre.polygraph import batch_ood_analysis

        results = batch_ood_analysis(
            designed_sequences=sequences,
            reference_set=args.reference,
            output_dir=str(output_dir),
            k=args.k,
            n_neighbors=args.n_neighbors,
            sequence_labels=labels,
            max_reference=args.max_reference,
        )

        # Print summary
        print(f"\n=== OOD Analysis Summary ===")
        for k, v in results["summary"].items():
            print(f"  {k}: {v}")
        print(f"\n{results['interpretation']}")

        # Generate report
        if args.report:
            generate_report(results, output_dir, sequences, labels)


if __name__ == "__main__":
    main()
