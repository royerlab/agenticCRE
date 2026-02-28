#!/usr/bin/env python3
"""
Prepare endogenous promoter sequences for seed exploration.

Extracts 200bp upstream of TSS for top DE genes in a given cell type.
Falls back to known marker genes if DE analysis fails.

Usage:
    # MHB (default)
    python scripts/seed_exploration/01_prepare_endogenous_sequences.py

    # Adaxial cell
    python scripts/seed_exploration/01_prepare_endogenous_sequences.py \
        --celltype "adaxial cell" --timepoint "16hpf" --top-n 3

    # Custom output path
    python scripts/seed_exploration/01_prepare_endogenous_sequences.py \
        --celltype "adaxial cell" --output endogenous_sequences_adaxial_cell.json
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))


# Known marker genes per cell type (fallback if DE fails)
KNOWN_MARKERS = {
    "midbrain hindbrain boundary": ["pax2a", "fgf8a", "en2a"],
    "adaxial cell": ["myod1", "myf5", "smyhc1"],
    "notochord": ["shha", "noto", "tbxta"],
    "neural crest": ["sox10", "foxd3", "crestin"],
    "erythrocyte": ["gata1a", "alas2", "hbbe1.1"],
}

# Default parameters
DEFAULT_CELLTYPE = "midbrain hindbrain boundary"
DEFAULT_TIMEPOINT = "16hpf"
DEFAULT_TOP_N = 3
PROMOTER_UPSTREAM = 200
PROMOTER_DOWNSTREAM = 0
SPECIES = "zebrafish"


def parse_args():
    parser = argparse.ArgumentParser(
        description="Prepare endogenous promoter sequences for seed exploration"
    )
    parser.add_argument(
        "--celltype",
        default=DEFAULT_CELLTYPE,
        help=f"Target cell type (default: '{DEFAULT_CELLTYPE}')",
    )
    parser.add_argument(
        "--timepoint",
        default=DEFAULT_TIMEPOINT,
        help=f"Timepoint for DE analysis (default: '{DEFAULT_TIMEPOINT}')",
    )
    parser.add_argument(
        "--top-n",
        type=int,
        default=DEFAULT_TOP_N,
        help=f"Number of top DE genes to use (default: {DEFAULT_TOP_N})",
    )
    parser.add_argument(
        "--de-top-n",
        type=int,
        default=5,
        help="Number of DE genes to query (default: 5, top --top-n are used)",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Output JSON path (default: endogenous_sequences_{celltype_clean}.json)",
    )
    return parser.parse_args()


def clean_celltype_name(celltype):
    """Convert cell type name to filesystem-safe string."""
    return re.sub(r"[^a-z0-9]+", "_", celltype.lower()).strip("_")


def run_de_analysis(celltype, timepoint, de_top_n):
    """Run differential expression analysis for given cell type."""
    from agenticcre.sdk.tools.de_tools import de_analysis

    print(f"Running DE analysis for '{celltype}' at {timepoint}...")
    result = de_analysis(
        celltype=celltype,
        timepoint=timepoint,
        top_n=de_top_n,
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

    return result["genes"]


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
    args = parse_args()

    celltype = args.celltype
    timepoint = args.timepoint
    top_n = args.top_n
    de_top_n = args.de_top_n
    celltype_clean = clean_celltype_name(celltype)

    # Determine output path
    if args.output:
        output_path = Path(args.output)
        if not output_path.is_absolute():
            output_path = Path(__file__).parent / output_path
    else:
        output_path = Path(__file__).parent / f"endogenous_sequences_{celltype_clean}.json"

    # Get fallback markers for this cell type
    fallback_markers = KNOWN_MARKERS.get(celltype.lower(), None)
    if fallback_markers is None:
        # Try partial match
        for key, markers in KNOWN_MARKERS.items():
            if celltype.lower() in key or key in celltype.lower():
                fallback_markers = markers
                break
    if fallback_markers is None:
        print(f"WARNING: No known fallback markers for '{celltype}'")
        print(f"  Known cell types: {list(KNOWN_MARKERS.keys())}")
        print(f"  DE analysis must succeed for this cell type.")

    # Step 1: Try DE analysis
    print("=" * 60)
    print(f"Step 1: Differential expression analysis for '{celltype}'")
    print("=" * 60)

    de_genes = run_de_analysis(celltype, timepoint, de_top_n)

    if de_genes is None or len(de_genes) == 0:
        if fallback_markers:
            print(f"\nFalling back to known markers: {fallback_markers}")
            genes_to_use = fallback_markers
            source = "fallback_markers"
        else:
            print("\nFATAL: DE analysis failed and no fallback markers available.")
            sys.exit(1)
    else:
        genes_to_use = de_genes[:top_n]
        source = "de_analysis"

    # Step 2: Extract promoter sequences
    print("\n" + "=" * 60)
    print("Step 2: Promoter sequence extraction")
    print("=" * 60)

    promoters = extract_promoter_sequences(genes_to_use)

    if promoters is None or len(promoters) == 0:
        # If DE genes failed, try fallback markers
        if source == "de_analysis" and fallback_markers:
            print(f"\nDE gene promoters failed. Trying fallback markers: {fallback_markers}")
            promoters = extract_promoter_sequences(fallback_markers)
            genes_to_use = fallback_markers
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

    if len(valid_sequences) < top_n:
        print(f"\nWARNING: Only {len(valid_sequences)} valid sequences (wanted {top_n})")

    # Step 4: Save output
    print("\n" + "=" * 60)
    print("Step 4: Save output")
    print("=" * 60)

    output = {
        "celltype": celltype,
        "timepoint": timepoint,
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
    print(f"  Cell type: {celltype}")
    print(f"  Source: {source}")
    for i, s in enumerate(valid_sequences):
        print(f"  [{i}] {s['gene']}: {s['sequence'][:50]}... ({s['length']}bp)")

    print(f"\nOutput: {output_path}")
    print(f"Ready for use with 03_submit_seed_exploration.sh")


if __name__ == "__main__":
    main()
