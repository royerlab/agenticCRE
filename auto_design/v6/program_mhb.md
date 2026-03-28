# AutoDesign Program: MHB Specificity @ 16hpf

**Version:** V6 (two-phase ISM + motif injection)
**Organism:** Danio rerio (zebrafish)
**Target:** midbrain-hindbrain boundary (MHB) at 16hpf
**Sequence length:** 200bp

---

## Goal

Design a 200bp synthetic DNA sequence with:
1. **Maximum specificity** for midbrain-hindbrain boundary cells at 16hpf
2. **Detectable expression** (T > 1.0 in log-normalized scRNA-seq units)

---

## What You Can Change

| Field | Options | Notes |
|-------|---------|-------|
| `start_type` | `random`, `endogenous`, `warm` | See start types below |
| `start_seed` | integer | Used when start_type=random |
| `start_gene` | gene name (e.g. `pax2a`) | Used when start_type=endogenous |
| `objective_mode` | `simple`, `log_gap` | ISM objective function |
| `epsilon` | 0.001–0.1 | Only for log_gap; ignored for simple |
| `phase1_steps` | 20–60 | ISM rounds before motif injection (default 50) |
| `phase2_steps` | 20–60 | ISM rounds after motif injection (default 50) |
| `plateau_window` | 10–20 | Rounds to check for plateau (default 15) |
| `plateau_threshold` | 0.01–0.05 | Min spread to not be a plateau (default 0.02) |
| `inject_genes` | list of MHB markers | Donor genes for motif windows (default: pax2a, fgf8a, gbx2) |
| `inject_n_candidates` | 30–150 | Candidates to score with DanioDecima (default 80) |
| `early_stop_checkpoints` | list of [round, min_improvement] | Kill run if insufficient improvement |

## What You CANNOT Change

- Target celltype: `midbrain hindbrain boundary` @ `16hpf`
- Sequence length: 200bp
- Model: DanioDecima (zebrafish single-cell model)

---

## V6 Algorithm: Two-Phase ISM + Motif Injection

### Why V5 got stuck

V5 found that the V4 best sequence is a **local optimum** for the `simple` objective.
ISM is a greedy one-base-at-a-time optimizer and **cannot insert functional TF binding
motifs** — these require 8–12 simultaneous base changes that each look worse individually.

### V6 solution

```
Phase 1: ISM for 50 rounds
   ↓ (plateau detected OR Phase 1 done)
Motif injection: score ~80 candidates
  - Extract 12bp windows from pax2a, fgf8a, gbx2 TSS regions
  - Try replacing "frozen positions" (ISM never edited these)
  - Score each with DanioDecima → pick best improving candidate
   ↓
Phase 2: ISM for 50 rounds from injected sequence
   ↓
Keep global best across Phase 1 + Phase 2
```

### Injection details

- **Frozen positions**: positions the Phase 1 ISM trajectory never edited
  → ISM can't improve these one-base-at-a-time → ideal injection sites
- **Donor windows**: 12bp windows extracted from known MHB marker TSS regions
  → biologically-primed regulatory grammar not in the current sequence
- **Scoring**: DanioDecima forward pass per candidate (~1s each, done on GPU)
- **Expected effect**: injection Δspec can be negative (the sequence looked bad)
  but Phase 2 ISM can then recover — the key is escaping the basin

---

## Primary Metric: log_specificity (ε-free)

```
log_specificity = T - B
```

Where T and B are DanioDecima predictions in log-normalized space (log(1+count)).

**Interpretation:**
- log_specificity > 1.8 → fold-change > 6× (excellent — V4/V5 best)
- log_specificity > 2.0 → fold-change > 7.4× (new V6 target)
- log_specificity > 2.5 → fold-change > 12× (stretch goal)

**V6 goal**: exceed V5 plateau of 1.84 by injecting MHB motifs that ISM alone cannot discover.

---

## Results Ledger: `results.tsv`

V6 results are logged to `auto_design/v6/results.tsv`. Additional columns vs V5:
- `phase1_spec` — log_specificity after Phase 1
- `phase2_spec` — log_specificity after Phase 2 (post-injection)

**What to look for:**
- `phase2_spec > phase1_spec` → injection helped escape the local optimum
- `phase2_spec ≈ phase1_spec` → injection didn't help (try different inject_genes)
- High `phase1_spec` with no improvement in phase2 → try longer phase2 or different donors

---

## Start Types

### `warm` — Start from V5 best (the V4/V5 plateau sequence)
```json
{"start_type": "warm"}
```
The V4 best sequence (log_specificity=1.847) is the starting point.
Motif injection will try to push it past the plateau.

### `endogenous` — Biology-primed start
Known MHB marker genes: `pax2a`, `en2a`, `gbx2`, `pax5`, `otx2b`, `fgf8a`
```json
{"start_type": "endogenous", "start_gene": "fgf8a"}
```

### `random` — Cold start from seed
```json
{"start_type": "random", "start_seed": 73}
```

---

## Donor Genes for Injection

| Gene | Role | Why inject |
|------|------|------------|
| `pax2a` | MHB boundary specification | V4 winning basin — inject its grammar into other sequences |
| `fgf8a` | MHB organizer | Key MHB signaling gene; TSS may contain FGF-response elements |
| `gbx2` | Hindbrain side of MHB | Complementary to pax2a; currently being tested in V5 |
| `en2a` | MHB maintenance | V5 endogenous en2a start failed but injecting its motifs may help |
| `otx2b` | Anterior boundary | May contain repressor sites — injecting its sequence could REDUCE background |

---

## Prior Knowledge

### V5 findings (7 warm+simple, 1 en2a, gbx2 running)
- warm+simple: 7× the same result (log_specificity=1.84) — confirmed local optimum
- en2a endogenous: T=0.09, stopped early — TSS window had no useful MHB grammar
- gbx2 endogenous: currently running (V5 job)

### V4 best (warm start baseline)
- log_specificity=1.847, T=3.447, B=1.600, T/B=6.3×
- Achieved via: pax2a → ε=0.1 → ε=0.01 → hybrid_ratio ε=0.01

---

## Recommended Experiments

**Priority order:**
1. **warm + inject [pax2a, fgf8a, gbx2]** — inject MHB motifs into V4 best to escape plateau
2. **endogenous fgf8a + inject [pax2a, en2a]** — new basin with motif injection
3. **endogenous otx2b + inject [pax2a, fgf8a]** — explore anterior-boundary basin
4. **random seed=73 + inject [pax2a, fgf8a]** — known good basin from V3 with injection
5. **warm + inject [en2a, otx2b, pax5]** — try less-explored donor genes

---

## Stopping Criteria

Stop when ANY of these is true:
- `log_specificity > 2.0` AND `T > 1.5` (beats V5 plateau by >0.15)
- 20+ V6 experiments logged
- All promising (start_type, inject_genes) combinations exhausted
