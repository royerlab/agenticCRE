#!/usr/bin/env python3
"""Re-score wet-lab candidates with CisBP (production `fimo_scan` from main).

The branch ISM-design-daniocell is 191 commits behind main. Main now has
`src/agenticcre/sdk/tools/comp_bio_tools.py` with organism-aware CisBP
default for zebrafish (5,298 PWMs with explicit OTX/EN/GBX/LMX/DMBX/IRX —
exactly the MHB drivers JASPAR2024 lacks).

Rather than rebase 191 commits while wet-lab is pending, we vendor the
production module into `scripts/run-ISM/_vendored_from_main/` and call
it directly. This produces the gold-standard zebrafish motif annotation
for the wet-lab synthesis order.

This file should be deleted after a proper rebase onto main.
"""

import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "_vendored_from_main"))

# Production fimo_scan from main (PR #131, May 8 2026)
import comp_bio_tools

# CisBP data location on this HPC
os.environ["AGENTICCRE_CISBP_PWM_DIR"] = (
    "/hpc/projects/data.science/yangjoon.kim/celloracle_data/motif_data"
)

RESULTS = "/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell"

WET_LAB_CANDIDATES = {
    "RANK_1_joint_48-58": (
        "Joint temporal (λ=0.1), MHB @ 48-58 hpf — best MHB-grammar score (HOCOMOCO 15.5)",
        "GTAGGGAAGTGGGGGATTAGCACTTCCTTTTATCCAGATGGCCTTTTGTCCCGAGAGAGAGGAAGCGATCCAACACTTGTCCATTCATTCCTCCCCCTTAGCATCCCTGTTGGCGCACTTGACGAGTATTGCAAGAAAGTTATTTGTGATGGAAATGCATGATTTAAGCCTAGATCGGAGAGCGCCTGGCGGAGGCCCAG",
    ),
    "RANK_10_celltype_48-58": (
        "Cell-type only (λ=0), MHB @ 48-58 hpf — best log-gap (2.20)",
        "GTAGGGAAGTCCGGGATTTGCACTTCCTTTGACCTATAAGGCCCATTGTGGCGTGTTTGAGGAAGCTCTCCCACACTTGTTCTTCCCATCTTCTCTTTCAGTCTCCCTCGGGTCGTGGTCTATAAGCCTTTAAAGAAAGGTCTTTGTGATGGAGATGCATAATCCTTGGCTAGTGCGGAGAGCAAATCGCGGAGAAACAG",
    ),
}

# MHB-driver TFs we want to track explicitly (the list the MHB motif scan reported;
# that report is not in this repository; see docs/README.md)
MHB_DRIVERS = [
    "OTX1", "OTX2", "EN1", "EN2", "GBX1", "GBX2",
    "LMX1A", "LMX1B", "DMBX1", "IRX1", "IRX2", "IRX3", "IRX4", "IRX5",
    "PAX2", "PAX2A", "PAX2B", "PAX5", "PAX8",
    "FGF8", "WNT1", "HES5", "HEY1", "BARHL1", "BARHL2",
    "MEIS1", "MEIS2", "MEIS3", "PKNOX1",
    "FOXA2", "NEUROD1", "ASCL1",
]

MHB_DRIVERS_LOWER = {tf.lower() for tf in MHB_DRIVERS}


def summarize_matches(matches, sequence):
    """Group matches by TF and return per-TF summary."""
    by_tf = {}
    for m in matches:
        tf = m["tf_name"]
        if tf not in by_tf:
            by_tf[tf] = []
        by_tf[tf].append(m)
    return by_tf


def main():
    print("=" * 100)
    print("CisBP RE-SCORING OF WET-LAB CANDIDATES")
    print("Production fimo_scan from main (PR #131, organism-aware CisBP default)")
    print("=" * 100)

    all_results = {}

    for cand_id, (desc, seq) in WET_LAB_CANDIDATES.items():
        print(f"\n--- {cand_id} ---")
        print(f"    {desc}")
        print(f"    Length: {len(seq)} bp")

        # CisBP scan, restricted to canonical MHB drivers for speed
        # (full CisBP scan with 5298 PWMs in pure Python is slow)
        result = comp_bio_tools.fimo_scan(
            sequence=seq,
            motif_db="cisbp",
            p_threshold=1e-4,
            organism="zebrafish",
            tf_filter=MHB_DRIVERS,
        )

        matches = result["matches"]
        meta = result["metadata"]
        print(f"    DB: {meta['motif_db']}  scanned {meta['n_motifs_scanned']} PWMs")
        print(f"    Hits at p<{meta['p_threshold']}: {meta['n_matches']}")

        by_tf = summarize_matches(matches, seq)
        print(f"    Unique TFs hitting: {len(by_tf)}")

        # Canonical MHB drivers found
        mhb_hits = {tf: hits for tf, hits in by_tf.items() if tf.lower() in MHB_DRIVERS_LOWER}
        print(f"    Canonical MHB-driver hits: {len(mhb_hits)}")
        if mhb_hits:
            for tf in sorted(mhb_hits, key=lambda t: -len(mhb_hits[t])):
                hits = mhb_hits[tf]
                positions = ", ".join(f"{h['position']}({h['strand']})" for h in hits[:3])
                print(f"      {tf:<10s}  n={len(hits)}  positions: {positions}")

        all_results[cand_id] = {
            "description": desc,
            "sequence": seq,
            "fimo_scan_metadata": meta,
            "total_hits": len(matches),
            "unique_tfs": len(by_tf),
            "mhb_drivers_found": list(mhb_hits.keys()),
            "n_mhb_driver_hits": sum(len(v) for v in mhb_hits.values()),
            "mhb_driver_details": {
                tf: [{"position": h["position"], "strand": h["strand"],
                      "score": h["score"], "p_value": h["p_value"],
                      "matched_seq": h["matched_sequence"]}
                     for h in hits]
                for tf, hits in mhb_hits.items()
            },
            "top_tfs_by_hits": [
                {"tf": tf, "n_hits": len(hits)}
                for tf, hits in sorted(by_tf.items(), key=lambda kv: -len(kv[1]))[:15]
            ],
            "coverage_caveat": meta["coverage_caveat"],
        }

    # Comparison
    print()
    print("=" * 100)
    print("HEAD-TO-HEAD COMPARISON (CisBP zebrafish-explicit PWMs)")
    print("=" * 100)
    print(f"{'Metric':<35s} {'Rank 1 (joint_48-58)':>22s} {'Rank 10 (celltype_48-58)':>26s}")
    print("-" * 100)
    r1, r10 = all_results["RANK_1_joint_48-58"], all_results["RANK_10_celltype_48-58"]
    print(f"{'Total motif hits':<35s} {r1['total_hits']:>22d} {r10['total_hits']:>26d}")
    print(f"{'Unique TFs':<35s} {r1['unique_tfs']:>22d} {r10['unique_tfs']:>26d}")
    print(f"{'Canonical MHB drivers found':<35s} {len(r1['mhb_drivers_found']):>22d} {len(r10['mhb_drivers_found']):>26d}")
    print(f"{'Total MHB-driver hits':<35s} {r1['n_mhb_driver_hits']:>22d} {r10['n_mhb_driver_hits']:>26d}")
    print(f"  TFs: r1={', '.join(sorted(r1['mhb_drivers_found']))}")
    print(f"  TFs: r10={', '.join(sorted(r10['mhb_drivers_found']))}")

    # Save full results
    out_dir = Path(RESULTS) / "figures" / "cisbp_wet_lab_rescore"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_json = out_dir / "cisbp_wet_lab_results.json"
    with open(out_json, "w") as f:
        json.dump(all_results, f, indent=2)
    print(f"\nSaved: {out_json}")

    # Coverage caveat reminder
    print()
    print("=" * 100)
    print("§3.2 NEGATIVE-EVIDENCE CAVEAT (from fimo_scan metadata)")
    print("=" * 100)
    print(r1["coverage_caveat"])


if __name__ == "__main__":
    main()
