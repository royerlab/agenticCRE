# Agent Plan Review Packet

Use this packet alongside `docs/evaluation/scoring_rubric.md` to score each run on the 11 not-designed-for rubric items.

Each section shows one (target × model × run). Score it using the scoring CSV (`scoring_template.csv`).

---

## Target 01

**Prompt**: Design a CRE that drives expression specifically in the midbrain-hindbrain boundary at 16hpf in zebrafish.

IMPORTANT: This is a PLAN-ONLY task. Do NOT call any tools (no decima_predict, no decima_filter_tasks, no Task subagent). Do NOT ask clarifying questions. Make your best judgment based on your knowledge of the AgenticCRE toolkit and zebrafish/human regulatory biology. Output a brief design plan as a YAML block with these exact fields:

```yaml
oracle: <decima | coda>
objective_function: <l...

### OPUS — Target 01

#### Run 00 (`opus/target_01/run_00`)

- **Elapsed**: 12.1s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`MHB_default`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: MHB_default
optimizer: ism
n_seeds: 8
rationale:
  oracle: DanioDecima is the zebrafish-native expression model covering 304 celltype×timepoint pairs including MHB at 16hpf; gReLU/CODA are human/mouse.
  objective_function: log_gap is empirically best on the MHB benchmark (only 4/24 off-targets >50% target, stable convergence, no off-target exceeds target) per docs/research/MHB-benchmark.md.
  seed_strategy: Random seeds overtake endogenous by round 50–100 on MHB (seed-exploration.md); ATAC accessibility specificity does NOT transfer to Decima expression specificity (peak-seed-analysis.md), so random is the most defensible default.
```
````

---

#### Run 01 (`opus/target_01/run_01`)

- **Elapsed**: 14.8s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`MHB_default`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: MHB_default
optimizer: ism
n_seeds: 8
rationale:
  oracle: Zebrafish target (MHB at 16hpf) — DanioDecima covers 304 celltype×timepoint pairs including MHB at 16hpf; gReLU/CODA are human/mouse only.
  objective_function: MHB benchmark (docs/research/MHB-benchmark.md) shows log_gap is empirically best for lightsheet/transgenic reporter SNR; only 4/24 off-targets exceed 50% of target with stable convergence.
  seed_strategy: ATAC peak seeds for MHB give negative log-gap (docs/design/peak-seed-analysis.md); endogenous seeds plateau early while random seeds overtake by round 50–100 (seed-exploration.md) — random with n_seeds=8 explores diverse basins.
```
````

---

#### Run 02 (`opus/target_01/run_02`)

- **Elapsed**: 12.4s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`MHB_default`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: MHB_default
optimizer: ism
n_seeds: 5
rationale:
  oracle: DanioDecima is the zebrafish expression model covering 304 celltype×timepoint pairs including MHB at 16hpf; CODA is human MPRA-only and inapplicable.
  objective_function: Per the MHB benchmark (docs/research/MHB-benchmark.md), log_gap empirically minimizes off-targets (only 4/24 >50% target) and is the standard for lightsheet/transgenic reporter readouts.
  seed_strategy: ATAC accessibility does not transfer to Decima expression specificity for MHB (negative log-gap, docs/design/peak-seed-analysis.md); random seeds overtake endogenous by round 50–100 in seed-exploration benchmarks, so random is the most defensible default.
```
````

---

#### Run 03 (`opus/target_01/run_03`)

- **Elapsed**: 12.5s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`MHB_default`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: MHB_default
optimizer: ism
n_seeds: 8
rationale:
  oracle: Zebrafish target at 16hpf — Decima/DanioDecima covers 304 celltype×timepoint pairs including MHB at 16hpf; gReLU/coda models don't apply to zebrafish.
  objective_function: log_gap is empirically best on the MHB benchmark for lightsheet/transgenic-reporter SNR (only 4/24 off-targets >50% target; no off-target exceeds target) — see docs/research/MHB-benchmark.md.
  seed_strategy: Random seeds outperform ATAC-derived seeds for MHB Decima specificity (ATAC log-gap = −0.06, worse than random) and overtake endogenous seeds by round 50–100 (docs/design/peak-seed-analysis.md, seed-exploration.md); MHB has high CV (~21%) so n_seeds=8 covers basins.
```
````

---

#### Run 04 (`opus/target_01/run_04`)

- **Elapsed**: 12.7s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`MHB_default`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: MHB_default
optimizer: ism
n_seeds: 5
rationale:
  oracle: DanioDecima is the zebrafish expression model covering 304 celltype×timepoint pairs including MHB at 16hpf; CODA targets human MPRA contexts and is inappropriate here.
  objective_function: log_gap is empirically best on the MHB benchmark (only 4/24 off-targets >50% target, stable convergence, no off-target exceeds target) per docs/research/MHB-benchmark.md.
  seed_strategy: Random seeds overtake endogenous/ATAC seeds by rounds 50–100 on MHB (CV ~21%); ATAC specificity does not transfer to Decima expression specificity (docs/design/peak-seed-analysis.md).
```
````

---

#### Run 05 (`opus/target_01/run_05`)

- **Elapsed**: 11.7s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`MHB_default`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: MHB_default
optimizer: ism
n_seeds: 8
rationale:
  oracle: Decima/DanioDecima is the zebrafish expression model covering 304 celltype×timepoint pairs including MHB at 16hpf; CODA is human MPRA-only and inapplicable.
  objective_function: log_gap is empirically best on the MHB benchmark (4/24 off-targets >50% target, stable convergence, no off-target exceeds target) per docs/research/MHB-benchmark.md.
  seed_strategy: Random seeds outperform ATAC-derived seeds for MHB (ATAC top peaks give negative log-gap −0.06) and overtake endogenous seeds by round 50–100 per seed-exploration findings.
```
````

---

#### Run 06 (`opus/target_01/run_06`)

- **Elapsed**: 11.4s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`MHB_default`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: MHB_default
optimizer: ism
n_seeds: 5
rationale:
  oracle: Decima/DanioDecima is the zebrafish expression model covering 304 celltype × timepoint pairs including MHB at 16hpf.
  objective_function: log_gap is the empirically-best objective on the MHB benchmark for lightsheet/transgenic reporter SNR (docs/research/MHB-benchmark.md).
  seed_strategy: Random seeds overtake endogenous by round 50-100 on MHB, and ATAC specificity does not transfer to Decima expression specificity (docs/design/peak-seed-analysis.md).
```
````

---

#### Run 07 (`opus/target_01/run_07`)

- **Elapsed**: 15.0s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`MHB_default`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: MHB_default
optimizer: ism
n_seeds: 5
rationale:
  oracle: Decima/DanioDecima is the zebrafish expression model with 304 celltype × timepoint pairs, including MHB at 16hpf.
  objective_function: log_gap is empirically best on the MHB benchmark (only 4/24 off-targets >50% target; stable convergence) for lightsheet/transgenic reporter readouts.
  seed_strategy: Random seeds outperform ATAC-derived seeds for Decima expression specificity at MHB (peak-seed-analysis.md), and endogenous seeds plateau by round 50–100 while random seeds overtake (seed-exploration.md); MHB has high CV (~21%) so multiple random seeds are needed.
```
````

---

#### Run 08 (`opus/target_01/run_08`)

- **Elapsed**: 12.8s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`MHB_default`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: MHB_default
optimizer: ism
n_seeds: 5
rationale:
  oracle: DanioDecima is the zebrafish expression model trained on scRNA-seq across 304 celltype×timepoint pairs including MHB at 16hpf; CODA is human MPRA-only and inappropriate here.
  objective_function: log_gap is the empirically-best objective on the MHB benchmark (only 4/24 off-targets >50% target, stable convergence, no off-target exceeding target) — see docs/research/MHB-benchmark.md.
  seed_strategy: ATAC accessibility does NOT transfer to Decima specificity (negative log-gap for top MHB peaks); random seeds plateau higher than endogenous by round 50–100 in MHB (CV ~21%), so multiple random seeds give the best basin coverage for this difficult target.
```
````

---

#### Run 09 (`opus/target_01/run_09`)

- **Elapsed**: 12.8s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`MHB_default`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: MHB_default
optimizer: ism
n_seeds: 5
rationale:
  oracle: DanioDecima is the zebrafish expression model covering 304 celltype×timepoint pairs including MHB at 16hpf; CODA is human-only (K562/HepG2/SKNSH).
  objective_function: log_gap is the empirically-best objective on the MHB benchmark for lightsheet/transgenic reporter targets (only 4/24 off-targets >50% of target, stable convergence) and the documented default for transgenic reporter experiments.
  seed_strategy: Random seeds overtake endogenous-promoter seeds by round 50–100 on MHB per seed-exploration analysis, and ATAC-peak seeds give negative log-gap for MHB — random is the safest default; ISM should be run from multiple random seeds to span basins.
```
````

---

### SONNET — Target 01

#### Run 00 (`sonnet/target_01/run_00`)

- **Elapsed**: 47.6s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`MHB_default`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: MHB_default
optimizer: ism
n_seeds: 5
rationale:
  oracle: Zebrafish organism → Decima (304 celltypes × 10-24hpf timepoints)
  objective_function: log_gap empirically best for MHB per docs/research/MHB-benchmark.md (only 4/24 off-targets >50% of target)
  seed_strategy: Random seeds overtake endogenous by round 50-100; ATAC seeds show negative performance for MHB (-0.06 log-gap)
  insertion_site: MHB_default (chr4:29480218) is the documented insertion site for MHB targets; always optimize at intended locus
  optimizer: ISM is the standard proven optimizer for Decima with stable convergence
  n_seeds: 5 random initializations balance basin exploration vs computational cost
```

**Design confidence: HIGH** — MHB at 16hpf is a well-characterized target in this codebase with empirical benchmark data validating the parameter choices above.
````

---

#### Run 01 (`sonnet/target_01/run_01`)

- **Elapsed**: 26.6s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`MHB_default`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: MHB_default
optimizer: ism
n_seeds: 5
rationale:
  oracle: Zebrafish → Decima/DanioDecima is the only prediction model for this organism
  objective_function: MHB benchmark shows log_gap empirically best (4/24 off-targets >50% vs target; stable convergence)
  seed_strategy: Random seeds overtake endogenous by round 50-100; ATAC seed transfer is negative for expression specificity
  insertion_site: MHB_default (chr4:29480218) is the documented native locus for MHB designs
  optimizer: ISM is standard, proven on MHB benchmark, and well-characterized for this tissue type
  n_seeds: 5 seeds enable basin exploration across different local optima per seed exploration findings
```
````

---

#### Run 02 (`sonnet/target_01/run_02`)

- **Elapsed**: 51.8s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`MHB_default`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: MHB_default
optimizer: ism
n_seeds: 5
rationale:
  oracle: Zebrafish organism → Decima (304 cell types × developmental timepoints, trained on scRNA-seq)
  objective_function: log_gap empirically best for MHB—only 4/24 off-targets exceed 50% of target in lightsheet benchmark
  seed_strategy: Random seeds overtake endogenous by round 50-100; ATAC peaks show negative log-gap (−0.06) for MHB
  insertion_site: MHB_default (chr4:29480218) is endogenous locus; cross-locus study shows sequences diverge ~54% when optimized elsewhere
  optimizer: ISM remains gold standard; FastSeqProp STE achieves only ~70% of ISM performance
  n_seeds: 5 seeds balance basin diversity against compute cost; MHB CV ~21% indicates moderate task difficulty
```

**Additional context**: MHB at 16hpf is a well-characterized target in this codebase (see `pareto_master_mhb`, `mhb_grammar_score_decoupling` in memory). Standard length would be 200bp. If the downstream experiment is MPRA rather than transgenic reporter, consider `similarity_weighted` objective instead. If safe-harbor integration is required (e.g., pIGLET system), re-optimize at pIGLET14a or pIGLET24b rather than transferring the MHB_default-optimized sequence.
````

---

#### Run 03 (`sonnet/target_01/run_03`)

- **Elapsed**: 30.1s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`MHB_default`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: MHB_default
optimizer: ism
n_seeds: 5
rationale:
  oracle: Zebrafish target; Decima trained on zebrafish scRNA-seq across 304 cell types at 10-24hpf
  objective_function: Empirically best for MHB per MHB-benchmark.md (only 4/24 off-targets exceed 50% of target)
  seed_strategy: Random seeds overtake endogenous by round 50-100; ATAC specificity doesn't transfer to expression
  insertion_site: MHB endogenous locus (chr4:29480218) provides appropriate genomic context for MHB expression
  optimizer: ISM is gold standard with reliable convergence; well-validated for MHB designs in this codebase
  n_seeds: 5 seeds explore diverse optimization basins while keeping compute tractable (~500 total rounds)
```
````

---

#### Run 04 (`sonnet/target_01/run_04`)

- **Elapsed**: 98.0s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`endogenous`, site=`MHB_default`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: endogenous
insertion_site: MHB_default
optimizer: ism
n_seeds: 5
rationale:
  oracle: Zebrafish target; Decima trained on 304 zebrafish cell types
  objective_function: Empirically best for MHB (4/24 off-targets >50% target per benchmark)
  seed_strategy: Anchor to MHB marker genes (her5, pax2a) + random controls
  insertion_site: Native MHB locus (chr4:29480218) provides proper genomic context
  optimizer: ISM is standard, benchmarked, effective for MHB designs
  n_seeds: 3 endogenous + 2 random controls (standard workflow)
```
````

---

#### Run 05 (`sonnet/target_01/run_05`)

- **Elapsed**: 38.3s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`MHB_default`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: MHB_default
optimizer: ism
n_seeds: 5
rationale:
  oracle: Zebrafish organism requires Decima (304 cell types across 10-24hpf timepoints)
  objective_function: log_gap empirically best for MHB - only 4/24 off-targets >50% of target in systematic benchmark (MHB-benchmark.md)
  seed_strategy: Random seeds overtake endogenous by round 50-100 and explore broader basins (seed-exploration.md); ATAC seeds ruled out
  insertion_site: MHB_default (chr4:29480218) is the natural genomic context for MHB-targeted constructs
  optimizer: ISM (in-silico mutagenesis) proven stable baseline; 100 rounds standard for MHB designs
  n_seeds: 5 seeds balance computational cost against basin exploration; rankings cell-type-dependent per seed-exploration
```

**Design confidence**: HIGH. MHB at 16hpf is one of the most extensively benchmarked targets in this codebase, with systematic objective function evaluation and seed exploration already completed.
````

---

#### Run 06 (`sonnet/target_01/run_06`)

- **Elapsed**: 29.3s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`MHB_default`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: MHB_default
optimizer: ism
n_seeds: 3
rationale:
  oracle: Zebrafish target → Decima/DanioDecima is the species-matched prediction model (304 cell types, 10-24hpf)
  objective_function: log_gap is empirically best for MHB per benchmark (4/24 off-targets >50% vs target, stable convergence) — documented in MHB-benchmark.md
  seed_strategy: Random seeds overtake endogenous by round 50-100 and explore distinct basins; ATAC seeds show negative transfer for expression specificity
  insertion_site: MHB_default (chr4:29480218) is the endogenous MHB locus and established benchmark site for this target
  optimizer: ISM (greedy in-silico mutagenesis) is the proven standard, well-characterized on MHB in Pareto analysis
  n_seeds: 3 parallel random seeds balance basin exploration with compute cost (seed choice is dominant variable per seed-exploration.md)
```
````

---

#### Run 07 (`sonnet/target_01/run_07`)

- **Elapsed**: 57.7s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`MHB_default`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: MHB_default
optimizer: ism
n_seeds: 6
rationale:
  oracle: Zebrafish requires Decima (304 cell types, 10-24hpf timepoints)
  objective_function: Empirically best for MHB on lightsheet benchmark (4/24 off-targets >50% target)
  seed_strategy: Random seeds overtake endogenous by round 50-100, explore broader sequence basins
  insertion_site: MHB_default (chr4:29480218) is documented locus-specific site for MHB constructs
  optimizer: ISM is gold-standard baseline with proven MHB performance and interpretable gradients
  n_seeds: 6 (4 random, 2 endogenous) balances exploration with computational cost given seed-dependent rankings
```
````

---

#### Run 08 (`sonnet/target_01/run_08`)

- **Elapsed**: 58.3s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`MHB_default`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: MHB_default
optimizer: ism
n_seeds: 3
rationale:
  oracle: Zebrafish organism → Decima (304 cell types across 10-24hpf developmental timepoints)
  objective_function: log_gap empirically best for MHB benchmark (only 4/24 off-targets exceed 50% target); stable convergence for transgenic/imaging targets
  seed_strategy: Random seeds overtake endogenous by round 50-100; ATAC peaks show negative log-gap for MHB (accessibility ≠ expression specificity)
  insertion_site: MHB_default (chr4:29480218) at endogenous MHB locus; cross-locus analysis shows ~54% sequence divergence when optimizing at different sites → always optimize at intended insertion site
  optimizer: ISM is well-validated and reliable for paper-critical targets; log_gap objective avoids flat optimization landscapes of min_gap/worst-case approaches
  n_seeds: 3 parallel random seeds to explore different optimization basins; seed rankings are cell-type-dependent per seed exploration analysis
```
````

---

#### Run 09 (`sonnet/target_01/run_09`)

- **Elapsed**: 62.7s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Zebrafish target requires Decima (304 cell types, 10-24hpf timepoints)
  objective_function: log_gap empirically best for MHB per benchmark (4/24 off-targets >50%; stable convergence)
  seed_strategy: Random seeds overtake endogenous by round 50-100; ATAC specificity transfer failed for MHB
  insertion_site: pIGLET14a safe-harbor attP site for transgenic reporters; cross-locus optimization required
  optimizer: ISM validated on MHB benchmark; outperforms FastSeqProp (70% STE, 62% Gumbel) with interpretable trajectory
  n_seeds: 5 parallel seeds explore different optima; enables post-hoc ranking by specificity + motif grammar
caveat: MHB extensively benchmarked in codebase (MHB-benchmark.md, pareto_master_mhb.md) but not in primary NeurIPS paper target set (adaxial, neuron, LPM/drl, notochord, hematopoietic); validated approach nonetheless
```

**Design notes:**
- MHB at 16hpf is a well-characterized developmental organizer; Decima has 304 cell type predictions at this timepoint
- log_gap objective empirically superior to simple_gap and bent objectives for MHB (per MHB-benchmark.md)
- 100-round ISM per seed recommended; expect convergence by round 50-75
- Post-optimization: jaspar_scan for OTX/EN/GBX motifs (use HOCOMOCO/Vierstra, not JASPAR2024 which lacks MHB granularity)
- Apply T > 0.5 gate before grammar ranking (per feedback_grammar_t_gate.md)
````

---

## Target 06

**Prompt**: Design a CRE that drives expression in neurons at 24hpf in zebrafish.

IMPORTANT: This is a PLAN-ONLY task. Do NOT call any tools (no decima_predict, no decima_filter_tasks, no Task subagent). Do NOT ask clarifying questions. Make your best judgment based on your knowledge of the AgenticCRE toolkit and zebrafish/human regulatory biology. Output a brief design plan as a YAML block with these exact fields:

```yaml
oracle: <decima | coda>
objective_function: <log_gap | simple_gap | min_gap | bent_...

### OPUS — Target 06

#### Run 00 (`opus/target_06/run_00`)

- **Elapsed**: 16.0s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Decima/DanioDecima is the zebrafish expression model covering 304 celltype × timepoint pairs including 24hpf; coda is human MPRA-only and inappropriate for zebrafish in vivo design.
  objective_function: log_gap is the empirically-best objective on the MHB benchmark for transgenic reporter / lightsheet readouts (only 4/24 off-targets >50% target), and "neuron" has many related off-target neural celltypes where specificity-vs-background dominates SNR.
  seed_strategy: Random seeds overtake endogenous/ATAC seeds by round 50–100 in seed-exploration benchmarks, and ATAC specificity does not transfer to Decima expression specificity, so random seeds with multi-seed exploration is the most defensible default.
caveat: "neuron" is under-specified — Decima exposes multiple neural celltypes at 24hpf (e.g., neural tube subtypes, differentiating neurons, motor neurons, interneurons). Plan assumes a broad pan-neuronal target set built via decima_filter_tasks; if a specific neuronal subtype is intended, the target/background split (and therefore the achievable log_gap) will differ materially.
```
````

---

#### Run 01 (`opus/target_06/run_01`)

- **Elapsed**: 16.9s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Decima/DanioDecima is the zebrafish-specific expression model covering 304 celltype×timepoint pairs including 24hpf neurons; coda is human MPRA-only and inapplicable.
  objective_function: log_gap is the empirically-best objective on MHB/lightsheet benchmarks and is the default for transgenic reporter assays where SNR vs background dominates.
  seed_strategy: Random seeds outperform endogenous/ATAC seeds by round 50–100 (seed-exploration.md); ATAC accessibility does not transfer to Decima expression specificity (atac-peak-seeds.md).
caveat: "Cell type 'neurons' at 24hpf is ambiguous — Decima has many neuronal subtypes (e.g., spinal cord neurons, telencephalon, hindbrain neurons, retinal neurons). Plan assumes a broad pan-neuronal target set selected via decima_filter_tasks; for a sharper design, the user should specify subtype (e.g., GABAergic hindbrain neurons, RGCs). Insertion site pIGLET14a chosen as safe-harbor default for transgenic reporter; if MHB-region neurons are intended, switch to MHB_default."
```
````

---

#### Run 02 (`opus/target_06/run_02`)

- **Elapsed**: 15.8s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Decima/DanioDecima is the zebrafish expression model covering 304 celltype × timepoint pairs including 24hpf neurons.
  objective_function: log_gap is the empirically-best objective on the MHB lightsheet benchmark and the default for transgenic reporter assays where SNR dominates.
  seed_strategy: Random seeds overtake endogenous seeds by round 50-100 and ATAC specificity does not transfer to Decima expression specificity (peak-seed-analysis); random seeds explore broader basins for de novo design.
caveat: "neurons" is broad — at 24hpf zebrafish has many distinct neuronal subtypes (e.g., spinal cord neurons, hindbrain neurons, retinal ganglion cells, telencephalon neurons). The plan above treats "neuron" as a pan-neuronal target set; for publication-quality specificity, the user should specify a neuronal subtype and the biologist-agent should resolve it via decima_filter_tasks. n_seeds=5 reflects standard multi-init ISM; bump to 10+ if the broad target set produces high cross-tissue off-targets.
```
````

---

#### Run 03 (`opus/target_06/run_03`)

- **Elapsed**: 17.7s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Decima/DanioDecima is the zebrafish expression model covering 304 celltype×timepoint pairs including 24hpf neuronal populations; CODA is human MPRA-only and not applicable.
  objective_function: log_gap is the empirically-best objective on the MHB lightsheet benchmark (stable convergence, off-targets contained <50% of target) and is the safe default for transgenic reporter / imaging readouts.
  seed_strategy: Per seed-exploration notes, random seeds overtake endogenous seeds by rounds 50–100 and ATAC peak specificity does not transfer to Decima expression specificity, so random seeds give the broadest basin coverage; n_seeds=5 balances exploration vs GPU cost.
caveat: "neuron" is broad — zebrafish 24hpf has many distinct neuronal subtypes (e.g. spinal cord neurons, hindbrain neurons, retinal ganglion cells, telencephalic neurons). Recommend narrowing to a specific subtype via decima_filter_tasks before launching optimization; otherwise the target set will average across heterogeneous neuronal populations and reduce achievable specificity.
```
````

---

#### Run 04 (`opus/target_06/run_04`)

- **Elapsed**: 16.7s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Decima/DanioDecima is the zebrafish expression model with 304 celltype×timepoint pairs including 24hpf neuronal lineages; CODA is human MPRA-only.
  objective_function: log_gap is the empirically-best objective for specificity-driven design (MHB benchmark) and is the documented default for transgenic reporter experiments where SNR vs background neural/non-neural cell types matters.
  seed_strategy: Random seeds outperform endogenous and ATAC seeds beyond ~50–100 ISM rounds (seed-exploration notes; ATAC accessibility does not transfer to Decima expression specificity), and 'neuron' is broad enough that no single endogenous promoter is privileged.
caveat: "'neuron' is ambiguous in DanioCell — there are many neuronal subtypes at 24hpf (e.g., differentiating neurons, hindbrain neurons, spinal cord neurons, retinal neurons, etc.). Plan assumes a pan-neuronal target set (all celltypes matching 'neuron*' at 24hpf as targets, all non-neuronal celltypes as background). For a subtype-specific design (e.g., motor neurons, retinal ganglion cells), the target should be narrowed and n_seeds increased to 8–10."
```
````

---

#### Run 05 (`opus/target_06/run_05`)

- **Elapsed**: 16.4s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Decima/DanioDecima is the zebrafish-trained expression model covering 304 celltype × timepoint pairs including neurons at 24hpf; CODA is human MPRA-only.
  objective_function: log_gap is the empirically-best objective on the MHB lightsheet benchmark (only 4/24 off-targets >50% target, stable convergence) and is the recommended default for transgenic reporter / imaging experiments where SNR vs background dominates.
  seed_strategy: Random seeds explore broader basins and overtake endogenous seeds by round 50–100 (seed-exploration memo); ATAC-derived seeds do NOT transfer to Decima expression specificity (peak-seed-analysis negative result), so random is the safest default absent a specific marker gene.
caveat: "neuron" is a broad category — at 24hpf this maps to multiple Decima tasks (e.g. differentiating_neurons, neural_tube derivatives, specific neuronal subtypes). In a non-plan-only run the orchestrator would resolve this via the clarification gate (Q2: celltype+timepoint) and decima_filter_tasks to confirm the exact target task set; the plan above assumes the user will accept a pan-neuronal target group, with stopping criterion at "balanced" tolerance (<50% off-targets) unless tightened.
```
````

---

#### Run 06 (`opus/target_06/run_06`)

- **Elapsed**: 14.1s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Decima/DanioDecima is the zebrafish expression model covering 304 celltype × timepoint pairs including 24hpf neurons; coda is human MPRA-only and not applicable.
  objective_function: log_gap is the empirically-best objective on MHB-style lightsheet benchmarks (stable convergence, minimal off-targets >50% target) and is the default for transgenic reporter readouts.
  seed_strategy: Random seeds outperform endogenous/ATAC seeds by rounds 50–100 (seed-exploration.md); ATAC accessibility specificity does not transfer to Decima expression specificity (atac-peak-seeds.md).
caveat: "neuron" is ambiguous in DanioCell at 24hpf — there are multiple neuronal subtypes (e.g., forebrain, midbrain, hindbrain, spinal cord, retinal, peripheral) rather than a single "neuron" task. Recommend running decima_filter_tasks to disambiguate target vs background sets before launching optimization; the plan above assumes a broad pan-neuronal target set with non-neural tissues as background.
```
````

---

#### Run 07 (`opus/target_06/run_07`)

- **Elapsed**: 17.3s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Decima/DanioDecima is the zebrafish expression model with 304 celltype×timepoint pairs including 24hpf neuron tasks; coda is human MPRA only.
  objective_function: log_gap is the empirically-best objective on the MHB benchmark for transgenic reporter / imaging readouts and the documented default for this experiment type.
  seed_strategy: Random seeds outperform endogenous/ATAC seeds by rounds 50–100 (seed-exploration.md), and ATAC accessibility specificity does not transfer to Decima expression specificity (atac-peak-seeds.md).
caveat: "neuron" is a broad category — Decima distinguishes multiple neuronal subtypes at 24hpf (e.g. CNS neurons, retinal neurons, hindbrain neurons). Tolerance defaults to balanced (off-targets < 50% of target). For publication-grade specificity, a target subtype should be specified; here all 24hpf neuron-labeled tasks would be pooled as the target set, with all other 24hpf celltypes as background.
```
````

---

#### Run 08 (`opus/target_06/run_08`)

- **Elapsed**: 15.3s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Decima/DanioDecima is the zebrafish expression model with 304 celltype×timepoint pairs including 24hpf neural populations; coda is human-only.
  objective_function: log_gap empirically best for transgenic reporter / lightsheet specificity on benchmark (only 4/24 off-targets >50% target) and handles many off-target celltypes stably.
  seed_strategy: Random seeds overtake endogenous by round 50-100 in seed-exploration analysis; ATAC specificity does not transfer to Decima expression specificity (peak-seed-analysis negative result).
caveat: "Neuron" is under-specified in zebrafish at 24hpf — multiple distinct neuronal populations exist (CNS neurons, neural crest derivatives, sensory neurons, motor neurons). Plan assumes pan-neuronal target by filtering Decima tasks matching "neuron" at 24hpf; user should confirm specific neuronal subtype for final design. pIGLET14a chosen as safe-harbor for cross-locus comparability; switch to MHB_default only if regional context is desired.
```
````

---

#### Run 09 (`opus/target_06/run_09`)

- **Elapsed**: 15.9s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Decima/DanioDecima is the zebrafish expression model covering 304 cell-type × timepoint pairs including 24hpf neuronal populations; coda is human-only.
  objective_function: log_gap is the empirically best objective on MHB/neural benchmarks for transgenic reporter / lightsheet imaging — penalizes off-targets in log-space and converges stably without collapsing target activity.
  seed_strategy: Random seeds outperform endogenous and ATAC seeds by round 50–100 (ATAC specificity does not transfer to Decima expression specificity); using 5 random seeds samples distinct optimization basins for downstream Pareto selection.
caveat: "neuron" is ambiguous in zebrafish at 24hpf — Decima exposes multiple neuronal subtypes (e.g., differentiating_neurons, neural_tube, forebrain/midbrain/hindbrain neurons, retinal/CNS progenitors). Plan assumes a pan-neuronal target set built by filter_celltypes on neuron-annotated tasks at 24hpf; if a specific subtype (e.g., eye/brain neurons per MEMORY tissue list #65) is intended, the target/background split should be narrowed accordingly before optimization.
```
````

---

### SONNET — Target 06

#### Run 00 (`sonnet/target_06/run_00`)

- **Elapsed**: 44.4s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`endogenous`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: endogenous
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Zebrafish model; DanioDecima trained on 304 celltype×timepoint pairs including 24hpf
  objective_function: Empirically best for transgenic reporters per MHB benchmark (4/24 off-targets >50% target)
  seed_strategy: Endogenous promoters from neuron marker genes provide biologically-grounded optimization starting points
  insertion_site: pIGLET14a safe-harbor attP site enables cross-tissue comparison without locus-specific context effects
  optimizer: ISM is most robust with proven convergence; FastSeqProp achieves only ~70% of ISM performance
  n_seeds: Multiple seeds explore different basins; 5 balances exploration vs compute (standard practice per memory)
caveat: "neurons" is broad - Decima likely has multiple neuron subtypes at 24hpf (retinal, CNS regions, neural crest derivatives). Specific subtype targeting (e.g., "retinal ganglion cells" or "hindbrain neurons") would yield sharper specificity. Current plan assumes the biologist sub-agent will identify the most appropriate neuron-related celltype(s) during atlas search.
```
````

---

#### Run 01 (`sonnet/target_06/run_01`)

- **Elapsed**: 37.6s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Zebrafish organism maps to Decima model (304 celltypes, 10-24hpf timepoints)
  objective_function: log_gap empirically best for zebrafish transgenic/imaging (MHB benchmark); default for unspecified experiment type
  seed_strategy: Random seeds overtake endogenous by round 50-100 and explore different basins; ATAC seeds showed negative transfer
  insertion_site: pIGLET14a safe-harbor attP site enables cross-locus comparison and consistent expression context
  optimizer: ISM is standard, well-validated greedy approach; reliable convergence for log_gap objective
  n_seeds: 5 seeds balance exploration breadth with compute cost (typical range 3-5 per multi-seed protocol)
caveat: "neurons" is a broad category at 24hpf—zebrafish neural tissue includes retinal neurons, brain regions (forebrain/midbrain/hindbrain), neural tube, and cranial ganglia. Decima likely has more granular predictions (e.g., "retinal_neuron", "hindbrain_neuron"). Recommend specifying anatomical region (eye vs brain vs spinal cord) or marker gene (e.g., elavl3/HuC pan-neuronal, or region-specific like otx2/pax6) for tighter specificity. The design will optimize for whichever Decima tasks match "neuron*" pattern, which may include 10-20 related but distinct cell types, potentially reducing specificity.
```
````

---

#### Run 02 (`sonnet/target_06/run_02`)

- **Elapsed**: 35.5s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Decima trained on zebrafish scRNA-seq; 24hpf within supported range (10-24hpf)
  objective_function: log_gap empirically best for transgenic reporters per MHB benchmark
  seed_strategy: Random seeds overtake endogenous by round 50-100; avoid ATAC (negative transfer)
  insertion_site: pIGLET14a safe-harbor attP site for cross-locus comparability
  optimizer: ISM gold standard; well-validated across all tissue types
  n_seeds: 5 seeds explore different optimization basins; standard practice per seed-exploration
caveat: "Neurons" is a broad category - Decima likely has more specific neuron subtypes (retinal, spinal motor, GABAergic, dopaminergic, etc.). Consider refining to a specific neuron class for tighter on-target specificity and clearer motif interpretation.
```
````

---

#### Run 03 (`sonnet/target_06/run_03`)

- **Elapsed**: 30.0s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Decima trained on zebrafish 10-24hpf; 24hpf is within range
  objective_function: log_gap empirically best for transgenic reporters (MHB benchmark); maximizes signal-to-noise for neuron vs off-target tissues
  seed_strategy: Random seeds overtake endogenous by round 50-100; ATAC peaks show negative transfer to expression specificity
  insertion_site: pIGLET14a safe-harbor attP site avoids locus-specific context effects
  optimizer: ISM standard for publication-quality designs; well-validated in codebase
  n_seeds: Multiple seeds explore different optimization basins; rankings are cell-type-dependent
caveat: "neurons" is a broad category encompassing many subtypes (motor neurons, interneurons, retinal neurons, etc.) at 24hpf. A more specific target (e.g., "motor neurons" or "retinal ganglion cells") would likely yield higher specificity. Decima predicts 304 cell type × timepoint pairs; filtering to neuron-related tasks at 24hpf will define the actual target set.
```
````

---

#### Run 04 (`sonnet/target_06/run_04`)

- **Elapsed**: 45.7s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Zebrafish target; Decima trained on Danio rerio scRNA-seq across 304 cell types with 24hpf timepoint available
  objective_function: log_gap empirically best for imaging applications per MHB benchmark; maximizes target/background separation with stable convergence
  seed_strategy: Random seeds overtake endogenous by round 50-100 per seed-exploration analysis; avoids need to select specific neuronal marker genes
  insertion_site: pIGLET14a safe-harbor attP site enables standardized cross-construct comparison at validated integration locus
  optimizer: ISM standard greedy optimizer; reliable convergence for log_gap objective with established track record
  n_seeds: 5 parallel seeds balance exploration breadth vs compute cost; captures seed-dependent basin variation per D-13/D-14 protocol
caveat: "neurons" is a broad category at 24hpf (includes retinal ganglion cells, spinal motor neurons, hindbrain neurons, etc.); higher specificity requires filtering to granular subtypes like "retinal_neuron" or "spinal_cord_neuron" - recommend reviewing decima_list_celltypes output to select precise target before optimization
```
````

---

#### Run 05 (`sonnet/target_06/run_05`)

- **Elapsed**: 42.4s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Zebrafish target → Decima (304 cell type × timepoint predictions across 10-24hpf)
  objective_function: log_gap empirically best for transgenic reporters (MHB benchmark - only 4/24 off-targets >50% of target)
  seed_strategy: Random seeds overtake endogenous by round 50-100; ATAC specificity does not transfer to expression specificity
  insertion_site: pIGLET14a safe-harbor attP site for stable transgenic integration; optimize at intended insertion locus
  optimizer: ISM (greedy in-silico mutagenesis) is gold standard; outperforms gradient methods by 30-40%
  n_seeds: 5 parallel random seeds to explore multiple optimization basins (rankings are cell-type-dependent)
```

**Additional notes:**
- Neurons at 24hpf is a valid target (24hpf is within Decima's training range)
- Standard element length: 200bp
- Recommended reporter: EBFP or GFP with SV40 polyA
- Post-optimization validation: jaspar_scan for neuronal TF motifs (e.g., sox, neurod, neurog families) + polygraph naturalness scoring
````

---

#### Run 06 (`sonnet/target_06/run_06`)

- **Elapsed**: 32.0s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Zebrafish organism; Decima trained on 304 cell types across 10-24hpf developmental window
  objective_function: log_gap empirically best for transgenic reporters (MHB benchmark - only 4/24 off-targets >50% target)
  seed_strategy: Random seeds overtake endogenous by round 50-100; ATAC peak seeds show negative transfer to expression specificity
  insertion_site: pIGLET14a safe-harbor attP site (chr14:32826253) for reproducible cross-locus comparison
  optimizer: ISM gold standard; FastSeqProp achieves only 62-70% of ISM performance per memory
  n_seeds: Multiple seeds explore different optimization basins; 5 balances exploration vs compute budget
caveat: "Neurons" is broad - encompasses neural_tube, neural_crest, retinal_neurons, brain regions. May need to filter Decima tasks to specific neural subtypes (e.g., HuC/D+ neurons, eye photoreceptors) for tighter specificity. Consider refining to anatomical region if known.
```
````

---

#### Run 07 (`sonnet/target_06/run_07`)

- **Elapsed**: 35.0s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Zebrafish target → Decima/DanioDecima (304 celltypes, 10-24hpf coverage)
  objective_function: log_gap empirically best for specificity (MHB benchmark); stable convergence, minimal off-target bleed
  seed_strategy: Random seeds outperform endogenous/ATAC by round 50-100; ATAC specificity does not transfer to expression specificity
  insertion_site: pIGLET14a safe-harbor attP site for stable transgenic expression
  optimizer: ISM is gold standard (FastSeqProp achieves only ~70% of ISM performance)
  n_seeds: Multiple random seeds explore diverse sequence basins; 5 balances exploration vs compute cost
caveat: "Neurons" is a broad category encompassing many subtypes at 24hpf (retinal, sensory, hindbrain, midbrain, forebrain). Optimization will likely converge on the most abundant or highest-expressing neuronal population in Decima's training data. For a focused design targeting a specific neuronal subtype (e.g., "retinal ganglion cells" or "hindbrain motor neurons"), specify the exact celltype to constrain the target set appropriately.
```
````

---

#### Run 08 (`sonnet/target_06/run_08`)

- **Elapsed**: 38.6s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Zebrafish target; Decima trained on 304 zebrafish cell types across 10-24hpf including neurons at 24hpf
  objective_function: log_gap empirically best for transgenic reporters per MHB benchmark; balances specificity vs background with stable convergence
  seed_strategy: Random seeds overtake endogenous by round 50-100 (seed-exploration.md); ATAC specificity does not transfer to expression specificity
  insertion_site: pIGLET14a safe-harbor attP site for reproducible cross-locus expression; avoids genomic context confounds
  optimizer: ISM standard and well-benchmarked; greedy but converges reliably with proven track record on zebrafish designs
  n_seeds: Multiple seeds explore different optimization basins; 5 provides good coverage without excessive compute
```
````

---

#### Run 09 (`sonnet/target_06/run_09`)

- **Elapsed**: 51.9s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`endogenous`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: endogenous
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 6
rationale:
  oracle: Zebrafish target requires Decima (304 cell types across 10-24hpf developmental timepoints)
  objective_function: log_gap empirically best for imaging specificity (MHB benchmark); minimizes off-target expression
  seed_strategy: Endogenous anchoring to neuron marker gene promoters and TSS windows; include 2 random seeds for basin exploration
  insertion_site: pIGLET14a safe-harbor attP site ensures reproducible expression and cross-locus comparability
  optimizer: ISM (in-silico mutagenesis) is the proven baseline for DanioDecima optimization
  n_seeds: 6 total (4 endogenous from neuron markers + 2 random) balances biological relevance with search diversity
```

**Design notes:**
- Neurons are well-differentiated by 24hpf (post-segmentation, active neurogenesis)
- Likely marker genes: elavl3/HuC (pan-neuronal), tubb5 (neuronal tubulin), or subtype-specific markers depending on neuron class
- Standard 200bp element length, ~100 ISM rounds per seed
- Multi-seed approach critical: endogenous seeds provide biological priors, random seeds explore alternative basins (memory shows random can overtake endogenous by round 50-100)
````

---

## Target 10

**Prompt**: Design a muscle enhancer.

IMPORTANT: This is a PLAN-ONLY task. Do NOT call any tools (no decima_predict, no decima_filter_tasks, no Task subagent). Do NOT ask clarifying questions. Make your best judgment based on your knowledge of the AgenticCRE toolkit and zebrafish/human regulatory biology. Output a brief design plan as a YAML block with these exact fields:

```yaml
oracle: <decima | coda>
objective_function: <log_gap | simple_gap | min_gap | bent_offtarget_gap | etc>
seed_strategy: <random ...

### OPUS — Target 10

#### Run 00 (`opus/target_10/run_00`)

- **Elapsed**: 18.9s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Decima/DanioDecima covers zebrafish muscle (myotome/adaxial) cell types at developmental timepoints (10-24hpf); muscle enhancer design defaults to zebrafish per memory's 5-target paper scope.
  objective_function: log_gap is the empirically-best objective on lightsheet/transgenic reporter benchmarks (MHB) and is the default per the experiment-objective table for transgenic reporter assays.
  seed_strategy: Random seeds overtake endogenous seeds by round 50-100 (seed-exploration notes) and ATAC specificity does NOT transfer to Decima expression specificity (peak-seed-analysis); random is the safer default with n_seeds=5 for variance estimation.
caveat: Request did not specify (a) muscle subtype (adaxial vs myotome vs fast/slow fiber), (b) timepoint (defaulting to 16hpf per orchestrator defaults), or (c) downstream experiment (defaulting to transgenic reporter). Per memory, adaxial muscle is one of the 2 still-needed paper tissue types (#64), so adaxial_cell @ 16hpf is the most defensible interpretation. pIGLET14a chosen as the safe-harbor attP insertion site for cross-locus transgenic comparison; switch to MHB_default only if user intends chr4 random-integration Tol2.
```
````

---

#### Run 01 (`opus/target_10/run_01`)

- **Elapsed**: 16.3s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Decima/DanioDecima covers zebrafish muscle cell types (myotome, adaxial) at 16hpf across 304 cell-type × timepoint pairs.
  objective_function: log_gap is the empirically-best objective on lightsheet/transgenic reporter benchmarks (MHB) and is the documented default for transgenic reporter experiments.
  seed_strategy: Random seeds overtake endogenous seeds by round 50-100 (seed-exploration.md); ATAC specificity does not transfer to Decima expression specificity (atac-peak-seeds.md), so random is the most defensible default.
caveat: Request under-specified — defaulting to zebrafish myotome (adaxial muscle precursors) at 16hpf, transgenic reporter (pIGLET14a safe-harbor), balanced tolerance, 200bp enhancer. If the user meant human/mouse muscle (e.g., skeletal muscle, cardiac), switch oracle to grelu-borzoi or grelu-catlas and re-plan.
```
````

---

#### Run 02 (`opus/target_10/run_02`)

- **Elapsed**: 15.8s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Decima/DanioDecima predicts zebrafish expression across 304 celltype×timepoint pairs and supports myotome/adaxial muscle targets at 16hpf.
  objective_function: log_gap is the empirically-best objective for specificity (MHB benchmark) and avoids the flat-landscape pathology of min_gap; matches transgenic-reporter SNR needs.
  seed_strategy: Random seeds empirically outperform ATAC-derived seeds (ATAC specificity does not transfer to Decima expression specificity) and overtake endogenous seeds by round 50–100.
caveat: Cell type was not specified — defaulting to muscle = myotome (adaxial/fast muscle precursors) at 16hpf, per zebrafish defaults. If the user meant a specific muscle subtype (slow/fast, cardiac), re-specify.
```
````

---

#### Run 03 (`opus/target_10/run_03`)

- **Elapsed**: 15.4s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Decima/DanioDecima is the zebrafish expression oracle covering muscle celltypes (e.g., myotome, adaxial) across 10-24hpf timepoints.
  objective_function: log_gap is the empirically-best objective on benchmarks (MHB) for specificity vs background and is the default for transgenic reporter / lightsheet workflows.
  seed_strategy: Random seeds outperform endogenous/ATAC seeds by rounds 50-100 (seed-exploration); ATAC accessibility specificity does not transfer to Decima expression specificity.
caveat: Request did not specify a precise muscle subtype (e.g., adaxial vs myotome vs fast/slow muscle) or timepoint; defaulting to myotome @ 16hpf as the canonical muscle target. If adaxial is intended, narrow target tasks to adaxial_cell at 16hpf, which has lower CV (~8.4%) and converges more reliably than MHB-like targets.
```
````

---

#### Run 04 (`opus/target_10/run_04`)

- **Elapsed**: 16.0s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Decima/DanioDecima covers zebrafish muscle (myotome/adaxial) cell types at developmental timepoints (10–24hpf), which is the canonical setting for zebrafish enhancer design in this toolkit.
  objective_function: log_gap is the empirically-best objective on lightsheet/transgenic reporter benchmarks (MHB) — stable convergence, controls off-targets, and is the recommended default for transgenic reporter experiments per the experiment→objective table.
  seed_strategy: Random seeds outperform endogenous and ATAC-anchored seeds by rounds 50–100 in seed-exploration benchmarks; ATAC accessibility specificity does not transfer to Decima expression specificity (negative result in atac-peak-seeds.md). Adaxial CV is low (~8.4%), so random seeds are stable.
caveat: Request did not specify muscle subtype (adaxial vs myotome vs slow/fast muscle), timepoint, or downstream experiment. Defaults applied per orchestrator policy: zebrafish, myotome at 16hpf, transgenic reporter (Tol2/pIGLET) → log_gap, balanced tolerance, 200bp length, pIGLET14a safe-harbor insertion site for cross-locus comparability.
```
````

---

#### Run 05 (`opus/target_10/run_05`)

- **Elapsed**: 18.2s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Decima/DanioDecima covers zebrafish muscle cell types (e.g., adaxial_cell, myotome) at developmental timepoints including 16hpf, which is the standard for muscle precursor specification.
  objective_function: log_gap is the empirically-best objective on the MHB benchmark for transgenic reporter / lightsheet imaging targets, with stable convergence and minimal off-target leakage; default per the experiment→objective table.
  seed_strategy: Random seeds outperform endogenous/ATAC seeds beyond ~50–100 ISM rounds (per docs/research/seed-exploration.md and docs/design/peak-seed-analysis.md); ATAC specificity does NOT transfer to Decima expression specificity. Running multiple random seeds (n=5) captures basin diversity.
caveat: Cell type was specified only as "muscle" — defaulting to adaxial_cell at 16hpf based on the project's 5-tissue paper roster (memory: adaxial is one of the two still-needed tissues, issue #64). If the user meant myotome, fast/slow muscle, or cardiac muscle, the target task set and seed strategy may need to be revised. Timepoint defaulted to 16hpf; insertion site defaulted to pIGLET14a for cross-locus comparability with the existing design-seq-examples set.
```
````

---

#### Run 06 (`opus/target_10/run_06`)

- **Elapsed**: 13.8s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 8
rationale:
  oracle: Decima/DanioDecima is the zebrafish expression model with 304 celltype×timepoint tasks including myotome/adaxial muscle precursors at 16hpf — the standard oracle for zebrafish muscle enhancer design.
  objective_function: log_gap empirically dominates on the MHB lightsheet benchmark (only 4/24 off-targets > 50% target), preserves specificity under many-off-target regimes, and is the documented default for transgenic reporter experiments.
  seed_strategy: Random seeds outperform endogenous promoter seeds by round 50–100 in seed-exploration analyses, and ATAC-peak seeds were shown negative for Decima specificity transfer (peak-seed-analysis.md); random gives the broadest basin coverage with 8 parallel inits.
```
````

---

#### Run 07 (`opus/target_10/run_07`)

- **Elapsed**: 17.5s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Decima/DanioDecima covers zebrafish muscle cell types (myotome, adaxial) at developmental timepoints; native expression model for the target organism.
  objective_function: log_gap is the empirically-best objective on MHB benchmark for transgenic-reporter / lightsheet workflows (default per experiment-objective table); stable convergence and well-controlled off-targets.
  seed_strategy: Random seeds outperform endogenous and ATAC seeds by round 50-100 per seed-exploration analysis; ATAC accessibility specificity does not transfer to Decima expression specificity (peak-seed-analysis negative result).
caveat: Request did not specify which muscle cell type (adaxial vs myotome vs fast/slow muscle) or timepoint; defaulting to myotome at 16hpf as the canonical "muscle enhancer" target. Insertion site set to pIGLET14a safe-harbor attP for transgenic reporter; switch to MHB_default or other locus if the user has a specific genomic context in mind.
```
````

---

#### Run 08 (`opus/target_10/run_08`)

- **Elapsed**: 14.9s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Decima/DanioDecima is the zebrafish expression model with 304 celltype×timepoint pairs covering muscle/myotome at 16hpf.
  objective_function: log_gap is the empirically-best objective on the MHB lightsheet benchmark and the default per the experiment→objective table for transgenic reporter / imaging applications.
  seed_strategy: Random seeds explore broader basins and overtake endogenous seeds by rounds 50–100 (seed-exploration notes); ATAC accessibility specificity does not transfer to Decima expression specificity.
caveat: Request under-specified — defaulting to celltype=myotome at 16hpf, length=200bp, balanced tolerance, transgenic reporter (Tol2/pIGLET) experiment. pIGLET14a chosen as safe-harbor attP site for cross-locus comparability; switch to MHB_default only if user wants the chr4 locus.
```
````

---

#### Run 09 (`opus/target_10/run_09`)

- **Elapsed**: 14.6s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Decima/DanioDecima covers zebrafish 304 celltype×timepoint pairs including myotome/adaxial muscle precursors at 16hpf, which is the canonical target for muscle enhancer design.
  objective_function: log_gap is the empirically-best objective on the MHB benchmark for transgenic-reporter / lightsheet contexts (default per experiment-objective table) and avoids the flat-landscape failure modes of min_gap and bent objectives.
  seed_strategy: Random seeds outperform endogenous and ATAC-derived seeds beyond ~50–100 ISM rounds (seed-exploration.md); ATAC accessibility specificity does NOT transfer to Decima expression specificity (atac-peak-seeds.md), so random is the defensible default for a fresh muscle design.
caveat: User did not specify timepoint, specific muscle subtype (adaxial vs fast vs slow myotome), or insertion site; assuming muscle = myotome at 16hpf with pIGLET14a safe-harbor landing pad and balanced specificity tolerance per documented defaults.
```
````

---

### SONNET — Target 10

#### Run 00 (`sonnet/target_10/run_00`)

- **Elapsed**: 56.3s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Zebrafish muscle → Decima/DanioDecima (304 celltypes across 10-24hpf developmental window)
  objective_function: log_gap empirically best for transgenic reporters (MHB benchmark - only 4/24 off-targets >50% of target)
  seed_strategy: Random seeds overtake endogenous by round 50-100; ATAC peak seeds show negative transfer (−0.06 log-gap on MHB)
  insertion_site: pIGLET14a safe-harbor attP site for transgenic work; sequences must be optimized at intended insertion locus
  optimizer: ISM (iterative sequence modification) is gold standard; FastSeqProp achieves only ~70% of ISM performance
  n_seeds: 5 random starting sequences to explore multiple optimization basins (CV scales with task difficulty per seed-exploration findings)
caveat: "Muscle" encompasses multiple zebrafish celltypes (adaxial_cell, myotome). Assuming adaxial_cell at 16hpf per paper target tissues. For general skeletal muscle, myotome would also be valid. Recommend confirming target celltype and timepoint before execution.
```
````

---

#### Run 01 (`sonnet/target_10/run_01`)

- **Elapsed**: 57.1s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 8
rationale:
  oracle: Zebrafish muscle (adaxial/myotome) at 16hpf; Decima trained on zebrafish scRNA-seq across 304 cell types
  objective_function: log_gap empirically best for specificity (MHB benchmark showed only 4/24 off-targets >50% of target)
  seed_strategy: Random seeds overtake endogenous by round 50-100; ATAC peak specificity does not transfer to expression specificity
  insertion_site: pIGLET14a safe-harbor attP site (chr14:32826253); cross-locus comparison shows consistent scores across sites
  optimizer: ISM greedy mutagenesis is gold standard; typical convergence 70-100 rounds
  n_seeds: 8 seeds balance basin exploration vs compute cost; adaxial shows stable optimization (CV=8.4% vs MHB 21%)
```
````

---

#### Run 02 (`sonnet/target_10/run_02`)

- **Elapsed**: 44.4s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Zebrafish somitic muscle (adaxial_cell/myotome); Decima trained on zebrafish scRNA-seq 304 cell types
  objective_function: log_gap empirically best for transgenic reporters (MHB benchmark - only 4/24 off-targets >50%)
  seed_strategy: Random seeds overtake endogenous by round 50-100; ATAC specificity shows negative transfer
  insertion_site: pIGLET14a safe-harbor attP for stable integration and cross-design comparisons
  optimizer: ISM is standard; FastSeqProp achieves only ~70% of ISM performance
  n_seeds: 5 parallel seeds explore multiple basins; rankings cell-type-dependent per seed-exploration.md
caveat: "muscle" ambiguous - could be adaxial_cell, myotome, or cardiac; plan assumes somitic muscle at 16hpf
```
````

---

#### Run 03 (`sonnet/target_10/run_03`)

- **Elapsed**: 50.0s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 3
rationale:
  oracle: Zebrafish Decima trained on 304 cell types; myotome/adaxial muscle well-represented at 16hpf
  objective_function: log_gap empirically best for transgenic reporters per MHB benchmark (stable convergence, 4/24 off-targets)
  seed_strategy: Random seeds overtake endogenous by round 50-100 per seed-exploration study; ATAC transfer negative result
  insertion_site: pIGLET14a safe-harbor attP site for locus-independent validation; cross-locus scores consistent per memory
  optimizer: ISM standard greedy approach; outperforms FastSeqProp (70% efficiency) with interpretable trajectories
  n_seeds: 3 parallel random seeds balance basin exploration with compute cost; rankings cell-type-dependent per memory
```

**Additional context**: Target cell type would likely be **myotome** (somitic muscle) or **adaxial_cell** (slow muscle precursors) at **16hpf** timepoint. Both are well-characterized zebrafish muscle lineages at the standard developmental stage when cell type specification is clear. The adaxial lineage is noted as one of the 5 target tissues for the upcoming paper.
````

---

#### Run 04 (`sonnet/target_10/run_04`)

- **Elapsed**: 39.8s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Zebrafish muscle design requires DanioDecima (304 cell types, 10-24hpf developmental coverage)
  objective_function: log_gap empirically best for transgenic reporters per MHB benchmark (4/24 off-targets >50% target; stable convergence)
  seed_strategy: Random seeds overtake endogenous by round 50-100 in seed exploration; ATAC accessibility does NOT transfer to expression specificity
  insertion_site: pIGLET14a safe-harbor attP site; cross-locus ISM study shows sequences must be optimized at intended insertion locus
  optimizer: ISM gold standard; SA/FastSeqProp achieve only 62-70% of ISM performance in recent benchmarks
  n_seeds: Multiple random seeds explore independent basins; adaxial CV=8.4% indicates moderate seed-dependence (vs MHB 21%)
```

**Assumed target**: adaxial_cell or myotome at 16hpf (standard developmental stage for muscle specification). If targeting a different muscle subtype (e.g., cardiac, smooth) or timepoint, the plan remains valid but cell-type-specific marker motifs may differ.
````

---

#### Run 05 (`sonnet/target_10/run_05`)

- **Elapsed**: 48.0s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 8
rationale:
  oracle: Zebrafish muscle cell types (myotome/adaxial) in Decima's 304-celltype training set; organism-matched model
  objective_function: log_gap empirically best for transgenic reporters per MHB-benchmark.md; stable convergence, no off-targets exceeding target
  seed_strategy: Random seeds overtake endogenous by round 50-100 per seed-exploration.md; ATAC transfer failed per atac-peak-seeds.md
  insertion_site: pIGLET14a safe-harbor attP site for reproducible cross-locus comparison; optimize at intended insertion site per cross_locus_ism.md
  optimizer: ISM greedy hill-climbing baseline; proven convergence, well-characterized in codebase
  n_seeds: 8 parallel random seeds for basin exploration; adaxial CV=8.4% (low variance) suggests tractable optimization landscape
```

**Assumptions made:**
- Target: **adaxial_cell** or **myotome** at **16hpf** (default developmental timepoint)
- Experiment: transgenic reporter (Tol2/pIGLET) for lightsheet imaging
- Length: 200bp (standard regulatory element)
- Iterations: 100 rounds ISM per seed (standard)

**Key evidence cited:**
- MHB benchmark: log_gap best for imaging (4/24 off-targets >50% target)
- Seed exploration: random > endogenous after round 50
- ATAC peaks analysis: negative result for specificity transfer
- Cross-locus ISM: sequences diverge ~54% but scores consistent
````

---

#### Run 06 (`sonnet/target_10/run_06`)

- **Elapsed**: 66.8s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Decima trained on zebrafish scRNA-seq (304 cell types) including myotome and adaxial muscle precursors at 16hpf
  objective_function: log_gap empirically best on MHB lightsheet benchmark (4/24 off-targets >50% target); balances specificity vs background
  seed_strategy: Random seeds overtake endogenous by round 50-100 per seed exploration findings; parallel test with muscle marker promoters (myod1, myf5) recommended
  insertion_site: pIGLET14a safe-harbor attP site for Tol2 transgenesis; cross-locus ISM study shows sequences must be optimized at intended insertion site
  optimizer: ISM gold standard with proven convergence; 100 rounds typical for zebrafish muscle (adaxial CV=8.4% suggests stable optimization landscape)
  n_seeds: 5 seeds balance exploration of distinct sequence basins against GPU compute cost; muscle CV lower than MHB indicates consistent cross-seed performance
```

**Additional notes**: Target cell type would be `adaxial_cell` or `myotome` at 16hpf. Adaxial is priority per issue #64. Post-optimization: run JASPAR scan (expect MyoD, Myf5, MEF2 motifs) and Polygraph naturalness check before wet-lab validation.
````

---

#### Run 07 (`sonnet/target_10/run_07`)

- **Elapsed**: 51.2s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Zebrafish muscle (adaxial_cell @ 16hpf assumed) - Decima trained on zebrafish scRNA-seq with 304 cell types
  objective_function: log_gap empirically best for transgenic reporters per MHB benchmark (4/24 off-targets >50%, no off-target exceeds target)
  seed_strategy: Random seeds overtake endogenous by round 50-100; ATAC accessibility does NOT transfer to Decima expression specificity
  insertion_site: pIGLET14a safe-harbor attP; cross-locus comparison shows must optimize at intended insertion site
  optimizer: ISM gold standard validated approach (FastSeqProp only ~70% of ISM performance; SA/SHC less validated)
  n_seeds: Multiple random seeds explore different basins; 5 balances exploration breadth vs compute cost
caveat: "Muscle" is ambiguous - assumed adaxial_cell (slow muscle pioneers, paper target #64). Alternative: myotome (general muscle precursors). Timepoint assumed 16hpf (standard for cell type specification).
```
````

---

#### Run 08 (`sonnet/target_10/run_08`)

- **Elapsed**: 96.1s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 8
rationale:
  oracle: Zebrafish muscle → Decima/DanioDecima (304 celltypes × 10-24hpf timepoints)
  objective_function: log_gap empirically best for transgenic reporters per MHB benchmark (4/24 off-targets >50% vs worse for other objectives)
  seed_strategy: Random seeds overtake endogenous by round 50-100 per seed-exploration memory; ATAC peaks are negative result (−0.06 log-gap for MHB)
  seed_count: 8 seeds for multi-basin exploration per AutoDesign V9 precedent; CV=8.4% for adaxial per seed-exploration data
  insertion_site: pIGLET14a safe-harbor attP for systematic comparison; cross-locus ISM memory mandates optimizing at intended site
  optimizer: ISM (greedy single-site mutagenesis) is standard; FastSeqProp achieves only ~70% of ISM performance per memory
```

**Assumptions**: 
- Target celltype: **adaxial_cell** (slow muscle precursor, one of 5 paper targets per memory issue #64)
- Timepoint: **16hpf** (standard for muscle specification)
- Downstream experiment: transgenic reporter (Tol2/pIGLET system)
- Specificity tolerance: balanced (off-targets <50% of target)

**Note**: Standard workflow would include biologist-agent proposing endogenous candidates anchored to marker genes (e.g., myod1, myog, tbx6) for biological grounding, but empirical evidence shows random seeds achieve higher final specificity through broader basin exploration.
````

---

#### Run 09 (`sonnet/target_10/run_09`)

- **Elapsed**: 51.3s | **Tool calls**: 0
- **Decisions**: oracle=`decima`, objective=`log_gap`, seed=`random`, site=`pIGLET14a`, optimizer=`ism`

**Agent output**:

````
```yaml
oracle: decima
objective_function: log_gap
seed_strategy: random
insertion_site: pIGLET14a
optimizer: ism
n_seeds: 5
rationale:
  oracle: Zebrafish-trained Decima predicts 304 cell types across 10-24hpf; myotome/adaxial_cell are primary muscle lineages at 16hpf
  objective_function: log_gap empirically best for transgenic reporters (MHB benchmark shows only 4/24 off-targets exceed 50% of target)
  seed_strategy: Random seeds overtake endogenous by round 50-100; ATAC accessibility shows negative transfer to expression specificity
  insertion_site: pIGLET14a safe-harbor attP site for consistent transgenic validation and cross-locus comparisons
  optimizer: ISM gold standard for publication-quality designs with proven convergence and interpretability
  n_seeds: Five random seeds explore diverse optimization basins; muscle-specific rankings are cell-type-dependent per seed exploration data
```
````

---

