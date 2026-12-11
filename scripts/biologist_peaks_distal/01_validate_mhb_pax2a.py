"""End-to-end validation: pax2a → distal peaks → 500-bp windows → report.

Recovers the two pax2a-anchored peaks in a hand-curated reference panel
(chr13:29,766,363-29,766,863 distal and chr13:29,768,602-29,769,102
proximal, both 5' of TSS), scores 500-bp windows on each, and writes a
``BiologistReport`` plus a Markdown comparison vs the hand-curated 500-bp
candidates.

Requires pysam (pip install agenticcre[scripts]).

Run::

    module load anaconda
    conda activate gReLu
    PYTHONPATH=src python scripts/biologist_peaks_distal/01_validate_mhb_pax2a.py
"""

from __future__ import annotations

import json
import os
import sys
import warnings
from pathlib import Path

import pysam


REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from agenticcre.sdk.result import (
    BiologistReport,
    CandidateSequence,
    ChoppedWindow,
)
from agenticcre.sdk.tools.motif_window_tools import score_motif_windows
from agenticcre.sdk.tools.peaks_parts_list_tools import peaks_from_de_genes


OUT_DIR = REPO_ROOT / "analysis" / "biologist_peaks_distal_mhb"
OUT_DIR.mkdir(parents=True, exist_ok=True)


# 500-bp candidates from the hand-curated reference panel
HAND_CURATED = {
    "Candidate1_distal": ("13", 29_766_363, 29_766_863),
    "Candidate2_proximal": ("13", 29_768_602, 29_769_102),
}

# MHB-driver TFs that should be present in cisBP_v2_danio_rerio
MHB_TFS = [
    "pax2a", "pax2b", "pax5", "pax8",
    "en1a", "en1b", "en2a", "en2b",
    "otx1", "otx2a", "otx2b",
    "gbx1", "gbx2",
    "lmx1a", "lmx1ba", "lmx1bb",
    "dmbx1a", "dmbx1b",
    "irx1a", "irx1b", "irx2a", "irx3a", "irx3b",
    "her5", "wnt1", "fgf8a",
]


FASTA_PATH = (
    "/hpc/reference/sequencing_alignment/alignment_references/"
    "zebrafish_genome_GRCz11/fasta/genome.fa"
)


def _resolve_chrom(fa: pysam.FastaFile, c: str) -> str:
    if c in fa.references:
        return c
    for candidate in (c, f"chr{c}", c.lstrip("chr")):
        if candidate in fa.references:
            return candidate
    raise KeyError(f"chrom {c!r} not in FASTA references")


def _jaccard(a_start: int, a_end: int, b_start: int, b_end: int) -> float:
    inter = max(0, min(a_end, b_end) - max(a_start, b_start))
    union = max(a_end, b_end) - min(a_start, b_start)
    return inter / union if union > 0 else 0.0


def main() -> int:
    print(f"[1/5] peaks_from_de_genes(['pax2a']) — MHB distal+promoter, 5' of TSS …")
    res = peaks_from_de_genes(
        genes=["pax2a"],
        organism="zebrafish",
        target_celltype="midbrain_hindbrain_boundary",
        min_z=2.0,
        max_distance_bp=50_000,
        peak_type_keep=["intergenic", "promoter"],
        side="upstream",
        include_linked=True,
        include_nearest=True,
    )
    print(
        f"     n_total={res['n_total']}  n_returned={res['n_returned']}  "
        f"filter_summary={res['filter_summary']}"
    )
    print()
    for p in res["peaks"]:
        print(
            f"     {p['peak_id']:30s} type={p['peak_type']:10s} side={p['side']:10s} "
            f"d_tss={p['distance_to_tss']:7.0f} top1={p['top1_celltype']:30s} z={p['top1_z']:.2f}"
        )

    # Pass-criterion check
    peak_ids = {p["peak_id"] for p in res["peaks"]}
    expect = {
        "13-29766310-29767145": "Candidate1 (-4.1 kb, intergenic, MHB)",
        "13-29768232-29769128": "Candidate2 (-2.2 kb, promoter, MHB)",
    }
    pass_a = "13-29766310-29767145" in peak_ids
    pass_b = "13-29768232-29769128" in peak_ids
    print()
    print(f"[2/5] Pass criterion A (Candidate1 distal recovered): {pass_a}")
    print(f"      Pass criterion B (Candidate2 proximal recovered): {pass_b}")

    # Extract sequences + score windows
    print()
    print(f"[3/5] Extracting peak sequences from GRCz11 + scoring motif windows …")
    fa = pysam.FastaFile(FASTA_PATH)

    candidates = []
    jaccard_report = {}
    for p in res["peaks"]:
        chrom = _resolve_chrom(fa, p["chrom"])
        seq = fa.fetch(chrom, int(p["start"]), int(p["end"])).upper()

        ms = score_motif_windows(
            sequence=seq,
            organism="zebrafish",
            window=500,
            stride=50,
            top_k=3,
            celltype_motifs=MHB_TFS,
            include_hit_positions=False,
        )

        # If this peak corresponds to a hand-curated candidate, compute
        # positional Jaccard between top-1 window and the hand-curated window
        hand_match = None
        for name, (hc_chrom, hc_start, hc_end) in HAND_CURATED.items():
            if p["chrom"] == hc_chrom and hc_start >= p["start"] and hc_end <= p["end"]:
                top = ms["windows"][0]
                w_abs_start = p["start"] + top["start"]
                w_abs_end = p["start"] + top["end"]
                jac = _jaccard(w_abs_start, w_abs_end, hc_start, hc_end)
                jaccard_report[name] = {
                    "peak_id": p["peak_id"],
                    "hand_curated": f"{hc_chrom}:{hc_start}-{hc_end}",
                    "top1_window": f"{p['chrom']}:{w_abs_start}-{w_abs_end}",
                    "jaccard": round(jac, 3),
                    "top1_per_tf_top8": sorted(
                        top["per_tf_counts"].items(), key=lambda x: -x[1]
                    )[:8],
                    "top1_motifs_top8": sorted(
                        top["per_motif"].items(), key=lambda item: -item[1]["hit_count"]
                    )[:8],
                    "top1_mhb_weighted": top["celltype_weighted_count"],
                }
                hand_match = name
                break

        # Build CandidateSequence
        windows = [
            ChoppedWindow(
                start=w["start"],
                end=w["end"],
                sequence=w["sequence"],
                motif_hit_count=w["hit_count"],
                per_tf_counts=w["per_tf_counts"],
                per_motif=w["per_motif"],
                hit_positions=[],
                celltype_weighted_count=w["celltype_weighted_count"],
            )
            for w in ms["windows"]
        ]

        v3_norm = min(float(p["max_z"]) / 8.0, 1.0)
        cand = CandidateSequence(
            sequence=seq,  # full peak as default sequence
            source="atac_peak",
            gene=p["gene"],
            coords=f"chr{p['chrom']}:{p['start']}-{p['end']}",
            provenance={
                "atlas": "zebrahub_multiome_v3",
                "de_rank_norm": 1.0,  # pax2a is the input
                "literature_support_norm": 1.0,  # canonical MHB driver
                "atac_strength_norm": 0.0,  # parts-list has no fold-enrichment column
                "specificity_z_norm": v3_norm,
                "rank_score": 0.40 + 0.25 + 0.20 * v3_norm,
                "literature_citations": [],
            },
            full_length_sequence=seq,
            chopped_500bp_windows=windows,
            peak_metadata={
                "peak_type": p["peak_type"],
                "side": p["side"],
                "distance_to_tss": p["distance_to_tss"],
                "tss_position": p["tss_position"],
                "strand": p["strand"],
                "top1_celltype": p["top1_celltype"],
                "top1_z": p["top1_z"],
                "max_z": p["max_z"],
                "source_dataset": "peaks_parts_list_v3",
                "matches_hand_curated": hand_match,
            },
        )
        candidates.append(cand)

    print()
    print(f"[4/5] Jaccard overlap of top-1 window vs hand-curated 500-bp candidate:")
    for name, rec in jaccard_report.items():
        verdict = "PASS" if rec["jaccard"] >= 0.5 else "FAIL"
        print(
            f"      {name}: hand={rec['hand_curated']} top1={rec['top1_window']} "
            f"jaccard={rec['jaccard']:.2f} mhb_weighted={rec['top1_mhb_weighted']} [{verdict}]"
        )
        print(f"         single-factor top-8: {rec['top1_per_tf_top8']}")
        print(f"         motif top-8: {rec['top1_motifs_top8']}")

    # Build the BiologistReport (suppress 10-20 count warning for 4 candidates)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        report = BiologistReport(
            organism="zebrafish",
            celltype="midbrain hindbrain boundary",
            timepoint="16hpf",
            de_genes=["pax2a"],
            atac_available=True,
            candidates=candidates,
            notes=(
                "Validation run for the biologist-peaks-distal addition. "
                "Anchor: pax2a (single DE gene, MHB canonical driver). "
                "Filter: 5'-of-TSS, intergenic+promoter, ≤50 kb, V3 z>=2.0. "
                f"n_total={res['n_total']}, n_returned={res['n_returned']}, "
                f"pass_a={pass_a}, pass_b={pass_b}. "
                f"Jaccard vs hand-curated: {jaccard_report}."
            ),
            motif_db_used="cisBP_v2_danio_rerio",
        )

    out_json = OUT_DIR / "biologist_report_mhb_pax2a_validation.json"
    out_json.write_text(report.to_json())
    print()
    print(f"[5/5] Wrote: {out_json}")

    # Also dump the raw peaks dict + jaccard report for the MD report
    (OUT_DIR / "raw_peaks_response.json").write_text(json.dumps(res, indent=2, default=str))
    (OUT_DIR / "jaccard_report.json").write_text(json.dumps(jaccard_report, indent=2))

    return 0 if (pass_a and pass_b) else 1


if __name__ == "__main__":
    raise SystemExit(main())
