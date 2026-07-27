"""
Batch OOD analysis for designed CRE sequences.

Wraps Polygraph's embedding_analysis() to produce comprehensive OOD reports:
- UMAP/PCA visualizations (designed vs reference)
- 1-NN statistics, SVM AUROC, Hotelling T2
- Distance-to-reference distributions
- Per-sequence score table

Intended to run after all designs are complete (paper figure generation).
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from agenticcre.polygraph.reference import load_reference_sequences, make_combined_dataframe


def batch_ood_analysis(
    designed_sequences: List[str],
    reference_set: str = "decima_fullwindow",
    output_dir: Optional[str] = None,
    k: int = 6,
    n_neighbors: int = 5,
    designed_group: str = "designed",
    sequence_labels: Optional[List[str]] = None,
    max_reference: int = 5000,
    save_plots: bool = True,
) -> Dict[str, Any]:
    """
    Comprehensive batch OOD analysis using Polygraph's embedding_analysis.

    Runs the full Polygraph suite: PCA, UMAP, 1-NN, KNN diversity,
    distance-to-reference, distribution shift (Hotelling T2), and SVM
    classification.

    Args:
        designed_sequences: List of designed DNA sequences
        reference_set: Reference set name or path to TSV
        output_dir: Directory to save results and plots (None = no saving)
        k: K-mer size for embedding (default: 6)
        n_neighbors: Neighbors for KNN analysis (keep < smallest group size)
        designed_group: Group label for designed sequences
        sequence_labels: Optional per-sequence labels (e.g., "seed_42_MHB")
        max_reference: Max reference sequences to include
        save_plots: Whether to generate and save plots

    Returns:
        Dict with:
            - per_sequence: DataFrame with per-sequence metrics
            - summary: Aggregate OOD statistics
            - svm_performance: SVM accuracy/AUROC
            - one_nn_stats: 1-NN reference proportion and test
            - distribution_shift: Hotelling T2 test results
            - knn_diversity: Within-group KNN distance stats
            - anndata: The full AnnData object (for custom downstream use)
            - output_dir: Where results were saved (if applicable)
    """
    import polygraph.sequence as pgseq
    import polygraph.embedding as pgemb

    if not designed_sequences:
        return {"error": "No designed sequences provided"}

    # Build combined DataFrame
    combined_df = make_combined_dataframe(
        designed_sequences=designed_sequences,
        reference_set=reference_set,
        designed_group=designed_group,
        sequence_labels=sequence_labels,
        max_reference=max_reference,
    )

    n_ref = (combined_df["Group"] == "reference").sum()
    n_des = (combined_df["Group"] == designed_group).sum()
    print(f"Running Polygraph analysis: {n_des} designed vs {n_ref} reference sequences")

    # Compute k-mer embedding matrix
    kmer_matrix = pgseq.kmer_frequencies(combined_df, k=k, normalize=True)

    # Adjust n_neighbors to be safe for small groups
    min_group_size = combined_df["Group"].value_counts().min()
    safe_neighbors = min(n_neighbors, min_group_size - 2)
    if safe_neighbors < 2:
        safe_neighbors = 2
    if safe_neighbors != n_neighbors:
        print(f"Adjusted n_neighbors from {n_neighbors} to {safe_neighbors} (small group)")

    # Run embedding analysis steps individually (instead of embedding_analysis())
    # to handle small designed groups gracefully (SVM needs >= 5 samples for CV)
    from anndata import AnnData

    ad = AnnData(kmer_matrix, obs=combined_df.reset_index(drop=True))
    ad = ad[:, ad.X.sum(0) > 0]

    ad = pgemb.embedding_pca(ad)
    ad = pgemb.embedding_umap(ad, n_neighbors=safe_neighbors)
    ad = pgemb.differential_analysis(ad, "reference", "Group")
    ad = pgemb.reference_1nn(ad, "reference", "Group", use_pca=True)

    if min_group_size >= safe_neighbors + 1:
        ad = pgemb.group_diversity(ad, safe_neighbors, "Group", use_pca=True)
    else:
        print(f"Skipping KNN diversity (need {safe_neighbors + 1} samples, have {min_group_size})")

    ad = pgemb.dist_to_reference(ad, "reference", "Group", use_pca=True)

    try:
        ad = pgemb.distribution_shift(ad, "reference", "Group", use_pca=True)
    except Exception as e:
        print(f"Skipping distribution shift test: {e}")

    # SVM requires >= 5 samples per group for 5-fold CV
    if min_group_size >= 5:
        from polygraph.classifier import groupwise_svm
        ad = groupwise_svm(ad, "reference", group_col="Group", cv=5, is_kernel=False)
    elif min_group_size >= 2:
        from polygraph.classifier import groupwise_svm
        cv_folds = min(min_group_size, 3)
        try:
            ad = groupwise_svm(ad, "reference", group_col="Group", cv=cv_folds, is_kernel=False)
        except Exception as e:
            print(f"Skipping SVM (too few samples): {e}")
    else:
        print(f"Skipping SVM classifier (need >= 2 designed sequences, have {min_group_size})")

    # --- Extract per-sequence metrics for designed sequences ---
    designed_mask = ad.obs["Group"] == designed_group
    per_seq_df = ad.obs.loc[designed_mask].copy()

    # Add sequence labels if provided
    if sequence_labels:
        per_seq_df["label"] = sequence_labels

    # Add GC content (compute directly from sequences to avoid index mismatch)
    designed_seqs = per_seq_df["Sequence"].tolist()
    per_seq_df["gc_content"] = [
        (s.upper().count("G") + s.upper().count("C")) / len(s) if len(s) > 0 else 0
        for s in designed_seqs
    ]

    # --- Extract summary statistics ---
    summary = {
        "n_designed": n_des,
        "n_reference": n_ref,
        "kmer_k": k,
        "n_neighbors": safe_neighbors,
    }

    # Distance to reference
    ref_dist_col = "Distance to closest reference"
    if ref_dist_col in per_seq_df.columns:
        summary["mean_dist_to_reference"] = round(float(per_seq_df[ref_dist_col].mean()), 6)
        summary["std_dist_to_reference"] = round(float(per_seq_df[ref_dist_col].std()), 6)
        summary["median_dist_to_reference"] = round(float(per_seq_df[ref_dist_col].median()), 6)

    # KNN diversity
    knn_col = "KNN Distance"
    if knn_col in per_seq_df.columns:
        summary["mean_knn_diversity"] = round(float(per_seq_df[knn_col].mean()), 6)

    # SVM performance
    svm_perf = {}
    if "svm_performance" in ad.uns:
        svm_raw = ad.uns["svm_performance"]
        for metric_name, metric_df in svm_raw.items():
            if hasattr(metric_df, "to_dict"):
                svm_perf[metric_name] = metric_df.to_dict()
            else:
                svm_perf[metric_name] = str(metric_df)
        # Extract key number: AUROC for designed group
        if "AUROC" in svm_raw:
            auroc_df = svm_raw["AUROC"]
            if hasattr(auroc_df, "loc") and designed_group in auroc_df.index:
                summary["svm_auroc"] = round(float(auroc_df.loc[designed_group]), 4)

    # 1-NN stats
    one_nn_stats = {}
    if "1NN_ref_prop_test" in ad.uns:
        nn_test = ad.uns["1NN_ref_prop_test"]
        if hasattr(nn_test, "to_dict"):
            one_nn_stats = nn_test.to_dict()
        else:
            one_nn_stats = str(nn_test)
        # Extract key number
        if hasattr(nn_test, "loc") and designed_group in nn_test.index:
            summary["one_nn_ref_fraction"] = round(float(nn_test.loc[designed_group, "ref_prop"]), 4)

    # Distribution shift
    dist_shift = {}
    if "dist_shift_test" in ad.uns:
        ds_test = ad.uns["dist_shift_test"]
        if hasattr(ds_test, "to_dict"):
            dist_shift = ds_test.to_dict()
        else:
            dist_shift = str(ds_test)
        if hasattr(ds_test, "loc") and designed_group in ds_test.index:
            summary["hotelling_t2_pval"] = round(float(ds_test.loc[designed_group, "padj"]), 6)

    # --- Save results ---
    if output_dir:
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)

        # Per-sequence scores CSV
        scores_path = out_path / "ood_per_sequence_scores.csv"
        per_seq_df.to_csv(scores_path)
        print(f"Saved per-sequence scores: {scores_path}")

        # Summary JSON
        summary_path = out_path / "ood_summary.json"
        with open(summary_path, "w") as f:
            json.dump(summary, f, indent=2, default=str)
        print(f"Saved summary: {summary_path}")

        # Plots
        if save_plots:
            _save_plots(ad, designed_group, out_path)

    # --- Interpretation ---
    interpretation = _interpret_results(summary)

    return {
        "per_sequence": per_seq_df,
        "summary": summary,
        "svm_performance": svm_perf,
        "one_nn_stats": one_nn_stats,
        "distribution_shift": dist_shift,
        "interpretation": interpretation,
        "anndata": ad,
        "output_dir": str(output_dir) if output_dir else None,
    }


def _save_plots(ad, designed_group: str, output_dir: Path):
    """Generate and save Polygraph visualization plots."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        # --- UMAP plot ---
        if "X_umap" in ad.obsm:
            fig, ax = plt.subplots(1, 1, figsize=(8, 6))
            groups = ad.obs["Group"].unique()
            colors = {"reference": "#cccccc", designed_group: "#e74c3c"}
            for group in groups:
                mask = ad.obs["Group"] == group
                coords = ad.obsm["X_umap"][mask]
                alpha = 0.3 if group == "reference" else 0.8
                size = 5 if group == "reference" else 30
                zorder = 1 if group == "reference" else 2
                ax.scatter(
                    coords[:, 0], coords[:, 1],
                    label=group, alpha=alpha, s=size,
                    c=colors.get(group, "#3498db"), zorder=zorder,
                )
            ax.set_xlabel("UMAP 1")
            ax.set_ylabel("UMAP 2")
            ax.set_title("Designed vs Reference Sequences (k-mer UMAP)")
            ax.legend()
            fig.tight_layout()
            fig.savefig(output_dir / "umap_designed_vs_reference.png", dpi=150)
            fig.savefig(output_dir / "umap_designed_vs_reference.pdf")
            plt.close(fig)
            print(f"Saved UMAP plot: {output_dir / 'umap_designed_vs_reference.png'}")

        # --- PCA plot ---
        if "X_pca" in ad.obsm:
            fig, ax = plt.subplots(1, 1, figsize=(8, 6))
            for group in ad.obs["Group"].unique():
                mask = ad.obs["Group"] == group
                coords = ad.obsm["X_pca"][mask]
                alpha = 0.3 if group == "reference" else 0.8
                size = 5 if group == "reference" else 30
                zorder = 1 if group == "reference" else 2
                ax.scatter(
                    coords[:, 0], coords[:, 1],
                    label=group, alpha=alpha, s=size,
                    c=colors.get(group, "#3498db"), zorder=zorder,
                )
            ax.set_xlabel("PC 1")
            ax.set_ylabel("PC 2")
            ax.set_title("Designed vs Reference Sequences (k-mer PCA)")
            ax.legend()
            fig.tight_layout()
            fig.savefig(output_dir / "pca_designed_vs_reference.png", dpi=150)
            fig.savefig(output_dir / "pca_designed_vs_reference.pdf")
            plt.close(fig)
            print(f"Saved PCA plot: {output_dir / 'pca_designed_vs_reference.png'}")

        # --- Distance to reference boxplot ---
        ref_dist_col = "Distance to closest reference"
        if ref_dist_col in ad.obs.columns:
            fig, ax = plt.subplots(1, 1, figsize=(6, 5))
            groups_data = []
            group_names = []
            for group in ad.obs["Group"].unique():
                mask = ad.obs["Group"] == group
                groups_data.append(ad.obs.loc[mask, ref_dist_col].values)
                group_names.append(group)
            bp = ax.boxplot(groups_data, labels=group_names, patch_artist=True)
            for patch, group in zip(bp["boxes"], group_names):
                patch.set_facecolor("#cccccc" if group == "reference" else "#e74c3c")
                patch.set_alpha(0.6)
            ax.set_ylabel("Euclidean distance to closest reference")
            ax.set_title("Distance to Nearest Reference Sequence")
            fig.tight_layout()
            fig.savefig(output_dir / "distance_to_reference_boxplot.png", dpi=150)
            fig.savefig(output_dir / "distance_to_reference_boxplot.pdf")
            plt.close(fig)
            print(f"Saved distance boxplot: {output_dir / 'distance_to_reference_boxplot.png'}")

    except Exception as e:
        print(f"Warning: plot generation failed: {e}")


def _interpret_results(summary: Dict[str, Any]) -> str:
    """Generate a human-readable interpretation of OOD results."""
    lines = []

    # SVM AUROC interpretation
    auroc = summary.get("svm_auroc")
    if auroc is not None:
        if auroc < 0.6:
            lines.append(
                f"SVM AUROC={auroc:.2f}: Designed sequences are nearly indistinguishable "
                "from reference (strongly in-distribution)."
            )
        elif auroc < 0.75:
            lines.append(
                f"SVM AUROC={auroc:.2f}: Designed sequences show moderate divergence "
                "from reference (mildly out-of-distribution)."
            )
        elif auroc < 0.9:
            lines.append(
                f"SVM AUROC={auroc:.2f}: Designed sequences are distinguishable from "
                "reference (moderately out-of-distribution)."
            )
        else:
            lines.append(
                f"SVM AUROC={auroc:.2f}: Designed sequences are clearly different from "
                "reference (strongly out-of-distribution). Consider checking for "
                "degenerate sequences or extreme GC bias."
            )

    # 1-NN interpretation
    ref_frac = summary.get("one_nn_ref_fraction")
    if ref_frac is not None:
        lines.append(
            f"1-NN ref fraction={ref_frac:.2f}: "
            f"{'Most' if ref_frac > 0.5 else 'Fewer than half of'} designed sequences "
            f"have a reference sequence as their nearest neighbor."
        )

    # Hotelling T2
    t2_pval = summary.get("hotelling_t2_pval")
    if t2_pval is not None:
        if t2_pval > 0.05:
            lines.append(
                f"Hotelling T2 p={t2_pval:.4f}: No significant distributional shift "
                "(designed sequences occupy same region as reference)."
            )
        else:
            lines.append(
                f"Hotelling T2 p={t2_pval:.4f}: Significant distributional shift detected "
                "(designed sequences occupy a different region than reference)."
            )

    if not lines:
        return "Insufficient data for interpretation."

    return " ".join(lines)
