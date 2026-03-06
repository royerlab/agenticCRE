# tbxta CRE Design — Reasoning Trace

**Date**: 2026-03-02
**Gene**: tbxta (ntla / Brachyury)
**Target tissue**: notochord
**Input**: `tbxta_knowledge.md` (literature review)

---

## Step 1: What are we actually designing?

A 200bp synthetic CRE that drives **notochord-specific** expression in zebrafish — scored by the Decima model at 16hpf and 24hpf.

The knowledge doc tells us something important: tbxta's endogenous regulatory architecture is **promoter-proximal** (E1/E2 within -2.1kb), unlike mammalian Brachyury which uses distal enhancers. This matters because:

- Our 200bp extraction window (upstream of TSS) likely captures part of the endogenous specificity elements
- But E1/E2 span the -2.1kb region — so our 200bp window is only the very tip. We probably miss the core E1/E2 elements.
- This means the endogenous 200bp seed has *some* specificity signal but probably not the full E1/E2 machinery.

**Open question 1**: Should we also try a larger window (e.g. 500bp, 1kb upstream) to capture more of E1/E2? Decima takes 200bp input, but we could extract longer regions for motif context, then pick the best 200bp sub-window.

## Step 2: Seed selection strategy

From the seed exploration work (finding: "endogenous seeds start fast but plateau; random seeds overtake by round 50-100"), we should run **both**:

| Seed | Rationale |
|------|-----------|
| **Endogenous 200bp** | Contains some proximal regulatory grammar. Good initial specificity. May plateau. |
| **Random** | No biological bias. Slower start but potentially reaches higher optimum. |
| **E1/E2 fragment?** | If we can identify a 200bp region within the -2.1kb that overlaps E1 or E2, this could be a strong informed seed. |

The third option is interesting but requires knowing exactly where E1/E2 sit within the -2.1kb. The Harvey et al. 2010 paper would have coordinates.

## Step 3: Temporal profile

The knowledge doc says: "ramp-up then maintain" (~4-30+ hpf). At the timepoints Decima covers:
- **16hpf**: tbxta should be strongly active in notochord (mid-somitogenesis)
- **24hpf**: still active but potentially starting to refine

Two approaches:
- **Simple**: optimize for 16hpf notochord specificity alone (clearest signal)
- **Temporal**: use `decima_optimize(temporal_pattern="sustained", timepoints=["16hpf","24hpf"])` to enforce activity at both timepoints

Lean toward starting with **single-timepoint (16hpf)** for the simplest baseline, then running **sustained** as a second design to see if the temporal constraint changes the solution.

## Step 4: Validation — the auto-regulatory angle

This is the most exciting part from the knowledge doc. Kemmler et al. found that notochord enhancers contain **essential TBXT binding motifs (T-box motifs)** and are auto-regulatory. This gives us a concrete validation:

> If our optimized sequences are biologically meaningful, they should be enriched for **T-box motifs** — because Decima should have learned that T-box TFs drive notochord expression.

We can check this with `motif_validate_tools`. The known notochord markers are: `ta, tbxta, tbx6, ntla, noto, foxa2, shha, col2a1a` — T-box and Fox family TFs.

## Step 5: Proposed notebook structure

```
01_explore_target.py        ← done (gene exploration utility)
02_design_notochord_cre.py  ← the main design notebook
03_motif_analysis.py        ← validate optimized sequences against known biology
```

For `02_design_notochord_cre.py`:

1. **Baseline**: run `explore_target()` to get endogenous specificity numbers
2. **Design A**: optimize from endogenous seed, 16hpf, 100+ iterations
3. **Design B**: optimize from random seed, 16hpf, 100+ iterations
4. **Design C** (optional): optimize with `temporal_pattern="sustained"` across both timepoints
5. **Compare**: specificity improvement, convergence trajectories
6. **Cross-predict**: take the 16hpf-optimized sequences and predict at 24hpf — does the specificity transfer?

## Step 6: Open questions

1. **Upstream window**: 200bp captures the immediate promoter, but the real E1/E2 elements are further upstream. Should we explore a larger extraction window (e.g. scan the -2.1kb in 200bp tiles to find the most notochord-specific sub-region)?

2. **Off-target penalty weighting**: `decima_optimize` has `lambda_offtarget`. For a clean target like notochord, the default (1.0) may be fine, or we might want to increase it to aggressively suppress non-notochord activity. Any preference?

3. **Number of random seeds**: The seed exploration showed seed-dependent outcomes. For a thorough design experiment, we'd want 5-10 random seeds. But for a first pass, 1-3 might suffice. How many replicates?
