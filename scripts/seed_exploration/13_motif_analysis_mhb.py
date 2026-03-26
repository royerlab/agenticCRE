#!/usr/bin/env python3
"""
Motif enrichment analysis of top MHB-optimized sequences from DanioDecima ISM.

Scans the top seeds (by specificity/log-gap) for JASPAR TF binding motifs,
compares against random sequences as background, and reports enriched motifs.

No GPU needed — runs on CPU.

Usage:
    python scripts/seed_exploration/13_motif_analysis_mhb.py
"""

import os
import re
import sys
from pathlib import Path
from collections import Counter, defaultdict

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# MHB seed exploration results (combined round 1 + round 2)
# Use absolute paths since results live in the main repo, not the worktree
_MAIN_REPO = "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE"
MHB_RESULTS = [
    f"{_MAIN_REPO}/results/seed-exploration-mhb",
    f"{_MAIN_REPO}/results/seed-exploration-midbrain_hindbrain_boundary-extended-seeds",
]

# Known MHB-associated TFs in zebrafish (literature)
MHB_KNOWN_TFS = {
    # Wnt/Fgf signaling
    "TCF7", "TCF7L2", "LEF1", "TCF4",  # Wnt pathway
    # Pax family (MHB identity)
    "PAX2", "PAX5", "PAX8",
    # Engrailed (MHB boundary)
    "EN1", "EN2",
    # Otx/Gbx boundary
    "OTX2", "GBX2",
    # FGF targets
    "ETV4", "ETV5", "ETS1", "ETS2",
    # General neural TFs
    "SOX2", "SOX3", "SOX9",
    # Signaling downstream
    "IRF", "SP1", "KLF4",
}

N_RANDOM_SEQS = 100  # Number of random background sequences
PVAL_THRESHOLD = 0.001  # More permissive for enrichment comparison


def find_repo_root():
    path = Path(__file__).resolve()
    for parent in [path] + list(path.parents):
        if (parent / ".git").exists():
            return parent
    return Path.cwd()


def load_mhb_sequences(repo_root=None):
    """Load all MHB seed exploration final sequences."""
    sequences = []
    seen = set()

    for rel_dir in MHB_RESULTS:
        results_dir = Path(rel_dir)
        if not results_dir.exists():
            continue

        for d in sorted(results_dir.iterdir()):
            if not d.is_dir() or d.name in ("logs", "figures", "figures_combined"):
                continue
            if d.name in seen:
                continue
            seen.add(d.name)

            csvs = list(d.glob("evolved_promoter_*_single.csv"))
            if not csvs:
                continue

            try:
                df = pd.read_csv(csvs[0])
                if len(df) == 0:
                    continue

                final = df.iloc[-1]
                target = float(final["Target_Mean"])
                background = float(final["Background_Mean"])
                gap = target - background
                log_gap = np.log(target + 0.1) - np.log(background + 0.1)

                # Determine type/label
                if d.name.startswith("random_seed"):
                    seed_match = re.search(r"seed(\d+)", d.name)
                    label = f"seed={seed_match.group(1)}" if seed_match else d.name
                    seq_type = "random"
                elif d.name.startswith("endogenous_"):
                    label = d.name.replace("endogenous_", "")
                    seq_type = "endogenous"
                else:
                    label = d.name
                    seq_type = "unknown"

                sequences.append({
                    "name": d.name,
                    "label": label,
                    "type": seq_type,
                    "target_mean": target,
                    "background_mean": background,
                    "gap": gap,
                    "log_gap": log_gap,
                    "sequence": final["Current_Element"],
                })
            except Exception as e:
                print(f"  ERROR: {d.name}: {e}")

    return sorted(sequences, key=lambda x: -x["gap"])


def generate_random_sequences(n, length=200, seed=42):
    """Generate random DNA sequences as background."""
    rng = np.random.RandomState(seed)
    bases = list("ATGC")
    seqs = []
    for _ in range(n):
        seq = "".join(rng.choice(bases, size=length))
        seqs.append(seq)
    return seqs


def scan_sequence_jaspar(sequence, pval_threshold=0.001):
    """Scan a single sequence with JASPAR. Returns list of hits."""
    try:
        from grelu.interpret.motifs import scan_sequences
        import tangermeme  # noqa — needed for motif scanning

        # Use tangermeme's JASPAR scanning
        hits_df = scan_sequences(
            sequences=[sequence],
            database="JASPAR2024_CORE_vertebrates",
            pvalue_threshold=pval_threshold,
        )

        results = []
        if hits_df is not None and len(hits_df) > 0:
            for _, row in hits_df.iterrows():
                results.append({
                    "tf_name": row.get("motif_name", row.get("name", "Unknown")),
                    "motif_id": row.get("motif_id", row.get("key", "")),
                    "score": float(row.get("score", 0)),
                    "pvalue": float(row.get("pvalue", row.get("p-value", 1.0))),
                    "start": int(row.get("start", 0)),
                    "end": int(row.get("end", 0)),
                    "strand": row.get("strand", "+"),
                })
        return results

    except Exception as e:
        print(f"  gReLU/tangermeme scan failed: {e}")
        print("  Falling back to MOODS scanning...")
        return scan_sequence_moods(sequence, pval_threshold)


def scan_sequence_moods(sequence, pval_threshold=0.001):
    """Fallback: scan with MOODS + pyjaspar."""
    try:
        import MOODS.scan
        import MOODS.tools
        import MOODS.parsers
        from pyjaspar import jaspardb

        # Load JASPAR database
        jdb = jaspardb(release="JASPAR2024")
        motifs = jdb.fetch_motifs(
            collection="CORE",
            tax_group=["vertebrates"],
        )

        results = []
        for motif in motifs:
            matrix = [
                list(motif.counts.get("A", [])),
                list(motif.counts.get("C", [])),
                list(motif.counts.get("G", [])),
                list(motif.counts.get("T", [])),
            ]

            if not matrix[0]:
                continue

            # Convert to log-odds
            bg = [0.25, 0.25, 0.25, 0.25]
            lo_matrix = MOODS.tools.log_odds(matrix, bg, len(matrix[0]))
            threshold = MOODS.tools.threshold_from_p(lo_matrix, bg, pval_threshold)

            # Scan both strands
            rc_matrix = MOODS.tools.reverse_complement(lo_matrix)
            scan_results = MOODS.scan.scan_dna(
                sequence, [lo_matrix, rc_matrix], bg, [threshold, threshold]
            )

            tf_name = motif.name
            motif_id = motif.matrix_id

            for strand_idx, strand_hits in enumerate(scan_results):
                strand = "+" if strand_idx == 0 else "-"
                for pos, score in strand_hits:
                    results.append({
                        "tf_name": tf_name,
                        "motif_id": motif_id,
                        "score": score,
                        "pvalue": pval_threshold,  # approximate
                        "start": pos,
                        "end": pos + len(matrix[0]),
                        "strand": strand,
                    })

        return results

    except ImportError as e:
        print(f"  MOODS/pyjaspar not available: {e}")
        print("  Using simple consensus matching as last resort...")
        return scan_sequence_consensus(sequence)


def scan_sequence_consensus(sequence):
    """Last resort: scan for known consensus motifs."""
    # Key MHB-relevant motifs (IUPAC consensus)
    MOTIFS = {
        "E-box (bHLH)": "CA[ACGT][ACGT]TG",
        "TCF/LEF (Wnt)": "CTTTG[AT][AT]",
        "Pax2": "G[CT]GTGAC[GT]",
        "ETS": "GGA[AT]",
        "Sox": "AACAA[AT]G",
        "TATA-box": "TATA[AT]A[AT]",
        "SP1/KLF": "GGGCGG",
        "AP-1": "TGA[CG]TCA",
        "GATA": "GATA[AG]",
        "FOX": "TGTTTAC",
    }

    results = []
    for tf_name, pattern in MOTIFS.items():
        for match in re.finditer(pattern, sequence):
            results.append({
                "tf_name": tf_name,
                "motif_id": "consensus",
                "score": len(match.group()),
                "pvalue": 0.001,
                "start": match.start(),
                "end": match.end(),
                "strand": "+",
            })
        # Reverse complement
        rc = reverse_complement(sequence)
        for match in re.finditer(pattern, rc):
            pos = len(sequence) - match.end()
            results.append({
                "tf_name": tf_name,
                "motif_id": "consensus",
                "score": len(match.group()),
                "pvalue": 0.001,
                "start": pos,
                "end": pos + len(match.group()),
                "strand": "-",
            })

    return results


def reverse_complement(seq):
    comp = {"A": "T", "T": "A", "G": "C", "C": "G", "N": "N"}
    return "".join(comp.get(b, "N") for b in reversed(seq.upper()))


def compute_enrichment(designed_counts, random_counts, n_designed, n_random):
    """Compute motif enrichment: designed vs random background."""
    all_tfs = set(designed_counts.keys()) | set(random_counts.keys())
    enrichment = []

    for tf in all_tfs:
        d_count = designed_counts.get(tf, 0)
        r_count = random_counts.get(tf, 0)

        d_freq = d_count / max(n_designed, 1)
        r_freq = r_count / max(n_random, 1)

        if r_freq > 0:
            fold_enrichment = d_freq / r_freq
        elif d_count > 0:
            fold_enrichment = float("inf")
        else:
            fold_enrichment = 0

        enrichment.append({
            "tf_name": tf,
            "designed_count": d_count,
            "designed_freq": d_freq,
            "random_count": r_count,
            "random_freq": r_freq,
            "fold_enrichment": fold_enrichment,
            "known_mhb": tf.upper() in {t.upper() for t in MHB_KNOWN_TFS},
        })

    return sorted(enrichment, key=lambda x: -x["fold_enrichment"])


def main():
    repo_root = find_repo_root()

    print("=" * 60)
    print("Motif Enrichment Analysis: Top MHB Sequences")
    print("=" * 60)

    # Load sequences
    print("\n--- Loading MHB sequences ---")
    sequences = load_mhb_sequences(repo_root)
    print(f"  Loaded {len(sequences)} conditions")

    # Select top sequences (by gap)
    top_n = min(8, len(sequences))
    top_seqs = sequences[:top_n]
    print(f"\n  Top {top_n} by specificity (gap):")
    for s in top_seqs:
        print(f"    {s['label']:20s}  gap={s['gap']:.3f}  target={s['target_mean']:.3f}  "
              f"log_gap={s['log_gap']:.3f}")

    # Generate random background
    print(f"\n--- Generating {N_RANDOM_SEQS} random background sequences ---")
    random_seqs = generate_random_sequences(N_RANDOM_SEQS)

    # Scan designed sequences
    print(f"\n--- Scanning {top_n} designed sequences ---")
    designed_all_hits = []
    designed_per_seq = {}

    for i, s in enumerate(top_seqs):
        hits = scan_sequence_jaspar(s["sequence"], pval_threshold=PVAL_THRESHOLD)
        designed_all_hits.extend(hits)
        designed_per_seq[s["label"]] = hits
        tf_names = [h["tf_name"] for h in hits]
        n_unique = len(set(tf_names))
        print(f"  [{i+1}/{top_n}] {s['label']}: {len(hits)} hits, {n_unique} unique TFs")

    # Scan random sequences
    print(f"\n--- Scanning {N_RANDOM_SEQS} random sequences ---")
    random_all_hits = []
    for i, seq in enumerate(random_seqs):
        hits = scan_sequence_jaspar(seq, pval_threshold=PVAL_THRESHOLD)
        random_all_hits.extend(hits)
        if (i + 1) % 20 == 0:
            print(f"  [{i+1}/{N_RANDOM_SEQS}] ...")

    # Count TF occurrences
    designed_counts = Counter(h["tf_name"] for h in designed_all_hits)
    random_counts = Counter(h["tf_name"] for h in random_all_hits)

    # Compute enrichment
    print(f"\n{'='*70}")
    print(f"MOTIF ENRICHMENT: Top {top_n} MHB Sequences vs Random")
    print(f"{'='*70}")
    print(f"Designed: {len(designed_all_hits)} total hits from {top_n} sequences")
    print(f"Random:   {len(random_all_hits)} total hits from {N_RANDOM_SEQS} sequences")

    enrichment = compute_enrichment(designed_counts, random_counts, top_n, N_RANDOM_SEQS)

    # Print enriched motifs
    print(f"\n{'TF Name':<25s} {'Designed':>10s} {'Random':>10s} {'Fold':>8s} {'MHB?':>6s}")
    print("-" * 65)

    n_shown = 0
    for e in enrichment:
        if e["designed_count"] == 0:
            continue
        if n_shown >= 30:
            break

        mhb_flag = " ***" if e["known_mhb"] else ""
        fold_str = f"{e['fold_enrichment']:.1f}x" if e["fold_enrichment"] != float("inf") else "inf"
        print(f"{e['tf_name']:<25s} {e['designed_count']:>10d} {e['random_count']:>10d} "
              f"{fold_str:>8s} {mhb_flag}")
        n_shown += 1

    # Highlight known MHB TFs
    print(f"\n--- Known MHB-associated TFs found ---")
    mhb_found = [e for e in enrichment if e["known_mhb"] and e["designed_count"] > 0]
    if mhb_found:
        for e in mhb_found:
            fold_str = f"{e['fold_enrichment']:.1f}x" if e["fold_enrichment"] != float("inf") else "inf"
            print(f"  {e['tf_name']}: {e['designed_count']} hits ({fold_str} vs random)")
    else:
        print("  None of the predefined MHB TFs found. Checking case-insensitive...")
        # Check partial matches
        for e in enrichment:
            if e["designed_count"] > 0:
                for known in MHB_KNOWN_TFS:
                    if known.lower() in e["tf_name"].lower() or e["tf_name"].lower() in known.lower():
                        fold_str = f"{e['fold_enrichment']:.1f}x" if e["fold_enrichment"] != float("inf") else "inf"
                        print(f"  {e['tf_name']} (matches {known}): {e['designed_count']} hits ({fold_str})")

    # Per-sequence TF profile
    print(f"\n--- Per-sequence motif profiles ---")
    for s in top_seqs:
        hits = designed_per_seq[s["label"]]
        tf_counts = Counter(h["tf_name"] for h in hits)
        top3 = tf_counts.most_common(5)
        top3_str = ", ".join(f"{tf}({n})" for tf, n in top3)
        print(f"  {s['label']:20s} [{len(hits)} hits]: {top3_str}")

    # Save results
    output_dir = repo_root / "results" / "motif-analysis-mhb"
    os.makedirs(output_dir, exist_ok=True)

    # Save enrichment table
    enrich_df = pd.DataFrame(enrichment)
    enrich_path = output_dir / "motif_enrichment_mhb.csv"
    enrich_df.to_csv(enrich_path, index=False)
    print(f"\nSaved enrichment table: {enrich_path}")

    # Save per-sequence hits
    all_rows = []
    for s in top_seqs:
        for hit in designed_per_seq[s["label"]]:
            row = {"sequence_label": s["label"], "gap": s["gap"], "log_gap": s["log_gap"]}
            row.update(hit)
            all_rows.append(row)
    hits_df = pd.DataFrame(all_rows)
    hits_path = output_dir / "motif_hits_per_sequence.csv"
    hits_df.to_csv(hits_path, index=False)
    print(f"Saved per-sequence hits: {hits_path}")

    print("\nDone!")


if __name__ == "__main__":
    main()
