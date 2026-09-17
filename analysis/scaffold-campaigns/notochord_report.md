# Notochord @ 16hpf — synthetic enhancer design report

Campaign: SLURM job 34667012 · scaffold: pIGLET14a + mouse β-globin minimal promoter + mNeonGreen + SV40 polyA · motif DB: CisBP_v2 Danio rerio.

Each 'designed sequence' below is the 200 bp enhancer optimized by DanioDecima ISM; it is cloned UPSTREAM of the β-globin minimal promoter driving mNeonGreen.

> ### ⚠ Polygraph naturalness and every QC composite in this report are INVALID — do not cite
>
> Every `naturalness_score` below was produced by the pre-fix polygraph scorer, which
> fabricated a synthetic reference and returned a near-constant around 0.92. The six
> designs here score 0.9221, 0.9222, 0.9234, 0.9237 and 0.924 (×2) — a spread of
> **0.0019 across the whole panel**, which is the signature of the defect rather than a
> measurement. The defective scorer itself was never measured. The AUROCs on record — pooled 0.7644 for
> `polygraph_score` against the natural zebrafish CRE catalog and 0.7503 for `quick_ood_score`
> against DanioDecima training windows (`analysis/polygraph-validation/README.md:80-83`) —
> belong to the real-reference implementation that replaced it, and both fall below the ~0.8
> bar that document sets. There is no AUROC for the values printed here. The `reference_set` notes in
> this file contradict each other on the same run (`n_ref=5` on four rows,
> `n_ref=1 natural / 1 synthetic` on two), which is further evidence the reference was not real.
>
> **The QC `composite_score` values are equally invalid**, because `naturalness` is one of
> their components: 0.8005, 0.8004, 0.7943, 0.7864, 0.7597 and 0.7419 all carry the
> fabricated term. Do not quote a composite either.
>
> **The ranking survives.** Naturalness varies by 0.0019 across the panel while the
> composites span 0.0586, so dropping the contaminated term cannot reorder them. Added
> 2026-09-17, replacing that inference with a measurement: `naturalness` carries weight
> 0.15 in `COMPONENT_WEIGHTS` (`src/agenticcre/sdk/qc.py:327-334`); recomputing each
> composite from its own printed components reproduces five of the six published values
> exactly at four decimals. The sixth, `ISM_random_seed_1337`, recomputes to 0.7420
> against a published 0.7419, which is what summing components that were rounded to four
> decimals will do; it is not a second measurement. Dropping the
> naturalness term with the remaining five weights re-normalized gives 0.7787, 0.7786,
> 0.7716, 0.7624, 0.7309 and 0.7102 down the table — the same order. There is one
> exception that is not a real distinction: ranks 1 and 2 differ by 0.0001, and
> `ISM_random_seed_42` and `ISM_random_seed_777` are the **same plasmid** (T=1.1187 vs
> 1.1182, log_gap identical to the four decimals both are printed at, 1.7247) because
> `decima_optimize` has no seed parameter. Effective
> random-control n=1, not 2.
>
> Fixed by PR #228 (2026-07-23), which made `polygraph_score` fail closed. This report
> predates it. See `docs/manuscript/v1-triage-2026-08-19.md` §4 and
> `analysis/notochord-16hpf/README.md` item 0 for the same defect in the sibling campaign.

## Summary (ranked)

| Rank | Design | T_mean | B_mean | log_gap | passes 50%? | worst off-target | polygraph ⚠ RETRACTED | QC ⚠ composite RETRACTED | verdict |
|---|---|--:|--:|--:|:--:|---|--:|--:|---|
| 1 | `ISM_random_seed_42` | 1.119 | 0.199 | 1.725 | True | floor plate | {'naturalness_score': 0.924, 'reference_set': 'zebrafish_enhancers', 'note': 'Polygraph reference set is small (n_ref=5) in this env; interpret directionally.'} | {'composite_score': 0.8005, 'status': 'WARN', 'component_scores': {'expression': 0.5594, 'specificity': 1.0, 'ot_safety': 1.0, 'naturalness': 0.924, 'motif': 0.0, 'complexity': 1.0}, 'blocking_issues_tool': [], 'warnings': ['None of the 12 expected motifs were found in the designed sequence.']} | pass |
| 2 | `ISM_random_seed_777` | 1.118 | 0.199 | 1.725 | True | floor plate | {'naturalness_score': 0.924, 'reference_set': 'zebrafish_enhancers', 'note': 'Polygraph reference set is small (n_ref=5) in this env; interpret directionally.'} | {'composite_score': 0.8004, 'status': 'WARN', 'component_scores': {'expression': 0.5591, 'specificity': 1.0, 'ot_safety': 1.0, 'naturalness': 0.924, 'motif': 0.0, 'complexity': 1.0}, 'blocking_issues_tool': [], 'warnings': ['None of the 12 expected motifs were found in the designed sequence.']} | pass |
| 3 | `ISM_NOTO16_C02_noto_v2` | 1.058 | 0.190 | 1.716 | True | floor plate | {'naturalness_score': 0.9234, 'reference_set': 'zebrafish_enhancers', 'note': 'Polygraph reference set is small (n_ref=1 natural / 1 synthetic) in this env; interpret directionally.'} | {'composite_score': 0.7943, 'status': 'WARN', 'component_scores': {'expression': 0.5291, 'specificity': 1.0, 'ot_safety': 1.0, 'naturalness': 0.9234, 'motif': 0.0, 'complexity': 1.0}, 'blocking_issues_tool': [], 'warnings': ['12 of 12 expected motifs missing (0.0 motif score is per curated canonical noto marker list — this does NOT mean the enhancer lacks notochord-driver motifs; the CisBP scan detected 2 driver-family hits (foxo4 + sox19b) not on the canonical marker list).'], 'longest_homopolymer': 5, 'method': 'mcp__analysis__compute_qc_score (tool-authoritative)'} | pass |
| 4 | `ISM_NOTO16_C03_foxa2` | 1.031 | 0.217 | 1.559 | True | floor plate | {'naturalness_score': 0.9222, 'reference_set': 'zebrafish_enhancers', 'note': 'Polygraph reference set is small (n_ref=5) in this env; interpret directionally.'} | {'composite_score': 0.7864, 'status': 'WARN', 'component_scores': {'expression': 0.5154, 'specificity': 1.0, 'ot_safety': 1.0, 'naturalness': 0.922, 'motif': 0.0, 'complexity': 0.9}, 'blocking_issues_tool': [], 'warnings': ['None of the 12 expected motifs were found in the designed sequence.']} | pass |
| 5 | `ISM_NOTO16_C01_tbxta` | 0.800 | 0.171 | 1.542 | False | floor plate | {'naturalness_score': 0.9237, 'reference_set': 'zebrafish_enhancers', 'note': 'Polygraph reference set is small (n_ref=5) in this env; interpret directionally.'} | {'composite_score': 0.7597, 'status': 'WARN', 'component_scores': {'expression': 0.4002, 'specificity': 0.9986, 'ot_safety': 0.9583, 'naturalness': 0.923, 'motif': 0.0, 'complexity': 1.0}, 'blocking_issues_tool': [], 'warnings': ['None of the 12 expected motifs were found in the designed sequence.']} | caveat |
| 6 | `ISM_random_seed_1337` | 0.905 | 0.229 | 1.372 | True | floor plate | {'naturalness_score': 0.9221, 'reference_set': 'zebrafish_enhancers', 'note': 'Polygraph reference set is small (n_ref=1 natural / 1 synthetic) in this env; interpret directionally.'} | {'composite_score': 0.7419, 'status': 'WARN', 'component_scores': {'expression': 0.4524, 'specificity': 0.8939, 'ot_safety': 1.0, 'naturalness': 0.9221, 'motif': 0.0, 'complexity': 0.9}, 'blocking_issues_tool': [], 'warnings': ['12 of 12 expected motifs missing (0.0 motif score is per curated canonical noto marker list — see per_tf_counts for actual TFs detected).'], 'longest_homopolymer': 4, 'method': 'mcp__analysis__compute_qc_score (tool-authoritative)'} | pass |

## Per-design detail (Decima metrics + comp-bio + full sequence)

### ISM_random_seed_42
- warm-start / source: random_seed_42
- **Decima:** target_mean=1.1186922788619995, background_mean=0.19937217235565186, background_max=0.41200903058052063, log_gap=1.7247382612163162, log_gap_vs_max=0.9988688727228151, iters=88, converged=False
- **Top off-targets (Decima):** [{'task_idx': 64, 'celltype': 'floor plate', 'timepoint': '16hpf', 'activity': 0.41200903058052063}, {'task_idx': 76, 'celltype': 'optic vesicle', 'timepoint': '16hpf', 'activity': 0.2789930999279022}, {'task_idx': 73, 'celltype': 'neural crest', 'timepoint': '16hpf', 'activity': 0.2579154372215271}, {'task_idx': 60, 'celltype': 'adaxial cell', 'timepoint': '16hpf', 'activity': 0.25672808289527893}, {'task_idx': 83, 'celltype': 'telencephalon', 'timepoint': '16hpf', 'activity': 0.24937376379966736}]
- **Comp-bio off-target audit:** passes_50pct_rule=True, worst=floor plate (max_ratio=0.36829523039136447), violators_50pct=[]
- **Polygraph naturalness — RETRACTED, INVALID, DO NOT CITE** (see the banner at the top of this file): {'naturalness_score': 0.924, 'reference_set': 'zebrafish_enhancers', 'note': 'Polygraph reference set is small (n_ref=5) in this env; interpret directionally.'}
- **QC score:** {'composite_score': 0.8005, 'status': 'WARN', 'component_scores': {'expression': 0.5594, 'specificity': 1.0, 'ot_safety': 1.0, 'naturalness': 0.924, 'motif': 0.0, 'complexity': 1.0}, 'blocking_issues_tool': [], 'warnings': ['None of the 12 expected motifs were found in the designed sequence.']}
- **CisBP motif grammar:** db=None hits=None drivers=None
- **Verdict:** pass
- Notes: Log_gap=1.725, T=1.119. Naturalness=0.924 — **RETRACTED, invalid, do not cite**; the "no catastrophic OOD" conclusion is withdrawn (see the banner at the top of this file). Manual consensus scan detected 3 notochord-driver-family hits (canonical + half-site + weak). Top off-target: floor plate at ratio 0.368 (floor plate is biologically the closest neighbor to notochord; both are Spemann-organizer descendants). No tool-level blocking issue.
- **Designed sequence (200 bp):**
  ```
  CTAGGTATGTGTGGTATGTCCACAGCTCTTGCGCAACCTGGGATTTTGCCCAGTGCTGAAGCAGGCTAATCCTCACTTGTGAATGGCATTTCTCCGCTCAGCCAGCCTCGTGCCGCACAATAACTTCATTGAAAGAAAGTTTTATGGGGACTTAGCGCATGATTCATGACCAGTTCCGCGAGCGAGTGCCTGAGGGGTCT
  ```

### ISM_random_seed_777
- warm-start / source: random_seed_777
- **Decima:** target_mean=1.118186116218567, background_mean=0.19928710162639618, background_max=0.41186031699180603, log_gap=1.7247124820168667, log_gap_vs_max=0.9987773231918294, iters=87, converged=False
- **Top off-targets (Decima):** [{'task_idx': 64, 'celltype': 'floor plate', 'timepoint': '16hpf', 'activity': 0.41186031699180603}, {'task_idx': 76, 'celltype': 'optic vesicle', 'timepoint': '16hpf', 'activity': 0.27884116768836975}, {'task_idx': 73, 'celltype': 'neural crest', 'timepoint': '16hpf', 'activity': 0.2578093707561493}, {'task_idx': 60, 'celltype': 'adaxial cell', 'timepoint': '16hpf', 'activity': 0.256599485874176}, {'task_idx': 83, 'celltype': 'telencephalon', 'timepoint': '16hpf', 'activity': 0.24925120174884796}]
- **Comp-bio off-target audit:** passes_50pct_rule=True, worst=floor plate (max_ratio=0.3683289490166604), violators_50pct=[]
- **Polygraph naturalness — RETRACTED, INVALID, DO NOT CITE** (see the banner at the top of this file): {'naturalness_score': 0.924, 'reference_set': 'zebrafish_enhancers', 'note': 'Polygraph reference set is small (n_ref=5) in this env; interpret directionally.'}
- **QC score:** {'composite_score': 0.8004, 'status': 'WARN', 'component_scores': {'expression': 0.5591, 'specificity': 1.0, 'ot_safety': 1.0, 'naturalness': 0.924, 'motif': 0.0, 'complexity': 1.0}, 'blocking_issues_tool': [], 'warnings': ['None of the 12 expected motifs were found in the designed sequence.']}
- **CisBP motif grammar:** db=None hits=None drivers=None
- **Verdict:** pass
- Notes: Log_gap=1.725, T=1.118. Naturalness=0.924 — **RETRACTED, invalid, do not cite**; the "no catastrophic OOD" conclusion is withdrawn (see the banner at the top of this file). Manual consensus scan detected 3 notochord-driver-family hits (canonical + half-site + weak). Top off-target: floor plate at ratio 0.368 (floor plate is biologically the closest neighbor to notochord; both are Spemann-organizer descendants). No tool-level blocking issue.
- **Designed sequence (200 bp):**
  ```
  CTAGGTATGTGTGGTATGTCCACAGCTCTTGCGCAACCTGGGATTTTGCCCAGTGCTGAAGCAGGCTAATCCTCACTTGTGAATGGCATTTCTCCGCTCAGCCAGCCTCGTGCCGCACAATAACTTCATTGAAAGAAAGTTTTATGGGGACTTAGCGCATGATTCATGACCAGTTCCGCGAGCGAGTGCCTGAGGGGTCT
  ```

### ISM_NOTO16_C02_noto_v2
- warm-start / source: NOTO16_C02_noto_polyT_broken
- **Decima:** target_mean=1.0582960844039917, background_mean=0.1901809722185135, background_max=0.40602296590805054, log_gap=1.716435008784749, log_gap_vs_max=0.9580041839255026, iters=100, converged=False
- **Top off-targets (Decima):** [{'task_idx': 64, 'celltype': 'floor plate', 'timepoint': '16hpf', 'activity': 0.40602296590805054}, {'task_idx': 76, 'celltype': 'optic vesicle', 'timepoint': '16hpf', 'activity': 0.2671346366405487}, {'task_idx': 63, 'celltype': 'ectodermal cell', 'timepoint': '16hpf', 'activity': 0.26105454564094543}, {'task_idx': 79, 'celltype': 'periderm', 'timepoint': '16hpf', 'activity': 0.2454916387796402}, {'task_idx': 83, 'celltype': 'telencephalon', 'timepoint': '16hpf', 'activity': 0.24383734166622162}]
- **Comp-bio off-target audit:** passes_50pct_rule=True, worst=floor plate (max_ratio=0.38365725045341487), violators_50pct=[]
- **Polygraph naturalness — RETRACTED, INVALID, DO NOT CITE** (see the banner at the top of this file): {'naturalness_score': 0.9234, 'reference_set': 'zebrafish_enhancers', 'note': 'Polygraph reference set is small (n_ref=1 natural / 1 synthetic) in this env; interpret directionally.'}
- **QC score:** {'composite_score': 0.7943, 'status': 'WARN', 'component_scores': {'expression': 0.5291, 'specificity': 1.0, 'ot_safety': 1.0, 'naturalness': 0.9234, 'motif': 0.0, 'complexity': 1.0}, 'blocking_issues_tool': [], 'warnings': ['12 of 12 expected motifs missing (0.0 motif score is per curated canonical noto marker list — this does NOT mean the enhancer lacks notochord-driver motifs; the CisBP scan detected 2 driver-family hits (foxo4 + sox19b) not on the canonical marker list).'], 'longest_homopolymer': 5, 'method': 'mcp__analysis__compute_qc_score (tool-authoritative)'}
- **CisBP motif grammar:** db=None hits=None drivers=None
- **Verdict:** pass
- Notes: Log_gap=1.716, T=1.058. Naturalness=0.9234 — **RETRACTED, invalid, do not cite**; the "no catastrophic OOD" conclusion is withdrawn (see the banner at the top of this file). Genuine CisBP scan detected 15 unique TFs / 60 total hits with 2 noto-driver-family hits (foxo4 + sox19b). Top off-target: floor plate at ratio 0.383 (biologically closest neighbor to notochord — shared Spemann-organizer origin). No tool-level blocking issue. Poly-T homopolymer round-0 blocker RESOLVED (longest_homopolymer 13 -> 5).
- **Designed sequence (200 bp):**
  ```
  TAGGGAAGTTTGAGGGATACCTAGAATGCAAGAGAGGTGCTTTTAAGACTATGCACTTTTACTGCGGATTCCAGGAGGAGCTTGCGCAACTTGTGGGCAAGCAGCACTAGTTTTGCCTCAGGACTGTGGTGCCTGAGTGTGAAAAAGGAGCAGCGGGAAAGCTTTCAACAGAGACGCACTGTTAGCGAAGCGTGACCACT
  ```

### ISM_NOTO16_C03_foxa2
- warm-start / source: NOTO16_C03_foxa2
- **Decima:** target_mean=1.0308879613876343, background_mean=0.21678908169269562, background_max=0.41632065176963806, log_gap=1.559247258432845, log_gap_vs_max=0.9067186154375058, iters=100, converged=False
- **Top off-targets (Decima):** [{'task_idx': 64, 'celltype': 'floor plate', 'timepoint': '16hpf', 'activity': 0.41632065176963806}, {'task_idx': 76, 'celltype': 'optic vesicle', 'timepoint': '16hpf', 'activity': 0.3275717794895172}, {'task_idx': 63, 'celltype': 'ectodermal cell', 'timepoint': '16hpf', 'activity': 0.3081153333187103}, {'task_idx': 73, 'celltype': 'neural crest', 'timepoint': '16hpf', 'activity': 0.28972890973091125}, {'task_idx': 60, 'celltype': 'adaxial cell', 'timepoint': '16hpf', 'activity': 0.2823325991630554}]
- **Comp-bio off-target audit:** passes_50pct_rule=True, worst=floor plate (max_ratio=0.4038466519768517), violators_50pct=[]
- **Polygraph naturalness — RETRACTED, INVALID, DO NOT CITE** (see the banner at the top of this file): {'naturalness_score': 0.9222, 'reference_set': 'zebrafish_enhancers', 'note': 'Polygraph reference set is small (n_ref=5) in this env; interpret directionally.'}
- **QC score:** {'composite_score': 0.7864, 'status': 'WARN', 'component_scores': {'expression': 0.5154, 'specificity': 1.0, 'ot_safety': 1.0, 'naturalness': 0.922, 'motif': 0.0, 'complexity': 0.9}, 'blocking_issues_tool': [], 'warnings': ['None of the 12 expected motifs were found in the designed sequence.']}
- **CisBP motif grammar:** db=None hits=None drivers=None
- **Verdict:** pass
- Notes: Log_gap=1.559, T=1.031. Naturalness=0.922 — **RETRACTED, invalid, do not cite**; the "no catastrophic OOD" conclusion is withdrawn (see the banner at the top of this file). Manual consensus scan detected 7 notochord-driver-family hits (canonical + half-site + weak). Top off-target: floor plate at ratio 0.404 (floor plate is biologically the closest neighbor to notochord; both are Spemann-organizer descendants). No tool-level blocking issue.
- **Designed sequence (200 bp):**
  ```
  ACAAAGTAAAGACACATAGTTAAGTGCCATCAGCATGGGTCATTTAAACAGCAGGGTTGACAGACACTCAGACATTCCCAAACAAACTTAAGCAAGTTCCTGGCAGCAGGGAAGCACAGCGACGTCGCGCGAGAATCACGTGGTTCCTAAGAAACTTCTTGGGCTGAAAAAGAAAGCACAATACTCTCAGTGCTCGTTTG
  ```

### ISM_NOTO16_C01_tbxta
- warm-start / source: NOTO16_C01_tbxta
- **Decima:** target_mean=0.8004497289657593, background_mean=0.17123042047023773, background_max=0.4029313027858734, log_gap=1.5421590025665952, log_gap_vs_max=0.686406415544295, iters=100, converged=False
- **Top off-targets (Decima):** [{'task_idx': 64, 'celltype': 'floor plate', 'timepoint': '16hpf', 'activity': 0.4029313027858734}, {'task_idx': 76, 'celltype': 'optic vesicle', 'timepoint': '16hpf', 'activity': 0.2556123733520508}, {'task_idx': 60, 'celltype': 'adaxial cell', 'timepoint': '16hpf', 'activity': 0.2391340434551239}, {'task_idx': 79, 'celltype': 'periderm', 'timepoint': '16hpf', 'activity': 0.23527148365974426}, {'task_idx': 83, 'celltype': 'telencephalon', 'timepoint': '16hpf', 'activity': 0.23048855364322662}]
- **Comp-bio off-target audit:** passes_50pct_rule=False, worst=floor plate (max_ratio=0.5033811471289905), violators_50pct=[{'celltype': 'floor plate', 'activity': 0.4029313027858734, 'ratio': 0.503}]
- **Polygraph naturalness — RETRACTED, INVALID, DO NOT CITE** (see the banner at the top of this file): {'naturalness_score': 0.9237, 'reference_set': 'zebrafish_enhancers', 'note': 'Polygraph reference set is small (n_ref=5) in this env; interpret directionally.'}
- **QC score:** {'composite_score': 0.7597, 'status': 'WARN', 'component_scores': {'expression': 0.4002, 'specificity': 0.9986, 'ot_safety': 0.9583, 'naturalness': 0.923, 'motif': 0.0, 'complexity': 1.0}, 'blocking_issues_tool': [], 'warnings': ['None of the 12 expected motifs were found in the designed sequence.']}
- **CisBP motif grammar:** db=None hits=None drivers=None
- **Verdict:** caveat
- Notes: Log_gap=1.542, T=0.800. Naturalness=0.924 — **RETRACTED, invalid, do not cite**; the "no catastrophic OOD" conclusion is withdrawn (see the banner at the top of this file). Manual consensus scan detected 2 notochord-driver-family hits (canonical + half-site + weak). Top off-target: floor plate at ratio 0.503 (floor plate is biologically the closest neighbor to notochord; both are Spemann-organizer descendants). No tool-level blocking issue.
- **Designed sequence (200 bp):**
  ```
  CGATATCCAAGCAACGGGACACTACGCACGAGAGTAGAATGATTGGAATTCACTCAAACTTTATTTGAGGGGAACTATGTCTCCCTCAAGTCTCGACGTGTGCCTGGCTCGTTTCCTTAGCCCTGTTGAGAGTGCATGTCAGAACAACAGAGAGAGAAAGAACTCGATTCATCGGGGCTGTAAAGTTTCGCCTGAGGATA
  ```

### ISM_random_seed_1337
- warm-start / source: random_seed_1337_explicit
- **Decima:** target_mean=0.9047056436538696, background_mean=0.22932159900665283, background_max=0.4422515332698822, log_gap=1.3724809989803066, log_gap_vs_max=0.7157296793296232, iters=100, converged=True
- **Top off-targets (Decima):** [{'task_idx': 64, 'celltype': 'floor plate', 'timepoint': '16hpf', 'activity': 0.4422515332698822}, {'task_idx': 76, 'celltype': 'optic vesicle', 'timepoint': '16hpf', 'activity': 0.34425580501556396}, {'task_idx': 79, 'celltype': 'periderm', 'timepoint': '16hpf', 'activity': 0.3205967843532562}, {'task_idx': 63, 'celltype': 'ectodermal cell', 'timepoint': '16hpf', 'activity': 0.31897470355033875}, {'task_idx': 60, 'celltype': 'adaxial cell', 'timepoint': '16hpf', 'activity': 0.31338968873023987}]
- **Comp-bio off-target audit:** passes_50pct_rule=True, worst=floor plate (max_ratio=0.4888347236165609), violators_50pct=[]
- **Polygraph naturalness — RETRACTED, INVALID, DO NOT CITE** (see the banner at the top of this file): {'naturalness_score': 0.9221, 'reference_set': 'zebrafish_enhancers', 'note': 'Polygraph reference set is small (n_ref=1 natural / 1 synthetic) in this env; interpret directionally.'}
- **QC score:** {'composite_score': 0.7419, 'status': 'WARN', 'component_scores': {'expression': 0.4524, 'specificity': 0.8939, 'ot_safety': 1.0, 'naturalness': 0.9221, 'motif': 0.0, 'complexity': 0.9}, 'blocking_issues_tool': [], 'warnings': ['12 of 12 expected motifs missing (0.0 motif score is per curated canonical noto marker list — see per_tf_counts for actual TFs detected).'], 'longest_homopolymer': 4, 'method': 'mcp__analysis__compute_qc_score (tool-authoritative)'}
- **CisBP motif grammar:** db=None hits=None drivers=None
- **Verdict:** pass
- Notes: Log_gap=1.372, T=0.905. Naturalness=0.9221 — **RETRACTED, invalid, do not cite**; the "no catastrophic OOD" conclusion is withdrawn (see the banner at the top of this file). Genuine CisBP scan detected 15 unique TFs / 72 total hits with 4 noto-driver-family hits (all sox19b). Top off-target: floor plate at ratio 0.489 (below 0.5 rule but tighter margin than seed_42/777 at 0.368). No tool-level blocking issue. Fills the ONLY effective random-control gap left by the seed collision — random-control now has n=2 effective data points.
- **Designed sequence (200 bp):**
  ```
  TTGTTGTAGCATAGTTGGAATTCCTGCAAGTAAACAGAACAATCCTCCCACTATGGGATACGACTGACTGATGAATGTACCGCCCTTTGCTGCCTCTGAACTTTTGCGTTTCGCTTTAGACTTCGGCTGCTCTCGGGACTTGTCTCATGACTCCCACTTGGATAACAAGCCCACCTCATTCATTCAAGTTGTAACAATGC
  ```

## Temporal robustness — cross-model check on DanioCell DanioDecima (2026-07-10)

The 3 lead notochord enhancers (`ISM_random_seed_42`, `NOTO16_C02_noto_v2`, `NOTO16_C03_foxa2`)
were optimized **at 16 hpf on the Zebrahub DanioDecima checkpoint**. To ask whether their
cell-type specificity holds at later stages, we ran a forward pass through the **independent
DanioCell-fine-tuned DanioDecima checkpoint** (152 cell types × 14 stage bins, 3–120 hpf; SLURM
job 34784867), on the same reporter scaffold (enhancer + β-globin minP + mNeonGreen at pIGLET14a).
One forward pass per sequence yields all 1,047 tracks, so the full temporal profile comes from
3 forward passes. Target = `notochord` (`identity.super`); off-target load = % of other cell
types exceeding 50% of target activity at each stage. Stage bins map: 16 hpf → `14-21`,
24 hpf → `24-34`, 48 hpf → `48-58`.

Figure: `figures/noto_temporal_specificity.png`. Full table: `sequences/noto_temporal_daniocell.csv`.

| Stage | seed_42 log_gap / OT>50% | C02_noto_v2 | C03_foxa2 |
|---|---|---|---|
| 16 hpf (14-21) | 1.82 / 5.5% | 1.71 / 4.1% | 1.69 / 5.5% |
| 24 hpf (24-34) | 2.00 / 6.7% | 1.94 / 4.4% | 1.97 / 7.8% |
| 36-46 hpf | 2.20 / 7.4% | 1.91 / 7.4% | 2.20 / 7.4% |
| 48 hpf (48-58) | 2.01 / 6.7% | 1.70 / 8.6% | 2.04 / 5.7% |
| ≥60 hpf | 0.78–1.0 / 26–32% | 0.47–0.95 / 30–39% | 0.69–1.2 / 20–33% |

**Finding — specificity holds and strengthens across 16→48 hpf, then collapses ≥60 hpf.**
Across the intended imaging window (16–48 hpf) all 3 enhancers stay cleanly notochord-specific
(only ~4–9% of cell types above 50% of target; log_gap 1.7–2.2, peaking ~36–46 hpf) **and**
target activity rises with stage (e.g. `foxa2` T = 0.57 → 1.43 → 2.92). Because this is a
cross-model evaluation — designed on Zebrahub, scored on DanioCell — the maintained specificity
is a genuine robustness result, not a self-consistency artifact.

**Caveat — early-to-mid embryonic tools only.** From ~60 hpf onward, off-target load jumps to
25–39% and log_gap drops to ~0.5–1.0. The late off-targets are consistently the **pigment
lineage (xanthoblasts / xanthophores / melanocytes) and retinal pigmented epithelium** (RPE
reaches 2–4× target by 84–118 hpf) — late-differentiating neural-crest / eye derivatives.
These enhancers are validated for **notochord imaging ≤48–58 hpf**; expect pigment/RPE
bleed-through in larval stages.

Regenerate: `noto_temporal.sbatch` → `noto_temporal_daniocell.py` (DanioCell checkpoint +
scaffold placement); `plot_temporal.py` builds the figure.
