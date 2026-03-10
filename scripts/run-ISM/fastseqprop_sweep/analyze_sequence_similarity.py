#!/usr/bin/env python3
"""
Analyze sequence similarity across FastSeqProp sweep configs.

Computes pairwise Hamming distances, clusters configs by sequence similarity,
and checks whether different hyperparameter settings converge to the same
local optimum.
"""

import json
import sys
from pathlib import Path

import numpy as np

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def main():
    results_dir = Path(__file__).parent.parent.parent.parent / "results" / "fastseqprop_sweep"
    if not results_dir.exists():
        print(f"ERROR: {results_dir} not found")
        sys.exit(1)

    # Load all final sequences
    configs = []
    for d in sorted(results_dir.glob("config_*")):
        sp = d / "summary.json"
        if not sp.exists():
            continue
        s = json.load(open(sp))
        configs.append({
            "id": s["config_id"],
            "label": s["label"],
            "score": s["best_score"],
            "seq": s["best_sequence"],
            "start": s["start_sequence"],
            "n_edits": s["n_edits"],
        })

    configs.sort(key=lambda x: -x["score"])
    n = len(configs)
    L = len(configs[0]["seq"])
    print(f"Loaded {n} configs, sequence length = {L}bp")
    print()

    # Pairwise Hamming distance matrix (indexed by rank order)
    seqs = [c["seq"] for c in configs]
    ham = np.zeros((n, n), dtype=int)
    for i in range(n):
        for j in range(i + 1, n):
            d = sum(1 for a, b in zip(seqs[i], seqs[j]) if a != b)
            ham[i, j] = d
            ham[j, i] = d

    # Print top 10 pairwise distances
    print("TOP 10 CONFIGS - PAIRWISE HAMMING DISTANCES (out of 200bp)")
    print("=" * 90)
    header = "          "
    for c in configs[:10]:
        header += f"  c{c['id']:02d}"
    print(header)
    print("-" * 90)
    for i in range(10):
        row = f"c{configs[i]['id']:02d}({configs[i]['score']:.2f})"
        row = row.ljust(10)
        for j in range(10):
            if i == j:
                row += "    -"
            else:
                row += f"  {ham[i, j]:3d}"
        print(row)
    print()

    # Edits from start
    start = configs[0]["start"]
    print("EDITS FROM START SEQUENCE (grelu seed=42):")
    for c in configs[:10]:
        edits = sum(1 for a, b in zip(start, c["seq"]) if a != b)
        print(f"  config {c['id']:2d}: {edits:3d}/200 edits, score={c['score']:.3f}")
    print()

    # Top 5 consensus
    print("TOP 5 - POSITION-BY-POSITION CONSENSUS:")
    top5 = [c["seq"] for c in configs[:5]]
    n_agree = 0
    disagree_pos = []
    for pos in range(L):
        bases = set(s[pos] for s in top5)
        if len(bases) == 1:
            n_agree += 1
        else:
            disagree_pos.append(pos)
    print(f"  Consensus positions: {n_agree}/{L} ({100 * n_agree / L:.1f}%)")
    print(f"  Disagreement positions: {len(disagree_pos)}/{L} ({100 * len(disagree_pos) / L:.1f}%)")
    print()

    # All-28 consensus
    print("ALL 28 CONFIGS - POSITION-BY-POSITION CONSENSUS:")
    all_seqs = [c["seq"] for c in configs]
    n_agree_all = 0
    for pos in range(L):
        bases = set(s[pos] for s in all_seqs)
        if len(bases) == 1:
            n_agree_all += 1
    print(f"  Consensus positions: {n_agree_all}/{L} ({100 * n_agree_all / L:.1f}%)")
    print()

    # Single-linkage clustering at multiple thresholds
    for threshold in [20, 30, 50]:
        print(f"CLUSTERING (single-linkage, threshold={threshold}bp):")
        visited = set()
        clusters = []
        for i in range(n):
            if i in visited:
                continue
            cluster = [i]
            visited.add(i)
            queue = [i]
            while queue:
                curr = queue.pop()
                for j in range(n):
                    if j not in visited and ham[curr, j] <= threshold:
                        cluster.append(j)
                        visited.add(j)
                        queue.append(j)
            clusters.append(cluster)

        for ci, cluster in enumerate(clusters):
            members = sorted(
                [(configs[i]["id"], configs[i]["score"]) for i in cluster],
                key=lambda x: -x[1],
            )
            labels = ", ".join(f"c{m[0]:02d}({m[1]:.2f})" for m in members[:6])
            if len(members) > 6:
                labels += f", ... +{len(members) - 6} more"
            print(f"  Cluster {ci + 1} ({len(cluster)} configs): {labels}")
        print()

    # Summary statistics
    print("HAMMING DISTANCE STATISTICS:")
    upper = ham[np.triu_indices(n, k=1)]
    print(f"  All pairs:  mean={upper.mean():.1f}, median={np.median(upper):.0f}, "
          f"min={upper.min()}, max={upper.max()}")

    # Top 5 pairs only
    top5_ham = ham[:5, :5]
    top5_upper = top5_ham[np.triu_indices(5, k=1)]
    print(f"  Top 5 only: mean={top5_upper.mean():.1f}, median={np.median(top5_upper):.0f}, "
          f"min={top5_upper.min()}, max={top5_upper.max()}")
    print()

    # Heatmap figure
    fig, ax = plt.subplots(figsize=(12, 10))
    im = ax.imshow(ham, cmap="YlOrRd_r", aspect="equal")
    labels = [f"c{c['id']:02d} ({c['score']:.2f})" for c in configs]
    ax.set_xticks(range(n))
    ax.set_xticklabels(labels, rotation=90, fontsize=7)
    ax.set_yticks(range(n))
    ax.set_yticklabels(labels, fontsize=7)
    ax.set_title(
        "Pairwise Hamming Distance Between Optimized Sequences\n"
        "(sorted by score, descending)",
        fontsize=13,
    )
    cbar = fig.colorbar(im, ax=ax, label="Hamming distance (out of 200bp)")

    # Annotate top-left 10x10
    for i in range(min(10, n)):
        for j in range(min(10, n)):
            if i != j:
                color = "white" if ham[i, j] > 100 else "black"
                ax.text(j, i, str(ham[i, j]), ha="center", va="center",
                        fontsize=6, color=color)

    plt.tight_layout()
    out_path = results_dir / "sweep_hamming_heatmap.png"
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {out_path}")


if __name__ == "__main__":
    main()
