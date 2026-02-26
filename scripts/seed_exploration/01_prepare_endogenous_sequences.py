#!/usr/bin/env python3
"""
Prepare endogenous promoter sequences for MHB seed exploration.

Extracts 200bp upstream of TSS for top DE genes in midbrain_hindbrain_boundary
at 16hpf. Falls back to known MHB marker genes (pax2a, fgf8a, en2a) if DE
analysis fails.

Output: scripts/seed_exploration/endogenous_sequences.json

Usage:
    python scripts/seed_exploration/01_prepare_endogenous_sequences.py
"""

import json
import os
import re
import sys
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))


# Known MHB marker genes (fallback if DE fails)
MHB_MARKERS = ["pax2a", "fgf8a", "en2a"]

# Parameters
CELLTYPE = "midbrain hindbrain boundary"
TIMEPOINT = "16hpf"
DE_TOP_N = 5
PROMOTER_UPSTREAM = 200
PROMOTER_DOWNSTREAM = 0
SPECIES = "zebrafish"
N_ENDOGENOUS = 3  # Top 3 genes to use


def run_de_analysis():
    """Run differential expression analysis for MHB."""
    from agenticcre.sdk.tools.de_tools import de_analysis

    print(f"Running DE analysis for '{CELLTYPE}' at {TIMEPOINT}...")
    result = de_analysis(
        celltype=CELLTYPE,
        timepoint=TIMEPOINT,
        top_n=DE_TOP_N,
    )

    if "error" in result:
        print(f"  DE analysis failed: {result['error']}")
        return None

    print(f"  Found {result['n_genes_returned']} DE genes")
    print(f"  Matched celltype: '{result['celltype']}'")
    for i, (gene, lfc) in enumerate(
        zip(result["genes"], result["log_fold_changes"])
    ):
        print(f"    {i+1}. {gene} (log2FC={lfc:.2f})")

    return result["genes"][:N_ENDOGENOUS]


def extract_promoter_sequences(genes):
    """Extract 200bp upstream of TSS for given genes."""
    from agenticcre.sdk.tools.promoter_tools import extract_promoters

    print(f"\nExtracting {PROMOTER_UPSTREAM}bp upstream promoters for: {genes}")
    result = extract_promoters(
        genes=genes,
        species=SPECIES,
        upstream=PROMOTER_UPSTREAM,
        downstream=PROMOTER_DOWNSTREAM,
    )

    if "error" in result:
        print(f"  Promoter extraction failed: {result['error']}")
        return None

    print(f"  Found: {result['n_found']}/{len(genes)}")
    if result["n_missing"] > 0:
        print(f"  Missing: {result['missing_genes']}")

    return result["promoters"]


def validate_sequence(seq, expected_length=200):
    """Validate a DNA sequence: correct length, uppercase ATGC only."""
    if len(seq) != expected_length:
        return False, f"Length {len(seq)} != {expected_length}"
    if not re.match(r"^[ATGC]+$", seq):
        invalid = set(seq) - set("ATGC")
        return False, f"Invalid characters: {invalid}"
    return True, "OK"


def main():
    output_path = Path(__file__).parent / "endogenous_sequences.json"

    # Step 1: Try DE analysis
    print("=" * 60)
    print("Step 1: Differential expression analysis")
    print("=" * 60)

    de_genes = run_de_analysis()

    if de_genes is None or len(de_genes) == 0:
        print(f"\nFalling back to known MHB markers: {MHB_MARKERS}")
        genes_to_use = MHB_MARKERS
        source = "fallback_markers"
    else:
        genes_to_use = de_genes
        source = "de_analysis"

    # Step 2: Extract promoter sequences
    print("\n" + "=" * 60)
    print("Step 2: Promoter sequence extraction")
    print("=" * 60)

    promoters = extract_promoter_sequences(genes_to_use)

    if promoters is None or len(promoters) == 0:
        # If DE genes failed, try fallback markers
        if source == "de_analysis":
            print(f"\nDE gene promoters failed. Trying fallback markers: {MHB_MARKERS}")
            promoters = extract_promoter_sequences(MHB_MARKERS)
            genes_to_use = MHB_MARKERS
            source = "fallback_markers"

    if promoters is None or len(promoters) == 0:
        print("\nFATAL: Could not extract any promoter sequences.")
        sys.exit(1)

    # Step 3: Validate sequences
    print("\n" + "=" * 60)
    print("Step 3: Sequence validation")
    print("=" * 60)

    valid_sequences = []
    for p in promoters:
        seq = p["sequence"].upper()

        # Trim or pad to exactly 200bp
        if len(seq) > PROMOTER_UPSTREAM:
            # Take the last 200bp (closest to TSS)
            seq = seq[-PROMOTER_UPSTREAM:]
        elif len(seq) < PROMOTER_UPSTREAM:
            print(f"  WARNING: {p['gene']} sequence is {len(seq)}bp < {PROMOTER_UPSTREAM}bp, skipping")
            continue

        valid, msg = validate_sequence(seq)
        if not valid:
            # Replace any N with random base
            if "N" in seq:
                import random
                random.seed(42)
                seq = "".join(
                    random.choice("ATGC") if c == "N" else c for c in seq
                )
                valid, msg = validate_sequence(seq)

        if valid:
            valid_sequences.append({
                "gene": p["gene"],
                "gene_id": p.get("gene_id", ""),
                "sequence": seq,
                "chrom": p.get("chrom", ""),
                "tss": p.get("tss", 0),
                "strand": p.get("strand", ""),
                "length": len(seq),
            })
            print(f"  {p['gene']}: {len(seq)}bp - {msg} - {seq[:40]}...")
        else:
            print(f"  {p['gene']}: INVALID - {msg}")

    if len(valid_sequences) < N_ENDOGENOUS:
        print(f"\nWARNING: Only {len(valid_sequences)} valid sequences (wanted {N_ENDOGENOUS})")

    # Step 4: Save output
    print("\n" + "=" * 60)
    print("Step 4: Save output")
    print("=" * 60)

    output = {
        "celltype": CELLTYPE,
        "timepoint": TIMEPOINT,
        "source": source,
        "genes_queried": genes_to_use,
        "upstream_bp": PROMOTER_UPSTREAM,
        "downstream_bp": PROMOTER_DOWNSTREAM,
        "n_sequences": len(valid_sequences),
        "sequences": valid_sequences,
    }

    with open(output_path, "w") as f:
        json.dump(output, f, indent=2)

    print(f"  Saved {len(valid_sequences)} sequences to {output_path}")

    # Summary
    print("\n" + "=" * 60)
    print("Summary")
    print("=" * 60)
    for i, s in enumerate(valid_sequences):
        print(f"  [{i}] {s['gene']}: {s['sequence'][:50]}... ({s['length']}bp)")

    print(f"\nReady for 03_submit_seed_exploration.sh (jobs 5-{4+len(valid_sequences)})")


if __name__ == "__main__":
    main()
