"""
AgenticCRE AutoDesign — 10-slide summary for Loic Royer
Generated: 2026-03-26
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path.home() / ".claude/skills/generate-slides"))
from pptx_helpers import *

REPO = Path("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design")
DESIGN_REPO = Path("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-design-seq-examples")
OUTPUT = REPO / "docs/slides/agenticCRE-autodesign-2026-03-26.pptx"


# ── Slide 1: Title ────────────────────────────────────────────────────────────
def slide_01_title(prs):
    slide = add_blank_slide(prs)
    make_title_slide(
        slide,
        title="AgenticCRE: Autonomous Synthetic Promoter Design",
        author="Yang-Joon Kim",
        affiliation="Royer Lab | Chan Zuckerberg Biohub",
        date="March 26, 2026",
    )
    # Subtitle tag
    add_textbox(slide, Inches(1.0), Inches(3.5), Inches(11.0), Inches(0.5),
                "Beating the hand-tuned ISM baseline with an LLM-guided optimization loop",
                font_size=20, color=MEDIUM_GREY)


# ── Slide 2: The Result ───────────────────────────────────────────────────────
def slide_02_result(prs):
    slide = add_blank_slide(prs)
    make_content_slide(slide, "New Record: log_specificity = 2.18",
                       subtitle="18% above the previous best — achieved in <20 GPU-hours")

    # Comparison table
    data = [
        ["Run", "Basin", "Best log_spec", "T (expression)", "vs. baseline"],
        ["V4 (hand-tuned template)", "pax2a", "1.847", "3.447", "baseline"],
        ["V5 (plateau confirmed)", "pax2a", "1.847", "3.447", "="],
        ["V7 (en2a discovery)", "en2a", "1.546", "2.817", "−16%"],
        ["V8 (this run)", "en2a", "2.184 ★", "3.783", "+18%"],
    ]
    add_table(
        slide, LEFT_MARGIN, Inches(1.55), Inches(11.7), Inches(2.9),
        rows=5, cols=5, data=data,
        col_widths=[Inches(3.5), Inches(1.8), Inches(2.0), Inches(2.0), Inches(2.4)],
        font_size=18,
        bold_rows={4},
        highlight_cells={(4, 2): GREEN, (4, 4): GREEN},
    )

    add_callout_box(
        slide, LEFT_MARGIN, Inches(4.7), Inches(11.7), Inches(0.75),
        "Key: ", "en2a is a new regulatory grammar — different gene from V4's pax2a, higher ceiling",
        font_size=20,
    )


# ── Slide 3: What Are We Designing? ───────────────────────────────────────────
def slide_03_what(prs):
    slide = add_blank_slide(prs)
    make_content_slide(slide, "What Are We Designing?",
                       subtitle="200bp synthetic promoter for midbrain-hindbrain boundary (MHB) @ 16hpf zebrafish")

    add_bullets(slide, LEFT_MARGIN, Inches(1.6), Inches(5.8), Inches(4.5), [
        ("Target cell type: ", "Midbrain-hindbrain boundary (MHB) — a key organizer region"),
        ("Model: ", "DanioDecima — trained on zebrafish single-cell RNA-seq + ATAC-seq"),
        ("Metric: ", "log_specificity = T − B  (log count fold-change, MHB vs. background)"),
        ("Goal: ", "T > 3.0  and  log_spec > 1.9  (bright MHB, dark everywhere else)"),
        ("Application: ", "EBFP reporter knock-in at pIGLET locus → lightsheet imaging"),
    ], font_size=19)

    # V8 progress plot
    fig = REPO / "auto_design/v8/progress.png"
    add_figure(slide, fig, Inches(7.0), Inches(1.5), width=Inches(6.0))


# ── Slide 4: The Pipeline ─────────────────────────────────────────────────────
def slide_04_pipeline(prs):
    slide = add_blank_slide(prs)
    make_content_slide(slide, "The Pipeline — Two-Level Optimization Loop")

    pipeline_ascii = """  ┌─────────────────────────────────────────────────────────────┐
  │                    CPU Node (SLURM)                         │
  │                                                             │
  │  Claude Agent (Opus 4.6)                                    │
  │    • Reads results.tsv (all past experiments)               │
  │    • Reasons about basin geometry, stage ordering           │
  │    • Proposes strategy.json  {objective, ε, n_steps, start} │
  └──────────────────────┬──────────────────────────────────────┘
                         │ sbatch
  ┌──────────────────────▼──────────────────────────────────────┐
  │                    GPU Node (H200)                          │
  │                                                             │
  │  ISM (In Silico Mutagenesis)                                │
  │    • Score 200 positions × 3 alternatives = 600 mutations   │
  │    • Apply best single-base edit → next round               │
  │    • 100 rounds × 48s/round ≈ 1.5h per experiment          │
  │    → trajectory.csv + result row in results.tsv             │
  └─────────────────────────────────────────────────────────────┘"""

    add_code_box(slide, LEFT_MARGIN, Inches(1.45), Inches(11.7), Inches(5.4),
                 pipeline_ascii, font_size=13)


# ── Slide 5: Key Insight — Objective Stages ───────────────────────────────────
def slide_05_stages(prs):
    slide = add_blank_slide(prs)
    make_content_slide(slide, "Key Insight: Objective Stages Shape the Landscape",
                       subtitle="Discovered autonomously in V4; validated and extended in V8")

    data = [
        ["Stage", "Objective", "ε", "Effect on sequence", "Typical outcome"],
        ["A  Bootstrap", "log_gap", "0.1", "Soft gradient; T grows, B grows too",
         "T: 0.04 → 0.97"],
        ["B  Sharpen", "log_gap", "0.01", "Tight gradient; forces T/B separation",
         "T drops, T/B improves"],
        ["C  Recover", "hybrid_ratio", "—", "Directly maximizes T + T/B blend",
         "T: 0.7 → 3.5 (jump!)"],
    ]
    add_table(
        slide, LEFT_MARGIN, Inches(1.55), Inches(11.7), Inches(2.5),
        rows=4, cols=5, data=data,
        col_widths=[Inches(2.0), Inches(1.8), Inches(0.8), Inches(4.1), Inches(3.0)],
        font_size=17,
        highlight_cells={(3, 4): GREEN},
    )

    add_bullets(slide, LEFT_MARGIN, Inches(4.3), Inches(11.7), Inches(2.8), [
        ("Why ε matters: ", "ε=0.1 floors T and B → soft gradient, lets T grow from near-zero cold starts"),
        ("Why ε=0.01 drops T: ", "Makes the objective hypersensitive to small B values → aggressive background suppression"),
        ("V8 discovery: ", "Cycling A→C→A→C repeatedly keeps improving (not a one-shot template)"),
    ], font_size=19)


# ── Slide 6: V8 Breakthrough — Multi-Cycle ────────────────────────────────────
def slide_06_breakthrough(prs):
    slide = add_blank_slide(prs)
    make_content_slide(slide, "V8 Breakthrough: Multi-Cycle A→C→A→C Pattern",
                       subtitle="Each cycle alternates re-loosening (ε=0.1) and hybrid_ratio recovery")

    data = [
        ["Exp", "Start from", "Objective", "log_spec", "T", "Status"],
        ["en2a Stage B\n(exp_170132)", "en2a r59", "log_gap ε=0.01", "0.482", "0.681", "done (V7)"],
        ["exp_000701", "Stage B best", "hybrid_ratio", "1.668", "2.988", "ok  ← Stage C"],
        ["exp_041958", "exp_000701", "log_gap ε=0.1", "1.081", "1.573", "re-loosen"],
        ["exp_045222", "exp_041958", "hybrid_ratio", "1.836", "3.265", "ok  ← cycle 2"],
        ["exp_055858", "exp_045222", "log_gap ε=0.1", "0.915", "1.317", "re-loosen"],
        ["exp_070735", "exp_055858", "hybrid_ratio", "2.085 ✓", "3.480", "ok  ← RECORD"],
        ["exp_080052", "exp_070735", "log_gap ε=0.1", "1.159", "1.641", "re-loosen"],
        ["exp_103653", "exp_080052", "hybrid_ratio", "2.184 ★", "3.783", "ok  ← NEW BEST"],
    ]
    add_table(
        slide, LEFT_MARGIN, Inches(1.5), Inches(11.7), Inches(5.5),
        rows=9, cols=6, data=data,
        col_widths=[Inches(2.3), Inches(1.9), Inches(2.1), Inches(1.7), Inches(1.7), Inches(2.0)],
        font_size=15,
        bold_rows={7, 8},
        highlight_cells={(7, 3): GREEN, (7, 5): GREEN, (8, 3): GREEN, (8, 5): GREEN},
    )


# ── Slide 7: Basin Landscape ──────────────────────────────────────────────────
def slide_07_basins(prs):
    slide = add_blank_slide(prs)
    make_content_slide(slide, "What Basins Exist? en2a is the New Winner",
                       subtitle="Endogenous TSS windows provide biologically-primed starting sequences")

    data = [
        ["Gene", "Biology", "V4 result", "V8 result", "Status"],
        ["pax2a", "MHB boundary marker (anterior)", "1.847 (winner)", "—", "Exhausted"],
        ["en2a", "Engrailed-2 — MHB organizer TF", "stopped early", "2.184 ★ (winner)", "ACTIVE"],
        ["gbx2", "Hindbrain side of MHB", "0.938 (secondary)", "0.246", "Weak"],
        ["otx2b", "Anterior MHB boundary TF", "—", "0.901", "Weak"],
        ["fgf8a / pax5", "MHB signaling / B-cell TF", "—", "<0.05", "Structural failure"],
    ]
    add_table(
        slide, LEFT_MARGIN, Inches(1.5), Inches(11.7), Inches(3.2),
        rows=6, cols=5, data=data,
        col_widths=[Inches(1.8), Inches(3.8), Inches(2.0), Inches(2.0), Inches(2.1)],
        font_size=16,
        bold_rows={2},
        highlight_cells={(2, 3): GREEN, (1, 2): GREY},
    )

    add_bullets(slide, LEFT_MARGIN, Inches(4.95), Inches(11.7), Inches(2.2), [
        ("Key insight: ", "Not all MHB marker genes are equally good starting points — en2a's TSS contains stronger ISM-accessible regulatory grammar than pax2a's"),
        ("Implication: ", "Basin search (which gene to start from) is as important as objective choice"),
    ], font_size=19)


# ── Slide 8: Bugs & Lessons ───────────────────────────────────────────────────
def slide_08_lessons(prs):
    slide = add_blank_slide(prs)
    make_content_slide(slide, "Infrastructure Reliability = Scientific Throughput",
                       subtitle="V7 lost 45% of experiments to a single silent bug")

    data = [
        ["Bug / Issue", "Experiments lost", "Root cause", "Fix"],
        ["warm_start_id ignored", "18 / 40 (45%)", "Code always read best_sequence.fasta;\nignored the ID in strategy JSON",
         "Trajectory CSV lookup by exp ID\n(round suffix supported)"],
        ["Local optimum loop", "6 / 40 (15%)", "No exit rule when same value\nreturns 2+ times",
         "Hard rule in program:\n2× identical → EXHAUSTED"],
        ["40-step early kill", "3 / 40 (8%)", "ISM ramps at rounds 20-30;\n40 steps too short for cold starts",
         "Screening at 100 steps,\ncheckpoints at [60,0.05][80,0.15]"],
        ["two_phase crash (V5)", "4 experiments", "Silent crash, no result logged",
         "Avoid two_phase until\nroot cause diagnosed"],
    ]
    add_table(
        slide, LEFT_MARGIN, Inches(1.5), Inches(11.7), Inches(4.2),
        rows=5, cols=4, data=data,
        col_widths=[Inches(2.8), Inches(2.0), Inches(3.7), Inches(3.2)],
        font_size=15,
        highlight_cells={(1, 1): RED, (2, 1): RED},
    )

    add_callout_box(
        slide, LEFT_MARGIN, Inches(5.95), Inches(11.7), Inches(0.75),
        "Net efficiency V7: ", "7 useful / 40 experiments (18%)  →  V8 design targets >60% useful rate",
        font_size=19,
    )


# ── Slide 9: Summary & Best Sequence ─────────────────────────────────────────
def slide_09_summary(prs):
    slide = add_blank_slide(prs)
    make_content_slide(slide, "Summary & Best Sequence")

    add_bullets(slide, LEFT_MARGIN, Inches(1.55), Inches(6.0), Inches(3.0), [
        ("New record: ", "log_spec = 2.184,  T = 3.783  (en2a basin)"),
        ("vs. V4/V5: ", "+18% log_spec,  +10% T expression"),
        ("Discovery: ", "Multi-cycle A→C→A→C pattern — not a one-shot template"),
        ("New basin: ", "en2a endogenous start outperforms pax2a (V4 winner)"),
        ("Wet lab ready: ", "200bp sequence below — designed for EBFP @ pIGLET14a"),
    ], font_size=19)

    # Best sequence
    seq = ("CCGGTATACTATCCCGAAGGGGTCAAGGGTCAAAAATAGGAACAAAGGAGGGGAGATACT"
           "GTCGCCTAGGAGCGCTATGGGGCCCAAGTCCTTTGTCGAGAGTGTAGCCGTTGGTCCATT"
           "GCGAGATGCTGCTAGCAGCTGCACATCAACAAGAACCATGTAAGTGAGTGTCCAGCATCC"
           "CTACCTTGAGAGCATCCCAT")
    seq_display = f">{' exp_20260326_103653  |  log_spec=2.184  |  T=3.783  |  gene=en2a'}\n{seq[:60]}\n{seq[60:120]}\n{seq[120:180]}\n{seq[180:]}"
    add_code_box(slide, LEFT_MARGIN, Inches(4.75), Inches(11.7), Inches(2.4),
                 seq_display, font_size=13)


# ── Slide 10: Next Steps ──────────────────────────────────────────────────────
def slide_10_next(prs):
    slide = add_blank_slide(prs)
    make_content_slide(slide, "Next Steps")

    # Left column: immediate
    add_textbox(slide, LEFT_MARGIN, Inches(1.45), Inches(5.5), Inches(0.4),
                "Immediate (this week)", font_size=20, bold=True, color=BLUE)
    add_bullets(slide, LEFT_MARGIN, Inches(1.9), Inches(5.5), Inches(3.5), [
        ("Tier 2 selection: ", "Run per-celltype DanioDecima profile on V8 best sequence — check max_OT < T×0.5, n_bright ≤ 3"),
        ("Wet lab hand-off: ", "Send top 5-10 sequences to the wet-lab collaborator by April 5 (1-month lead time for imaging)"),
        ("Motif analysis: ", "JASPAR scan on best sequences — identify which TF binding sites drive MHB specificity"),
    ], font_size=18)

    # Right column: paper
    add_textbox(slide, Inches(7.0), Inches(1.45), Inches(5.5), Inches(0.4),
                "Paper (NeurIPS 2026 target)", font_size=20, bold=True, color=BLUE)
    add_bullets(slide, Inches(7.0), Inches(1.9), Inches(5.5), Inches(3.5), [
        ("5 tissue types: ", "adaxial (muscle), neuron (eye/brain), LPM/drl, notochord, hematopoietic"),
        ("Baselines: ", "Plain ISM (no Claude), endogenous promoters from gene loci"),
        ("Ablation: ", "Agent vs. ISM-only on same tasks — measure contribution of reasoning"),
        ("AutoDesign V8+: ", "Continue multi-cycle A→C pattern; screen pax2a/gbx2 with 100-step protocol"),
    ], font_size=18)

    # Bottom callout
    add_callout_box(
        slide, LEFT_MARGIN, Inches(5.7), Inches(11.7), Inches(0.75),
        "V8 loop still running: ",
        "Monitoring in real-time — may push log_spec further above 2.18 before stopping",
        font_size=19,
    )


# ── Main ───────────────────────────────────────────────────────────────────────
def main():
    prs = new_presentation()
    slide_01_title(prs)
    slide_02_result(prs)
    slide_03_what(prs)
    slide_04_pipeline(prs)
    slide_05_stages(prs)
    slide_06_breakthrough(prs)
    slide_07_basins(prs)
    slide_08_lessons(prs)
    slide_09_summary(prs)
    slide_10_next(prs)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUTPUT))
    print(f"Saved: {OUTPUT}")
    return OUTPUT


if __name__ == "__main__":
    main()
