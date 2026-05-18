#!/usr/bin/env python3
"""ISM CRE Design for MHB Enhancers — full slide deck.

15-slide Results-First deck covering 43 ISM runs across Zebrahub and
DanioCell Decima checkpoints, with multi-database motif analysis and
two wet-lab candidate sequences.
"""

import sys
from pathlib import Path

for d in Path.home().glob(".claude/plugins/cache/*/generate-slides/*/scripts"):
    if (d / "pptx_helpers.py").exists():
        sys.path.insert(0, str(d))
        break

from pptx.util import Inches, Pt
from pptx_helpers import (
    new_presentation, add_blank_slide, add_slide_title, make_title_slide,
    make_content_slide, add_bullets, add_figure, add_callout_box,
    add_table, add_textbox, BLACK, BLUE, GREEN, RED, LIGHT_GREY,
    LEFT_MARGIN, CONTENT_W,
)

FIGS = Path("/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell/figures")
OUT = Path("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ISM-design-daniocell/docs/slides/ISM-design-daniocell-2026-05-17.pptx")

# Slide canvas dimensions used by helpers: 13.333" × 7.5"
W = Inches(13.333)
H = Inches(7.5)


def s1_title(prs):
    s = add_blank_slide(prs)
    make_title_slide(
        s,
        title="Designing temporal MHB enhancers via ISM",
        author="Yang-Joon Kim",
        affiliation="CZ Biohub SF · Royer Lab",
        date="May 17, 2026",
    )


def s2_motivation(prs):
    s = add_blank_slide(prs)
    add_slide_title(s, "Two Decima checkpoints + four objective variants enable temporal MHB design")
    add_bullets(s,
        left=LEFT_MARGIN, top=Inches(1.4), width=CONTENT_W, height=Inches(2.5),
        items=[
            ("Goal: ", "design 200bp synthetic enhancers that drive midbrain-hindbrain boundary expression at specific developmental stages"),
            ("Two models: ", "Zebrahub-DanioDecima (304 tracks, 1 timepoint) vs DanioCell-DanioDecima (1,047 tracks, 14 timepoints, 3–120 hpf)"),
            ("Five ISM campaigns: ", "Zebrahub baseline (16 seqs) + DanioCell temporal sweep (4) + seed exploration (8) + λ sweep (12) + baseline-normalized (3)"),
            ("Wet-lab outcome: ", "2 candidate sequences extracted, annotated with JASPAR2024 + HOCOMOCO v12 + CisBP, ready for Vera"),
        ])


def s3_approach(prs):
    s = add_blank_slide(prs)
    add_slide_title(s, "43 ISM runs across 5 campaigns produce 43 unique 200bp candidates")
    add_table(s,
        left=LEFT_MARGIN, top=Inches(1.4), width=CONTENT_W, height=Inches(3.5),
        rows=6, cols=4,
        data=[
            ["Campaign", "Checkpoint", "Objective", "n_seqs"],
            ["Zebrahub baseline", "Zebrahub", "log_gap (cell-type only)", "16"],
            ["DanioCell temporal sweep", "DanioCell", "log_gap @ 4 timepoints, same seed", "4"],
            ["DanioCell seed exploration", "DanioCell", "log_gap @ 14-21 hpf, 8 seeds", "8"],
            ["temporal_log_gap λ-sweep", "DanioCell", "joint cell-type + temporal penalty", "12"],
            ["baseline_temporal_log_gap", "DanioCell", "fold-change over null baseline", "3"],
        ])
    add_callout_box(s,
        left=Inches(1.5), top=Inches(5.5), width=Inches(10.5), height=Inches(1.0),
        label="Insertion site", text="MHB locus, chr4:29480218 | 200bp element + EBFP cargo",
    )


def s4_sweet_spot(prs):
    s = add_blank_slide(prs)
    add_slide_title(s, "48–58 hpf is the structural sweet spot — 1/106 off-target at 50% threshold")
    add_figure(s, str(FIGS / "mhb_temporal_profiles.png"),
               left=LEFT_MARGIN, top=Inches(1.4), width=Inches(7.6))
    add_bullets(s,
        left=Inches(8.6), top=Inches(1.5), width=Inches(3.95), height=Inches(5.5),
        items=[
            ("48–58 hpf: ", "log-gap 2.20, target 3.62"),
            ("Background: ", "105 cell types vs 73 at 14-21"),
            ("Stars: ", "optimization target timepoint"),
            ("Each curve: ", "designed for one TP, predicted at all 14"),
            "Same seed=42 across all 4 runs",
            "Sequences diverge 40-49% from each other → model encodes temporal grammar",
        ], font_size=16)


def s5_offtarget(prs):
    s = add_blank_slide(prs)
    add_slide_title(s, "Cell-type specificity improves with developmental stage")
    add_figure(s, str(FIGS / "offtarget_fraction_temporal.png"),
               left=LEFT_MARGIN, top=Inches(1.4), width=CONTENT_W)
    add_callout_box(s,
        left=Inches(1.5), top=Inches(6.4), width=Inches(10.5), height=Inches(0.7),
        label="48–58 hpf",
        text="Only 1% of cell types exceed 50% of MHB expression — best specificity in the dataset",
    )


def s6_temporal_obj(prs):
    s = add_blank_slide(prs)
    add_slide_title(s, "Joint temporal penalty (λ=0.1) preserves expression while reducing leakage")
    add_figure(s, str(FIGS / "temporal_objective_comparison.png"),
               left=LEFT_MARGIN, top=Inches(1.4), width=CONTENT_W)
    add_bullets(s,
        left=LEFT_MARGIN, top=Inches(6.0), width=CONTENT_W, height=Inches(1.2),
        items=[
            ("λ=0.1 productive: ", "preserves 80–95% of target expression, reduces temporal leakage 25–42%"),
            ("λ≥0.5 destructive: ", "temporal penalty dominates, target expression collapses to ~0"),
        ], font_size=16)


def s7_baseline_norm(prs):
    s = add_blank_slide(prs)
    add_slide_title(s, "Baseline-normalized objective sharpens the 48–58 hpf peak")
    add_figure(s, str(FIGS / "baseline_normalized_profiles.png"),
               left=LEFT_MARGIN, top=Inches(1.4), width=CONTENT_W)
    add_bullets(s,
        left=LEFT_MARGIN, top=Inches(6.0), width=CONTENT_W, height=Inches(1.2),
        items=[
            ("Null baseline is nearly flat ", "(0.03–0.14 across 14 timepoints from 20 shuffled sequences)"),
            ("Sequence-driven, not model bias: ", "15–35× fold-change over baseline at the target timepoint"),
        ], font_size=16)


def s8_motif_arch(prs):
    s = add_blank_slide(prs)
    add_slide_title(s, "Stage-specific TF grammar emerges naturally — without temporal supervision")
    add_figure(s, str(FIGS / "designed_sequence_motif_maps_v2.png"),
               left=Inches(3.9), top=Inches(1.3), width=Inches(5.5))


def s9_motif_composition(prs):
    s = add_blank_slide(prs)
    add_slide_title(s, "Motif class composition matches the developmental stage targeted")
    add_figure(s, str(FIGS / "motif_class_composition.png"),
               left=Inches(2.2), top=Inches(1.4), width=Inches(8.9))
    add_bullets(s,
        left=LEFT_MARGIN, top=Inches(5.5), width=CONTENT_W, height=Inches(1.4),
        items=[
            ("Early (14-21): ", "SOX, NEURO_TCF, DMRT_SOX dominant"),
            ("Mid (48-58): ", "BHLHE_OLIG, GSC_PITX, ELF_SPI commitment factors"),
            ("Late (72-82): ", "FOS_JUN/AP-1, ZNF384, PAX_PHOX2, HOXB_LHX maintenance"),
        ], font_size=16)


def s10_decoupling(prs):
    s = add_blank_slide(prs)
    add_slide_title(s, "log-gap and motif grammar are partially decoupled — both axes matter")
    add_figure(s, str(FIGS / "mhb_grammar_hocomoco/scatter_loggap_vs_hocomoco_grammar.png"),
               left=LEFT_MARGIN, top=Inches(1.4), width=Inches(8.0))
    add_bullets(s,
        left=Inches(9.0), top=Inches(1.5), width=Inches(3.55), height=Inches(5.5),
        items=[
            ("Pearson r = −0.33 ", "(HOCOMOCO v12, n=26)"),
            ("JASPAR2024: r = +0.07 ", "(missing OTX/EN/GBX/LMX/DMBX)"),
            "Two equally-specific sequences differ at 32% of positions",
            "Same target, same seed → very different motif grammars",
            ("Implication: ", "rank candidates on both axes, not log-gap alone"),
        ], font_size=14)


def s11_db_choice(prs):
    s = add_blank_slide(prs)
    add_slide_title(s, "Database choice matters: HOCOMOCO v12 + CisBP reveal canonical MHB drivers")
    add_figure(s, str(FIGS / "mhb_grammar_hocomoco/mhb_grammar_hocomoco_ranking.png"),
               left=LEFT_MARGIN, top=Inches(1.3), width=Inches(8.0))
    add_bullets(s,
        left=Inches(9.0), top=Inches(1.5), width=Inches(3.55), height=Inches(5.5),
        items=[
            ("21/26 sequences ", "contain ≥1 Tier-1 MHB driver in HOCOMOCO"),
            "JASPAR2024 missed most of them",
            ("Tier-1 (w=4): ", "OTX, EN, GBX, LMX, DMBX, PAX2/5/8"),
            ("Tier-2 (w=2): ", "HES, MEIS/PKNOX, BHLHE, BARHL"),
            ("Tier-3 (w=1): ", "SOX, POU, LEF/TCF, IRX"),
            ("CisBP (zebrafish): ", "OTX2 confirmed in both wet-lab candidates"),
        ], font_size=13)


def s12_cross_model(prs):
    s = add_blank_slide(prs)
    add_slide_title(s, "Zebrahub-designed sequences transfer to DanioCell as early-MHB CREs")
    add_figure(s, str(FIGS / "zebrahub_temporal_specificity_overlay.png"),
               left=Inches(2.5), top=Inches(1.3), width=Inches(8.3))
    add_bullets(s,
        left=LEFT_MARGIN, top=Inches(6.3), width=CONTENT_W, height=Inches(0.9),
        items=[
            ("10/16 Zebrahub designs peak at 14-21 hpf ", "in DanioCell — early-MHB transfer"),
            ("Activity-specificity tradeoff: ", "red dots at 14-21 (high off-target) vs green at 48-58 (clean)"),
        ], font_size=14)


def s13_wet_lab(prs):
    s = add_blank_slide(prs)
    add_slide_title(s, "Two wet-lab candidates span the log-gap × motif-grammar tradeoff")
    add_table(s,
        left=LEFT_MARGIN, top=Inches(1.4), width=CONTENT_W, height=Inches(3.8),
        rows=8, cols=3,
        data=[
            ["Metric", "Rank 1 (joint λ=0.1)", "Rank 10 (cell-type only)"],
            ["log-gap (DanioCell)", "2.10", "2.20  ← best"],
            ["Target MHB expression", "3.09", "3.62"],
            ["Off-target @ >50%", "1/106 (1%)", "1/106 (1%)"],
            ["HOCOMOCO grammar score", "75 (Tier-1: 8)", "78 (Tier-1: 6)"],
            ["CisBP MHB drivers", "OTX2 ×2, ASCL1A ×2, NEUROD1, FOXA2", "OTX2 ×3, IRX1A, IRX3A"],
            ["Hamming distance", "—", "64/200 (32% different)"],
            ["Status", "ready for synthesis", "ready for synthesis"],
        ])
    add_callout_box(s,
        left=Inches(1.5), top=Inches(5.6), width=Inches(10.5), height=Inches(1.4),
        label="A/B test framing",
        text="Both contain OTX2 (canonical midbrain master). Rank 1 has richer neural-commitment grammar (ASCL1A + NEUROD1 + FOXA2); Rank 10 has Iroquois boundary TFs. Wet-lab will reveal whether grammar richness predicts in vivo activity.",
    )


def s14_conclusions(prs):
    s = add_blank_slide(prs)
    add_slide_title(s, "Six takeaways: temporal MHB enhancer design works, grammar is multi-axis")
    add_bullets(s,
        left=LEFT_MARGIN, top=Inches(1.4), width=CONTENT_W, height=Inches(5.5),
        items=[
            ("1. ", "DanioCell's denser temporal coverage (14 timepoints, 1,047 tracks) enables joint cell-type × timepoint enhancer design that Zebrahub could not support"),
            ("2. ", "48–58 hpf is the structural sweet spot for MHB specificity (105 background cell types, 1/106 off-target at >50% threshold)"),
            ("3. ", "Joint temporal penalty (temporal_log_gap, λ=0.1) reduces leakage 25–42% while preserving 80–95% target expression; λ≥0.5 collapses expression entirely"),
            ("4. ", "Stage-specific TF grammar emerges from ISM without supervision: SOX→bHLH/PITX→AP-1/HOX/PAX matches known MHB developmental biology"),
            ("5. ", "log-gap and motif grammar are partially decoupled (r ≈ ±0.3); 21/26 sequences contain canonical MHB drivers when scored with HOCOMOCO v12 or CisBP — JASPAR2024 misses these"),
            ("6. ", "Two wet-lab candidates extracted, both contain OTX2 + canonical neural drivers, ready for Vera Janssen's synthesis"),
        ], font_size=16)


def s15_next_steps(prs):
    s = add_blank_slide(prs)
    add_slide_title(s, "Wet-lab synthesis and joint-objective experiments come next")
    add_bullets(s,
        left=LEFT_MARGIN, top=Inches(1.4), width=CONTENT_W, height=Inches(5.5),
        items=[
            ("Wet-lab validation ", "(Vera, ~1 month): inject rank 1 vs rank 10 in zebrafish embryos, image at 24-72 hpf, score MHB-specific fluorescence"),
            ("Rank-based temporal objective ", "(Approach 2): scale-invariant ranking — should fix the 72-82 hpf 36-46 leaker that baseline-norm couldn't"),
            ("Unified celltype × timepoint objective: ", "three-term formulation combining cell-type specificity + max CT off-target + temporal fold-change"),
            ("Adaxial cell type ", "(paper target #64): same temporal framework on DanioCell adaxial @ 14-21 hpf"),
            ("PR merge: ", "PR #138 open with 19 commits, 5,792 lines added — needs rebase onto main (191 commits behind)"),
            ("Methods cleanup: ", "promote stage-aware motif scoring as a shared module after rebase"),
        ], font_size=16)


# ─── Supplementary slides ───

def s16_supp_pipeline(prs):
    s = add_blank_slide(prs)
    add_slide_title(s, "Backup: temporal_log_gap λ-sweep — full Pareto behavior")
    add_figure(s, str(FIGS / "temporal_objective_offtarget.png"),
               left=LEFT_MARGIN, top=Inches(1.4), width=CONTENT_W)


def s17_supp_grid(prs):
    s = add_blank_slide(prs)
    add_slide_title(s, "Backup: 16-panel grid — Zebrahub designs through DanioCell")
    add_figure(s, str(FIGS / "zebrahub_temporal_specificity_grid.png"),
               left=Inches(2.5), top=Inches(1.4), width=Inches(7.0))


def s18_supp_motif_maps(prs):
    s = add_blank_slide(prs)
    add_slide_title(s, "Backup: motif position maps for all 10 key DanioCell sequences")
    add_figure(s, str(FIGS / "motif_maps_key_sequences/composite_grid.png"),
               left=Inches(2.5), top=Inches(1.4), width=Inches(8.3))


def main():
    prs = new_presentation()
    s1_title(prs)
    s2_motivation(prs)
    s3_approach(prs)
    s4_sweet_spot(prs)
    s5_offtarget(prs)
    s6_temporal_obj(prs)
    s7_baseline_norm(prs)
    s8_motif_arch(prs)
    s9_motif_composition(prs)
    s10_decoupling(prs)
    s11_db_choice(prs)
    s12_cross_model(prs)
    s13_wet_lab(prs)
    s14_conclusions(prs)
    s15_next_steps(prs)
    # Supplementary
    s16_supp_pipeline(prs)
    s17_supp_grid(prs)
    s18_supp_motif_maps(prs)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUT)

    # Verify
    from pptx import Presentation
    p = Presentation(OUT)
    n_img = sum(1 for sl in p.slides for sh in sl.shapes if sh.shape_type == 13)
    print(f"Generated {len(p.slides)} slides ({n_img} images embedded)")
    print(f"Output: {OUT}")
    print(f"Size:   {OUT.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
