#!/usr/bin/env python
"""Build the Natural CRE catalog reference (promoter + distal_enhancer, 200bp peak-center).

Usage (HPC): python scripts/build_cre_catalog_reference.py \
    --peaks <all_peaks_annotated.csv> --genome <GRCz11 genome.fa> \
    --out-tsv data/references/zebrafish_cre_catalog_reference.tsv \
    --out-meta data/references/zebrafish_cre_catalog_reference_metadata.csv

`agenticcre.data.paths` does not currently expose `zebrahub_peaks_csv()` /
`grcz11_genome_fa()` resolvers, so `--peaks`/`--genome` are required flags
(no hardcoded `/hpc` defaults live in this script; see CLAUDE.md for the
current HPC path values to pass in).
"""
import argparse

import numpy as np
import pandas as pd
import pyfaidx

CLASS_MAP = {"promoter": "promoter", "intergenic": "distal_enhancer"}  # intronic/exonic excluded
VALID = set("ACGT")
# Pre-sample multiplier applied per-class before the (slow, per-peak) sequence
# extraction loop below, only when the filtered peak set is much larger than
# what the eventual n_target downsampling will keep. Equivalent to extracting
# everything and downsampling after (same random reference distribution) but
# avoids spending extraction time on peaks that would be discarded anyway.
# Real Zebrahub-Multiome all_peaks_annotated.csv has ~265k promoter+intergenic
# peaks for a default n_target=5000 — extracting all of them takes ~15+ min;
# pre-sampling to ~5x the eventual per-class quota keeps ample margin for the
# boundary/invalid-base filters in the loop while running in ~1-2 min.
PRE_SAMPLE_MULT = 5


def build_catalog(peaks_csv, genome_fa, out_tsv, out_meta,
                   n_target=5000, window=200, seed=42, heldout_frac=0.1, min_promoter_frac=0.2):
    rng = np.random.RandomState(seed)
    peaks = pd.read_csv(peaks_csv)
    if "peak_id" not in peaks.columns:
        # Real Zebrahub-Multiome all_peaks_annotated.csv has no explicit
        # `peak_id` column; the peak id lives in the unnamed index column
        # (pandas reads it as "Unnamed: 0") in "chrom-start-end" format that
        # matches this row's own chrom/start/end. Promote it rather than
        # inventing a new id scheme.
        peaks = peaks.rename(columns={peaks.columns[0]: "peak_id"})
    peaks = peaks[peaks["peak_type"].isin(CLASS_MAP)].copy()
    peaks["class"] = peaks["peak_type"].map(CLASS_MAP)
    peaks["chrom"] = peaks["chrom"].astype(str)
    peaks = peaks[peaks["chrom"].isin([str(c) for c in range(1, 26)])]

    if n_target:
        n_prom_target = max(int(min_promoter_frac * n_target), 0)
        n_dist_target = max(n_target - n_prom_target, 0)
        cap_prom = PRE_SAMPLE_MULT * max(n_prom_target, 1)
        cap_dist = PRE_SAMPLE_MULT * max(n_dist_target, 1)
        prom_mask = peaks["class"] == "promoter"
        dist_mask = peaks["class"] == "distal_enhancer"
        parts = []
        parts.append(peaks[prom_mask].sample(n=cap_prom, random_state=seed)
                      if prom_mask.sum() > cap_prom else peaks[prom_mask])
        parts.append(peaks[dist_mask].sample(n=cap_dist, random_state=seed)
                      if dist_mask.sum() > cap_dist else peaks[dist_mask])
        peaks = pd.concat(parts).sort_index()

    genome = pyfaidx.Fasta(genome_fa)
    rows = []
    for _, p in peaks.iterrows():
        center = (int(p["start"]) + int(p["end"])) // 2
        s, e = center - window // 2, center + window // 2
        if s < 0:
            continue
        chrom = p["chrom"]
        if chrom not in genome:
            continue
        seq = str(genome[chrom][s:e]).upper()
        if len(seq) != window or set(seq) - VALID:
            continue
        rows.append({"peak_id": p["peak_id"], "chrom": chrom, "start": s, "end": e,
                     "class": p["class"], "sequence": seq})
    cat = pd.DataFrame(rows)

    # Stratified sample preserving natural (distal-dominant) proportions, with a promoter floor.
    if n_target and len(cat) > n_target:
        prom = cat[cat["class"] == "promoter"]
        dist = cat[cat["class"] == "distal_enhancer"]
        n_prom = max(int(min_promoter_frac * n_target), 0)
        n_prom = min(n_prom, len(prom))
        n_dist = min(n_target - n_prom, len(dist))
        cat = pd.concat([
            prom.sample(n=n_prom, random_state=seed) if n_prom else prom.iloc[0:0],
            dist.sample(n=n_dist, random_state=seed),
        ]).sample(frac=1.0, random_state=seed).reset_index(drop=True)

    # Held-out split (excluded from the reference TSV; kept in metadata for validation positives).
    heldout = np.zeros(len(cat), dtype=bool)
    if heldout_frac > 0 and len(cat) > 0:
        n_ho = int(heldout_frac * len(cat))
        heldout[rng.choice(len(cat), n_ho, replace=False)] = True
    cat["heldout"] = heldout

    ref = cat[~cat["heldout"]]
    ref[["sequence"]].assign(Group="reference").to_csv(
        out_tsv, sep="\t", header=False, index=False, columns=["sequence", "Group"])
    cat[["peak_id", "chrom", "start", "end", "class", "heldout"]].to_csv(out_meta, index=False)
    return cat


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--peaks", required=True, help="Path to Zebrahub-Multiome all_peaks_annotated.csv")
    ap.add_argument("--genome", required=True, help="Path to GRCz11 genome.fa (pyfaidx-indexable)")
    ap.add_argument("--out-tsv", required=True)
    ap.add_argument("--out-meta", required=True)
    ap.add_argument("--n-target", type=int, default=5000)
    ap.add_argument("--window", type=int, default=200)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--heldout-frac", type=float, default=0.1)
    ap.add_argument("--min-promoter-frac", type=float, default=0.2)
    a = ap.parse_args()
    build_catalog(a.peaks, a.genome, a.out_tsv, a.out_meta,
                  n_target=a.n_target, window=a.window, seed=a.seed,
                  heldout_frac=a.heldout_frac, min_promoter_frac=a.min_promoter_frac)


if __name__ == "__main__":
    main()
