"""Smoke test: human Decima prediction issued from the *gReLu* env.

Proves the cross-env bridge end to end. Run it from ``gReLu`` (NOT
``gReLu-decima-hf``) -- the point is that the forward pass is executed
out-of-process in the decima env while the caller has no ``decima`` package.

    source scripts/activate_grelu.sh <worktree>
    python scripts/e2e-tests/mammalian_decima_bridge_smoke.py
"""

from __future__ import annotations

import argparse
import json
import os
import random
import statistics
import sys
from pathlib import Path


def random_element(length: int, seed: int) -> str:
    rng = random.Random(seed)
    return "".join(rng.choice("ACGT") for _ in range(length))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--anchor-gene", default="ALB")
    parser.add_argument("--celltype", default="hepatocyte")
    parser.add_argument("--offset", type=int, default=-10_000)
    parser.add_argument("--element-length", type=int, default=200)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--out", default="results/decima_smoke")
    args = parser.parse_args()

    from agenticcre.oracles import decima_importable
    from agenticcre.sdk.tools.mammalian_tools import mammalian_predict

    print(f"caller CONDA_DEFAULT_ENV = {os.environ.get('CONDA_DEFAULT_ENV')!r}")
    print(f"decima importable in caller = {decima_importable()}")
    if decima_importable():
        print("WARNING: running inside the decima env; the bridge is not exercised.")

    element = random_element(args.element_length, args.seed)
    print(f"element ({len(element)} bp, seed={args.seed}) = {element[:60]}...")

    result = mammalian_predict(
        element,
        organism="human",
        model="decima",
        celltypes=[args.celltype],
        anchor_gene=args.anchor_gene,
        insert_offset_bp=args.offset,
        device=args.device,
        include_reference_delta=True,
    )

    predictions = result["predictions"]
    summary = predictions["summary"]
    context = predictions["context"]

    print("\n=== CONTEXT (gene-anchored 524,288 bp window) ===")
    for key in (
        "anchor_gene",
        "chrom",
        "window_start",
        "window_end",
        "strand",
        "tss",
        "gene_mask_start",
        "gene_mask_end",
        "element_chrom_start",
        "element_chrom_end",
        "bases_changed",
        "expected_mismatch",
    ):
        if key in context:
            print(f"  {key:22s} {context[key]}")

    vector = summary["celltype_predictions"]
    labels = summary["celltype_labels"]
    print("\n=== DELIVERABLE 1: per-celltype vector ===")
    print(f"  n_tracks (raw model outputs) = {summary['n_tracks']}")
    print(f"  len(per-celltype vector)     = {len(vector)}")
    print(f"  variance across cell types   = {statistics.pvariance(vector):.6f}")
    print(f"  stdev                        = {statistics.pstdev(vector):.6f}")
    print(f"  min / max                    = {min(vector):.6f} / {max(vector):.6f}")
    ranked = sorted(zip(labels, vector), key=lambda kv: kv[1], reverse=True)
    print("  top 5 cell types:")
    for label, value in ranked[:5]:
        print(f"    {value:9.5f}  {label}")
    print("  bottom 5 cell types:")
    for label, value in ranked[-5:]:
        print(f"    {value:9.5f}  {label}")

    print(f"\n=== DELIVERABLE 2: named cell type '{args.celltype}' vs background ===")
    print(f"  celltypes_matched = {predictions['celltypes_matched']}")
    target = summary["target"]
    background = summary["background"]
    print(
        f"  TARGET     n={target['n_tracks']:5d}  mean={target['mean']:.6f}  "
        f"std={target['std']:.6f}  min={target['min']:.6f}  max={target['max']:.6f}"
    )
    print(
        f"  BACKGROUND n={background['n_tracks']:5d}  mean={background['mean']:.6f}  "
        f"std={background['std']:.6f}  min={background['min']:.6f}  "
        f"max={background['max']:.6f}"
    )
    print(f"  gap (T - B) = {summary['gap']:.6f}")
    print(f"  target track indices = {target['track_indices']}")

    if "delta" in predictions:
        print("\n=== edit is real (spliced vs reference) ===")
        print(f"  delta max_abs    = {predictions['delta']['max_abs']:.6f}")
        print(f"  delta target_mean= {predictions['delta'].get('target_mean')}")
        reference = predictions["reference_summary"]
        print(f"  REF  target mean = {reference['target']['mean']:.6f}")
        print(f"  ALT  target mean = {target['mean']:.6f}")

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"decima_bridge_smoke_{args.anchor_gene}.json"
    out_file.write_text(json.dumps(result, indent=2))
    print(f"\nwrote {out_file}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
